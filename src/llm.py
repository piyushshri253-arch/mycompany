"""Unified LLM client using google-genai with automatic offline demo fallback."""

from __future__ import annotations

import json
import os
import re
import time
from typing import Any
import httpx

from src.config import FORCE_DEMO_MODE, GEMINI_API_KEY, GEMINI_MODEL, GROQ_API_KEY, GROQ_MODEL
from src.cost_logger import log_api_call

FALLBACK_MODELS = ("gemini-4-argon", "gemini-3.8-flash")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "").strip()
_GROQ_COOLDOWN: dict[str, float] = {}


def _groq_keys() -> list[str]:
    """Support single GROQ_API_KEY or comma-separated GROQ_API_KEYS for zero-429 rotation."""
    raw = ",".join(
        x for x in (GROQ_API_KEY, os.getenv("GROQ_API_KEYS", ""), os.getenv("GROQ_API_KEY_2", "")) if x
    )
    return list(dict.fromkeys(k.strip() for k in raw.split(",") if k.strip()))


def is_demo_mode() -> bool:
    """Return True if running without Gemini/Groq API keys or if DEMO_MODE=1."""
    return FORCE_DEMO_MODE or (not GEMINI_API_KEY and not GROQ_API_KEY)


def _extract_json(text: str) -> Any:
    """Extract JSON object or array from model output, stripping markdown fences or surrounding prose."""
    cleaned = (text or "").strip()
    fence_match = re.search(r"```(?:json)?\s*([\s\S]*?)```", cleaned)
    if fence_match:
        cleaned = fence_match.group(1).strip()
    try:
        return json.loads(cleaned, strict=False)
    except Exception:
        obj_match = re.search(r"(\{[\s\S]*\}|\[[\s\S]*\])", cleaned)
        if obj_match:
            candidate = obj_match.group(1)
            try:
                return json.loads(candidate, strict=False)
            except Exception:
                # Strip trailing commas and control characters before } or ]
                repaired = re.sub(r",\s*([}\]])", r"\1", candidate)
                repaired = re.sub(r"[\x00-\x1f]+", " ", repaired)
                return json.loads(repaired, strict=False)
        raise


def _call_groq(prompt: str, system_role: str = "") -> str:
    """Call Groq API with per-model cooldown memory, multi-family + multi-key rotation."""
    messages = []
    if system_role:
        messages.append({"role": "system", "content": system_role})
    messages.append({"role": "user", "content": prompt})
    # Distinct Groq model families each have separate RPM/TPM buckets
    models = list(
        dict.fromkeys(
            m for m in (
                "llama-3.1-8b-instant",
                GROQ_MODEL,
                "llama-3.3-70b-versatile",
                "meta-llama/llama-4-scout-17b-16e-instruct",
                "qwen/qwen3-32b",
                "openai/gpt-oss-20b",
                "openai/gpt-oss-120b",
            ) if m
        )
    )
    keys = _groq_keys() or [GROQ_API_KEY]
    with httpx.Client(timeout=40.0) as client:
        last_resp = None
        max_retry_wait = 6.0
        for attempt in range(3):
            now = time.time()
            ordered = sorted(models, key=lambda m: 1 if _GROQ_COOLDOWN.get(m, 0.0) > now else 0)
            for key in keys:
                for gm in ordered:
                    if _GROQ_COOLDOWN.get(gm, 0.0) > time.time() and attempt == 0:
                        continue
                    resp = client.post(
                        "https://api.groq.com/openai/v1/chat/completions",
                        headers={
                            "Authorization": f"Bearer {key}",
                            "User-Agent": "social-media-agent-force/1.0",
                            "Accept": "application/json",
                        },
                        json={"model": gm, "messages": messages, "temperature": 0.6},
                    )
                    last_resp = resp
                    if resp.is_success:
                        txt = (resp.json()["choices"][0]["message"]["content"] or "").strip()
                        if txt:
                            log_api_call("groq", "chat_completions", model=gm, cost_usd=0.0, status="ok")
                            return txt
                        continue
                    if resp.status_code == 429:
                        try:
                            ra = min(22.0, float(resp.headers.get("retry-after", "10") or "10"))
                        except Exception:
                            ra = 10.0
                        _GROQ_COOLDOWN[gm] = time.time() + ra
                        max_retry_wait = max(max_retry_wait, min(22.0, ra + 1.0))
                        continue
            if attempt < 2:
                time.sleep(max_retry_wait)
        if last_resp is not None:
            last_resp.raise_for_status()
        return ""


def _call_gemini(prompt: str, system_role: str = "") -> str:
    """Call Google Gemini API across configured models with fast timeout."""
    from google import genai

    client = genai.Client(api_key=GEMINI_API_KEY.strip())
    full_input = f"{system_role}\n\n{prompt}".strip() if system_role else prompt
    models_to_try = []
    for m in ("gemini-3.5-flash-lite", GEMINI_MODEL, "gemini-3.8-flash"):
        if m and m not in models_to_try:
            models_to_try.append(m)

    last_err: Exception | None = None
    for model_name in models_to_try:
        try:
            resp = client.models.generate_content(model=model_name, contents=full_input)
            txt = (getattr(resp, "text", None) or "").strip()
            if txt:
                log_api_call("gemini", "generate_content", model=model_name, cost_usd=0.0, status="ok")
                return txt
        except Exception as exc:
            last_err = exc
            if "FAILED_PRECONDITION" in str(exc) or "location is not supported" in str(exc):
                break
            continue
    raise RuntimeError(f"All Gemini models failed: {last_err}") from last_err


def call_llm(prompt: str, system_role: str = "") -> str:
    """Call local Ollama, Groq (fastest + multi-model), or Gemini fallback."""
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

    errors: list[str] = []
    last_err: Exception | None = None
    if GROQ_API_KEY:
        try:
            return _call_groq(prompt, system_role=system_role)
        except Exception as exc:
            last_err = exc
            errors.append(f"Groq: {exc}")
    else:
        errors.append("Groq: GROQ_API_KEY not set")

    if GEMINI_API_KEY:
        try:
            return _call_gemini(prompt, system_role=system_role)
        except Exception as exc:
            last_err = exc
            errors.append(f"Gemini: {exc}")

    raise RuntimeError(f"All LLM providers failed: {' | '.join(errors)}") from last_err


def call_llm_json(prompt: str, system_role: str = "") -> Any:
    """Call LLM and parse the response as JSON, retrying once if output is empty/malformed."""
    last_err: Exception | None = None
    for attempt in range(3):
        suffix = (
            "Return ONLY valid JSON without extra commentary."
            if attempt == 0
            else "CRITICAL: Return ONLY a raw valid JSON object starting with { and ending with }. No markdown, no prose."
        )
        raw = call_llm(
            prompt=f"{prompt}\n\n{suffix}",
            system_role=system_role,
        )
        try:
            return _extract_json(raw)
        except Exception as exc:
            last_err = exc
    raise last_err if last_err else RuntimeError("call_llm_json returned invalid JSON")
