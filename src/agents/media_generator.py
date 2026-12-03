"""Agent 6: AI Cover Image & Reel Video Generator (Nano Banana 2.1 + Omni 1.2 Flash)."""

from __future__ import annotations

import base64
from pathlib import Path
from typing import Any

from src.config import GEMINI_API_KEY, GEMINI_IMAGE_MODEL, GEMINI_VIDEO_MODEL
from src.llm import is_demo_mode


def generate_cover_image(script: dict[str, Any], out_path: Path) -> Path | None:
    """Generate a 9:16 Instagram Reel cover image using Gemini Nano Banana 2.1."""
    if is_demo_mode():
        return None

    from google import genai

    client = genai.Client(api_key=GEMINI_API_KEY)
    prompt = (
        f"Create a sleek, modern dark-mode SaaS / Web App UI showcase cover image (9:16 vertical) "
        f"for an Instagram Reel titled '{script.get('title', '')}'. "
        "Clean grid background, glowing dashboard cards, crisp typography space at top, high contrast, no clutter."
    )
    try:
        interaction = client.interactions.create(
            model=GEMINI_IMAGE_MODEL,
            input=prompt,
            store=False,
        )
        img = getattr(interaction, "output_image", None)
        if img and getattr(img, "data", None):
            raw_bytes = base64.b64decode(img.data) if isinstance(img.data, str) else img.data
            out_path.write_bytes(raw_bytes)
            return out_path
    except Exception:
        return None
    return None


def generate_reel_clip(script: dict[str, Any], out_path: Path, duration: int = 8) -> Path | None:
    """Generate a vertical 9:16 B-roll video clip using Gemini Omni 1.2 Flash."""
    if is_demo_mode():
        return None

    from google import genai

    client = genai.Client(api_key=GEMINI_API_KEY)
    prompt = (
        f"Vertical 9:16 sleek motion-graphics showcase of a modern custom Web Application dashboard "
        f"replacing messy spreadsheets, smooth dark-mode UI animations, topic: {script.get('title', '')}."
    )
    try:
        interaction = client.interactions.create(
            model=GEMINI_VIDEO_MODEL,
            input=prompt,
            generation_config={"aspect_ratio": "9:16", "duration_seconds": duration},
            store=False,
        )
        vid = getattr(interaction, "output_video", None)
        if vid and getattr(vid, "data", None):
            raw_bytes = base64.b64decode(vid.data) if isinstance(vid.data, str) else vid.data
            out_path.write_bytes(raw_bytes)
            return out_path
    except Exception:
        return None
    return None
