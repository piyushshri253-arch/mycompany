"""Agent 6: Creative 3D Perspective SaaS Graphic Studio & Reel Clip Generator."""

from __future__ import annotations

import base64
import hashlib
from pathlib import Path
import shutil
import subprocess
import textwrap
from typing import Any

from PIL import Image, ImageDraw, ImageFilter

from src.config import APIFY_TOKEN, FAL_KEY, GEMINI_API_KEY, GEMINI_IMAGE_MODEL, GEMINI_VIDEO_MODEL, KNOWLEDGE_DIR, OUTPUT_DIR
from src.llm import is_demo_mode

THEMES_3D = [
    {"name": "cyber_cyan", "bg": (8, 13, 28), "orb1": (14, 116, 144), "orb2": (109, 40, 217), "accent": (34, 211, 238), "accent2": (168, 85, 247)},
    {"name": "emerald_saas", "bg": (6, 20, 18), "orb1": (16, 185, 129), "orb2": (14, 165, 233), "accent": (52, 211, 153), "accent2": (56, 189, 248)},
    {"name": "sunset_founder", "bg": (22, 10, 24), "orb1": (225, 29, 72), "orb2": (245, 158, 11), "accent": (251, 113, 133), "accent2": (251, 191, 36)},
    {"name": "royal_indigo", "bg": (11, 12, 32), "orb1": (79, 70, 229), "orb2": (217, 70, 239), "accent": (129, 140, 248), "accent2": (232, 121, 249)},
]


def _perspective_coeffs(src_pts: list[tuple[float, float]], dst_pts: list[tuple[float, float]]) -> list[float]:
    """Solve 8-parameter 3D homography coefficients for PIL Image.Transform.PERSPECTIVE."""
    matrix = []
    rhs = []
    for (x, y), (u, v) in zip(dst_pts, src_pts):
        matrix.append([x, y, 1, 0, 0, 0, -u * x, -u * y])
        matrix.append([0, 0, 0, x, y, 1, -v * x, -v * y])
        rhs.extend([u, v])
    # Gaussian elimination (8x8)
    n = 8
    a = [row + [rhs[i]] for i, row in enumerate(matrix)]
    for i in range(n):
        piv = max(range(i, n), key=lambda r: abs(a[r][i]))
        a[i], a[piv] = a[piv], a[i]
        div = a[i][i] or 1e-9
        a[i] = [v / div for v in a[i]]
        for r in range(n):
            if r != i:
                f = a[r][i]
                a[r] = [a[r][c] - f * a[i][c] for c in range(n + 1)]
    return [a[i][n] for i in range(n)]


def _extract_photo_backdrop(w: int, h: int, seed: int, theme: dict[str, Any]) -> Image.Image:
    """Blend a real B-roll desk/dashboard photo frame with ambient studio bokeh."""
    bg = Image.new("RGB", (w, h), theme["bg"])
    d = ImageDraw.Draw(bg)
    d.ellipse([-120, -80, 620, 660], fill=theme["orb1"])
    d.ellipse([480, 440, 1240, 1200], fill=theme["orb2"])
    bg = bg.filter(ImageFilter.GaussianBlur(115))

    ffmpeg = shutil.which("ffmpeg")
    broll_dir = OUTPUT_DIR / "broll"
    clips = sorted(p for p in broll_dir.glob("*.mp4") if not p.name.startswith("_") and p.stat().st_size > 200_000)
    if ffmpeg and clips:
        chosen = clips[seed % len(clips)]
        frame_png = OUTPUT_DIR / f"_bg_frame_{seed % 4}.png"
        try:
            subprocess.run(
                [ffmpeg, "-y", "-ss", "2.0", "-i", str(chosen), "-frames:v", "1", "-vf", f"scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h}", str(frame_png)],
                capture_output=True, text=True, timeout=10,
            )
            if frame_png.exists():
                photo = Image.open(frame_png).convert("RGB").filter(ImageFilter.GaussianBlur(12))
                bg = Image.blend(photo, bg, 0.58)
        except Exception:
            pass
    return bg.convert("RGBA")


def _build_3d_dashboard_card(title: str, scenes: list[dict[str, Any]], theme: dict[str, Any]) -> Image.Image:
    """Create a high-res glassmorphic SaaS UI card with 3D extruded bars & specular shine."""
    from src.agents.video_assembler import _load_font

    cw, ch = 800, 540
    card = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    draw = ImageDraw.Draw(card)

    # Frosted dark glass body
    draw.rounded_rectangle([0, 0, cw - 1, ch - 1], radius=34, fill=(14, 19, 36, 232), outline=(*theme["accent"], 235), width=4)
    # Top glass bar + macOS dots
    draw.rounded_rectangle([0, 0, cw - 1, 68], radius=34, fill=(24, 32, 58, 245))
    for i, col in enumerate(((239, 68, 68), (245, 158, 11), (34, 197, 94))):
        draw.ellipse([30 + i * 28, 24, 48 + i * 28, 42], fill=col)

    f_sm = _load_font(20, bold=True)
    f_md = _load_font(28, bold=True)
    f_lg = _load_font(38, bold=True)
    slug = "".join(ch.lower() if ch.isalnum() else "-" for ch in title).strip("-")[:24] or "custom-app"
    draw.text((140, 21), f"https://{slug}.app", fill=(148, 163, 184), font=f_sm)

    # Left Sidebar inside 3D UI
    draw.rounded_rectangle([24, 88, 220, ch - 24], radius=20, fill=(20, 27, 48, 220))
    for idx in range(4):
        sc = scenes[idx] if idx < len(scenes) else {}
        lbl = (sc.get("card_badge") or f"MODULE {idx + 1}")[:13]
        by = 112 + idx * 66
        is_active = idx == 0
        draw.rounded_rectangle([38, by, 206, by + 48], radius=12, fill=(*theme["accent"], 230) if is_active else (30, 41, 59, 180))
        draw.text((52, by + 12), lbl, fill=(10, 14, 26) if is_active else (203, 213, 225), font=f_sm)

    # Main Dashboard Panel
    sc0 = scenes[0] if scenes else {}
    kpi_title = (sc0.get("card_title") or title)[:28]
    kpi_stat = (sc0.get("card_metric") or "+310% Growth")[:22]
    draw.text((250, 96), kpi_title, fill=(255, 255, 255), font=f_md)
    draw.text((250, 142), kpi_stat, fill=theme["accent"], font=f_lg)

    # 3D Extruded Chart Bars (Front + Right Side + Top Face for true 3D depth)
    heights = (80, 130, 105, 175, 215, 255)
    base_y = 485
    for i, bh in enumerate(heights):
        bx = 265 + i * 82
        top_y = base_y - bh
        bw = 44
        dep = 14
        col_front = theme["accent"] if i >= 3 else theme["accent2"]
        col_side = tuple(max(0, int(c * 0.58)) for c in col_front)
        col_top = tuple(min(255, int(c * 1.25)) for c in col_front)
        # Front face
        draw.rectangle([bx, top_y, bx + bw, base_y], fill=(*col_front, 245))
        # Right 3D extruded face
        draw.polygon([(bx + bw, top_y), (bx + bw + dep, top_y - dep), (bx + bw + dep, base_y - dep), (bx + bw, base_y)], fill=(*col_side, 245))
        # Top 3D face
        draw.polygon([(bx, top_y), (bx + dep, top_y - dep), (bx + bw + dep, top_y - dep), (bx + bw, top_y)], fill=(*col_top, 245))

    # Diagonal specular glass reflection
    shine = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    sd = ImageDraw.Draw(shine)
    sd.polygon([(0, 0), (320, 0), (140, ch), (0, ch)], fill=(255, 255, 255, 22))
    card = Image.alpha_composite(card, shine)
    return card


def _warp_3d_overlay(canvas: Image.Image, card: Image.Image, dst_quad: list[tuple[float, float]]) -> Image.Image:
    """Warp a flat UI card into 3D perspective and composite with soft 3D shadow."""
    cw, ch = card.size
    w, h = canvas.size
    src_quad = [(0.0, 0.0), (float(cw), 0.0), (float(cw), float(ch)), (0.0, float(ch))]
    coeffs = _perspective_coeffs(src_quad, dst_quad)
    warped = card.transform((w, h), Image.Transform.PERSPECTIVE, coeffs, resample=Image.Resampling.BICUBIC)

    # Real 3D soft drop shadow beneath floating card
    alpha = warped.split()[3]
    shadow = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    shadow_layer = Image.new("RGBA", (w, h), (0, 0, 0, 175))
    shadow.paste(shadow_layer, (18, 28), alpha)
    shadow = shadow.filter(ImageFilter.GaussianBlur(24))

    out = Image.alpha_composite(canvas, shadow)
    return Image.alpha_composite(out, warped)


def generate_cover_image(script: dict[str, Any], out_path: Path) -> Path | None:
    """Generate a creative 3D Perspective Floating SaaS Graphic (1080x1080)."""
    import os

    if os.getenv("USE_AI_IMAGE", "0") == "1" and not is_demo_mode():
        try:
            from google import genai

            client = genai.Client(api_key=GEMINI_API_KEY)
            interaction = client.interactions.create(
                model=GEMINI_IMAGE_MODEL,
                input=f"3D isometric floating SaaS web app UI render for '{script.get('title', '')}'",
                store=False,
            )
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
        title = script.get("title") or "Custom Web App"
        hook = script.get("hook") or "Automate workflows & get 3x more leads."
        scenes = script.get("scenes") or []

        seed = int(hashlib.md5(title.encode("utf-8")).hexdigest()[:6], 16)
        theme = THEMES_3D[seed % len(THEMES_3D)]
        tilt_right = (seed % 2 == 0)

        canvas = _extract_photo_backdrop(w, h, seed, theme)

        # Build main 3D dashboard & warp in perspective
        dash_card = _build_3d_dashboard_card(title, scenes, theme)
        dst_main = (
            [(130.0, 320.0), (960.0, 260.0), (985.0, 825.0), (105.0, 775.0)]
            if tilt_right
            else [(120.0, 260.0), (950.0, 320.0), (975.0, 775.0), (95.0, 825.0)]
        )
        canvas = _warp_3d_overlay(canvas, dash_card, dst_main)

        # Build foreground floating 3D metric toast widget (layered depth!)
        f_sm = _load_font(22, bold=True)
        f_big = _load_font(34, bold=True)
        toast = Image.new("RGBA", (420, 160), (0, 0, 0, 0))
        td = ImageDraw.Draw(toast)
        td.rounded_rectangle([0, 0, 419, 159], radius=26, fill=(15, 23, 42, 242), outline=(*theme["accent2"], 250), width=4)
        sc_last = scenes[-1] if scenes else {}
        td.text((28, 26), ">> LIVE RESULT", fill=theme["accent"], font=f_sm)
        td.text((28, 72), (sc_last.get("card_metric") or "3.5 Hrs Saved/Day")[:22], fill=(255, 255, 255), font=f_big)

        dst_toast = (
            [(570.0, 675.0), (1005.0, 645.0), (1015.0, 840.0), (585.0, 860.0)]
            if tilt_right
            else [(75.0, 645.0), (510.0, 675.0), (495.0, 860.0), (65.0, 840.0)]
        )
        canvas = _warp_3d_overlay(canvas, toast, dst_toast)

        # Clean script-driven top badge, headline + dynamic CTA pill (no hardcoded @handle)
        draw = ImageDraw.Draw(canvas)
        f_tag = _load_font(24, bold=True)
        f_head = _load_font(50, bold=True)
        f_cta = _load_font(30, bold=True)

        top_badge = ((scenes[0].get("card_badge") if scenes else None) or "WORKFLOW UPGRADE").upper()[:24]
        draw.rounded_rectangle([65, 48, 435, 98], radius=22, fill=(15, 23, 42, 220), outline=(*theme["accent"], 230), width=2)
        draw.text((90, 59), top_badge, fill=theme["accent"], font=f_tag)

        hy = 122
        for line in textwrap.wrap(title, width=28)[:2]:
            draw.text((68, hy + 3), line, fill=(0, 0, 0, 180), font=f_head)
            draw.text((65, hy), line, fill=(255, 255, 255), font=f_head)
            hy += 58

        cta_txt = (sc_last.get("on_screen_text") or 'Comment "WEB" to Upgrade ->')[:38]
        draw.rounded_rectangle([65, 920, 1015, 1018], radius=28, fill=(*theme["accent"], 245))
        bb = draw.textbbox((0, 0), cta_txt, font=f_cta)
        draw.text(((w - (bb[2] - bb[0])) // 2, 952), cta_txt, fill=(10, 14, 26), font=f_cta)

        canvas.convert("RGB").save(out_path)
        return out_path
    except Exception:
        return None


def _render_neon_mindmap_slide(
    slide_idx: int,
    total_slides: int,
    badge: str,
    title: str,
    body_text: str,
    nodes: list[str],
    out_path: Path,
) -> Path:
    """Render an upgraded dark charcoal + electric neon-green seamless mind-map carousel slide (1080x1350)."""
    from PIL import ImageFont

    def _font(sz: int, bold: bool = True) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
        paths = (
            ["C:/Windows/Fonts/segoeuib.ttf", "C:/Windows/Fonts/arialbd.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"]
            if bold
            else ["C:/Windows/Fonts/segoeui.ttf", "C:/Windows/Fonts/arial.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"]
        )
        for fp in paths:
            if Path(fp).exists():
                return ImageFont.truetype(fp, sz)
        return ImageFont.load_default()

    w, h = 1080, 1350
    img = Image.new("RGBA", (w, h), (20, 21, 20, 255))
    # Subtle neon emerald ambient glow in corners
    glow = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gd.ellipse((-180, -180, 420, 420), fill=(0, 255, 56, 36))
    gd.ellipse((680, 920, 1280, 1520), fill=(34, 211, 238, 30))
    glow = glow.filter(ImageFilter.GaussianBlur(80))
    img = Image.alpha_composite(img, glow)

    draw = ImageDraw.Draw(img)
    neon = (0, 255, 56, 255)
    cyan = (34, 211, 238, 255)

    # Top creator tag + slide indicator
    f_small = _font(28, bold=False)
    f_badge = _font(32, bold=True)
    f_title = _font(58, bold=True)
    f_body = _font(34, bold=False)
    f_node = _font(32, bold=True)

    draw.text((64, 54), "@piyushshri253  •  DEV & AI GUIDE", font=f_small, fill=(148, 163, 184, 255))
    draw.text((w - 170, 54), f"{slide_idx:02d} / {total_slides:02d}", font=f_badge, fill=neon)

    # Seamless horizontal neon mind-map connector spanning across slides (psychological swipe hook!)
    conn_y = 665
    x_start = 90 if slide_idx == 1 else 0
    x_end = w - 90 if slide_idx == total_slides else w
    draw.line([(x_start, conn_y), (x_end, conn_y)], fill=neon, width=5)
    draw.ellipse((520, conn_y - 12, 544, conn_y + 12), fill=neon)

    # Neon-green rounded pill header
    pill_w = min(920, max(320, len(badge) * 26 + 90))
    draw.rounded_rectangle((64, 150, 64 + pill_w, 224), radius=24, fill=neon)
    draw.text((94, 167), badge.upper()[:34], font=f_badge, fill=(15, 20, 15, 255))

    # Main Headline
    y_cur = 265
    for line in textwrap.wrap(title, width=24)[:3]:
        draw.text((64, y_cur), line, font=f_title, fill=(255, 255, 255, 255))
        y_cur += 72

    # Explanation text
    y_cur += 16
    for line in textwrap.wrap(body_text, width=42)[:4]:
        draw.text((64, y_cur), line, font=f_body, fill=(203, 213, 225, 255))
        y_cur += 46

    # Flowchart sub-nodes below connector line
    node_y = 735
    for i, node_txt in enumerate(nodes[:3]):
        box_top = node_y + i * 165
        draw.line([(532, conn_y if i == 0 else box_top - 32), (532, box_top)], fill=cyan, width=3)
        draw.rounded_rectangle((84, box_top, w - 84, box_top + 126), radius=22, fill=(26, 30, 28, 245), outline=neon if i % 2 == 0 else cyan, width=3)
        draw.text((120, box_top + 42), f"▸  {node_txt[:42]}", font=f_node, fill=(248, 250, 252, 255))

    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.convert("RGB").save(out_path, format="PNG")
    return out_path


def generate_carousel_images(script: dict[str, Any], out_dir: Path, base_name: str) -> list[Path]:
    """Generate a 4-slide seamless neon mind-map Instagram Carousel (Hook -> Steps -> Setup -> Save/Comment CTA)."""
    slides: list[Path] = []
    scenes = script.get("scenes") or []
    title = script.get("title") or "Developer & AI Guide"
    hook = script.get("hook") or "Step-by-step workflow to build & automate faster."

    slide_specs = [
        (
            "01 / START HERE",
            title,
            hook,
            [
                (scenes[0].get("card_title") if scenes else None) or "Core Concept & Market Use-Case",
                (scenes[1].get("card_title") if len(scenes) > 1 else None) or "Architecture & Setup",
                "Swipe -> Full Step-by-Step Breakdown",
            ],
        ),
        (
            (scenes[0].get("card_badge") if scenes else None) or "02 / CORE SETUP",
            (scenes[0].get("on_screen_text") if scenes else None) or "Install & Configure",
            (scenes[0].get("spoken") if scenes else hook),
            [
                (scenes[0].get("card_title") if scenes else None) or "Step 1: Project Initialization",
                (scenes[0].get("card_metric") if scenes else None) or "Fast & Production Ready",
            ],
        ),
        (
            (scenes[min(2, len(scenes) - 1)].get("card_badge") if scenes else None) or "03 / EXECUTION",
            (scenes[min(2, len(scenes) - 1)].get("on_screen_text") if scenes else None) or "How It Works Live",
            (scenes[min(2, len(scenes) - 1)].get("spoken") if scenes else "Automate the workflow cleanly."),
            [s.get("card_title") or s.get("on_screen_text") or "Key Step" for s in scenes[1:4]] or ["API & Logic Integration", "Automated Pipeline Run"],
        ),
        (
            "04 / SAVE & APPLY",
            "Save This Guide & Try Today",
            (scenes[-1].get("spoken") if scenes else "Save this carousel and comment your questions below!"),
            [
                "Bookmark (Save) for your next project",
                (scenes[-1].get("card_metric") if scenes else None) or "Follow @piyushshri253 for daily builds",
            ],
        ),
    ]
    total = len(slide_specs)
    for idx, (badge, s_title, s_body, s_nodes) in enumerate(slide_specs, start=1):
        p = out_dir / f"{base_name}_slide_{idx}.png"
        slides.append(_render_neon_mindmap_slide(idx, total, badge, s_title, s_body, s_nodes, p))
    return slides


def generate_ai_scene_image(visual_prompt: str, out_path: Path, seed: int = 1, photorealistic: bool = False) -> Path | None:
    """Generate a crisp 9:16 HD AI scene image via Fal.ai Flux (or Pollinations fallback, zero text)."""
    import urllib.parse
    import httpx

    short_vis = " ".join((visual_prompt or "tech developer with laptop").split())[:240]
    if photorealistic or "photorealistic" in short_vis.lower() or "real" in short_vis.lower():
        clean_prompt = f"{short_vis}, candid DSLR photography, natural lighting, sharp focus, no text, no watermark"
    else:
        clean_prompt = f"{short_vis}, ultra sharp 3D studio render dark indigo lighting, 8k, no text"
    if FAL_KEY:
        try:
            with httpx.Client(timeout=30.0) as client:
                r_flux = client.post(
                    "https://fal.run/fal-ai/flux/schnell",
                    headers={"Authorization": f"Key {FAL_KEY}", "Content-Type": "application/json"},
                    json={"prompt": clean_prompt, "image_size": "portrait_16_9", "num_inference_steps": 4, "seed": seed},
                )
                if r_flux.is_success:
                    img_url = ((r_flux.json().get("images") or [{}])[0]).get("url")
                    if img_url:
                        img_bytes = client.get(img_url, timeout=20.0).content
                        if len(img_bytes) > 15_000:
                            out_path.parent.mkdir(parents=True, exist_ok=True)
                            out_path.write_bytes(img_bytes)
                            return out_path
        except Exception:
            pass

    url = (
        f"https://image.pollinations.ai/prompt/{urllib.parse.quote(clean_prompt)}"
        f"?width=720&height=1280&nologo=true&seed={seed}"
    )
    for _ in range(2):
        try:
            with httpx.Client(timeout=30.0, follow_redirects=True) as client:
                resp = client.get(url)
                if resp.is_success and len(resp.content) > 12_000 and "image" in resp.headers.get("content-type", ""):
                    out_path.parent.mkdir(parents=True, exist_ok=True)
                    out_path.write_bytes(resp.content)
                    return out_path
        except Exception:
            continue
    return None


def fetch_pinterest_assets(query: str = "3d tech icon minimal ui", limit: int = 4) -> list[Path]:
    """Fetch clean visual icons/props from configured Pinterest boards or Pinterest search (zero cost)."""
    import hashlib as _hs
    import json as _json
    import re as _re
    import urllib.parse
    import httpx

    cache_dir = OUTPUT_DIR / "pinterest_cache"
    cache_dir.mkdir(parents=True, exist_ok=True)
    urls_to_fetch: list[tuple[str, str]] = []

    # 1. Check any custom user Pinterest board RSS feeds first
    board_file = KNOWLEDGE_DIR / "pinterest_boards.txt"
    if board_file.exists():
        for line in board_file.read_text(encoding="utf-8").splitlines():
            b = line.strip()
            if b.startswith("http") and "pinterest." in b:
                rss_url = b.rstrip("/") + ".rss"
                try:
                    r = httpx.get(rss_url, headers={"User-Agent": "Mozilla/5.0"}, timeout=8.0, follow_redirects=True)
                    if r.is_success:
                        for u in _re.findall(r"https://i\.pinimg\.com/(?:originals|736x|564x)/[^\"'<\s]+\.(?:jpg|jpeg|png)", r.text)[:limit]:
                            urls_to_fetch.append((u, query))
                except Exception:
                    pass

    # 2. If APIFY_TOKEN is set, scrape real Pinterest Pins / Boards via Apify WITH their titles/tags
    if len(urls_to_fetch) < limit and APIFY_TOKEN:
        board_urls = [
            ln.strip() for ln in (board_file.read_text(encoding="utf-8").splitlines() if board_file.exists() else [])
            if ln.strip().startswith("http")
        ]
        try:
            payload: dict[str, Any] = (
                {"startUrls": [{"url": u} for u in board_urls[:5]], "maxItems": limit}
                if board_urls
                else {"queries": [query], "limit": limit}
            )
            actor = "epctex~pinterest-scraper" if board_urls else "fatihtahta~pinterest-scraper-search"
            with httpx.Client(timeout=25.0) as client:
                ar = client.post(
                    f"https://api.apify.com/v2/acts/{actor}/run-sync-get-dataset-items?token={APIFY_TOKEN}&timeout=20",
                    json=payload,
                )
                if ar.is_success:
                    for item in ar.json():
                        u = item.get("image") or item.get("imageUrl") or (item.get("images") or {}).get("orig", {}).get("url")
                        tags = " ".join(
                            str(item.get(k) or "") for k in ("title", "grid_title", "description", "seo_title")
                        ).strip() or query
                        if u and isinstance(u, str):
                            urls_to_fetch.append((u, tags[:180]))
        except Exception:
            pass

    saved: list[Path] = []
    index_file = cache_dir / "index.json"
    try:
        pin_index: dict[str, str] = _json.loads(index_file.read_text(encoding="utf-8")) if index_file.exists() else {}
    except Exception:
        pin_index = {}

    seen_urls: set[str] = set()
    with httpx.Client(timeout=10.0, follow_redirects=True) as client:
        for img_url, tags in urls_to_fetch:
            if img_url in seen_urls or len(saved) >= limit:
                continue
            seen_urls.add(img_url)
            fname = cache_dir / f"pin_{_hs.md5(img_url.encode()).hexdigest()[:10]}.jpg"
            pin_index[fname.name] = tags.lower()
            if fname.exists() and fname.stat().st_size > 5000:
                saved.append(fname)
                continue
            try:
                ir = client.get(img_url)
                if ir.is_success and len(ir.content) > 5000:
                    fname.write_bytes(ir.content)
                    saved.append(fname)
            except Exception:
                continue
    try:
        index_file.write_text(_json.dumps(pin_index, indent=2, ensure_ascii=False), encoding="utf-8")
    except Exception:
        pass
    return saved


def pick_best_pinterest_asset(scene: dict[str, Any], used: set[Path] | None = None) -> Path | None:
    """Semantically pick the best Pinterest icon/image matching THIS scene's script & visual cues."""
    import json as _json
    import re as _re

    cache_dir = OUTPUT_DIR / "pinterest_cache"
    pins = sorted(p for p in cache_dir.glob("pin_*.jpg") if p.stat().st_size > 5000)
    if not pins:
        return None
    index_file = cache_dir / "index.json"
    try:
        pin_index: dict[str, str] = _json.loads(index_file.read_text(encoding="utf-8")) if index_file.exists() else {}
    except Exception:
        pin_index = {}

    scene_text = " ".join(
        str(scene.get(k) or "") for k in ("card_title", "on_screen_text", "spoken", "visual", "broll_query")
    ).lower()
    scene_words = set(_re.findall(r"[a-z0-9]{3,}", scene_text))

    best_p: Path | None = None
    best_score = -1
    for p in pins:
        if used and p in used and len(pins) > len(used):
            continue
        tags = pin_index.get(p.name, "")
        tag_words = set(_re.findall(r"[a-z0-9]{3,}", tags))
        overlap = len(scene_words & tag_words)
        if overlap > best_score:
            best_score = overlap
            best_p = p

    if best_p and used is not None:
        used.add(best_p)
    return best_p


def generate_fal_video_clip(visual_prompt: str, out_mp4: Path) -> Path | None:
    """Generate a crisp HD 9:16 moving AI video clip via Fal.ai Kling v1.6 (with Wan 2.1 fallback)."""
    if not FAL_KEY:
        return None
    import time as _time
    import httpx

    clean_prompt = f"{' '.join((visual_prompt or 'Two young tech founders in a sleek glass office cabin').split())[:220]}, photorealistic ultra sharp 1080p, smooth cinematic camera motion, vertical 9:16, no text, no watermark"
    headers = {"Authorization": f"Key {FAL_KEY}", "Content-Type": "application/json"}
    endpoints = (
        ("https://queue.fal.run/fal-ai/kling-video/v1.6/standard/text-to-video", {"prompt": clean_prompt, "aspect_ratio": "9:16", "duration": "5"}),
        ("https://queue.fal.run/fal-ai/wan/v2.1/1.3b/text-to-video", {"prompt": clean_prompt, "aspect_ratio": "9:16"}),
    )
    for submit_url, payload in endpoints:
        try:
            with httpx.Client(timeout=25.0) as client:
                sub = client.post(submit_url, headers=headers, json=payload)
                if sub.status_code in (401, 402, 403):
                    # Out of credits or invalid key — stop cleanly so pipeline falls back without wasting time
                    return None
                if not sub.is_success:
                    continue
                data = sub.json()
                status_url = data.get("status_url")
                resp_url = data.get("response_url")
                vid_url = (data.get("video") or {}).get("url")
                if not vid_url and status_url:
                    for _ in range(45):
                        _time.sleep(3.0)
                        st = client.get(status_url, headers=headers)
                        if st.is_success and st.json().get("status") == "COMPLETED":
                            res_r = client.get(resp_url or status_url, headers=headers)
                            if res_r.is_success:
                                vid_url = (res_r.json().get("video") or {}).get("url")
                            break
                        if st.is_success and st.json().get("status") in ("FAILED", "ERROR"):
                            break
                if vid_url:
                    vid_bytes = client.get(vid_url, timeout=30.0).content
                    if len(vid_bytes) > 50_000:
                        out_mp4.parent.mkdir(parents=True, exist_ok=True)
                        out_mp4.write_bytes(vid_bytes)
                        return out_mp4
        except Exception:
            continue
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
