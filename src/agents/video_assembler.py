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
    "english": "en-US-AndrewMultilingualNeural",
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
    "energetic_creator": ("+14%", "+4Hz"),
    "deep_authority": ("+6%", "-2Hz"),
    "fast_explainer": ("+18%", "+5Hz"),
}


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


def _ensure_sfx_files(ffmpeg: str) -> tuple[Path | None, Path | None]:
    """Generate crisp cached studio transition SFX (pop chime + whoosh) via ffmpeg."""
    sfx_dir = OUTPUT_DIR / "sfx"
    sfx_dir.mkdir(parents=True, exist_ok=True)
    pop_wav = sfx_dir / "pop.wav"
    whoosh_wav = sfx_dir / "whoosh.wav"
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
    return (pop_wav if pop_wav.exists() else None), (whoosh_wav if whoosh_wav.exists() else None)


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


def _render_scene_overlay(
    theme: dict[str, Any],
    scene: dict[str, Any],
    caption_chunk: str,
    progress_ratio: float,
    out_png: Path,
    scene_idx: int = 0,
) -> None:
    """Render Nafay-3D inspired Faceless Shorts overlay across 5 distinct visual styles + 3-word captions."""
    from src.agents.media_generator import _perspective_coeffs

    img = Image.new("RGBA", (1080, 1920), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    f_badge = _load_font(25, bold=True)
    f_title = _load_font(44, bold=True)
    f_metric = _load_font(34, bold=True)
    f_cap = _load_font(66, bold=True)

    # Top progress bar
    draw.rectangle([50, 95, 1030, 104], fill=(255, 255, 255, 55))
    fill_w = int(50 + (980 * max(0.05, min(1.0, progress_ratio))))
    draw.rectangle([50, 95, fill_w, 104], fill=(*theme["accent"], 250))

    badge = (scene.get("card_badge") or "KEY INSIGHT").upper()[:22]
    title = (scene.get("card_title") or scene.get("on_screen_text") or "Custom Web App")[:40]
    metric = (scene.get("card_metric") or "")[:30]
    style_name = theme.get("style", "deep_dive_3d")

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

    # Select distinct theme per reel (from script or rotating by reel_id)
    theme_names = list(DESIGN_THEMES.keys())
    requested_theme = script.get("visual_theme", "")
    theme_key = requested_theme if requested_theme in DESIGN_THEMES else theme_names[reel_id % len(theme_names)]
    theme = DESIGN_THEMES[theme_key]

    # 1. Generate per-scene TTS audio in parallel so voice generation finishes in ~2-3s
    from concurrent.futures import ThreadPoolExecutor

    voice_effect = script.get("voice_effect", "energetic_creator")
    video_effect = script.get("video_effect", "dynamic_pan_zoom")
    sfx_style = script.get("sfx_style", "pop_whoosh_every_cut")

    def _gen_one(idx_sc: tuple[int, dict[str, Any]]) -> tuple[int, dict[str, Any], Path, float]:
        idx, sc = idx_sc
        s_mp3 = work_dir / f"voice_{idx:02d}.mp3"
        d = _generate_scene_audio(sc.get("spoken", ""), s_mp3, language=lang, voice_effect=voice_effect)
        return idx, sc, s_mp3, d

    with ThreadPoolExecutor(max_workers=4) as pool:
        audio_results = list(pool.map(_gen_one, enumerate(scenes)))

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
    if voice_parts:
        v_list = work_dir / "voice_list.txt"
        v_list.write_text("\n".join(f"file '{p.as_posix()}'" for p in voice_parts), encoding="utf-8")
        subprocess.run(
            [ffmpeg, "-y", "-f", "concat", "-safe", "0", "-i", str(v_list), "-c", "copy", str(full_voice)],
            capture_output=True, text=True, timeout=20,
        )

    # 2. Cut + overlay EACH scene individually (~65MB peak RAM on Render Free) then concat with -c copy
    import os as _os
    is_cloud_free = bool(_os.getenv("RENDER"))
    target_w, target_h = (540, 960) if is_cloud_free else (1080, 1920)
    used_clips: set[Path] = set()
    final_segments: list[Path] = []

    for idx, (scene, t0, t1) in enumerate(scene_timings):
        seg_dur = max(0.8, t1 - t0)
        clip_src = _pick_broll_clip(scene.get("broll_query") or scene.get("visual", ""), idx, reel_id, used_clips)
        ov_path = work_dir / f"ov_{idx:03d}.png"
        caption_txt = scene.get("spoken") or scene.get("on_screen_text") or "Custom Web App"
        _render_scene_overlay(theme, scene, caption_txt, t1 / total_dur, ov_path, scene_idx=idx)
        if is_cloud_free:
            im_ov = Image.open(ov_path).resize((target_w, target_h), Image.Resampling.BILINEAR)
            im_ov.save(ov_path)

        seg_out = work_dir / f"seg_{idx:02d}.mp4"
        src_dur = _probe_duration(clip_src, default=12.0) if clip_src else 12.0
        max_offset = max(0.0, src_dur - seg_dur - 0.5)
        offset = ((reel_id * 2.3 + idx * 3.1) % max_offset) if max_offset > 1.0 else 0.0

        # Apply modeled viral video effect (dynamic pan, punch zoom, or smooth blueprint glide)
        if is_cloud_free:
            filter_seg = "[0:v][1:v]overlay=0:0[v]"
        elif video_effect == "punch_zoom_shake":
            filter_seg = f"[0:v]scale=1180:2100:force_original_aspect_ratio=increase,crop={target_w}:{target_h}:x='(iw-{target_w})/2+32*sin(t*2.6)':y='(ih-{target_h})/2+22*cos(t*2.2)'[b];[b][1:v]overlay=0:0[v]"
        elif video_effect == "smooth_blueprint_glide":
            filter_seg = f"[0:v]scale=1140:2020:force_original_aspect_ratio=increase,crop={target_w}:{target_h}:x='(iw-{target_w})/2+18*sin(t*0.7)':y='(ih-{target_h})/2+10*cos(t*0.7)'[b];[b][1:v]overlay=0:0[v]"
        else:
            filter_seg = f"[0:v]scale=1160:2060:force_original_aspect_ratio=increase,crop={target_w}:{target_h}:x='(iw-{target_w})/2+24*sin(t*1.2)':y='(ih-{target_h})/2+16*cos(t*1.2)'[b];[b][1:v]overlay=0:0[v]"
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

    # 3. Mix studio broadcast-EQ voiceover + transition SFX (pop + whoosh) on scene cuts
    pop_wav, whoosh_wav = _ensure_sfx_files(ffmpeg)
    b_list = work_dir / "broll_list.txt"
    b_list.write_text("\n".join(f"file '{p.as_posix()}'" for p in final_segments), encoding="utf-8")

    cmd = [ffmpeg, "-y", "-f", "concat", "-safe", "0", "-i", str(b_list)]
    if full_voice.exists() and full_voice.stat().st_size > 500:
        if whoosh_wav and pop_wav and len(scene_timings) > 1:
            cmd.extend(["-i", str(full_voice), "-i", str(pop_wav), "-i", str(whoosh_wav)])
            # Boost & compress voice + place subtle transition pop/whoosh at scene starts
            a_filters = [
                "[1:a]acompressor=threshold=-18dB:ratio=3:attack=5:release=50,equalizer=f=120:width_type=h:width=80:g=3,equalizer=f=4500:width_type=h:width=1000:g=2[voice]"
            ]
            mix_labels = ["[voice]"]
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
