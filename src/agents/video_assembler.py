"""Agent 8: Full 1080x1920 MP4 Reel Video Assembler (Gemini TTS + Pillow + FFmpeg)."""

from __future__ import annotations

import base64
from pathlib import Path
import shutil
import subprocess
import textwrap
from typing import Any

from PIL import Image, ImageDraw, ImageFont

from src.config import GEMINI_API_KEY
from src.llm import is_demo_mode


def _find_ffmpeg() -> str | None:
    """Locate ffmpeg executable on PATH."""
    return shutil.which("ffmpeg")


def _load_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    """Load a clean Windows or Linux sans-serif font, falling back to default."""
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


def _generate_tts_audio(spoken_text: str, out_wav: Path) -> bool:
    """Generate Hinglish voiceover WAV using gemini-3.8-flash-tts."""
    if is_demo_mode():
        return False
    try:
        from google import genai

        client = genai.Client(api_key=GEMINI_API_KEY)
        interaction = client.interactions.create(
            model="gemini-3.8-flash-tts",
            input=f"Read this Instagram Reel voiceover naturally and energetically:\n\n{spoken_text}",
            store=False,
        )
        audio = getattr(interaction, "output_audio", None)
        if audio and getattr(audio, "data", None):
            raw = base64.b64decode(audio.data) if isinstance(audio.data, str) else audio.data
            out_wav.write_bytes(raw)
            return True
    except Exception:
        return False
    return False


def _render_slide(
    scene: dict[str, str],
    reel_title: str,
    idx: int,
    total: int,
    out_png: Path,
    bg_image: Path | None = None,
) -> None:
    """Render a 1080x1920 vertical neon-violet Instagram Reel slide."""
    width, height = 1080, 1920
    img = Image.new("RGB", (width, height), (8, 7, 26))

    if bg_image and bg_image.exists():
        try:
            cover = Image.open(bg_image).convert("RGB").resize((width, height))
            overlay = Image.new("RGB", (width, height), (8, 7, 26))
            img = Image.blend(cover, overlay, 0.72)
        except Exception:
            pass

    draw = ImageDraw.Draw(img)
    # Subtle isometric/grid lines
    for x in range(0, width, 90):
        draw.line([(x, 0), (x, height)], fill=(34, 24, 78), width=1)
    for y in range(0, height, 90):
        draw.line([(0, y), (width, y)], fill=(34, 24, 78), width=1)

    font_brand = _load_font(34, bold=True)
    font_tag = _load_font(44, bold=True)
    font_body = _load_font(56, bold=True)
    font_small = _load_font(30, bold=False)

    # Top handle pill
    draw.rounded_rectangle([80, 120, 560, 195], radius=36, fill=(22, 16, 56), outline=(139, 92, 246), width=3)
    draw.text((115, 138), "@piyushshri253  •  WEB APPS", fill=(196, 181, 253), font=font_brand)

    # Main content card
    draw.rounded_rectangle([70, 380, 1010, 1460], radius=40, fill=(17, 13, 46), outline=(168, 85, 247), width=4)

    on_screen = (scene.get("on_screen_text") or f"STEP {idx}/{total}").upper()
    draw.text((120, 440), on_screen[:36], fill=(217, 70, 239), font=font_tag)

    spoken = scene.get("spoken") or reel_title
    wrapped = textwrap.wrap(spoken, width=24)
    y_cursor = 580
    for line in wrapped[:8]:
        draw.text((120, y_cursor), line, fill=(255, 255, 255), font=font_body)
        y_cursor += 84

    # Footer CTA
    draw.rounded_rectangle([80, 1580, 1000, 1710], radius=30, fill=(91, 33, 182), outline=(217, 70, 239), width=3)
    draw.text((135, 1620), 'Comment "WEB" for a Free Blueprint 👇', fill=(255, 255, 255), font=font_brand)
    draw.text((340, 1760), f"Scene {idx}/{total} • AI Content Command Center", fill=(165, 180, 252), font=font_small)

    img.save(out_png)


def assemble_reel_mp4(reel_data: dict[str, Any], out_mp4: Path) -> Path | None:
    """Assemble a complete 1080x1920 MP4 Instagram Reel from script + TTS + FFmpeg."""
    ffmpeg = _find_ffmpeg()
    if not ffmpeg:
        return None

    script = reel_data["script"]
    scenes = script.get("scenes") or [{"time": "0-10s", "spoken": script.get("hook", ""), "on_screen_text": "WEB APPS"}]
    work_dir = out_mp4.parent / f"_build_{reel_data['id']:03d}"
    work_dir.mkdir(parents=True, exist_ok=True)

    bg_path = Path(reel_data["cover_image"]) if reel_data.get("cover_image") else None
    slide_paths: list[Path] = []
    for idx, scene in enumerate(scenes, start=1):
        slide = work_dir / f"slide_{idx:02d}.png"
        _render_slide(scene, script.get("title", ""), idx, len(scenes), slide, bg_image=bg_path)
        slide_paths.append(slide)

    spoken_full = " ".join(s.get("spoken", "") for s in scenes)
    wav_path = work_dir / "voice.wav"
    has_tts = _generate_tts_audio(spoken_full, wav_path)

    concat_txt = work_dir / "slides.txt"
    per_slide_sec = max(4, round(script.get("duration_seconds", 32) / max(1, len(slide_paths))))
    lines = []
    for p in slide_paths:
        lines.append(f"file '{p.as_posix()}'")
        lines.append(f"duration {per_slide_sec}")
    lines.append(f"file '{slide_paths[-1].as_posix()}'")
    concat_txt.write_text("\n".join(lines), encoding="utf-8")

    cmd = [ffmpeg, "-y", "-f", "concat", "-safe", "0", "-i", str(concat_txt)]
    if has_tts and wav_path.exists():
        cmd.extend(["-i", str(wav_path), "-shortest"])
    else:
        cmd.extend(["-f", "lavfi", "-i", "anullsrc=channel_layout=stereo:sample_rate=44100", "-shortest"])

    cmd.extend([
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-r", "30",
        "-c:a", "aac", "-b:a", "128k",
        str(out_mp4),
    ])
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0 or not out_mp4.exists():
        return None
    return out_mp4
