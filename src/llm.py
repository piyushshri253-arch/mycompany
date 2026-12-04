"""Unified LLM client using google-genai with automatic offline demo fallback."""

from __future__ import annotations

import json
import os
import re
import time
from typing import Any
import httpx

from src.config import FORCE_DEMO_MODE, GEMINI_API_KEY, GEMINI_MODEL

FALLBACK_MODELS = ("gemini-4-argon", "gemini-3.8-flash")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "").strip()


def is_demo_mode() -> bool:
    """Return True if running without a Gemini API key or if DEMO_MODE=1."""
    return FORCE_DEMO_MODE or not GEMINI_API_KEY


def _extract_json(text: str) -> Any:
    """Extract JSON object or array from model output, stripping markdown fences."""
    cleaned = text.strip()
    fence_match = re.search(r"```(?:json)?\s*([\s\S]*?)```", cleaned)
    if fence_match:
        cleaned = fence_match.group(1).strip()
    return json.loads(cleaned)


def call_llm(prompt: str, system_role: str = "") -> str:
    """Call local Ollama (if OLLAMA_MODEL set) or Gemini via google-genai with fallback."""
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
            continue
    raise RuntimeError(f"All Gemini models failed: {last_err}") from last_err


def call_llm_json(prompt: str, system_role: str = "") -> Any:
    """Call Gemini and parse the response as JSON."""
    raw = call_llm(
        prompt=f"{prompt}\n\nReturn ONLY valid JSON without extra commentary.",
        system_role=system_role,
    )
    return _extract_json(raw)
