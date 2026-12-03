"""Agent 8: Cinematic Rapid-Cut 1080x1920 MP4 Reel Assembler (Blurred Studio BG + 6-Industry UI Montage + Voiceover)."""

from __future__ import annotations

import asyncio
import base64
from pathlib import Path
import shutil
import subprocess
import textwrap
from typing import Any

from PIL import Image, ImageDraw, ImageFilter, ImageFont

from src.config import GEMINI_API_KEY, GEMINI_IMAGE_MODEL, OUTPUT_DIR
from src.llm import is_demo_mode

VOICE_BY_LANG = {
    "hindi": "hi-IN-MadhurNeural",
    "hinglish": "en-IN-PrabhatNeural",
    "english": "en-US-AndrewNeural",
}

INDUSTRY_MOCKUPS = [
    {"brand": "Prospera Estates", "tag": "REAL ESTATE CRM", "headline": "MAXIMIZE PROPERTY INCOME", "bg": (15, 23, 42), "accent": (245, 158, 11), "stat": "+310% Leads"},
    {"brand": "CareFlow Clinics", "tag": "PATIENT BOOKING APP", "headline": "24/7 INSTANT APPOINTMENTS", "bg": (6, 44, 51), "accent": (34, 211, 238), "stat": "0 Missed Calls"},
    {"brand": "Amber Noir Store", "tag": "D2C LUXURY E-COMMERCE", "headline": "HIGH-CONVERTING STOREFRONT", "bg": (38, 18, 28), "accent": (244, 114, 182), "stat": "3.4x Checkout"},
    {"brand": "ScaleMetrics SaaS", "tag": "FOUNDER DASHBOARD", "headline": "LIVE REVENUE & AUTOMATION", "bg": (17, 13, 46), "accent": (168, 85, 247), "stat": "3.5 hrs Saved/Day"},
    {"brand": "EduBridge Portal", "tag": "COACHING & EDTECH", "headline": "STUDENT & COURSE PORTAL", "bg": (15, 32, 39), "accent": (52, 211, 153), "stat": "1,200+ Students"},
    {"brand": "Cafe Corner POS", "tag": "RESTAURANT WEB APP", "headline": "SMART TABLE & ORDER SYSTEM", "bg": (39, 24, 15), "accent": (251, 146, 60), "stat": "2x Faster Orders"},
]


def _find_bin(name: str) -> str | None:
    return shutil.which(name)


def _load_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = (
        [
            "C:/Windows/Fonts/segoeuib.ttf",
            "C:/Windows/Fonts/arialbd.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        ]
        if bold
        else [
            "C:/Windows/Fonts/segoeui.ttf",
            "C:/Windows/Fonts/arial.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        ]
    )
    for path in candidates:
        if Path(path).exists():
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def _generate_voiceover(spoken_text: str, out_mp3: Path, language: str = "hinglish") -> float:
    """Generate crisp neural voiceover using edge-tts matched to target language."""
    try:
        import edge_tts

        voice_name = VOICE_BY_LANG.get(language.lower(), "en-IN-PrabhatNeural")

        async def _save() -> None:
            comm = edge_tts.Communicate(spoken_text, voice=voice_name, rate="+10%")
            await comm.save(str(out_mp3))

        asyncio.run(_save())
        if out_mp3.exists() and out_mp3.stat().st_size > 1000:
            ffprobe = _find_bin("ffprobe")
            if ffprobe:
                res = subprocess.run(
                    [ffprobe, "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(out_mp3)],
                    capture_output=True, text=True,
                )
                if res.returncode == 0 and res.stdout.strip():
                    return float(res.stdout.strip())
            return 25.0
    except Exception:
        pass
    return 0.0


def _get_blurred_studio_bg() -> Image.Image:
    """Create or load a dark cinematic blurred MacBook/desk background (1080x1920)."""
    cached_bg = OUTPUT_DIR / "_cinematic_desk_bg.png"
    if cached_bg.exists():
        return Image.open(cached_bg).convert("RGB")

    if not is_demo_mode():
        try:
            from google import genai

            client = genai.Client(api_key=GEMINI_API_KEY)
            interaction = client.interactions.create(
                model=GEMINI_IMAGE_MODEL,
                input="Moody dark cinematic photo of a MacBook laptop on a modern dark office desk with soft teal and warm amber bokeh lights, shallow depth of field, vertical 9:16",
                store=False,
            )
            img_out = getattr(interaction, "output_image", None)
            if img_out and getattr(img_out, "data", None):
                raw = base64.b64decode(img_out.data) if isinstance(img_out.data, str) else img_out.data
                raw_path = OUTPUT_DIR / "_raw_bg.png"
                raw_path.write_bytes(raw)
                bg = Image.open(raw_path).convert("RGB").resize((1080, 1920)).filter(ImageFilter.GaussianBlur(14))
                dark = Image.new("RGB", (1080, 1920), (8, 12, 22))
                bg = Image.blend(bg, dark, 0.35)
                bg.save(cached_bg)
                return bg
        except Exception:
            pass

    # Moody dark teal/amber studio bokeh fallback
    bg = Image.new("RGB", (1080, 1920), (9, 14, 24))
    d = ImageDraw.Draw(bg)
    d.ellipse([-150, 150, 750, 1050], fill=(16, 48, 66))
    d.ellipse([380, 820, 1200, 1650], fill=(48, 32, 18))
    d.ellipse([180, 520, 920, 1260], fill=(22, 34, 62))
    bg = bg.filter(ImageFilter.GaussianBlur(90))
    bg.save(cached_bg)
    return bg


def _render_text_frame(bg: Image.Image, main_text: str, sub_text: str, out_png: Path, is_outro: bool = False) -> None:
    """Render minimalist cinematic opening/closing yellow & white text over blurred desk."""
    img = bg.copy()
    if is_outro:
        img = Image.new("RGB", (1080, 1920), (6, 8, 16))
    draw = ImageDraw.Draw(img)
    f_big = _load_font(62, bold=True)
    f_sub = _load_font(36, bold=True)

    lines = textwrap.wrap(main_text, width=22)[:3]
    y = 820 - (len(lines) * 40)
    for line in lines:
        bbox = draw.textbbox((0, 0), line, font=f_big)
        tw = bbox[2] - bbox[0]
        draw.text(((1080 - tw) // 2, y), line, fill=(250, 204, 21) if not is_outro else (255, 255, 255), font=f_big)
        y += 84

    if sub_text:
        bbox = draw.textbbox((0, 0), sub_text, font=f_sub)
        sw = bbox[2] - bbox[0]
        draw.text(((1080 - sw) // 2, y + 28), sub_text, fill=(226, 232, 240), font=f_sub)
    img.save(out_png)


def _render_montage_frame(bg: Image.Image, spec: dict[str, Any], top_caption: str, out_png: Path) -> None:
    """Render a crisp 3D-shadowed desktop browser mockup floating over blurred office B-roll."""
    img = bg.copy()
    draw = ImageDraw.Draw(img)

    # Drop shadow behind browser mockup
    draw.rounded_rectangle([95, 595, 1005, 1345], radius=28, fill=(4, 6, 14))
    # Desktop Browser Frame
    draw.rounded_rectangle([80, 580, 990, 1330], radius=26, fill=spec["bg"], outline=spec["accent"], width=4)
    # Top Browser Chrome Bar
    draw.rounded_rectangle([80, 580, 990, 648], radius=26, fill=(22, 28, 46))
    for i, col in enumerate(((239, 68, 68), (245, 158, 11), (34, 197, 94))):
        draw.ellipse([115 + i * 32, 604, 133 + i * 32, 622], fill=col)

    f_url = _load_font(22, bold=False)
    f_tag = _load_font(26, bold=True)
    f_head = _load_font(48, bold=True)
    f_stat = _load_font(38, bold=True)
    f_cap = _load_font(38, bold=True)

    url_slug = spec["brand"].lower().replace(" ", "") + ".app"
    draw.rounded_rectangle([240, 595, 840, 634], radius=14, fill=(12, 16, 30))
    draw.text((265, 602), f"https://{url_slug}", fill=(148, 163, 184), font=f_url)

    # Inside Website Hero Section
    draw.rounded_rectangle([125, 690, 420, 735], radius=16, fill=(30, 41, 59), outline=spec["accent"], width=2)
    draw.text((145, 698), spec["tag"], fill=spec["accent"], font=f_tag)

    y_h = 770
    for line in textwrap.wrap(spec["headline"], width=20)[:2]:
        draw.text((125, y_h), line, fill=(255, 255, 255), font=f_head)
        y_h += 62

    # Mockup UI Dashboard Cards inside browser
    draw.rounded_rectangle([125, 935, 530, 1110], radius=20, fill=(24, 32, 54), outline=spec["accent"], width=2)
    draw.text((155, 965), spec["brand"], fill=(203, 213, 225), font=f_tag)
    draw.text((155, 1020), spec["stat"], fill=spec["accent"], font=f_stat)

    draw.rounded_rectangle([560, 935, 945, 1110], radius=20, fill=(24, 32, 54))
    for i, bh in enumerate((65, 105, 85, 130, 115)):
        bx = 590 + i * 65
        draw.rounded_rectangle([bx, 1085 - bh, bx + 42, 1085], radius=8, fill=spec["accent"])

    # Mockup CTA button
    draw.rounded_rectangle([125, 1155, 440, 1235], radius=20, fill=spec["accent"])
    draw.text((165, 1178), "Get Started ->", fill=(10, 12, 20), font=f_tag)

    # Top minimalist yellow caption
    if top_caption:
        cap_lines = textwrap.wrap(top_caption, width=28)[:2]
        cy = 390
        for cl in cap_lines:
            bb = draw.textbbox((0, 0), cl, font=f_cap)
            draw.text(((1080 - (bb[2] - bb[0])) // 2, cy), cl, fill=(250, 204, 21), font=f_cap)
            cy += 50

    img.save(out_png)


def assemble_reel_mp4(reel_data: dict[str, Any], out_mp4: Path) -> Path | None:
    """Assemble a cinematic rapid-cut 1080x1920 MP4 Reel with voiceover."""
    ffmpeg = _find_bin("ffmpeg")
    if not ffmpeg:
        return None

    script = reel_data["script"]
    scenes = script.get("scenes") or [{"spoken": script.get("hook", "")}]
    work_dir = out_mp4.parent / f"_build_{reel_data['id']:03d}"
    work_dir.mkdir(parents=True, exist_ok=True)

    bg = _get_blurred_studio_bg()
    spoken_full = " ".join(s.get("spoken", "") for s in scenes)
    voice_mp3 = work_dir / "voice.mp3"
    lang = reel_data.get("analysis", {}).get("target_language", "hinglish")
    voice_dur = _generate_voiceover(spoken_full, voice_mp3, language=lang)
    total_dur = max(voice_dur + 0.6, 16.0) if voice_dur > 0 else 18.0

    # Build sequence: Hook (2.2s) -> 6 Rapid-Cut UI Mockups -> CTA (2.2s) -> Brand Outro (1.8s)
    timeline: list[tuple[Path, float, bool]] = []
    hook_png = work_dir / "f_00_hook.png"
    _render_text_frame(bg, script.get("hook", "We build custom Web Apps"), "@piyushshri253", hook_png)
    timeline.append((hook_png, 2.4, True))

    montage_budget = max(6.0, total_dur - 6.4)
    per_mockup = montage_budget / len(INDUSTRY_MOCKUPS)
    for idx, spec in enumerate(INDUSTRY_MOCKUPS):
        m_png = work_dir / f"f_{idx + 1:02d}_mockup.png"
        scene_cap = scenes[idx % len(scenes)].get("on_screen_text", "")
        _render_montage_frame(bg, spec, scene_cap, m_png)
        timeline.append((m_png, per_mockup, False))

    cta_png = work_dir / "f_98_cta.png"
    _render_text_frame(bg, "Need a Custom Web App?", 'Comment "WEB" for Free Blueprint 💻', cta_png)
    timeline.append((cta_png, 2.2, True))

    outro_png = work_dir / "f_99_outro.png"
    _render_text_frame(bg, "@piyushshri253", "Piyush Web Apps & SaaS", outro_png, is_outro=True)
    timeline.append((outro_png, 1.8, False))

    clip_paths: list[Path] = []
    for idx, (png, dur, do_zoom) in enumerate(timeline):
        clip = work_dir / f"c_{idx:02d}.mp4"
        frames = max(18, int(dur * 30))
        vf = (
            f"scale=1080:1920,zoompan=z='min(zoom+0.0012,1.08)':d={frames}:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s=1080x1920:fps=30"
            if do_zoom
            else "scale=1080:1920,fps=30"
        )
        subprocess.run(
            [
                ffmpeg, "-y", "-loop", "1", "-i", str(png),
                "-vf", vf, "-t", f"{dur:.2f}",
                "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", str(clip),
            ],
            capture_output=True, text=True,
        )
        if clip.exists():
            clip_paths.append(clip)

    if not clip_paths:
        return None

    concat_txt = work_dir / "clips.txt"
    concat_txt.write_text("\n".join(f"file '{c.as_posix()}'" for c in clip_paths), encoding="utf-8")

    cmd = [ffmpeg, "-y", "-f", "concat", "-safe", "0", "-i", str(concat_txt)]
    if voice_dur > 0 and voice_mp3.exists():
        cmd.extend(["-i", str(voice_mp3), "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest", str(out_mp4)])
    else:
        cmd.extend([
            "-f", "lavfi", "-i", "anullsrc=channel_layout=stereo:sample_rate=44100",
            "-c:v", "copy", "-c:a", "aac", "-b:a", "128k", "-shortest", str(out_mp4),
        ])

    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0 or not out_mp4.exists():
        return None
    return out_mp4
