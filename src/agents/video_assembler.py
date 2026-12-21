"""Agent 8: Dynamic Multi-Clip, Multi-Theme, Audio-Synced 1080x1920 MP4 Reel Assembler."""

from __future__ import annotations

import asyncio
from pathlib import Path
import re
import shutil
import subprocess
import textwrap
from typing import Any

from PIL import Image, ImageDraw, ImageFont

from src.config import ELEVENLABS_API_KEY, FAL_KEY, OUTPUT_DIR
from src.cost_logger import check_local_capabilities, log_api_call

ELEVENLABS_VOICES = {
    "energetic_creator": "N09NFwYJJG9VSSgdLQbT",  # Ishan - Bold, Upbeat & Excited Indian Creator
    "deep_authority": "dtb2DcRUiZX01F9bvBi0",     # Rian - Energetic Indian Explainer
    "fast_explainer": "SdbwEn9cz9936hKGPYna",     # Reyansh - Bright & Agile Social Media
}

VOICE_BY_LANG = {
    "hindi": "hi-IN-MadhurNeural",
    "hinglish": "en-IN-PrabhatNeural",
    "english": "en-US-ChristopherNeural",
}

DESIGN_THEMES: dict[str, dict[str, Any]] = {
    "deep_dive_3d": {
        "style": "deep_dive_3d",
        "card_bg": (12, 19, 36, 232),
        "accent": (34, 211, 238),
        "text_main": (255, 255, 255),
        "cap_fg": (34, 211, 238),
    },
    "night_file_3d": {
        "style": "night_file_3d",
        "card_bg": (24, 10, 14, 238),
        "accent": (248, 113, 113),
        "text_main": (255, 241, 242),
        "cap_fg": (251, 191, 36),
    },
    "inside_out_blueprint": {
        "style": "inside_out_blueprint",
        "card_bg": (8, 28, 48, 235),
        "accent": (56, 189, 248),
        "text_main": (224, 242, 254),
        "cap_fg": (125, 211, 252),
    },
    "stick_story": {
        "style": "stick_story",
        "card_bg": (20, 24, 38, 236),
        "accent": (250, 204, 21),
        "text_main": (255, 255, 255),
        "cap_fg": (250, 204, 21),
    },
    "paper_atlas": {
        "style": "paper_atlas",
        "card_bg": (246, 239, 224, 242),
        "accent": (217, 70, 39),
        "text_main": (28, 25, 23),
        "cap_fg": (251, 191, 36),
    },
    "pycode_ide": {
        "style": "pycode_ide",
        "card_bg": (20, 22, 24, 255),
        "accent": (234, 179, 8),
        "text_main": (248, 250, 252),
        "cap_fg": (29, 185, 84),
        "studio_stage": True,
    },
    "hud_roadmap": {
        "style": "hud_roadmap",
        "card_bg": (14, 19, 44, 255),
        "accent": (34, 197, 158),
        "text_main": (255, 255, 255),
        "cap_fg": (167, 139, 250),
        "studio_stage": True,
    },
    "cream_flow_3d": {
        "style": "cream_flow_3d",
        "card_bg": (245, 239, 224, 255),
        "accent": (24, 169, 116),
        "text_main": (22, 26, 36),
        "cap_fg": (123, 240, 184),
        "studio_stage": True,
    },
    "ai_character_story": {
        "style": "ai_character_story",
        "card_bg": (15, 23, 42, 235),
        "accent": (34, 211, 238),
        "text_main": (255, 255, 255),
        "cap_fg": (52, 211, 153),
        "studio_stage": True,
    },
    "graph_kinetic": {
        "style": "graph_kinetic",
        "card_bg": (245, 245, 245, 255),
        "accent": (106, 0, 244),
        "text_main": (17, 17, 17),
        "cap_fg": (10, 92, 10),
        "studio_stage": True,
    },
    "editorial_code_kit": {
        "style": "editorial_code_kit",
        "card_bg": (247, 244, 236, 255),
        "accent": (234, 88, 12),
        "text_main": (24, 24, 27),
        "cap_fg": (234, 88, 12),
        "studio_stage": True,
    },
}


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


def _probe_duration(media_path: Path, default: float = 4.0) -> float:
    ffprobe = _find_bin("ffprobe")
    if not ffprobe or not media_path.exists():
        return default
    try:
        res = subprocess.run(
            [ffprobe, "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(media_path)],
            capture_output=True, text=True, timeout=8,
        )
        if res.returncode == 0 and res.stdout.strip():
            return max(1.2, float(res.stdout.strip()))
    except Exception:
        pass
    return default


VOICE_EFFECT_PRESETS: dict[str, tuple[str, str]] = {
    "energetic_creator": ("+5%", "+2Hz"),
    "deep_authority": ("+2%", "-1Hz"),
    "fast_explainer": ("+7%", "+2Hz"),
}


def _generate_elevenlabs_tts(text: str, out_mp3: Path, voice_effect: str = "energetic_creator") -> float:
    """Generate ultra-realistic creator voiceover via ElevenLabs API (Hindi/Hinglish/English)."""
    if not ELEVENLABS_API_KEY or not text.strip():
        return 0.0
    import httpx
    from src.agents.hyperframes_renderer import _master_human_voice, _normalize_tts_hinglish

    tts_text = _normalize_tts_hinglish(text)
    voice_id = os.getenv("ELEVENLABS_VOICE_ID", "").strip() or "2qk7Tgw15D6YNXpGkjo5"
    url = f"https://api.elevenlabs.io/v1/text-to-speech/{voice_id}"
    try:
        with httpx.Client(timeout=20.0) as client:
            resp = client.post(
                url,
                headers={"xi-api-key": ELEVENLABS_API_KEY, "Content-Type": "application/json", "Accept": "audio/mpeg"},
                json={
                    "text": tts_text,
                    "model_id": "eleven_v4",
                    "voice_settings": {"stability": 0.35, "similarity_boost": 0.85, "style": 0.45, "use_speaker_boost": True, "speed": 1.00},
                },
            )
            if resp.is_success and len(resp.content) > 1000:
                out_mp3.parent.mkdir(parents=True, exist_ok=True)
                out_mp3.write_bytes(resp.content)
                _master_human_voice(out_mp3)
                log_api_call("elevenlabs", "tts", model="eleven_v4", cost_usd=0.0, status="ok", details=f"chars={len(text)}")
                return _probe_duration(out_mp3, default=4.5)
            log_api_call("elevenlabs", "tts", model="eleven_v4", cost_usd=0.0, status=f"http_{resp.status_code}")
    except Exception as exc:
        log_api_call("elevenlabs", "tts", model="eleven_v4", cost_usd=0.0, status="error", details=str(exc))
    return 0.0


def _generate_piper_tts(text: str, out_wav: Path) -> float:
    """Use local Piper TTS binary if installed (100% free offline fallback)."""
    piper_bin = _find_bin("piper")
    if not piper_bin or not text.strip():
        return 0.0
    model_path = OUTPUT_DIR / "piper_voice.onnx"
    if not model_path.exists():
        return 0.0
    try:
        proc = subprocess.run([piper_bin, "--model", str(model_path), "--output_file", str(out_wav)], input=text.strip(), text=True, capture_output=True, timeout=20)
        if proc.returncode == 0 and out_wav.exists() and out_wav.stat().st_size > 500:
            log_api_call("piper", "local_tts", model=model_path.name, cost_usd=0.0, status="ok")
            return _probe_duration(out_wav, default=4.5)
    except Exception:
        pass
    return 0.0


def _generate_scene_audio(
    spoken_text: str,
    out_mp3: Path,
    language: str = "hinglish",
    voice_effect: str = "energetic_creator",
) -> float:
    """Generate neural TTS audio for a single scene using modeled viral voice cadence."""
    text = (spoken_text or "").strip()
    if not text:
        return 0.0
    try:
        import edge_tts

        voice_name = VOICE_BY_LANG.get(language.lower(), "en-IN-PrabhatNeural")
        rate, pitch = VOICE_EFFECT_PRESETS.get(voice_effect, ("+14%", "+4Hz"))

        async def _save() -> None:
            comm = edge_tts.Communicate(text, voice=voice_name, rate=rate, pitch=pitch)
            await comm.save(str(out_mp3))

        asyncio.run(_save())
        if out_mp3.exists() and out_mp3.stat().st_size > 500:
            return _probe_duration(out_mp3, default=4.5)
    except Exception:
        pass
    return 0.0


def _pick_flow_clip(scene_idx: int, reel_id: int, used_clips: set[Path]) -> Path | None:
    """Pick user-dropped Google Flow MP4 clips from output/flow_clips/ if present."""
    flow_dir = OUTPUT_DIR / "flow_clips"
    flow_dir.mkdir(parents=True, exist_ok=True)
    for name in (
        f"reel_{reel_id}_scene_{scene_idx + 1}.mp4",
        f"scene_{scene_idx + 1}.mp4",
        f"scene_{scene_idx + 1:02d}.mp4",
    ):
        cand = flow_dir / name
        if cand.exists() and cand.stat().st_size > 50_000 and cand not in used_clips:
            used_clips.add(cand)
            return cand
    pool = sorted(p for p in flow_dir.glob("*.mp4") if not p.name.startswith("_") and p.stat().st_size > 50_000)
    unused = [p for p in pool if p not in used_clips]
    if unused:
        chosen = unused[0]
        used_clips.add(chosen)
        return chosen
    return None


def _export_flow_prompts(script: dict[str, Any], blueprint: dict[str, Any], out_mp4: Path) -> Path | None:
    """Save copy-paste-ready 9:16 Google Flow prompts alongside the output Reel."""
    try:
        scenes = script.get("scenes") or []
        genre = blueprint.get("label", "Cinematic Tech")
        lines = [
            f"GOOGLE FLOW PROMPTS (9:16 Vertical) — {script.get('title', 'Reel')}",
            f"Genre: {genre}",
            "Drop downloaded MP4s into: output/flow_clips/ (as scene_1.mp4, scene_2.mp4, scene_3.mp4)",
            "=" * 60,
            "",
        ]
        for idx, sc in enumerate(scenes, start=1):
            vis = (sc.get("visual") or sc.get("broll_query") or sc.get("on_screen_text") or "").strip()
            prompt_txt = (
                f"Vertical 9:16 {genre} shot: {vis}. "
                "Smooth cinematic camera movement, photorealistic lighting, shallow depth of field, "
                "no text overlays, no watermarks."
            )
            lines.append(f"[SCENE {idx} -> save as output/flow_clips/scene_{idx}.mp4]")
            lines.append(prompt_txt)
            lines.append("")
        prompt_file = out_mp4.with_suffix(".flow_prompts.txt")
        prompt_file.parent.mkdir(parents=True, exist_ok=True)
        body_txt = "\n".join(lines)
        prompt_file.write_text(body_txt, encoding="utf-8")

        from src.config import SMTP_APP_PASSWORD, SMTP_EMAIL
        if SMTP_EMAIL and SMTP_APP_PASSWORD:
            try:
                from email.message import EmailMessage
                import smtplib
                import ssl

                msg = EmailMessage()
                msg["Subject"] = f"[Reel Prompts Ready] {script.get('title', 'New Reel')} ({genre})"
                msg["From"] = SMTP_EMAIL
                msg["To"] = SMTP_EMAIL
                spoken_summary = "\n".join(
                    f"Scene {i}: {sc.get('spoken', '')}" for i, sc in enumerate(scenes, start=1)
                )
                msg.set_content(f"SPOKEN SCRIPT:\n{spoken_summary}\n\n{body_txt}")
                ctx = ssl.create_default_context()
                with smtplib.SMTP_SSL("smtp.gmail.com", 465, context=ctx, timeout=15) as srv:
                    srv.login(SMTP_EMAIL, SMTP_APP_PASSWORD)
                    srv.send_message(msg)
                log_api_call("gmail_smtp", "send_flow_prompts", model="smtp.gmail.com", cost_usd=0.0, status="ok", details=SMTP_EMAIL)
            except Exception as exc:
                log_api_call("gmail_smtp", "send_flow_prompts", model="smtp.gmail.com", cost_usd=0.0, status="error", details=str(exc))
        return prompt_file
    except Exception:
        return None


def _pick_broll_clip(query: str, scene_idx: int, reel_id: int, used_clips: set[Path]) -> Path | None:
    """Pick or dynamically fetch a distinct vertical B-roll clip matching the scene query."""
    import os as _os
    cloud_dir = OUTPUT_DIR / "broll_cloud"
    if _os.getenv("RENDER") and cloud_dir.exists():
        cloud_pool = sorted(p for p in cloud_dir.glob("*.mp4") if p.stat().st_size > 20_000)
        if cloud_pool:
            unused = [p for p in cloud_pool if p not in used_clips]
            candidates = unused if unused else cloud_pool
            chosen = candidates[(reel_id + scene_idx) % len(candidates)]
            used_clips.add(chosen)
            return chosen

    broll_dir = OUTPUT_DIR / "broll"
    broll_dir.mkdir(parents=True, exist_ok=True)
    ffmpeg = _find_bin("ffmpeg")
    ytdlp = _find_bin("yt-dlp")

    slug = re.sub(r"[^a-z0-9]+", "_", (query or "business_app").lower()).strip("_")[:36]
    cached = broll_dir / f"q_{slug}.mp4"
    if cached.exists() and cached.stat().st_size > 200_000 and cached not in used_clips:
        used_clips.add(cached)
        return cached

    # On local PC, always fetch scene-specific B-roll via yt-dlp when query isn't cached yet
    if not _os.getenv("RENDER") and ytdlp and ffmpeg and query and not cached.exists():
        raw = broll_dir / f"_raw_{slug}.mp4"
        try:
            subprocess.run(
                [
                    ytdlp, "-f", "mp4[height<=720]/best[height<=720]",
                    "--match-filter", "duration <= 240",
                    "-o", str(raw),
                    f"ytsearch1:{query} no copyright b roll",
                ],
                capture_output=True, text=True, timeout=18,
            )
            if raw.exists() and raw.stat().st_size > 100_000:
                subprocess.run(
                    [
                        ffmpeg, "-y", "-i", str(raw), "-t", "12",
                        "-vf", "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,eq=brightness=-0.05:contrast=1.08",
                        "-c:v", "libx264", "-preset", "ultrafast", "-an", str(cached),
                    ],
                    capture_output=True, text=True, timeout=22,
                )
                raw.unlink(missing_ok=True)
                if cached.exists() and cached.stat().st_size > 200_000:
                    log_api_call("yt_dlp", "fetch_broll", model="free_stock_broll", cost_usd=0.0, status="ok", details=slug)
                    used_clips.add(cached)
                    return cached
        except Exception:
            raw.unlink(missing_ok=True)

    # Fallback pool rotation
    pool = sorted(
        p for p in broll_dir.glob("*.mp4")
        if not p.name.startswith("_") and p.name != "tech_broll.mp4" and p.stat().st_size > 200_000
    )
    if pool:
        unused = [p for p in pool if p not in used_clips]
        candidates = unused if unused else pool
        chosen = candidates[(reel_id + scene_idx) % len(candidates)]
        used_clips.add(chosen)
        return chosen
    return None


def _ensure_sfx_files(ffmpeg: str) -> tuple[Path | None, Path | None, Path | None]:
    """Generate crisp cached studio transition SFX (pop, whoosh) + subtle ambient background beat via ffmpeg."""
    sfx_dir = OUTPUT_DIR / "sfx"
    sfx_dir.mkdir(parents=True, exist_ok=True)
    pop_wav = sfx_dir / "pop.wav"
    whoosh_wav = sfx_dir / "whoosh.wav"
    bg_wav = sfx_dir / "bg_beat.wav"
    if not pop_wav.exists():
        subprocess.run(
            [ffmpeg, "-y", "-f", "lavfi", "-i", "sine=frequency=920:duration=0.14", "-af", "afade=t=in:d=0.01,afade=t=out:st=0.05:d=0.09,volume=0.35", str(pop_wav)],
            capture_output=True, timeout=10,
        )
    if not whoosh_wav.exists():
        subprocess.run(
            [ffmpeg, "-y", "-f", "lavfi", "-i", "anoisesrc=color=pink:duration=0.32", "-af", "bandpass=f=900:width_type=h:width=600,afade=t=in:d=0.08,afade=t=out:st=0.16:d=0.16,volume=0.30", str(whoosh_wav)],
            capture_output=True, timeout=10,
        )
    if not bg_wav.exists():
        # Warm subtle ambient synth pulse bed (loopable 8s) to sit cleanly under voiceover
        subprocess.run(
            [
                ffmpeg, "-y", "-f", "lavfi", "-i", "sine=frequency=110:duration=8",
                "-f", "lavfi", "-i", "sine=frequency=165:duration=8",
                "-filter_complex", "[0:a][1:a]amix=inputs=2:duration=shortest,lowpass=f=420,tremolo=f=2.0:d=0.35,volume=0.12[a]",
                "-map", "[a]", str(bg_wav),
            ],
            capture_output=True, timeout=12,
        )
    return (
        pop_wav if pop_wav.exists() else None,
        whoosh_wav if whoosh_wav.exists() else None,
        bg_wav if bg_wav.exists() else None,
    )


def _draw_stick_figure(draw: ImageDraw.ImageDraw, cx: int, cy: int, color: tuple[int, int, int], happy: bool = True) -> None:
    """Draw an expressive Stick Story character inside the card."""
    draw.ellipse([cx - 24, cy - 88, cx + 24, cy - 40], outline=color, width=6)
    draw.line([(cx, cy - 40), (cx, cy + 28)], fill=color, width=6)
    if happy:
        draw.line([(cx, cy - 22), (cx - 34, cy - 48)], fill=color, width=6)
        draw.line([(cx, cy - 22), (cx + 34, cy - 48)], fill=color, width=6)
    else:
        draw.line([(cx, cy - 22), (cx - 32, cy + 4)], fill=color, width=6)
        draw.line([(cx, cy - 22), (cx + 32, cy + 4)], fill=color, width=6)
    draw.line([(cx, cy + 28), (cx - 26, cy + 78)], fill=color, width=6)
    draw.line([(cx, cy + 28), (cx + 26, cy + 78)], fill=color, width=6)


def _render_studio_scene_frame(
    theme: dict[str, Any],
    scene: dict[str, Any],
    caption_chunk: str,
    progress_ratio: float,
    out_png: Path,
    scene_idx: int = 0,
    total_scenes: int = 4,
    beat: int = 0,
    ref_img_path: str = "",
) -> None:
    """Render full-canvas 9:16 crisp Motion-Graphics Stage (IDE / HUD Roadmap / Cream Flow)."""
    style_name = theme.get("style", "pycode_ide")
    badge = (scene.get("card_badge") or f"STEP {scene_idx + 1}").upper()[:24]
    title = (scene.get("card_title") or scene.get("on_screen_text") or "AI Workflow")[:44]
    metric = (scene.get("card_metric") or "Save & Comment CODE")[:34]

    f_mono = _load_font(26, bold=True)
    f_pill = _load_font(28, bold=True)
    f_hero = _load_font(56, bold=True)
    f_code = _load_font(30, bold=True)
    f_cap = _load_font(54, bold=True)

    if style_name == "pycode_ide":
        # Dark #0A0D0E subtle warped grid + macOS IDE card + yellow active line box
        img = Image.new("RGBA", (1080, 1920), (10, 13, 14, 255))
        draw = ImageDraw.Draw(img)
        for gx in range(0, 1080, 72):
            draw.line([(gx, 0), (gx, 1920)], fill=(22, 32, 32, 255), width=2)
        for gy in range(0, 1920, 72):
            draw.line([(0, gy), (1080, gy)], fill=(22, 32, 32, 255), width=2)

        # Header badge + topic title
        draw.rounded_rectangle([90, 190, 460, 248], radius=16, fill=(29, 185, 84, 255))
        draw.text((120, 204), f">  {badge[:18]}", fill=(10, 13, 14, 255), font=f_pill)
        ty = 285
        for line in textwrap.wrap(title.upper(), width=20)[:2]:
            draw.text((90, ty), line, fill=(255, 255, 255, 255), font=f_hero)
            ty += 68

        # 3D Perspective-Tilted macOS IDE window (alternates 3D tilt angle between beat 0 & beat 1)
        from src.agents.media_generator import _perspective_coeffs

        cw, ch = 920, 660
        card = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
        cd = ImageDraw.Draw(card)
        cd.rounded_rectangle([0, 0, cw - 1, ch - 1], radius=28, fill=(20, 22, 24, 248), outline=(34, 211, 238, 220), width=4)
        cd.rounded_rectangle([0, 0, cw - 1, 74], radius=28, fill=(30, 33, 36, 255))
        cd.rectangle([0, 48, cw - 1, 74], fill=(30, 33, 36, 255))
        for ci, col in enumerate(((239, 68, 68), (234, 179, 8), (34, 197, 94))):
            cd.ellipse([28 + ci * 30, 26, 46 + ci * 30, 44], fill=(*col, 255))
        cd.text((135, 22), "main.py  •  workflow.ts", fill=(180, 190, 200, 255), font=f_mono)
        cd.rounded_rectangle([cw - 165, 14, cw - 24, 58], radius=18, fill=(29, 185, 84, 255))
        cd.text((cw - 140, 20), "> Run", fill=(10, 13, 14, 255), font=f_mono)

        code_lines = [
            f"1  step = '{badge}'",
            f"2  build = '{title[:24]}'",
            f"3  result = '{metric[:22]}'",
        ]
        active_idx = min(2, (scene_idx + beat) % 3)
        for li, cl in enumerate(code_lines):
            ly = 135 + li * 150
            if li == active_idx:
                cd.rounded_rectangle([26, ly - 14, cw - 26, ly + 86], radius=16, fill=(234, 179, 8, 42), outline=(234, 179, 8, 255), width=4)
                cd.text((48, ly + 18), cl, fill=(254, 240, 138, 255), font=f_code)
            else:
                cd.text((48, ly + 18), cl, fill=(148, 163, 184, 200), font=f_code)

        src_q = [(0.0, 0.0), (float(cw), 0.0), (float(cw), float(ch)), (0.0, float(ch))]
        dst_q = (
            [(85.0, 505.0), (995.0, 535.0), (990.0, 1175.0), (90.0, 1145.0)]
            if (scene_idx + beat) % 2 == 0
            else [(85.0, 535.0), (995.0, 505.0), (990.0, 1145.0), (90.0, 1175.0)]
        )
        warped = card.transform((1080, 1920), Image.Transform.PERSPECTIVE, _perspective_coeffs(src_q, dst_q), resample=Image.Resampling.BICUBIC)
        img = Image.alpha_composite(img, warped)
        draw = ImageDraw.Draw(img)

        draw.text((90, 1745), "@piyushshri253  •  DEV & AI GUIDE", fill=(120, 135, 150, 200), font=f_mono)

    elif style_name == "hud_roadmap":
        # Deep space navy #090C1C + 6-segment HUD progress bar + glowing LEVEL pill + Terminal card
        img = Image.new("RGBA", (1080, 1920), (9, 12, 28, 255))
        draw = ImageDraw.Draw(img)
        draw.text((80, 110), "TECH & AI ROADMAP 2026", fill=(167, 139, 250, 255), font=f_mono)
        draw.text((760, 110), "@piyushshri253", fill=(148, 163, 184, 220), font=f_mono)
        segs = max(4, total_scenes)
        seg_w = int((920 - (segs - 1) * 14) / segs)
        for si in range(segs):
            sx = 80 + si * (seg_w + 14)
            col = (34, 197, 158, 255) if si <= scene_idx else (45, 55, 90, 255)
            draw.rounded_rectangle([sx, 160, sx + seg_w, 176], radius=8, fill=col)

        # Glowing LEVEL pill + dual-tone title
        draw.rounded_rectangle([340, 255, 740, 322], radius=30, fill=(34, 197, 158, 45), outline=(34, 197, 158, 255), width=3)
        lvl_txt = f"LEVEL {scene_idx + 1}  •  {badge[:12]}"
        draw.text((380, 273), lvl_txt, fill=(110, 231, 183, 255), font=f_pill)

        ty = 370
        for line in textwrap.wrap(title, width=20)[:2]:
            draw.text((90, ty), line, fill=(255, 255, 255, 255), font=f_hero)
            ty += 68

        # Glowing border terminal / workflow card
        cx0, cy0, cx1, cy1 = 80, 560, 1000, 1180
        border_col = (167, 139, 250, 255) if beat == 0 else (34, 197, 158, 255)
        draw.rounded_rectangle([cx0, cy0, cx1, cy1], radius=30, fill=(14, 19, 44, 255), outline=border_col, width=4)
        nodes = [
            ("init:", title[:26]),
            ("exec:", (scene.get("on_screen_text") or "Automate Step")[:26]),
            ("out :", metric[:26]),
        ]
        for ni, (tag, val) in enumerate(nodes):
            ny = cy0 + 95 + ni * 165
            dot_col = (34, 197, 158, 255) if ni <= (beat + 1) else (100, 116, 139, 255)
            if ni < 2:
                draw.line([(cx0 + 78, ny + 26), (cx0 + 78, ny + 185)], fill=(56, 189, 248, 180), width=4)
            draw.ellipse([cx0 + 58, ny, cx0 + 98, ny + 40], fill=dot_col)
            draw.rounded_rectangle([cx0 + 130, ny - 18, cx1 - 45, ny + 76], radius=18, fill=(24, 32, 68, 255), outline=dot_col, width=2)
            draw.text((cx0 + 155, ny + 12), f"{tag} {val}", fill=(241, 245, 249, 255), font=f_code)

    else:
        # cream_flow_3d: Deep Indigo #1D1E52 studio + warm Cream #F8F2E2 flow card ([Step A] -> [Outcome B])
        img = Image.new("RGBA", (1080, 1920), (29, 30, 82, 255))
        draw = ImageDraw.Draw(img)
        for bx in range(40, 1080, 120):
            draw.line([(bx, 0), (bx, 1920)], fill=(38, 40, 105, 140), width=6)

        # Progress bar top
        draw.rectangle([70, 95, 1010, 107], fill=(255, 255, 255, 55))
        draw.rectangle([70, 95, int(70 + 940 * max(0.08, progress_ratio)), 107], fill=(24, 169, 116, 255))

        # High-contrast cream flow card
        cx0, cy0, cx1, cy1 = 80, 490, 1000, 1170
        draw.rounded_rectangle([cx0 + 12, cy0 + 14, cx1 + 12, cy1 + 14], radius=34, fill=(10, 12, 36, 140))
        draw.rounded_rectangle([cx0, cy0, cx1, cy1], radius=34, fill=(248, 242, 226, 255), outline=(24, 169, 116, 255), width=5)

        draw.rounded_rectangle([cx0 + 44, cy0 + 44, cx0 + 430, cy0 + 106], radius=24, fill=(24, 169, 116, 255))
        draw.text((cx0 + 72, cy0 + 58), badge[:20], fill=(255, 255, 255, 255), font=f_pill)

        # Flow pill boxes [Input/Step] -> [Result]
        flow_col_1 = (30, 64, 255, 255) if beat == 0 else (24, 169, 116, 255)
        draw.rounded_rectangle([cx0 + 44, cy0 + 150, cx1 - 44, cy0 + 290], radius=22, fill=(255, 255, 255, 255), outline=flow_col_1, width=4)
        for li, line in enumerate(textwrap.wrap(title, width=25)[:2]):
            draw.text((cx0 + 74, cy0 + 174 + li * 48), line, fill=(22, 26, 36, 255), font=f_code)

        draw.text((515, cy0 + 306), "⬇", fill=(30, 64, 255, 255), font=f_hero)

        draw.rounded_rectangle([cx0 + 44, cy0 + 385, cx1 - 44, cy0 + 520], radius=22, fill=(24, 169, 116, 255))
        draw.text((cx0 + 74, cy0 + 432), f"✓  {metric}", fill=(255, 255, 255, 255), font=f_code)
        draw.text((90, 1745), "@piyushshri253  •  SAVE & FOLLOW", fill=(199, 210, 254, 220), font=f_mono)

    if style_name == "graph_kinetic":
        # Bright off-white engineering graph-paper grid + flat multi-color additive kinetic typography (@codey_bhai style)
        img = Image.new("RGBA", (1080, 1920), (245, 245, 245, 255))
        draw = ImageDraw.Draw(img)
        for gx in range(0, 1080, 48):
            col_g = (218, 222, 228, 255) if gx % 192 == 0 else (234, 236, 240, 255)
            draw.line([(gx, 0), (gx, 1920)], fill=col_g, width=2 if gx % 192 == 0 else 1)
        for gy in range(0, 1920, 48):
            col_g = (218, 222, 228, 255) if gy % 192 == 0 else (234, 236, 240, 255)
            draw.line([(0, gy), (1080, gy)], fill=col_g, width=2 if gy % 192 == 0 else 1)

        f_conn = _load_font(46, bold=True)
        f_big = _load_font(86, bold=True)
        f_sub = _load_font(56, bold=True)
        f_tag = _load_font(28, bold=True)

        # Top subtle progress bar + creator handle
        draw.rectangle([80, 95, 1000, 103], fill=(215, 218, 224, 255))
        draw.rectangle([80, 95, int(80 + 920 * max(0.08, progress_ratio)), 103], fill=(106, 0, 244, 255))
        draw.text((80, 128), "@piyushshri253", fill=(122, 122, 122, 255), font=f_tag)

        # Rotating accent colors per scene (Purple, Crimson, Forest Green, Royal Blue)
        accents = [
            (106, 0, 244, 255),   # Vivid Purple
            (168, 0, 56, 255),    # Deep Crimson
            (10, 92, 10, 255),    # Forest Green
            (0, 87, 231, 255),    # Royal Blue
        ]
        c_main = accents[scene_idx % len(accents)]
        c_next = accents[(scene_idx + 2) % len(accents)]

        # Beat 0: Connector top-left + bold keyword; Beat 1: Adds crisp vector shield/tech icon + payoff line!
        connectors = ["Sabse Pehle...", "Fir...", "Uske Baad...", "SAVE KAR LO."]
        conn_txt = badge if len(badge) < 16 else connectors[scene_idx % len(connectors)]
        draw.text((88, 360), conn_txt, fill=(122, 122, 122, 255), font=f_conn)

        ty = 470
        for li, line in enumerate(textwrap.wrap(title, width=14)[:3]):
            col_l = c_main if li % 2 == 0 else (17, 17, 17, 255)
            draw.text((88, ty), line, fill=col_l, font=f_big)
            ty += 102

        if beat == 1:
            # Semantically pick the best Pinterest 3D icon/image matching THIS scene's script & topic
            ix, iy = 720, 825
            from src.agents.media_generator import pick_best_pinterest_asset

            chosen_pin = Path(ref_img_path) if (scene_idx == 0 and ref_img_path and Path(ref_img_path).exists()) else pick_best_pinterest_asset(scene)
            if chosen_pin and chosen_pin.exists():
                try:
                    p_img = Image.open(chosen_pin).convert("RGBA")
                    sz = min(p_img.width, p_img.height)
                    p_img = p_img.crop(((p_img.width - sz) // 2, (p_img.height - sz) // 2, (p_img.width + sz) // 2, (p_img.height + sz) // 2)).resize((240, 240), Image.Resampling.BICUBIC)
                    mask = Image.new("L", (240, 240), 0)
                    ImageDraw.Draw(mask).rounded_rectangle([0, 0, 240, 240], radius=44, fill=255)
                    draw.rounded_rectangle([ix - 6, iy - 6, ix + 246, iy + 246], radius=48, outline=c_next, width=6)
                    img.paste(p_img, (ix, iy), mask)
                    draw = ImageDraw.Draw(img)
                except Exception:
                    draw.rounded_rectangle([ix, iy, ix + 210, iy + 210], radius=44, fill=c_next)
                    draw.ellipse([ix + 52, iy + 48, ix + 158, iy + 154], outline=(255, 255, 255, 255), width=8)
                    draw.text((ix + 76, iy + 84), "{ }", fill=(255, 255, 255, 255), font=f_sub)
            else:
                draw.rounded_rectangle([ix, iy, ix + 210, iy + 210], radius=44, fill=c_next)
                draw.ellipse([ix + 52, iy + 48, ix + 158, iy + 154], outline=(255, 255, 255, 255), width=8)
                draw.text((ix + 76, iy + 84), "{ }", fill=(255, 255, 255, 255), font=f_sub)

            py = 960
            for pline in textwrap.wrap(metric, width=18)[:2]:
                draw.text((88, py), pline, fill=c_next, font=f_sub)
                py += 70

        # Clean spoken-word caption chunk near bottom (flat dark/accent text on graph grid, no heavy box)
        if caption_chunk:
            words = caption_chunk.split()
            mid = max(2, len(words) // 2)
            chunk = " ".join(words[:mid] if (beat == 0 and len(words) > 5) else words[mid:] if (beat == 1 and len(words) > 5) else words)
            cy = 1360
            for l_idx, cl in enumerate(textwrap.wrap(chunk, width=20)[:2]):
                bb = draw.textbbox((0, 0), cl, font=f_sub)
                tx = (1080 - (bb[2] - bb[0])) // 2
                draw.text((tx, cy), cl, fill=c_main if l_idx == 1 else (17, 17, 17, 255), font=f_sub)
                cy += 72

        img.convert("RGB").save(out_png)
        return

    if style_name == "editorial_code_kit":
        # Modeled on @itsflxkzy (De9nXY4zTP1 - 22.9K comments): warm cream grid, monospace breadcrumb, orange-red accent, tactile terminal + checklist card
        img = Image.new("RGBA", (1080, 1920), (247, 244, 236, 255))
        draw = ImageDraw.Draw(img)
        for gx in range(0, 1080, 54):
            draw.line([(gx, 0), (gx, 1920)], fill=(228, 224, 214, 255), width=2)
        for gy in range(0, 1920, 54):
            draw.line([(0, gy), (1080, gy)], fill=(228, 224, 214, 255), width=2)

        orange = (234, 88, 12, 255)
        ink = (24, 24, 27, 255)
        muted = (113, 113, 122, 255)
        f_ed_head = _load_font(62, bold=True)
        f_ed_sub = _load_font(34, bold=True)
        f_ed_cap = _load_font(48, bold=True)

        # Top editorial metadata bar
        draw.text((76, 120), f"// 0{scene_idx + 1}  ·  {badge.lower()}", fill=muted, font=f_mono)
        draw.text((870, 120), f"0{scene_idx + 1}/0{max(1, total_scenes)}", fill=orange, font=f_mono)
        draw.line([(76, 168), (1004, 168)], fill=(214, 209, 198, 255), width=2)

        # Bold editorial headline (last word highlighted in orange-red)
        hy = 215
        for l_idx, hline in enumerate(textwrap.wrap(title, width=22)[:2]):
            draw.text((76, hy), hline, fill=orange if l_idx == 1 else ink, font=f_ed_head)
            hy += 78

        # Centerpiece: Scene 0 with viral reference screenshot shows sleek iPhone/Browser preview; other scenes show Terminal + Checklist
        cx0, cy0, cx1, cy1 = 76, 440, 1004, 1160
        draw.rounded_rectangle([cx0 + 10, cy0 + 12, cx1 + 10, cy1 + 12], radius=28, fill=(214, 209, 198, 255))
        draw.rounded_rectangle([cx0, cy0, cx1, cy1], radius=28, fill=(255, 253, 249, 255), outline=ink, width=4)

        layout_type = (scene.get("layout_type") or "").lower()
        has_ref = (layout_type == "reference_split" or (not layout_type and scene_idx == 0)) and ref_img_path and Path(ref_img_path).exists()
        if has_ref:
            try:
                ref_im = Image.open(ref_img_path).convert("RGBA")
                pw, ph = 390, 620
                scale = max(pw / ref_im.width, ph / ref_im.height)
                ref_im = ref_im.resize((int(ref_im.width * scale), int(ref_im.height * scale)), Image.Resampling.BICUBIC)
                rx, ry = (ref_im.width - pw) // 2, (ref_im.height - ph) // 2
                ref_im = ref_im.crop((rx, ry, rx + pw, ry + ph))
                draw.rounded_rectangle([cx0 + 36, cy0 + 44, cx0 + 44 + pw, cy0 + 54 + ph], radius=30, fill=(18, 20, 26, 255), outline=ink, width=4)
                mask_r = Image.new("L", (pw, ph), 0)
                ImageDraw.Draw(mask_r).rounded_rectangle([0, 0, pw, ph], radius=24, fill=255)
                img.paste(ref_im, (cx0 + 40, cy0 + 49), mask_r)
                draw = ImageDraw.Draw(img)
                draw.rounded_rectangle([cx0 + 465, cy0 + 60, cx1 - 36, cy0 + 114], radius=14, fill=orange)
                draw.text((cx0 + 485, cy0 + 73), "VIRAL PATTERN", fill=(255, 255, 255, 255), font=f_mono)
                iy = cy0 + 145
                for ln in textwrap.wrap(scene.get("on_screen_text") or title, width=16)[:3]:
                    draw.text((cx0 + 465, iy), ln, fill=ink, font=f_ed_sub)
                    iy += 46
                draw.text((cx0 + 465, iy + 25), metric, fill=orange, font=f_mono)
                has_ref = True
            except Exception:
                has_ref = False

        if not has_ref and layout_type == "terminal_code":
            # Full dark macOS code/terminal window displaying exact code_lines from Script Writer
            draw.rounded_rectangle([cx0 + 28, cy0 + 28, cx1 - 28, cy1 - 28], radius=20, fill=(18, 20, 26, 255))
            for di, dcol in enumerate([(239, 68, 68), (245, 158, 11), (34, 197, 94)]):
                draw.ellipse([cx0 + 54 + di * 28, cy0 + 52, cx0 + 70 + di * 28, cy0 + 68], fill=(*dcol, 255))
            draw.text((cx0 + 152, cy0 + 47), "piyush@build ~/app", fill=(161, 161, 170, 255), font=f_mono)
            draw.line([(cx0 + 28, cy0 + 96), (cx1 - 28, cy0 + 96)], fill=(45, 48, 58, 255), width=2)
            code_lines = scene.get("code_lines") or [
                f"> {scene.get('on_screen_text') or 'uvicorn app:main'}",
                "res = ai.extract_structured(input_data)",
                "db.save_record(res)",
                f"# Output: {metric[:28]}",
            ]
            ly = cy0 + 135
            colors_code = [(251, 146, 60, 255), (74, 222, 128, 255), (56, 189, 248, 255), (250, 204, 21, 255)]
            for ci, c_line in enumerate(code_lines[:4]):
                is_active = (beat == 1 and ci >= 1) or (beat == 0 and ci == 0)
                if is_active:
                    draw.rounded_rectangle([cx0 + 46, ly - 10, cx1 - 46, ly + 52], radius=12, fill=(36, 40, 52, 255), outline=orange, width=2)
                draw.text((cx0 + 64, ly), str(c_line)[:36], fill=colors_code[ci % len(colors_code)], font=f_code)
                ly += 108

        elif not has_ref and layout_type == "before_after":
            # Crisp Red BEFORE vs Green AFTER split comparison card
            bef = (scene.get("before_text") or "Manual Repetitive Work")[:34]
            aft = (scene.get("after_text") or metric or "Automated in 1s")[:34]
            draw.rounded_rectangle([cx0 + 28, cy0 + 36, cx1 - 28, cy0 + 320], radius=20, fill=(254, 226, 226, 255), outline=(220, 38, 38, 255), width=4)
            draw.text((cx0 + 56, cy0 + 62), "BEFORE (MANUAL)", fill=(185, 28, 28, 255), font=f_mono)
            by = cy0 + 125
            for bl in textwrap.wrap(bef, width=22)[:2]:
                draw.text((cx0 + 56, by), bl, fill=ink, font=f_ed_sub)
                by += 48
            draw.rounded_rectangle([cx0 + 28, cy0 + 360, cx1 - 28, cy1 - 36], radius=20, fill=(220, 252, 231, 255), outline=(22, 163, 74, 255), width=4)
            draw.text((cx0 + 56, cy0 + 388), "AFTER (MY BUILD)", fill=(21, 128, 61, 255), font=f_mono)
            ay = cy0 + 455
            for al in textwrap.wrap(aft, width=22)[:2]:
                draw.text((cx0 + 56, ay), al, fill=ink, font=f_ed_sub)
                ay += 48

        elif not has_ref:
            # Dark terminal header strip inside card
            draw.rounded_rectangle([cx0 + 28, cy0 + 28, cx1 - 28, cy0 + 210], radius=18, fill=(20, 22, 26, 255))
            for di, dcol in enumerate([(239, 68, 68), (245, 158, 11), (34, 197, 94)]):
                draw.ellipse([cx0 + 52 + di * 28, cy0 + 48, cx0 + 68 + di * 28, cy0 + 64], fill=(*dcol, 255))
            draw.text((cx0 + 150, cy0 + 44), "piyush@build ~ %", fill=(161, 161, 170, 255), font=f_mono)
            cmd_txt = (scene.get("on_screen_text") or metric or "run build").strip()[:34]
            draw.text((cx0 + 54, cy0 + 112), f"> {cmd_txt}", fill=(74, 222, 128, 255) if beat == 1 else (251, 146, 60, 255), font=f_code)

            # 4 animated pipeline checklist rows inside card
            steps = [
                f"01  {badge[:20]}",
                f"02  {(scene.get('broll_query') or 'architecture flow')[:24]}",
                f"03  {metric[:24]}",
                "04  Live Code + Deploy Ready",
            ]
            sy = cy0 + 250
            active_row = min(3, scene_idx + (1 if beat == 1 else 0))
            for r_idx, st_txt in enumerate(steps):
                done = r_idx < active_row
                is_cur = r_idx == active_row
                row_fill = (254, 243, 199, 255) if is_cur else ((236, 253, 245, 255) if done else (244, 244, 245, 255))
                row_border = orange if is_cur else ((22, 163, 74, 255) if done else (212, 212, 216, 255))
                draw.rounded_rectangle([cx0 + 28, sy, cx1 - 28, sy + 96], radius=16, fill=row_fill, outline=row_border, width=3)
                tag_txt = "DONE" if done else ("RUNNING" if is_cur else "WAIT")
                tag_col = (22, 163, 74, 255) if done else (orange if is_cur else muted)
                draw.text((cx0 + 54, sy + 28), st_txt, fill=ink, font=f_ed_sub)
                draw.text((cx1 - 185, sy + 30), tag_txt, fill=tag_col, font=f_mono)
                sy += 112

        # Bottom-left persistent badge & bottom clean captions
        draw.rounded_rectangle([76, 1210, 420, 1268], radius=14, fill=ink)
        draw.text((100, 1223), f"CODE KIT · {metric[:18]}", fill=(255, 253, 249, 255), font=f_mono)

        if caption_chunk:
            words = caption_chunk.split()
            mid = max(2, len(words) // 2)
            chunk = " ".join(words[:mid] if (beat == 0 and len(words) > 5) else words[mid:] if (beat == 1 and len(words) > 5) else words)
            cy = 1370
            for l_idx, cl in enumerate(textwrap.wrap(chunk, width=22)[:2]):
                bb = draw.textbbox((0, 0), cl, font=f_ed_cap)
                tx = (1080 - (bb[2] - bb[0])) // 2
                draw.text((tx, cy), cl, fill=orange if l_idx == 1 else ink, font=f_ed_cap)
                cy += 68

        img.convert("RGB").save(out_png)
        return

    if style_name == "ai_character_story":
        # Custom AI-generated person/character/scene visual per scene + Cream Flow Card overlay (zero empty frames!)
        from src.agents.media_generator import generate_ai_scene_image

        ai_cache = out_png.parent / f"ai_scene_{scene_idx:02d}.jpg"
        if not ai_cache.exists():
            vis_desc = scene.get("visual") or scene.get("broll_query") or title
            generate_ai_scene_image(vis_desc, ai_cache, seed=100 + scene_idx * 7)

        if ai_cache.exists():
            raw_ai = Image.open(ai_cache).convert("RGBA")
            # Crop out bottom watermark strip cleanly before scaling to 1080x1920
            raw_ai = raw_ai.crop((0, 0, raw_ai.width, int(raw_ai.height * 0.91)))
            bg_img = raw_ai.resize((1080, 1920), Image.Resampling.BICUBIC)
            scrim = Image.new("RGBA", (1080, 1920), (0, 0, 0, 0))
            sd = ImageDraw.Draw(scrim)
            sd.rectangle([0, 0, 1080, 390], fill=(8, 12, 24, 165))
            sd.rectangle([0, 920, 1080, 1920], fill=(8, 12, 24, 185))
            img = Image.alpha_composite(bg_img, scrim)
        else:
            img = Image.new("RGBA", (1080, 1920), (29, 30, 82, 255))
            dd = ImageDraw.Draw(img)
            for bx in range(40, 1080, 120):
                dd.line([(bx, 0), (bx, 1920)], fill=(38, 40, 105, 140), width=6)
            # Cute mint AI robot mascot fallback so middle is ALWAYS visually rich
            dd.rounded_rectangle([420, 420, 660, 620], radius=36, fill=(240, 253, 250, 255), outline=(46, 209, 138, 255), width=6)
            dd.ellipse([475, 485, 515, 525], fill=(24, 169, 116, 255))
            dd.ellipse([565, 485, 605, 525], fill=(24, 169, 116, 255))
            dd.rounded_rectangle([490, 555, 590, 575], radius=8, fill=(24, 169, 116, 255))
        draw = ImageDraw.Draw(img)

        draw.rectangle([70, 95, 1010, 107], fill=(255, 255, 255, 65))
        draw.rectangle([70, 95, int(70 + 940 * max(0.08, progress_ratio)), 107], fill=(52, 211, 153, 255))
        pill_x = 80 if beat == 0 else 104
        draw.rounded_rectangle([pill_x, 150, pill_x + 410, 214], radius=24, fill=(34, 211, 238, 245))
        draw.text((pill_x + 28, 166), badge[:20], fill=(10, 14, 26, 255), font=f_pill)
        ty = 238
        for line in textwrap.wrap(title, width=22)[:2]:
            draw.text((80, ty), line, fill=(255, 255, 255, 255), font=f_hero, stroke_width=4, stroke_fill=(8, 12, 24))
            ty += 64

        # Floating Cream Flow Card in center-lower hero zone (like @money.iaoff)
        fx0, fy0, fx1, fy1 = 95, 860, 985, 1215
        draw.rounded_rectangle([fx0, fy0, fx1, fy1], radius=28, fill=(248, 242, 226, 245), outline=(24, 169, 116, 255), width=4)
        step_col = (30, 64, 255, 255) if beat == 0 else (24, 169, 116, 255)
        draw.rounded_rectangle([fx0 + 34, fy0 + 28, fx1 - 34, fy0 + 145], radius=18, fill=(255, 255, 255, 255), outline=step_col, width=3)
        for li, ln in enumerate(textwrap.wrap(title, width=26)[:2]):
            draw.text((fx0 + 58, fy0 + 44 + li * 42), ln, fill=(22, 26, 36, 255), font=f_code)
        # Crisp vector downward arrow between Step and Outcome (zero tofu font boxes)
        draw.line([(540, fy0 + 154), (540, fy0 + 204)], fill=(30, 64, 255, 255), width=7)
        draw.polygon([(522, fy0 + 188), (558, fy0 + 188), (540, fy0 + 214)], fill=(30, 64, 255, 255))
        draw.rounded_rectangle([fx0 + 34, fy0 + 225, fx1 - 34, fy0 + 322], radius=18, fill=(24, 169, 116, 255))
        draw.text((fx0 + 58, fy0 + 255), f"->  {metric[:26]}", fill=(255, 255, 255, 255), font=f_code)
        draw.text((90, 1745), f"@piyushshri253  •  {metric[:24]}", fill=(167, 243, 208, 240), font=f_mono)

    # Bottom kinetic rounded pill caption with accent keyword highlight (all 3 styles)
    if caption_chunk:
        words = caption_chunk.split()
        # Show first half on beat 0, second half (or full 4-6 words) on beat 1 for snappy readability
        mid = max(2, len(words) // 2)
        chunk = " ".join(words[:mid] if (beat == 0 and len(words) > 5) else words[mid:] if (beat == 1 and len(words) > 5) else words)
        lines = textwrap.wrap(chunk, width=22)[:2]
        draw.rounded_rectangle([70, 1300, 1010, 1525], radius=28, fill=(14, 18, 32, 235), outline=(*theme["cap_fg"], 240), width=3)
        cy = 1335
        for l_idx, cl in enumerate(lines):
            bb = draw.textbbox((0, 0), cl, font=f_cap)
            tw = bb[2] - bb[0]
            tx = (1080 - tw) // 2
            col = theme["cap_fg"] if l_idx == len(lines) - 1 else (255, 255, 255)
            draw.text((tx, cy), cl, fill=(*col, 255), font=f_cap)
            cy += 72

    img.convert("RGB").save(out_png)


def _render_scene_overlay(
    theme: dict[str, Any],
    scene: dict[str, Any],
    caption_chunk: str,
    progress_ratio: float,
    out_png: Path,
    scene_idx: int = 0,
    clean_cinematic: bool = False,
) -> None:
    """Render Faceless Shorts overlay; uses clean minimal top hook + subtitles when Fal.ai video is active."""
    from src.agents.media_generator import _perspective_coeffs

    img = Image.new("RGBA", (1080, 1920), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    f_badge = _load_font(25, bold=True)
    f_title = _load_font(44, bold=True)
    f_metric = _load_font(34, bold=True)
    f_cap = _load_font(62, bold=True)

    # Top progress bar
    draw.rectangle([50, 95, 1030, 104], fill=(255, 255, 255, 55))
    fill_w = int(50 + (980 * max(0.05, min(1.0, progress_ratio))))
    draw.rectangle([50, 95, fill_w, 104], fill=(*theme["accent"], 250))

    badge = (scene.get("card_badge") or "KEY INSIGHT").upper()[:22]
    title = (scene.get("card_title") or scene.get("on_screen_text") or "Custom Web App")[:40]
    metric = (scene.get("card_metric") or "")[:30]
    style_name = theme.get("style", "deep_dive_3d")

    if clean_cinematic:
        # @omnyalab style: keep middle 70% completely open so Fal.ai cinematic video shines
        hook_txt = (scene.get("on_screen_text") or title)[:44]
        pill_col = (56, 189, 248)
        bright_cap = (250, 204, 21)
        pill_w = min(420, max(190, len(badge) * 18 + 44))
        px = (1080 - pill_w) // 2
        draw.rounded_rectangle([px, 138, px + pill_w, 184], radius=22, fill=(10, 14, 24, 210), outline=(*pill_col, 235), width=2)
        bb_p = draw.textbbox((0, 0), badge, font=f_badge)
        draw.text(((1080 - (bb_p[2] - bb_p[0])) // 2, 147), badge, fill=pill_col, font=f_badge)

        hy = 208
        for hline in textwrap.wrap(hook_txt, width=24)[:2]:
            bb_h = draw.textbbox((0, 0), hline, font=f_title, stroke_width=5)
            hx = (1080 - (bb_h[2] - bb_h[0])) // 2
            draw.text((hx, hy), hline, fill=(255, 255, 255, 255), font=f_title, stroke_width=5, stroke_fill=(8, 10, 18))
            hy += 56

        if caption_chunk:
            words = caption_chunk.upper().split()
            lines = textwrap.wrap(" ".join(words), width=18)[:2]
            cy = 1460
            for l_idx, cl in enumerate(lines):
                bb = draw.textbbox((0, 0), cl, font=f_cap, stroke_width=8)
                tw = bb[2] - bb[0]
                tx = (1080 - tw) // 2
                col = bright_cap if (l_idx == len(lines) - 1) else (255, 255, 255)
                draw.text((tx, cy), cl, fill=col, font=f_cap, stroke_width=8, stroke_fill=(8, 10, 18))
                cy += 78
        img.save(out_png)
        return

    cw, ch = 840, 340
    card = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    cd = ImageDraw.Draw(card)
    cd.rounded_rectangle([0, 0, cw - 1, ch - 1], radius=28 if style_name != "paper_atlas" else 8, fill=theme["card_bg"], outline=(*theme["accent"], 245), width=5)

    # Style-specific visual artwork inside card
    if style_name == "inside_out_blueprint":
        for gx in range(0, cw, 56):
            cd.line([(gx, 0), (gx, ch)], fill=(56, 189, 248, 35), width=1)
        for gy in range(0, ch, 56):
            cd.line([(0, gy), (cw, gy)], fill=(56, 189, 248, 35), width=1)
    elif style_name == "stick_story":
        _draw_stick_figure(cd, 735, 190, theme["accent"], happy=(scene_idx >= 2))
    elif style_name == "night_file_3d":
        cd.rectangle([0, 0, 16, ch], fill=(248, 113, 113, 240))
    elif style_name == "paper_atlas":
        cd.rounded_rectangle([14, 14, cw - 14, ch - 14], radius=6, outline=(180, 83, 9, 120), width=2)

    cd.rounded_rectangle([28, 26, 350, 72], radius=12, fill=(*theme["accent"], 245))
    badge_fg = (255, 255, 255) if style_name in ("paper_atlas", "night_file_3d") else (12, 16, 28)
    cd.text((48, 34), badge, fill=badge_fg, font=f_badge)

    wrap_w = 21 if style_name == "stick_story" else 26
    ty = 96
    for line in textwrap.wrap(title, width=wrap_w)[:2]:
        cd.text((32, ty), line, fill=theme["text_main"], font=f_title)
        ty += 56
    if metric:
        cd.text((32, ty + 16), metric, fill=theme["accent"], font=f_metric)

    if style_name == "deep_dive_3d":
        shine = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
        ImageDraw.Draw(shine).polygon([(0, 0), (260, 0), (110, ch), (0, ch)], fill=(255, 255, 255, 20))
        card = Image.alpha_composite(card, shine)

    src_quad = [(0.0, 0.0), (float(cw), 0.0), (float(cw), float(ch)), (0.0, float(ch))]
    if style_name == "inside_out_blueprint":
        # Center X-Ray Diagram + full-screen subtle CAD grid
        for gx in range(0, 1080, 90):
            draw.line([(gx, 0), (gx, 1920)], fill=(56, 189, 248, 28), width=1)
        dst_quad = [(90.0, 560.0), (990.0, 560.0), (990.0, 930.0), (90.0, 930.0)]
    elif style_name == "night_file_3d":
        # High-suspense centered dark alert card
        dst_quad = [(105.0, 440.0), (975.0, 480.0), (965.0, 840.0), (115.0, 800.0)]
    elif style_name == "stick_story":
        # Large centered story board
        dst_quad = [(95.0, 520.0), (985.0, 520.0), (985.0, 900.0), (95.0, 900.0)]
    elif style_name == "paper_atlas":
        # Lower-middle stacked editorial paper card
        dst_quad = [(110.0, 740.0), (970.0, 710.0), (975.0, 1070.0), (105.0, 1090.0)]
    else:
        dst_quad = (
            [(110.0, 220.0), (965.0, 185.0), (975.0, 540.0), (100.0, 515.0)]
            if scene_idx % 2 == 0
            else [(115.0, 185.0), (970.0, 220.0), (980.0, 515.0), (105.0, 540.0)]
        )
    coeffs = _perspective_coeffs(src_quad, dst_quad)
    warped = card.transform((1080, 1920), Image.Transform.PERSPECTIVE, coeffs, resample=Image.Resampling.BICUBIC)
    img = Image.alpha_composite(img, warped)
    draw = ImageDraw.Draw(img)

    if caption_chunk:
        words = caption_chunk.upper().split()
        lines = textwrap.wrap(" ".join(words), width=16)[:2]
        cy = 1360
        for l_idx, cl in enumerate(lines):
            bb = draw.textbbox((0, 0), cl, font=f_cap, stroke_width=8)
            tw = bb[2] - bb[0]
            tx = (1080 - tw) // 2
            col = theme["cap_fg"] if (l_idx == len(lines) - 1) else (255, 255, 255)
            draw.text((tx, cy), cl, fill=col, font=f_cap, stroke_width=8, stroke_fill=(8, 10, 18))
            cy += 82

    img.save(out_png)


def assemble_reel_mp4(reel_data: dict[str, Any], out_mp4: Path) -> Path | None:
    """Assemble a unique, audio-synced 1080x1920 MP4 Reel with multi-scene B-roll & themed overlays."""
    ffmpeg = _find_bin("ffmpeg")
    if not ffmpeg:
        return None

    reel_id = int(reel_data.get("id", 1))
    script = reel_data["script"]
    scenes = script.get("scenes") or [
        {
            "spoken": script.get("hook", "Apne business ke liye custom web app banwao."),
            "on_screen_text": script.get("title", "Custom Web App"),
            "broll_query": "businessman working laptop office",
            "card_badge": "WEB APP",
            "card_title": script.get("title", "Custom Web App"),
            "card_metric": "Comment WEB",
        }
    ]

    work_dir = out_mp4.parent / f"_build_{reel_id:03d}"
    work_dir.mkdir(parents=True, exist_ok=True)
    lang = reel_data.get("analysis", {}).get("target_language", "hinglish")

    # Warm Pinterest icon cache once if empty (uses Piyush's configured Pinterest board)
    pin_cache = OUTPUT_DIR / "pinterest_cache"
    if not any(pin_cache.glob("pin_*.jpg")):
        try:
            from src.agents.media_generator import fetch_pinterest_assets
            fetch_pinterest_assets(limit=5)
        except Exception:
            pass

    # Select dynamic Creative Director editing blueprint (replaces static beige grid & repetitive cards)
    caps = check_local_capabilities()
    from src.agents.creative_director import build_editing_blueprint
    blueprint = build_editing_blueprint(script, seed=reel_id)

    # Auto-use HyperFrames (@nick_saraev blueprint) when available locally and no custom Flow clips are queued
    import os as _os_env
    flow_dir = OUTPUT_DIR / "flow_clips"
    has_flow_clips = flow_dir.exists() and any(p for p in flow_dir.glob("*.mp4") if not p.name.startswith("_") and p.stat().st_size > 50_000)
    if not has_flow_clips and not _os_env.getenv("RENDER"):
        hf_required = _os_env.getenv("HYPERFRAMES_REQUIRED", "").strip() == "1" or _os_env.getenv("GITHUB_ACTIONS", "").strip() == "true"
        try:
            from src.agents.hyperframes_renderer import is_hyperframes_available, render_hyperframes_nick_style
            from src.agents.story_ui_motion_renderer import render_story_ui_motion_reel
            from src.agents.studio_9tools_renderer import render_studio_9tools_reel
            if is_hyperframes_available():
                hf_out = render_story_ui_motion_reel(reel_data, out_mp4) or render_studio_9tools_reel(reel_data, out_mp4) or render_hyperframes_nick_style(reel_data, out_mp4)
                if hf_out and hf_out.exists():
                    return hf_out
                if hf_required:
                    raise RuntimeError("HyperFrames render returned None (check HyperFrames logs above)")
            elif hf_required:
                raise RuntimeError("HyperFrames CLI or FFmpeg not available in cloud runner")
        except Exception as hf_exc:
            print(f"[VideoAssembler] HyperFrames error: {hf_exc}", flush=True)
            if hf_required:
                raise

    theme_names = list(DESIGN_THEMES.keys())
    requested_theme = script.get("visual_theme", "")
    theme_key = requested_theme if requested_theme in DESIGN_THEMES else theme_names[reel_id % len(theme_names)]
    theme = DESIGN_THEMES[theme_key]

    # 1. Generate per-scene TTS audio (supports user narration -> ElevenLabs -> local Piper -> free edge-tts)
    voice_effect = blueprint.get("voice_effect") or script.get("voice_effect", "energetic_creator")
    video_effect = script.get("video_effect", "dynamic_pan_zoom")
    sfx_style = script.get("sfx_style", "pop_whoosh_every_cut")
    user_narration = Path(str(reel_data.get("narration_path") or script.get("narration_path") or "")) if (reel_data.get("narration_path") or script.get("narration_path")) else None

    async def _gen_all_audio() -> list[tuple[int, dict[str, Any], Path, float]]:
        import edge_tts

        voice_name = VOICE_BY_LANG.get(lang.lower(), "en-IN-PrabhatNeural")
        rate, pitch = VOICE_EFFECT_PRESETS.get(voice_effect, ("+14%", "+4Hz"))
        out_rows: list[tuple[int, dict[str, Any], Path, float]] = []
        for idx, sc in enumerate(scenes):
            s_mp3 = work_dir / f"voice_{idx:02d}.mp3"
            txt = (sc.get("spoken") or "").strip()
            custom_sc_audio = Path(str(sc.get("audio_path") or "")) if sc.get("audio_path") else None
            if custom_sc_audio and custom_sc_audio.exists():
                dur = _probe_duration(custom_sc_audio, default=4.0)
                out_rows.append((idx, sc, custom_sc_audio, dur))
                continue
            dur = _generate_elevenlabs_tts(txt, s_mp3, voice_effect=voice_effect) if (txt and ELEVENLABS_API_KEY) else 0.0
            if dur <= 0.0 and txt and caps.get("piper"):
                s_wav = work_dir / f"voice_{idx:02d}.wav"
                dur = _generate_piper_tts(txt, s_wav)
                if dur > 0.0:
                    s_mp3 = s_wav
            if dur <= 0.0 and txt:
                for v_try in (voice_name, "en-IN-PrabhatNeural"):
                    try:
                        await edge_tts.Communicate(txt, voice=v_try, rate=rate, pitch=pitch).save(str(s_mp3))
                        if s_mp3.exists() and s_mp3.stat().st_size > 500:
                            log_api_call("edge_tts", "neural_tts", model=v_try, cost_usd=0.0, status="ok")
                            dur = _probe_duration(s_mp3, default=4.5)
                            break
                    except Exception:
                        continue
            out_rows.append((idx, sc, s_mp3, dur))
        return out_rows

    try:
        audio_results = asyncio.run(_gen_all_audio())
    except Exception:
        audio_results = [(idx, sc, work_dir / f"voice_{idx:02d}.mp3", _generate_scene_audio(sc.get("spoken", ""), work_dir / f"voice_{idx:02d}.mp3", language=lang, voice_effect=voice_effect)) for idx, sc in enumerate(scenes)]

    scene_timings: list[tuple[dict[str, Any], float, float]] = []
    voice_parts: list[Path] = []
    cursor_t = 0.0
    for idx, scene, s_mp3, dur in audio_results:
        if dur <= 0.0:
            dur = 4.2
        else:
            voice_parts.append(s_mp3)
        scene_timings.append((scene, cursor_t, cursor_t + dur))
        cursor_t += dur

    total_dur = max(cursor_t, 6.0)
    full_voice = work_dir / "voice_full.mp3"
    if user_narration and user_narration.exists() and user_narration.stat().st_size > 1000:
        full_voice = user_narration
        total_dur = max(4.0, _probe_duration(full_voice, default=total_dur))
        per_sc = total_dur / max(1, len(scene_timings))
        scene_timings = [(sc, i * per_sc, (i + 1) * per_sc) for i, (sc, _, _) in enumerate(scene_timings)]
    elif voice_parts:
        v_list = work_dir / "voice_list.txt"
        v_list.write_text("\n".join(f"file '{p.resolve().as_posix()}'" for p in voice_parts), encoding="utf-8")
        subprocess.run(
            [ffmpeg, "-y", "-f", "concat", "-safe", "0", "-i", str(v_list), "-c", "copy", str(full_voice)],
            capture_output=True, text=True, timeout=20,
        )

    # 2. Render dynamic multi-frame scenes via OpenCV + FFmpeg Cinematic Motion Engine
    import os as _os
    is_cloud_free = bool(_os.getenv("RENDER"))
    target_w, target_h = (540, 960) if is_cloud_free else (1080, 1920)
    fps_val = 24 if is_cloud_free else 30
    used_clips: set[Path] = set()

    if caps.get("cv2") and caps.get("numpy"):
        from src.agents.motion_engine import concat_with_xfade, ensure_genre_audio_assets, render_kinetic_scene_mp4

        fade_dur = 0.25 if len(scene_timings) > 1 else 0.0
        kin_segments: list[Path] = []
        kin_durs: list[float] = []
        used_flow_clips: list[Path] = []
        scene_plans = blueprint.get("scene_plans") or []
        _export_flow_prompts(script, blueprint, out_mp4)

        for idx, (scene, t0, t1) in enumerate(scene_timings):
            base_dur = max(1.0, t1 - t0)
            render_dur = base_dur + (fade_dur if idx < len(scene_timings) - 1 else 0.0)
            plan = scene_plans[idx] if idx < len(scene_plans) else {
                "composition": "full_bleed_broll_kinetic",
                "camera_motion": "push_in",
                "transition": "slideleft",
                "sfx_cue": "whoosh",
                "text_position": "bottom_cinematic",
            }
            user_vid = Path(str(scene.get("video_path") or "")) if scene.get("video_path") else None
            flow_vid = None if (user_vid and user_vid.exists()) else _pick_flow_clip(idx, reel_id, used_clips)
            if flow_vid:
                used_flow_clips.append(flow_vid)
            clip_src = (
                user_vid if (user_vid and user_vid.exists()) else None
            ) or flow_vid or _pick_broll_clip(
                scene.get("broll_query") or scene.get("visual", ""), idx, reel_id, used_clips
            )
            src_dur = _probe_duration(clip_src, default=12.0) if clip_src else 12.0
            max_off = max(0.0, src_dur - render_dur - 0.5)
            offset_sec = ((reel_id * 2.1 + idx * 3.4) % max_off) if max_off > 1.0 else 0.0

            seg_out = work_dir / f"kin_{idx:02d}.mp4"
            rendered = render_kinetic_scene_mp4(
                ffmpeg=ffmpeg,
                clip_src=clip_src,
                scene=scene,
                plan=plan,
                blueprint=blueprint,
                out_mp4=seg_out,
                seg_dur=render_dur,
                target_w=target_w,
                target_h=target_h,
                fps=fps_val,
                scene_idx=idx,
                total_scenes=len(scene_timings),
                offset_sec=offset_sec,
            )
            if rendered:
                kin_segments.append(rendered)
                kin_durs.append(render_dur)

        if kin_segments:
            transitions = [p.get("transition", "slideleft") for p in scene_plans[1:]] or ["slideleft"]
            joined_vid, cut_times = concat_with_xfade(
                ffmpeg, kin_segments, kin_durs, transitions, work_dir / "joined_xfade.mp4", fade_dur=fade_dur
            )
            if joined_vid and joined_vid.exists():
                audio_assets = ensure_genre_audio_assets(ffmpeg, blueprint.get("music_mood", "tech_synth"))
                cmd_mix = [ffmpeg, "-y", "-i", str(joined_vid)]
                if full_voice.exists() and full_voice.stat().st_size > 500:
                    cmd_mix.extend(["-i", str(full_voice)])
                    a_filters = [
                        "[1:a]acompressor=threshold=-16dB:ratio=4:attack=4:release=45,equalizer=f=110:width_type=h:width=80:g=4,equalizer=f=4200:width_type=h:width=1200:g=3,loudnorm=I=-14:TP=-1.5:LRA=7[voice]"
                    ]
                    mix_labels = ["[voice]"]
                    next_in = 2
                    bg_wav = audio_assets.get("bg")
                    if bg_wav:
                        cmd_mix.extend(["-stream_loop", "-1", "-i", str(bg_wav)])
                        a_filters.append(f"[{next_in}:a]volume=0.16[bg]")
                        mix_labels.append("[bg]")
                        next_in += 1
                    for s_i, t_cut in enumerate(cut_times[1:], start=1):
                        cue = (scene_plans[s_i].get("sfx_cue") if s_i < len(scene_plans) else "whoosh") or "whoosh"
                        sfx_path = audio_assets.get(cue) or audio_assets.get("whoosh")
                        if sfx_path:
                            cmd_mix.extend(["-i", str(sfx_path)])
                            ms = max(0, int(t_cut * 1000))
                            a_filters.append(f"[{next_in}:a]adelay={ms}|{ms},volume=0.45[sfx{s_i}]")
                            mix_labels.append(f"[sfx{s_i}]")
                            next_in += 1
                    a_filters.append(f"{''.join(mix_labels)}amix=inputs={len(mix_labels)}:duration=first:normalize=0[aout]")
                    cmd_mix.extend(["-filter_complex", ";".join(a_filters), "-map", "0:v", "-map", "[aout]"])
                else:
                    cmd_mix.extend(["-f", "lavfi", "-i", "anullsrc=channel_layout=stereo:sample_rate=44100", "-map", "0:v", "-map", "1:a"])

                cmd_mix.extend(["-c:v", "copy", "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", "-shortest", str(out_mp4)])
                proc_mix = subprocess.run(cmd_mix, capture_output=True, text=True, timeout=45)
                if proc_mix.returncode == 0 and out_mp4.exists():
                    if used_flow_clips:
                        used_dir = OUTPUT_DIR / "flow_clips" / "used"
                        used_dir.mkdir(parents=True, exist_ok=True)
                        for fc in used_flow_clips:
                            try:
                                if fc.exists():
                                    shutil.move(str(fc), str(used_dir / f"reel_{reel_id}_{fc.name}"))
                            except Exception:
                                pass
                    return out_mp4

    final_segments: list[Path] = []

    is_studio_stage = bool(theme.get("studio_stage"))
    for idx, (scene, t0, t1) in enumerate(scene_timings):
        seg_dur = max(0.8, t1 - t0)
        caption_txt = scene.get("spoken") or scene.get("on_screen_text") or "Custom Web App"

        fal_clip: Path | None = None
        if FAL_KEY:
            from src.agents.media_generator import generate_fal_video_clip

            fal_target = work_dir / f"fal_{idx:02d}.mp4"
            fal_clip = fal_target if fal_target.exists() else generate_fal_video_clip(scene.get("visual") or scene.get("broll_query") or caption_txt, fal_target)

        if is_studio_stage and not fal_clip:
            # Render 2 animated micro-beats per scene so UI/code/flow steps visibly every 1.5-2s
            half_dur = max(0.5, seg_dur / 2.0)
            for beat in (0, 1):
                ov_path = work_dir / f"ov_{idx:03d}_b{beat}.png"
                _render_studio_scene_frame(
                    theme, scene, caption_txt, t1 / total_dur, ov_path,
                    scene_idx=idx, total_scenes=len(scene_timings), beat=beat,
                    ref_img_path=(reel_data.get("research") or {}).get("reference_image_path", ""),
                )
                if is_cloud_free:
                    Image.open(ov_path).resize((target_w, target_h), Image.Resampling.BILINEAR).save(ov_path)
                seg_out = work_dir / f"seg_{idx:02d}_b{beat}.mp4"
                x264_low_ram = ["-threads", "1", "-c:v", "libx264", "-preset", "ultrafast", "-tune", "zerolatency", "-x264-params", "rc-lookahead=5:bframes=0", "-crf", "26", "-pix_fmt", "yuv420p", "-an", str(seg_out)]
                fps_val = 24 if is_cloud_free else 30
                frames = max(12, int(half_dur * fps_val))
                z_expr = "min(zoom+0.0024,1.12)" if beat == 0 else "if(eq(on,1),1.10,max(zoom-0.0020,1.0))"
                zoom_filter = (
                    f"scale={target_w}:{target_h}"
                    if is_cloud_free
                    else f"zoompan=z='{z_expr}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={frames}:s={target_w}x{target_h}:fps={fps_val}"
                )
                cmd_seg = [
                    ffmpeg, "-y", "-i", str(ov_path),
                    "-t", f"{half_dur:.2f}",
                    "-vf", zoom_filter,
                    *x264_low_ram,
                ]
                if is_cloud_free:
                    cmd_seg = [ffmpeg, "-y", "-loop", "1", "-i", str(ov_path), "-t", f"{half_dur:.2f}", "-r", str(fps_val), "-vf", zoom_filter, *x264_low_ram]
                subprocess.run(cmd_seg, capture_output=True, text=True, timeout=45)
                if seg_out.exists() and seg_out.stat().st_size > 3000:
                    final_segments.append(seg_out)
            continue

        clip_src = fal_clip or _pick_broll_clip(scene.get("broll_query") or scene.get("visual", ""), idx, reel_id, used_clips)
        ov_path = work_dir / f"ov_{idx:03d}.png"
        _render_scene_overlay(theme, scene, caption_txt, t1 / total_dur, ov_path, scene_idx=idx, clean_cinematic=bool(fal_clip))
        if is_cloud_free:
            im_ov = Image.open(ov_path).resize((target_w, target_h), Image.Resampling.BILINEAR)
            im_ov.save(ov_path)

        seg_out = work_dir / f"seg_{idx:02d}.mp4"
        src_dur = _probe_duration(clip_src, default=12.0) if clip_src else 12.0
        max_offset = max(0.0, src_dur - seg_dur - 0.5)
        offset = ((reel_id * 2.3 + idx * 3.1) % max_offset) if max_offset > 1.0 else 0.0

        # Apply modeled viral video effect + Premiere-Pro color/contrast/sharpness mastering
        grade = "eq=contrast=1.08:saturation=1.15:brightness=0.02,unsharp=5:5:0.7:5:5:0.0"
        if is_cloud_free:
            filter_seg = f"[0:v]{grade}[g];[g][1:v]overlay=0:0[v]"
        elif video_effect == "punch_zoom_shake":
            filter_seg = f"[0:v]scale=1180:2100:force_original_aspect_ratio=increase,crop={target_w}:{target_h}:x='(iw-{target_w})/2+32*sin(t*2.6)':y='(ih-{target_h})/2+22*cos(t*2.2)',{grade}[b];[b][1:v]overlay=0:0[v]"
        elif video_effect == "smooth_blueprint_glide":
            filter_seg = f"[0:v]scale=1140:2020:force_original_aspect_ratio=increase,crop={target_w}:{target_h}:x='(iw-{target_w})/2+18*sin(t*0.7)':y='(ih-{target_h})/2+10*cos(t*0.7)',{grade}[b];[b][1:v]overlay=0:0[v]"
        else:
            filter_seg = f"[0:v]scale=1160:2060:force_original_aspect_ratio=increase,crop={target_w}:{target_h}:x='(iw-{target_w})/2+24*sin(t*1.2)':y='(ih-{target_h})/2+16*cos(t*1.2)',{grade}[b];[b][1:v]overlay=0:0[v]"
        x264_low_ram = ["-threads", "1", "-c:v", "libx264", "-preset", "ultrafast", "-tune", "zerolatency", "-x264-params", "rc-lookahead=5:bframes=0", "-crf", "28", "-pix_fmt", "yuv420p", "-an", str(seg_out)]
        if clip_src and clip_src.exists():
            cmd_seg = [
                ffmpeg, "-y", "-ss", f"{offset:.2f}", "-stream_loop", "-1", "-i", str(clip_src),
                "-i", str(ov_path),
                "-t", f"{seg_dur:.2f}", "-r", "24" if is_cloud_free else "30",
                "-filter_complex", filter_seg,
                "-map", "[v]", *x264_low_ram,
            ]
        else:
            c_rgb = theme["card_bg"][:3]
            hex_col = f"0x{c_rgb[0]:02x}{c_rgb[1]:02x}{c_rgb[2]:02x}"
            cmd_seg = [
                ffmpeg, "-y", "-f", "lavfi", "-i", f"color=c={hex_col}:s={target_w}x{target_h}:r=24",
                "-i", str(ov_path),
                "-t", f"{seg_dur:.2f}",
                "-filter_complex", "[0:v][1:v]overlay=0:0[v]",
                "-map", "[v]", *x264_low_ram,
            ]
        subprocess.run(cmd_seg, capture_output=True, text=True, timeout=45)
        if seg_out.exists() and seg_out.stat().st_size > 5000:
            final_segments.append(seg_out)

    if not final_segments:
        return None

    # 3. Mix studio broadcast-EQ voiceover + subtle ambient music bed + transition SFX on scene cuts
    pop_wav, whoosh_wav, bg_wav = _ensure_sfx_files(ffmpeg)
    b_list = work_dir / "broll_list.txt"
    b_list.write_text("\n".join(f"file '{p.resolve().as_posix()}'" for p in final_segments), encoding="utf-8")

    cmd = [ffmpeg, "-y", "-f", "concat", "-safe", "0", "-i", str(b_list)]
    if full_voice.exists() and full_voice.stat().st_size > 500:
        if whoosh_wav and pop_wav and len(scene_timings) > 1:
            cmd.extend(["-i", str(full_voice), "-i", str(pop_wav), "-i", str(whoosh_wav)])
            a_filters = [
                "[1:a]acompressor=threshold=-16dB:ratio=4:attack=4:release=45,equalizer=f=110:width_type=h:width=80:g=4,equalizer=f=4200:width_type=h:width=1200:g=3,loudnorm=I=-14:TP=-1.5:LRA=7[voice]"
            ]
            mix_labels = ["[voice]"]
            if bg_wav:
                cmd.extend(["-stream_loop", "-1", "-i", str(bg_wav)])
                a_filters.append("[4:a]volume=0.14[bg]")
                mix_labels.append("[bg]")
            for s_i, (_, t0, _) in enumerate(scene_timings[1:], start=1):
                if sfx_style == "minimal_pop" and s_i % 2 == 0:
                    continue
                ms = int(t0 * 1000)
                if sfx_style == "whoosh_heavy":
                    src_a = "3:a"
                elif sfx_style == "minimal_pop":
                    src_a = "2:a"
                else:
                    src_a = "2:a" if s_i % 2 == 1 else "3:a"
                a_filters.append(f"[{src_a}]adelay={ms}|{ms},volume=0.45[sfx{s_i}]")
                mix_labels.append(f"[sfx{s_i}]")
            a_filters.append(f"{''.join(mix_labels)}amix=inputs={len(mix_labels)}:duration=first:normalize=0[aout]")
            cmd.extend(["-filter_complex", ";".join(a_filters), "-map", "0:v", "-map", "[aout]"])
        else:
            cmd.extend(["-i", str(full_voice), "-af", "acompressor=threshold=-18dB:ratio=3:attack=5:release=50,equalizer=f=120:width_type=h:width=80:g=3", "-map", "0:v", "-map", "1:a"])
    else:
        cmd.extend(["-f", "lavfi", "-i", "anullsrc=channel_layout=stereo:sample_rate=44100", "-map", "0:v", "-map", "1:a"])

    cmd.extend([
        "-c:v", "copy",
        "-c:a", "aac", "-b:a", "160k",
        "-movflags", "+faststart",
        "-shortest",
        str(out_mp4),
    ])

    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=45)
    if proc.returncode == 0 and out_mp4.exists():
        return out_mp4
    return None
