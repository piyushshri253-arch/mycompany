"""Unified LLM client using google-genai with automatic offline demo fallback."""

from __future__ import annotations

import json
import os
import re
import time
from typing import Any
import httpx

from src.config import FORCE_DEMO_MODE, GEMINI_API_KEY, GEMINI_MODEL, GROQ_API_KEY, GROQ_MODEL

FALLBACK_MODELS = ("gemini-4-argon", "gemini-3.8-flash")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "").strip()


def is_demo_mode() -> bool:
    """Return True if running without Gemini/Groq API keys or if DEMO_MODE=1."""
    return FORCE_DEMO_MODE or (not GEMINI_API_KEY and not GROQ_API_KEY)


def _extract_json(text: str) -> Any:
    """Extract JSON object or array from model output, stripping markdown fences."""
    cleaned = text.strip()
    fence_match = re.search(r"```(?:json)?\s*([\s\S]*?)```", cleaned)
    if fence_match:
        cleaned = fence_match.group(1).strip()
    return json.loads(cleaned)


def _call_groq(prompt: str, system_role: str = "") -> str:
    """Call Groq OpenAI-compatible API with multi-family model rotation & smart 429 retry."""
    messages = []
    if system_role:
        messages.append({"role": "system", "content": system_role})
    messages.append({"role": "user", "content": prompt})
    # Distinct Groq model families each have separate RPM/TPM buckets
    models = list(
        dict.fromkeys(
            m for m in (
                GROQ_MODEL,
                "llama-3.3-70b-versatile",
                "llama-3.1-8b-instant",
                "openai/gpt-oss-20b",
                "openai/gpt-oss-120b",
            ) if m
        )
    )
    with httpx.Client(timeout=40.0) as client:
        last_resp = None
        max_retry_wait = 4.0
        for attempt in range(3):
            for gm in models:
                resp = client.post(
                    "https://api.groq.com/openai/v1/chat/completions",
                    headers={"Authorization": f"Bearer {GROQ_API_KEY}"},
                    json={"model": gm, "messages": messages, "temperature": 0.6},
                )
                last_resp = resp
                if resp.is_success:
                    return (resp.json()["choices"][0]["message"]["content"] or "").strip()
                if resp.status_code == 429:
                    try:
                        max_retry_wait = max(max_retry_wait, min(20.0, float(resp.headers.get("retry-after", "6") or "6")))
                    except Exception:
                        pass
                    # Immediately try next model family (separate rate-limit bucket)
                    continue
            # Only sleep if every model family in this round was rate-limited
            if attempt < 2:
                time.sleep(max_retry_wait)
        if last_resp is not None:
            last_resp.raise_for_status()
        return ""


def _call_gemini(prompt: str, system_role: str = "") -> str:
    """Call Google Gemini API across configured models."""
    from google import genai

    client = genai.Client(api_key=GEMINI_API_KEY.strip())
    full_input = f"{system_role}\n\n{prompt}".strip() if system_role else prompt
    models_to_try = []
    for m in (GEMINI_MODEL, "gemini-2.5-flash", "gemini-2.0-flash", *FALLBACK_MODELS):
        if m and m not in models_to_try:
            models_to_try.append(m)

    last_err: Exception | None = None
    for model_name in models_to_try:
        try:
            if hasattr(client, "interactions"):
                interaction = client.interactions.create(
                    model=model_name,
                    input=full_input,
                    store=False,
                )
                txt = (getattr(interaction, "output_text", None) or "").strip()
                if txt:
                    return txt
        except Exception as exc:
            last_err = exc

        try:
            resp = client.models.generate_content(model=model_name, contents=full_input)
            txt = (getattr(resp, "text", None) or "").strip()
            if txt:
                return txt
        except Exception as exc:
            last_err = exc
            if "FAILED_PRECONDITION" in str(exc) or "location is not supported" in str(exc):
                break
            continue
    raise RuntimeError(f"All Gemini models failed: {last_err}") from last_err


def call_llm(prompt: str, system_role: str = "") -> str:
    """Call local Ollama, Gemini, or Groq fallback with cross-provider 429 recovery."""
    if OLLAMA_MODEL:
        full_input = f"{system_role}\n\n{prompt}".strip() if system_role else prompt
        with httpx.Client(timeout=60.0) as client:
            resp = client.post(
                "http://127.0.0.1:11434/api/generate",
                json={"model": OLLAMA_MODEL, "prompt": full_input, "stream": False},
            )
            resp.raise_for_status()
            return (resp.json().get("response") or "").strip()

    if is_demo_mode():
        raise RuntimeError("LLM called in demo mode")

    last_err: Exception | None = None
    # On Render/cloud, prefer Groq first (fast) and fall back to Gemini if Groq hits 429
    if os.getenv("RENDER") and GROQ_API_KEY:
        try:
            return _call_groq(prompt, system_role=system_role)
        except Exception as exc:
            last_err = exc
            if GEMINI_API_KEY:
                return _call_gemini(prompt, system_role=system_role)
            raise

    if GEMINI_API_KEY:
        try:
            return _call_gemini(prompt, system_role=system_role)
        except Exception as exc:
            last_err = exc

    if GROQ_API_KEY:
        return _call_groq(prompt, system_role=system_role)

    raise RuntimeError(f"All LLM providers failed: {last_err}") from last_err


def call_llm_json(prompt: str, system_role: str = "") -> Any:
    """Call Gemini and parse the response as JSON."""
    raw = call_llm(
        prompt=f"{prompt}\n\nReturn ONLY valid JSON without extra commentary.",
        system_role=system_role,
    )
    return _extract_json(raw)
