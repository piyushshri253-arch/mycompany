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

from src.config import OUTPUT_DIR

VOICE_BY_LANG = {
    "hindi": "hi-IN-MadhurNeural",
    "hinglish": "en-IN-PrabhatNeural",
    "english": "en-US-AndrewNeural",
}

DESIGN_THEMES: dict[str, dict[str, Any]] = {
    "cyber_neon": {
        "layout": "glass_bottom",
        "card_bg": (12, 19, 36, 228),
        "accent": (34, 211, 238),
        "text_main": (255, 255, 255),
        "text_sub": (186, 230, 253),
        "cap_bg": (10, 15, 30, 220),
        "cap_fg": (34, 211, 238),
    },
    "editorial_gold": {
        "layout": "top_banner",
        "card_bg": (20, 20, 24, 230),
        "accent": (250, 204, 21),
        "text_main": (255, 255, 255),
        "text_sub": (229, 231, 235),
        "cap_bg": (15, 15, 18, 230),
        "cap_fg": (250, 204, 21),
    },
    "terminal_emerald": {
        "layout": "terminal",
        "card_bg": (9, 22, 18, 232),
        "accent": (52, 211, 153),
        "text_main": (236, 253, 245),
        "text_sub": (167, 243, 208),
        "cap_bg": (6, 18, 14, 225),
        "cap_fg": (52, 211, 153),
    },
    "minimal_light": {
        "layout": "light_card",
        "card_bg": (248, 250, 252, 242),
        "accent": (99, 102, 241),
        "text_main": (15, 23, 42),
        "text_sub": (71, 85, 105),
        "cap_bg": (15, 23, 42, 230),
        "cap_fg": (255, 255, 255),
    },
    "sunset_founder": {
        "layout": "toast",
        "card_bg": (34, 15, 28, 228),
        "accent": (251, 113, 133),
        "text_main": (255, 241, 242),
        "text_sub": (253, 164, 175),
        "cap_bg": (28, 12, 24, 225),
        "cap_fg": (253, 186, 116),
    },
    "royal_saas": {
        "layout": "split_card",
        "card_bg": (22, 14, 46, 232),
        "accent": (168, 85, 247),
        "text_main": (255, 255, 255),
        "text_sub": (216, 180, 254),
        "cap_bg": (17, 10, 36, 225),
        "cap_fg": (232, 121, 249),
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


def _generate_scene_audio(spoken_text: str, out_mp3: Path, language: str = "hinglish") -> float:
    """Generate neural TTS audio for a single scene and return exact duration in seconds."""
    text = (spoken_text or "").strip()
    if not text:
        return 0.0
    try:
        import edge_tts

        voice_name = VOICE_BY_LANG.get(language.lower(), "en-IN-PrabhatNeural")

        async def _save() -> None:
            comm = edge_tts.Communicate(text, voice=voice_name, rate="+10%")
            await comm.save(str(out_mp3))

        asyncio.run(_save())
        if out_mp3.exists() and out_mp3.stat().st_size > 500:
            return _probe_duration(out_mp3, default=4.5)
    except Exception:
        pass
    return 0.0


def _pick_broll_clip(query: str, scene_idx: int, reel_id: int, used_clips: set[Path]) -> Path | None:
    """Pick or dynamically fetch a distinct 1080x1920 B-roll clip matching the scene query."""
    broll_dir = OUTPUT_DIR / "broll"
    broll_dir.mkdir(parents=True, exist_ok=True)
    ffmpeg = _find_bin("ffmpeg")
    ytdlp = _find_bin("yt-dlp")

    slug = re.sub(r"[^a-z0-9]+", "_", (query or "business_app").lower()).strip("_")[:36]
    cached = broll_dir / f"q_{slug}.mp4"
    if cached.exists() and cached.stat().st_size > 200_000 and cached not in used_clips:
        used_clips.add(cached)
        return cached

    # Rotate across existing vertical B-roll clips first if >= 3 exist (avoids slow yt-dlp cloud hangs)
    pool = sorted(
        p for p in broll_dir.glob("*.mp4")
        if not p.name.startswith("_") and p.name != "tech_broll.mp4" and p.stat().st_size > 200_000
    )
    if len(pool) >= 3:
        unused = [p for p in pool if p not in used_clips]
        candidates = unused if unused else pool
        chosen = candidates[(reel_id + scene_idx) % len(candidates)]
        used_clips.add(chosen)
        return chosen

    # Try fast yt-dlp B-roll fetch only if local B-roll pool has < 3 clips
    if ytdlp and ffmpeg and query and not cached.exists() and scene_idx == 0:
        raw = broll_dir / f"_raw_{slug}.mp4"
        try:
            subprocess.run(
                [
                    ytdlp, "-f", "mp4[height<=720]/best[height<=720]",
                    "--match-filter", "duration <= 240",
                    "-o", str(raw),
                    f"ytsearch1:{query} no copyright b roll",
                ],
                capture_output=True, text=True, timeout=12,
            )
            if raw.exists() and raw.stat().st_size > 100_000:
                subprocess.run(
                    [
                        ffmpeg, "-y", "-i", str(raw), "-t", "15",
                        "-vf", "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,eq=brightness=-0.06:contrast=1.08",
                        "-c:v", "libx264", "-preset", "ultrafast", "-an", str(cached),
                    ],
                    capture_output=True, text=True, timeout=22,
                )
                raw.unlink(missing_ok=True)
                if cached.exists() and cached.stat().st_size > 200_000:
                    used_clips.add(cached)
                    return cached
        except Exception:
            raw.unlink(missing_ok=True)

    # Rotate across all existing vertical B-roll clips so no two scenes/reels repeat sequentially
    pool = sorted(
        p for p in broll_dir.glob("*.mp4")
        if not p.name.startswith("_") and p.name != "tech_broll.mp4" and p.stat().st_size > 200_000
    )
    if not pool:
        return None
    unused = [p for p in pool if p not in used_clips]
    candidates = unused if unused else pool
    chosen = candidates[(reel_id + scene_idx) % len(candidates)]
    used_clips.add(chosen)
    return chosen


def _render_scene_overlay(
    theme: dict[str, Any],
    scene: dict[str, Any],
    caption_chunk: str,
    progress_ratio: float,
    out_png: Path,
    scene_idx: int = 0,
) -> None:
    """Render Faceless Shorts style overlay: sleek 3D tilted scene card + large outlined 3-word captions."""
    from src.agents.media_generator import _perspective_coeffs

    img = Image.new("RGBA", (1080, 1920), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    f_badge = _load_font(26, bold=True)
    f_title = _load_font(44, bold=True)
    f_metric = _load_font(36, bold=True)
    f_cap = _load_font(66, bold=True)

    # Sleek top progress bar
    draw.rectangle([50, 95, 1030, 104], fill=(255, 255, 255, 55))
    fill_w = int(50 + (980 * max(0.05, min(1.0, progress_ratio))))
    draw.rectangle([50, 95, fill_w, 104], fill=(*theme["accent"], 250))

    # Build a crisp flat card (820x340) and warp it in 3D perspective (alternating tilt per scene!)
    badge = (scene.get("card_badge") or "KEY INSIGHT").upper()[:22]
    title = (scene.get("card_title") or scene.get("on_screen_text") or "Custom Web App")[:42]
    metric = (scene.get("card_metric") or "")[:30]

    cw, ch = 840, 330
    card = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    cd = ImageDraw.Draw(card)
    cd.rounded_rectangle([0, 0, cw - 1, ch - 1], radius=30, fill=theme["card_bg"], outline=(*theme["accent"], 245), width=5)
    cd.rounded_rectangle([28, 26, 340, 74], radius=14, fill=(*theme["accent"], 245))
    badge_fg = (12, 16, 28) if theme["accent"] != (99, 102, 241) else (255, 255, 255)
    cd.text((48, 34), badge, fill=badge_fg, font=f_badge)

    ty = 96
    for line in textwrap.wrap(title, width=26)[:2]:
        cd.text((32, ty), line, fill=theme["text_main"], font=f_title)
        ty += 56
    if metric:
        cd.text((32, ty + 16), metric, fill=theme["accent"], font=f_metric)

    # Diagonal glass specular shine on card (alpha_composite so card body is preserved)
    shine = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    ImageDraw.Draw(shine).polygon([(0, 0), (260, 0), (110, ch), (0, ch)], fill=(255, 255, 255, 20))
    card = Image.alpha_composite(card, shine)

    src_quad = [(0.0, 0.0), (float(cw), 0.0), (float(cw), float(ch)), (0.0, float(ch))]
    dst_quad = (
        [(110.0, 220.0), (965.0, 185.0), (975.0, 540.0), (100.0, 515.0)]
        if scene_idx % 2 == 0
        else [(115.0, 185.0), (970.0, 220.0), (980.0, 515.0), (105.0, 540.0)]
    )
    coeffs = _perspective_coeffs(src_quad, dst_quad)
    warped = card.transform((1080, 1920), Image.Transform.PERSPECTIVE, coeffs, resample=Image.Resampling.BICUBIC)
    img = Image.alpha_composite(img, warped)
    draw = ImageDraw.Draw(img)

    # Large 3-word kinetic Hormozi/Faceless Shorts captions with thick black outline + accent highlight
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

    # Select distinct theme per reel (from script or rotating by reel_id)
    theme_names = list(DESIGN_THEMES.keys())
    requested_theme = script.get("visual_theme", "")
    theme_key = requested_theme if requested_theme in DESIGN_THEMES else theme_names[reel_id % len(theme_names)]
    theme = DESIGN_THEMES[theme_key]

    # 1. Generate per-scene TTS audio so visuals & captions sync 100% with spoken words
    scene_timings: list[tuple[dict[str, Any], float, float]] = []
    voice_parts: list[Path] = []
    cursor_t = 0.0
    for idx, scene in enumerate(scenes):
        s_mp3 = work_dir / f"voice_{idx:02d}.mp3"
        dur = _generate_scene_audio(scene.get("spoken", ""), s_mp3, language=lang)
        if dur <= 0.0:
            dur = 4.2
        else:
            voice_parts.append(s_mp3)
        scene_timings.append((scene, cursor_t, cursor_t + dur))
        cursor_t += dur

    total_dur = max(cursor_t, 6.0)
    full_voice = work_dir / "voice_full.mp3"
    if voice_parts:
        v_list = work_dir / "voice_list.txt"
        v_list.write_text("\n".join(f"file '{p.as_posix()}'" for p in voice_parts), encoding="utf-8")
        subprocess.run(
            [ffmpeg, "-y", "-f", "concat", "-safe", "0", "-i", str(v_list), "-c", "copy", str(full_voice)],
            capture_output=True, text=True, timeout=20,
        )

    # 2. Cut a DIFFERENT B-roll clip per scene (instant -c copy when already 1080x1920!)
    used_clips: set[Path] = set()
    broll_segments: list[Path] = []
    for idx, (scene, t0, t1) in enumerate(scene_timings):
        seg_dur = max(0.8, t1 - t0)
        clip_src = _pick_broll_clip(scene.get("broll_query") or scene.get("visual", ""), idx, reel_id, used_clips)
        seg_out = work_dir / f"seg_{idx:02d}.mp4"
        if clip_src and clip_src.exists():
            src_dur = _probe_duration(clip_src, default=12.0)
            max_offset = max(0.0, src_dur - seg_dur - 0.5)
            offset = ((reel_id * 2.3 + idx * 3.1) % max_offset) if max_offset > 1.0 else 0.0
            # Fast stream-copy cut (near 0 CPU!) — fall back to ultrafast re-encode only if needed
            r_cp = subprocess.run(
                [ffmpeg, "-y", "-ss", f"{offset:.2f}", "-i", str(clip_src), "-t", f"{seg_dur:.2f}", "-c", "copy", "-an", str(seg_out)],
                capture_output=True, text=True, timeout=15,
            )
            if r_cp.returncode != 0 or not seg_out.exists() or seg_out.stat().st_size < 10_000:
                subprocess.run(
                    [
                        ffmpeg, "-y", "-ss", f"{offset:.2f}", "-stream_loop", "-1", "-i", str(clip_src),
                        "-t", f"{seg_dur:.2f}", "-r", "30",
                        "-vf", "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920",
                        "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", "-an", str(seg_out),
                    ],
                    capture_output=True, text=True, timeout=30,
                )
        else:
            c_rgb = theme["card_bg"][:3]
            hex_col = f"0x{c_rgb[0]:02x}{c_rgb[1]:02x}{c_rgb[2]:02x}"
            subprocess.run(
                [
                    ffmpeg, "-y", "-f", "lavfi", "-i", f"color=c={hex_col}:s=1080x1920:r=30",
                    "-t", f"{seg_dur:.2f}", "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", str(seg_out),
                ],
                capture_output=True, text=True, timeout=15,
            )
        if seg_out.exists():
            broll_segments.append(seg_out)

    if not broll_segments:
        return None

    base_broll = work_dir / "base_broll.mp4"
    b_list = work_dir / "broll_list.txt"
    b_list.write_text("\n".join(f"file '{p.as_posix()}'" for p in broll_segments), encoding="utf-8")
    subprocess.run(
        [ffmpeg, "-y", "-f", "concat", "-safe", "0", "-i", str(b_list), "-c", "copy", str(base_broll)],
        capture_output=True, text=True, timeout=20,
    )
    if not base_broll.exists():
        return None

    # 3. Render phrase-synced overlays (1 per scene on Render Free 0.1vCPU for 5x speed, 2 per scene locally)
    import os as _os
    is_cloud_free = bool(_os.getenv("RENDER"))
    overlay_items: list[tuple[Path, float, float]] = []
    ov_idx = 0
    for s_idx, (scene, t0, t1) in enumerate(scene_timings):
        words = [w for w in (scene.get("spoken") or "").split() if w.strip()]
        if not words:
            words = [scene.get("on_screen_text") or "Custom Web App"]
        if is_cloud_free or len(words) <= 4:
            chunks = [" ".join(words)]
        else:
            mid = max(1, len(words) // 2)
            chunks = [" ".join(words[:mid]), " ".join(words[mid:])]
        chunk_dur = (t1 - t0) / max(1, len(chunks))
        for c_i, chunk_text in enumerate(chunks):
            c0 = t0 + c_i * chunk_dur
            c1 = t0 + (c_i + 1) * chunk_dur
            ov_path = work_dir / f"ov_{ov_idx:03d}.png"
            _render_scene_overlay(theme, scene, chunk_text, c1 / total_dur, ov_path, scene_idx=s_idx)
            overlay_items.append((ov_path, c0, c1))
            ov_idx += 1

    # 4. Composite all synced overlays + voiceover onto multi-clip base_broll (720x1280 on cloud = 3x faster)
    cmd = [ffmpeg, "-y", "-i", str(base_broll)]
    for ov_path, _, _ in overlay_items:
        cmd.extend(["-i", str(ov_path)])

    audio_idx = 1 + len(overlay_items)
    if full_voice.exists() and full_voice.stat().st_size > 500:
        cmd.extend(["-i", str(full_voice)])
    else:
        cmd.extend(["-f", "lavfi", "-i", "anullsrc=channel_layout=stereo:sample_rate=44100"])

    filter_parts: list[str] = []
    if is_cloud_free:
        filter_parts.append("[0:v]scale=720:1280[base0]")
        prev_label = "base0"
    else:
        prev_label = "0:v"
    for idx, (_, c0, c1) in enumerate(overlay_items):
        in_idx = idx + 1
        in_tag = f"{in_idx}:v"
        if is_cloud_free:
            filter_parts.append(f"[{in_idx}:v]scale=720:1280[ov{idx}]")
            in_tag = f"ov{idx}"
        out_label = "vout" if idx == len(overlay_items) - 1 else f"v{idx}"
        filter_parts.append(f"[{prev_label}][{in_tag}]overlay=0:0:enable='between(t,{c0:.2f},{c1:.2f})'[{out_label}]")
        prev_label = out_label

    cmd.extend([
        "-filter_complex", ";".join(filter_parts),
        "-map", "[vout]",
        "-map", f"{audio_idx}:a",
        "-threads", "2",
        "-c:v", "libx264", "-preset", "ultrafast", "-crf", "28", "-maxrate", "1600k", "-bufsize", "3200k",
        "-movflags", "+faststart",
        "-c:a", "aac", "-b:a", "128k",
        "-t", f"{total_dur:.2f}",
        str(out_mp4),
    ])

    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
    if proc.returncode == 0 and out_mp4.exists():
        return out_mp4
    return None
