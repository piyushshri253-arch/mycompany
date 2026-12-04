"""Agent 6: Creative Multi-Layout 1080x1080 SaaS Graphic Studio & Reel Clip Generator."""

from __future__ import annotations

import base64
import hashlib
from pathlib import Path
import textwrap
from typing import Any

from PIL import Image, ImageDraw, ImageFilter

from src.config import GEMINI_API_KEY, GEMINI_IMAGE_MODEL, GEMINI_VIDEO_MODEL
from src.llm import is_demo_mode


def _ambient_bg(w: int, h: int, base: tuple[int, int, int], orb1: tuple[int, int, int], orb2: tuple[int, int, int]) -> Image.Image:
    """Create a rich, soft-blurred studio bokeh gradient background."""
    bg = Image.new("RGB", (w, h), base)
    d = ImageDraw.Draw(bg)
    d.ellipse([-140, -100, 620, 640], fill=orb1)
    d.ellipse([520, 480, 1260, 1220], fill=orb2)
    return bg.filter(ImageFilter.GaussianBlur(110))


def generate_cover_image(script: dict[str, Any], out_path: Path) -> Path | None:
    """Generate a creative, topic-matched 1080x1080 Instagram Graphic across 4 rotating SaaS layouts."""
    import os

    if os.getenv("USE_AI_IMAGE", "0") == "1" and not is_demo_mode():
        try:
            from google import genai

            client = genai.Client(api_key=GEMINI_API_KEY)
            prompt = (
                f"Create a sleek, modern dark-mode SaaS / Web App UI showcase graphic (1:1) "
                f"for an Instagram post titled '{script.get('title', '')}'."
            )
            interaction = client.interactions.create(model=GEMINI_IMAGE_MODEL, input=prompt, store=False)
            img = getattr(interaction, "output_image", None)
            if img and getattr(img, "data", None):
                raw_bytes = base64.b64decode(img.data) if isinstance(img.data, str) else img.data
                out_path.write_bytes(raw_bytes)
                return out_path
        except Exception:
            pass

    try:
        from src.agents.video_assembler import _load_font

        w, h = 1080, 1080
        title = script.get("title") or "Custom Web App Blueprint"
        hook = script.get("hook") or "Replace manual Excel & WhatsApp with a Custom Web App."
        scenes = script.get("scenes") or []

        seed = int(hashlib.md5(title.encode("utf-8")).hexdigest()[:6], 16)
        layout_idx = seed % 4

        f_tag = _load_font(26, bold=True)
        f_title = _load_font(52, bold=True)
        f_sub = _load_font(32, bold=False)
        f_card_h = _load_font(30, bold=True)
        f_card_b = _load_font(25, bold=False)
        f_cta = _load_font(30, bold=True)

        if layout_idx == 0:
            # Layout 0: Split "Old Way ❌ vs Custom Web App ✅" Comparison Card
            img = _ambient_bg(w, h, (10, 15, 30), (22, 78, 99), (88, 28, 135))
            draw = ImageDraw.Draw(img)
            accent = (34, 211, 238)
            draw.rounded_rectangle([65, 60, 470, 114], radius=24, fill=(15, 23, 42), outline=accent, width=2)
            draw.text((92, 73), "@piyushshri253  •  SAAS", fill=accent, font=f_tag)

            y = 145
            for line in textwrap.wrap(title, width=26)[:2]:
                draw.text((65, y), line, fill=(255, 255, 255), font=f_title)
                y += 66

            # Left card (Problem) & Right card (Solution)
            draw.rounded_rectangle([65, 320, 520, 840], radius=26, fill=(38, 16, 28), outline=(244, 63, 94), width=3)
            draw.text((95, 355), "❌ MANUAL CHAOS", fill=(251, 113, 133), font=f_card_h)
            left_txt = (scenes[0].get("card_title") if scenes else None) or hook
            ly = 425
            for line in textwrap.wrap(left_txt, width=20)[:5]:
                draw.text((95, ly), line, fill=(254, 205, 211), font=f_card_b)
                ly += 42
            draw.text((95, 760), "• 3+ Hrs Wasted Daily", fill=(253, 164, 175), font=f_card_b)

            draw.rounded_rectangle([555, 320, 1015, 840], radius=26, fill=(10, 36, 42), outline=(52, 211, 153), width=3)
            draw.text((585, 355), "✅ CUSTOM WEB APP", fill=(52, 211, 153), font=f_card_h)
            right_txt = (scenes[min(2, len(scenes) - 1)].get("card_title") if scenes else None) or "1-Click Automated Dashboard & Leads"
            ry = 425
            for line in textwrap.wrap(right_txt, width=20)[:4]:
                draw.text((585, ry), line, fill=(209, 250, 229), font=f_card_b)
                ry += 42
            # Mini growth bars inside right card
            for i, bh in enumerate((45, 75, 110, 145)):
                bx = 605 + i * 78
                draw.rounded_rectangle([bx, 790 - bh, bx + 48, 790], radius=8, fill=(52, 211, 153))

            draw.rounded_rectangle([65, 895, 1015, 1005], radius=28, fill=accent)
            draw.text((175, 932), 'Comment "WEB" for Free Blueprint 👇', fill=(10, 15, 30), font=f_cta)

        elif layout_idx == 1:
            # Layout 1: Dark Bento Grid SaaS Showcase
            img = _ambient_bg(w, h, (12, 10, 24), (109, 40, 217), (190, 24, 93))
            draw = ImageDraw.Draw(img)
            accent = (250, 204, 21)
            draw.text((70, 65), "@piyushshri253  •  SYSTEM BLUEPRINT", fill=accent, font=f_tag)
            y = 115
            for line in textwrap.wrap(title, width=26)[:2]:
                draw.text((70, y), line, fill=(255, 255, 255), font=f_title)
                y += 66

            # 3 Bento Tiles from actual script scenes
            tile_coords = [(70, 290, 525, 560), (555, 290, 1010, 560), (70, 585, 1010, 845)]
            for idx, (x0, y0, x1, y1) in enumerate(tile_coords):
                sc = scenes[idx] if idx < len(scenes) else {}
                badge = (sc.get("card_badge") or f"STEP 0{idx + 1}").upper()[:20]
                ctitle = sc.get("card_title") or sc.get("on_screen_text") or hook
                cmetric = sc.get("card_metric") or "Automated Flow"
                draw.rounded_rectangle([x0, y0, x1, y1], radius=26, fill=(24, 20, 44), outline=(168, 85, 247), width=3)
                draw.text((x0 + 28, y0 + 26), badge, fill=accent, font=f_tag)
                ty = y0 + 78
                for line in textwrap.wrap(ctitle, width=22 if idx < 2 else 42)[:3]:
                    draw.text((x0 + 28, ty), line, fill=(255, 255, 255), font=f_card_h)
                    ty += 40
                draw.text((x0 + 28, y1 - 52), f"⚡ {cmetric[:28]}", fill=(192, 132, 252), font=f_card_b)

            draw.rounded_rectangle([70, 895, 1010, 1005], radius=28, fill=(250, 204, 21))
            draw.text((175, 932), 'Save & Comment "WEB" for Demo 🚀', fill=(15, 15, 20), font=f_cta)

        elif layout_idx == 2:
            # Layout 2: Minimalist Apple / Editorial Light Canvas
            img = _ambient_bg(w, h, (244, 246, 252), (224, 231, 255), (209, 250, 229))
            draw = ImageDraw.Draw(img)
            indigo = (79, 70, 229)
            draw.rounded_rectangle([70, 65, 450, 118], radius=24, fill=indigo)
            draw.text((98, 78), "@piyushshri253  •  GUIDE", fill=(255, 255, 255), font=f_tag)

            y = 155
            for line in textwrap.wrap(title, width=24)[:2]:
                draw.text((70, y), line, fill=(15, 23, 42), font=f_title)
                y += 66
            draw.text((70, y + 10), textwrap.wrap(hook, width=44)[0], fill=(71, 85, 105), font=f_sub)

            # 3 Clean Checklist Cards
            cy = 390
            for idx in range(3):
                sc = scenes[idx] if idx < len(scenes) else {}
                item = sc.get("card_title") or sc.get("on_screen_text") or f"Custom SaaS Module #{idx + 1}"
                draw.rounded_rectangle([70, cy, 1010, cy + 130], radius=24, fill=(255, 255, 255), outline=(203, 213, 225), width=2)
                draw.ellipse([98, cy + 38, 152, cy + 92], fill=indigo)
                draw.text((116, cy + 48), str(idx + 1), fill=(255, 255, 255), font=f_card_h)
                draw.text((178, cy + 45), item[:38], fill=(15, 23, 42), font=f_card_h)
                cy += 155

            draw.rounded_rectangle([70, 895, 1010, 1005], radius=28, fill=(15, 23, 42))
            draw.text((185, 932), 'Comment "WEB" for Your App Plan ✨', fill=(255, 255, 255), font=f_cta)

        else:
            # Layout 3: Cyber Browser Window Showcase
            img = _ambient_bg(w, h, (8, 20, 24), (16, 185, 129), (14, 116, 144))
            draw = ImageDraw.Draw(img)
            emerald = (52, 211, 153)
            draw.rounded_rectangle([65, 65, 1015, 845], radius=28, fill=(13, 24, 33), outline=emerald, width=4)
            draw.rounded_rectangle([65, 65, 1015, 130], radius=28, fill=(20, 35, 48))
            for i, col in enumerate(((239, 68, 68), (245, 158, 11), (34, 197, 94))):
                draw.ellipse([105 + i * 32, 88, 123 + i * 32, 106], fill=col)
            draw.text((230, 84), "https://piyush-webapps.app/demo", fill=(148, 163, 184), font=f_card_b)

            y = 175
            for line in textwrap.wrap(title, width=25)[:2]:
                draw.text((105, y), line, fill=(255, 255, 255), font=f_title)
                y += 66
            hy = y + 18
            for line in textwrap.wrap(hook, width=36)[:3]:
                draw.text((105, hy), line, fill=(167, 243, 208), font=f_sub)
                hy += 46

            # Live metric bar card inside browser
            draw.rounded_rectangle([105, 550, 975, 795], radius=22, fill=(17, 34, 45), outline=emerald, width=2)
            draw.text((140, 585), "EXPECTED CLIENT IMPACT", fill=emerald, font=f_tag)
            draw.text((140, 640), "3x Faster Ops  •  24/7 Auto Leads", fill=(255, 255, 255), font=f_card_h)
            for i, bh in enumerate((50, 85, 70, 115, 140, 165)):
                bx = 620 + i * 52
                draw.rounded_rectangle([bx, 765 - bh, bx + 34, 765], radius=6, fill=emerald)

            draw.rounded_rectangle([65, 895, 1015, 1005], radius=28, fill=emerald)
            draw.text((185, 932), 'DM or Comment "WEB" to Build Yours 💻', fill=(8, 20, 24), font=f_cta)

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
