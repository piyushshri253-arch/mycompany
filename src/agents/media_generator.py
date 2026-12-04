"""Agent 6: AI Cover Image & Reel Video Generator (Nano Banana 2.1 + Omni 1.2 Flash)."""

from __future__ import annotations

import base64
from pathlib import Path
from typing import Any

from src.config import GEMINI_API_KEY, GEMINI_IMAGE_MODEL, GEMINI_VIDEO_MODEL
from src.llm import is_demo_mode


def generate_cover_image(script: dict[str, Any], out_path: Path) -> Path | None:
    """Generate a crisp 1080x1080 Instagram Graphic / Cover instantly via Pillow (or AI if USE_AI_IMAGE=1)."""
    import os
    if os.getenv("USE_AI_IMAGE", "0") == "1" and not is_demo_mode():
        try:
            from google import genai

            client = genai.Client(api_key=GEMINI_API_KEY)
            prompt = (
                f"Create a sleek, modern dark-mode SaaS / Web App UI showcase graphic (1:1) "
                f"for an Instagram post titled '{script.get('title', '')}'. "
                "Clean grid background, glowing neon-violet dashboard cards, high contrast."
            )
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
            pass

    # Guaranteed Pillow branded graphic fallback
    try:
        from PIL import Image, ImageDraw
        import textwrap
        from src.agents.video_assembler import _load_font

        w, h = 1080, 1080
        img = Image.new("RGB", (w, h), (8, 7, 26))
        draw = ImageDraw.Draw(img)
        for x in range(0, w, 90):
            draw.line([(x, 0), (x, h)], fill=(34, 24, 78), width=1)
        for y in range(0, h, 90):
            draw.line([(0, y), (w, y)], fill=(34, 24, 78), width=1)

        f_tag = _load_font(32, bold=True)
        f_title = _load_font(56, bold=True)
        f_hook = _load_font(38, bold=False)

        draw.rounded_rectangle([70, 80, 520, 145], radius=30, fill=(22, 16, 56), outline=(139, 92, 246), width=3)
        draw.text((100, 96), "@piyushshri253  •  WEB APPS", fill=(196, 181, 253), font=f_tag)

        draw.rounded_rectangle([70, 210, 1010, 820], radius=36, fill=(17, 13, 46), outline=(217, 70, 239), width=4)
        y_c = 270
        for line in textwrap.wrap(script.get("title", "Custom Web Apps"), width=24)[:3]:
            draw.text((115, y_c), line, fill=(255, 255, 255), font=f_title)
            y_c += 76
        y_c += 30
        for line in textwrap.wrap(script.get("hook", ""), width=34)[:4]:
            draw.text((115, y_c), line, fill=(147, 197, 253), font=f_hook)
            y_c += 54

        draw.rounded_rectangle([70, 880, 1010, 990], radius=28, fill=(91, 33, 182), outline=(217, 70, 239), width=3)
        draw.text((140, 916), 'Comment "WEB" for Free Web App Blueprint 👇', fill=(255, 255, 255), font=f_tag)
        img.save(out_path)
        return out_path
    except Exception:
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
