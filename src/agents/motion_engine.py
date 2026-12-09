"""Python + OpenCV + FFmpeg Cinematic Motion Engine (zero paid API dependency)."""

from __future__ import annotations

import math
from pathlib import Path
import subprocess
import textwrap
from typing import Any

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from src.config import OUTPUT_DIR


def _ease_out_cubic(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return 1.0 - (1.0 - t) ** 3


def _ease_in_out(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return 3 * t * t - 2 * t * t * t


_FONT_CACHE: dict[tuple[str, int], ImageFont.FreeTypeFont | ImageFont.ImageFont] = {}


def _load_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    key = ("bold" if bold else "reg", size)
    if key in _FONT_CACHE:
        return _FONT_CACHE[key]
    candidates = (
        ["C:/Windows/Fonts/segoeuib.ttf", "C:/Windows/Fonts/arialbd.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"]
        if bold
        else ["C:/Windows/Fonts/segoeui.ttf", "C:/Windows/Fonts/arial.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"]
    )
    for p in candidates:
        if Path(p).exists():
            font = ImageFont.truetype(p, size)
            _FONT_CACHE[key] = font
            return font
    return ImageFont.load_default()


def _load_mono_font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    key = ("mono", size)
    if key in _FONT_CACHE:
        return _FONT_CACHE[key]
    for p in ("C:/Windows/Fonts/consolab.ttf", "C:/Windows/Fonts/lucon.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf"):
        if Path(p).exists():
            font = ImageFont.truetype(p, size)
            _FONT_CACHE[key] = font
            return font
    return _load_font(size, bold=True)


def _make_vignette_mask(w: int, h: int, strength: float = 0.30) -> np.ndarray:
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    nx = (xx - w * 0.5) / (w * 0.5)
    ny = (yy - h * 0.5) / (h * 0.5)
    dist = np.clip(np.sqrt(nx * nx + ny * ny), 0.0, 1.414)
    mask = 1.0 - strength * (dist ** 1.8)
    return np.clip(mask, 0.35, 1.0)[:, :, None]


def _procedural_aurora_frame(w: int, h: int, t: float, bg1: tuple[int, int, int], bg2: tuple[int, int, int], accent: tuple[int, int, int]) -> np.ndarray:
    """Render a smooth animated dark gradient + drifting bokeh orbs (fallback when no B-roll exists)."""
    base = np.zeros((h, w, 3), dtype=np.float32)
    y_grad = np.linspace(0.0, 1.0, h, dtype=np.float32)[:, None, None]
    c1 = np.array(bg1, dtype=np.float32)[None, None, :]
    c2 = np.array(bg2, dtype=np.float32)[None, None, :]
    base[:] = c1 * (1.0 - y_grad) + c2 * y_grad

    # Animated glowing orbs
    overlay = np.zeros((h, w, 3), dtype=np.uint8)
    cx1 = int(w * (0.3 + 0.25 * math.sin(t * 1.4)))
    cy1 = int(h * (0.28 + 0.12 * math.cos(t * 1.1)))
    cx2 = int(w * (0.7 - 0.22 * math.cos(t * 1.2)))
    cy2 = int(h * (0.68 + 0.14 * math.sin(t * 0.9)))
    cv2.circle(overlay, (cx1, cy1), int(w * 0.38), accent, -1)
    cv2.circle(overlay, (cx2, cy2), int(w * 0.34), bg2, -1)
    overlay = cv2.GaussianBlur(overlay, (0, 0), sigmaX=max(25, w // 12))
    out = np.clip(base + overlay.astype(np.float32) * 0.38, 0, 255).astype(np.uint8)
    return out


def _apply_camera_motion(frame_rgb: np.ndarray, target_w: int, target_h: int, progress: float, motion: str) -> np.ndarray:
    """Apply smooth sub-pixel camera zoom, pan, or whip-zoom via OpenCV warpAffine."""
    sh, sw = frame_rgb.shape[:2]
    p = _ease_in_out(progress)
    if motion == "push_in":
        zoom = 1.02 + 0.14 * p
        dx, dy = 0.0, -0.02 * p
    elif motion == "pull_back":
        zoom = 1.16 - 0.14 * p
        dx, dy = 0.0, 0.02 * p
    elif motion == "pan_left":
        zoom = 1.14
        dx, dy = 0.06 * (1.0 - 2.0 * p), 0.0
    elif motion == "pan_right":
        zoom = 1.14
        dx, dy = -0.06 * (1.0 - 2.0 * p), 0.0
    elif motion == "whip_zoom":
        fast = _ease_out_cubic(min(1.0, progress / 0.32))
        zoom = 1.24 - 0.14 * fast + 0.04 * p
        dx, dy = 0.02 * math.sin(progress * 6.0), 0.0
    else:  # parallax_drift
        zoom = 1.10 + 0.06 * p
        dx, dy = 0.03 * math.sin(progress * math.pi), -0.025 * p

    base_scale = max(target_w / sw, target_h / sh) * zoom
    tx = (target_w * 0.5) - (sw * 0.5 + dx * sw) * base_scale
    ty = (target_h * 0.5) - (sh * 0.5 + dy * sh) * base_scale
    mat = np.array([[base_scale, 0.0, tx], [0.0, base_scale, ty]], dtype=np.float32)
    return cv2.warpAffine(frame_rgb, mat, (target_w, target_h), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT_101)


def _draw_kinetic_subtitles(
    draw: ImageDraw.ImageDraw,
    w: int,
    h: int,
    spoken: str,
    progress: float,
    highlight_rgb: tuple[int, int, int],
    mode: str,
) -> None:
    """Render animated word-by-word highlighted subtitles with dynamic placement."""
    words = [wd for wd in (spoken or "").split() if wd.strip()]
    if not words:
        return

    # Show a rolling 3-4 word window around the active spoken word
    active_idx = min(len(words) - 1, int(progress * len(words)))
    win_start = (active_idx // 3) * 3
    chunk = words[win_start : win_start + 3]
    local_active = active_idx - win_start

    f_sub = _load_font(max(30, int(w * 0.052)), bold=True)
    if mode == "center_kinetic":
        base_y = int(h * 0.62)
    elif mode == "upper_lower_split":
        base_y = int(h * 0.72)
    else:
        base_y = int(h * 0.77)

    # Measure total line width
    space_w = int(w * 0.018)
    widths = []
    for wd in chunk:
        bb = draw.textbbox((0, 0), wd.upper(), font=f_sub, stroke_width=5)
        widths.append(bb[2] - bb[0])
    total_w = sum(widths) + space_w * max(0, len(chunk) - 1)
    if total_w > int(w * 0.88):
        f_sub = _load_font(max(24, int(w * 0.042)), bold=True)
        widths = [draw.textbbox((0, 0), wd.upper(), font=f_sub, stroke_width=4)[2] for wd in chunk]
        total_w = sum(widths) + space_w * max(0, len(chunk) - 1)

    cx = (w - total_w) // 2
    for idx, wd in enumerate(chunk):
        txt = wd.upper()
        is_active = idx == local_active
        fill_col = (*highlight_rgb, 255) if is_active else (255, 255, 255, 245)
        y_off = -6 if is_active else 0
        if is_active:
            pad_x, pad_y = int(w * 0.014), int(h * 0.006)
            draw.rounded_rectangle(
                [cx - pad_x, base_y + y_off - pad_y, cx + widths[idx] + pad_x, base_y + y_off + int(w * 0.058) + pad_y],
                radius=12,
                fill=(10, 14, 24, 210),
            )
        draw.text((cx, base_y + y_off), txt, fill=fill_col, font=f_sub, stroke_width=5, stroke_fill=(6, 8, 14))
        cx += widths[idx] + space_w


def _draw_scene_composition(
    frame_rgb: np.ndarray,
    scene: dict[str, Any],
    plan: dict[str, Any],
    blueprint: dict[str, Any],
    progress: float,
    scene_idx: int,
    total_scenes: int,
) -> np.ndarray:
    """Composite dynamic, non-repetitive motion graphics onto the moving background frame."""
    h, w = frame_rgb.shape[:2]
    comp = plan["composition"]
    accent = tuple(blueprint["accent"])
    accent_alt = tuple(blueprint["accent_alt"])
    text_col = tuple(blueprint["text_color"])
    highlight_col = tuple(blueprint["subtitle_highlight"])

    # Dim background slightly where overlays sit so typography pops without boxy cards
    canvas = Image.fromarray(frame_rgb).convert("RGBA")
    overlay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)

    f_badge = _load_mono_font(max(14, int(w * 0.022)))
    f_head = _load_font(max(28, int(w * 0.050)), bold=True)
    f_mid = _load_font(max(20, int(w * 0.032)), bold=True)
    f_code = _load_mono_font(max(15, int(w * 0.024)))

    badge = (scene.get("card_badge") or blueprint["label"]).upper()[:22]
    headline = (scene.get("on_screen_text") or scene.get("card_title") or "LIVE BUILD")[:42]
    metric = (scene.get("card_metric") or "")[:30]

    # Smooth slide-in offset for scene intro
    slide_in = int((1.0 - _ease_out_cubic(min(1.0, progress / 0.25))) * w * 0.08)

    if comp == "animated_terminal_typing":
        # Floating translucent dark glass terminal with live character-by-character typing
        tx0, ty0, tx1, ty1 = int(w * 0.07), int(h * 0.23), int(w * 0.93), int(h * 0.55)
        draw.rounded_rectangle([tx0, ty0, tx1, ty1], radius=22, fill=(10, 14, 24, 218), outline=(*accent, 210), width=3)
        draw.rounded_rectangle([tx0, ty0, tx1, ty0 + int(h * 0.042)], radius=22, fill=(20, 26, 42, 235))
        for di, dcol in enumerate(((239, 68, 68), (245, 158, 11), (34, 197, 94))):
            r = max(5, int(w * 0.008))
            cx_d = tx0 + int(w * 0.04) + di * int(w * 0.03)
            cy_d = ty0 + int(h * 0.021)
            draw.ellipse([cx_d - r, cy_d - r, cx_d + r, cy_d + r], fill=(*dcol, 255))
        draw.text((tx0 + int(w * 0.14), ty0 + int(h * 0.011)), f"~/pipeline • {badge.lower()}", fill=(148, 163, 184, 240), font=f_badge)

        lines = scene.get("code_lines") or [
            "$ python extract_pdf.py --fast",
            "parsed = ai.extract(pdf_bytes)",
            "db.insert('records', parsed)  # 0.8s",
            "STATUS: 200 OK -> LIVE IN DB",
        ]
        full_chars = sum(len(ln) for ln in lines)
        typed_budget = int(_ease_in_out(min(1.0, progress / 0.82)) * full_chars)
        cy_code = ty0 + int(h * 0.068)
        rem = typed_budget
        for li, ln in enumerate(lines[:4]):
            show_n = min(len(ln), max(0, rem))
            rem -= len(ln)
            snippet = ln[:show_n]
            if show_n < len(ln) and rem <= 0 and int(progress * 10) % 2 == 0:
                snippet += "_"
            col = (*accent_alt, 255) if li == len(lines[:4]) - 1 else (226, 232, 240, 255)
            draw.text((tx0 + int(w * 0.045), cy_code), snippet, fill=col, font=f_code)
            cy_code += int(h * 0.048)

        # Animated bottom progress bar inside terminal
        bar_x0, bar_x1 = tx0 + int(w * 0.045), tx1 - int(w * 0.045)
        bar_y = ty1 - int(h * 0.038)
        draw.rounded_rectangle([bar_x0, bar_y, bar_x1, bar_y + int(h * 0.012)], radius=6, fill=(30, 41, 59, 255))
        fill_w = max(8, int((bar_x1 - bar_x0) * _ease_out_cubic(progress)))
        draw.rounded_rectangle([bar_x0, bar_y, bar_x0 + fill_w, bar_y + int(h * 0.012)], radius=6, fill=(*accent, 255))

    elif comp == "data_flow_particles":
        # Animated 3-node data flow pipeline with moving glowing packets
        ny = int(h * 0.39)
        nodes = [
            (int(w * 0.20), "INPUT"),
            (int(w * 0.50), "ENGINE"),
            (int(w * 0.80), "OUTPUT"),
        ]
        # Connecting track lines
        draw.line([(nodes[0][0], ny), (nodes[2][0], ny)], fill=(*accent, 110), width=max(4, int(w * 0.005)))
        # Moving glowing packets along the track
        for p_i in range(4):
            phase = (progress * 1.8 + p_i * 0.25) % 1.0
            px = int(nodes[0][0] + (nodes[2][0] - nodes[0][0]) * phase)
            pr = max(8, int(w * 0.014))
            draw.ellipse([px - pr * 2, ny - pr * 2, px + pr * 2, ny + pr * 2], fill=(*accent_alt, 90))
            draw.ellipse([px - pr, ny - pr, px + pr, ny + pr], fill=(255, 255, 255, 255))

        nr = max(36, int(w * 0.068))
        for ni, (nx, lbl) in enumerate(nodes):
            pulse = int(6 * math.sin(progress * 8.0 + ni))
            draw.ellipse([nx - nr - pulse, ny - nr - pulse, nx + nr + pulse, ny + nr + pulse], fill=(*accent, 55))
            draw.ellipse([nx - nr, ny - nr, nx + nr, ny + nr], fill=(12, 18, 34, 235), outline=(*accent, 255), width=3)
            bb = draw.textbbox((0, 0), lbl, font=f_badge)
            draw.text((nx - (bb[2] - bb[0]) // 2, ny - (bb[3] - bb[1]) // 2), lbl, fill=(*text_col, 255), font=f_badge)

        if headline:
            bb_h = draw.textbbox((0, 0), headline, font=f_head)
            draw.text(((w - (bb_h[2] - bb_h[0])) // 2, int(h * 0.22) + slide_in // 2), headline, fill=(*text_col, 255), font=f_head, stroke_width=4, stroke_fill=(6, 8, 14))

    elif comp == "split_before_after_wipe":
        # Animated wipe bar sweeping from BEFORE (problem) to AFTER (solution)
        wipe_x = int(w * (0.15 + 0.72 * _ease_in_out(min(1.0, progress * 1.15))))
        y_top, y_bot = int(h * 0.24), int(h * 0.52)
        before_txt = (scene.get("before_text") or "Manual Copy-Paste")[:26]
        after_txt = (scene.get("after_text") or metric or "1-Second Automated")[:26]

        # Left side (Before - tinted crimson)
        draw.rectangle([0, y_top, wipe_x, y_bot], fill=(65, 16, 22, 175))
        # Right side (After - tinted accent)
        draw.rectangle([wipe_x, y_top, w, y_bot], fill=(12, 42, 48, 175))
        # Glowing vertical wipe laser
        draw.line([(wipe_x, y_top - 15), (wipe_x, y_bot + 15)], fill=(*accent, 255), width=max(5, int(w * 0.007)))

        draw.text((int(w * 0.07), y_top + int(h * 0.03)), "BEFORE", fill=(248, 113, 113, 255), font=f_badge)
        draw.text((int(w * 0.07), y_top + int(h * 0.08)), before_txt, fill=(255, 235, 235, 245), font=f_mid)
        draw.text((int(w * 0.54), y_bot - int(h * 0.14)), "AFTER", fill=(*accent_alt, 255), font=f_badge)
        draw.text((int(w * 0.54), y_bot - int(h * 0.09)), after_txt, fill=(255, 255, 255, 255), font=f_mid)

    elif comp == "hud_telemetry_overlay":
        # Futuristic HUD corner brackets + vertical scanning laser + live counter
        pad = int(w * 0.07)
        top_y, bot_y = int(h * 0.20), int(h * 0.54)
        blen = int(w * 0.08)
        bw = max(3, int(w * 0.005))
        for (cx, cy, sx, sy) in ((pad, top_y, 1, 1), (w - pad, top_y, -1, 1), (pad, bot_y, 1, -1), (w - pad, bot_y, -1, -1)):
            draw.line([(cx, cy), (cx + sx * blen, cy)], fill=(*accent, 240), width=bw)
            draw.line([(cx, cy), (cx, cy + sy * blen)], fill=(*accent, 240), width=bw)
        scan_y = int(top_y + (bot_y - top_y) * ((progress * 1.5) % 1.0))
        draw.line([(pad + 10, scan_y), (w - pad - 10, scan_y)], fill=(*accent_alt, 190), width=3)
        draw.text((pad + int(w * 0.04), top_y + int(h * 0.04)), f"SYS // {badge}", fill=(*accent, 255), font=f_badge)
        hy = top_y + int(h * 0.10)
        for ln in textwrap.wrap(headline, width=18)[:2]:
            draw.text((pad + int(w * 0.04), hy), ln, fill=(*text_col, 255), font=f_head, stroke_width=4, stroke_fill=(6, 8, 14))
            hy += int(h * 0.055)
        if metric:
            draw.text((pad + int(w * 0.04), bot_y - int(h * 0.07)), metric, fill=(*accent_alt, 255), font=f_mid)

    elif comp == "minimal_cinematic_lower_third":
        # Clean documentary lower-third accent line + headline (zero heavy box)
        bar_y = int(h * 0.56)
        line_w = int(w * 0.78 * _ease_out_cubic(min(1.0, progress / 0.35)))
        draw.rectangle([int(w * 0.08), bar_y, int(w * 0.08) + line_w, bar_y + max(4, int(h * 0.004))], fill=(*accent, 255))
        draw.text((int(w * 0.08) + slide_in, bar_y + int(h * 0.018)), badge, fill=(*accent, 255), font=f_badge)
        draw.text((int(w * 0.08) + slide_in, bar_y + int(h * 0.052)), headline, fill=(*text_col, 255), font=f_head, stroke_width=4, stroke_fill=(6, 8, 14))

    else:  # full_bleed_broll_kinetic
        # Floating top pill + bold kinetic headline near upper-mid, letting B-roll motion dominate
        pill_x = int(w * 0.08) + slide_in
        pill_y = int(h * 0.12)
        draw.rounded_rectangle([pill_x, pill_y, pill_x + int(w * 0.42), pill_y + int(h * 0.042)], radius=18, fill=(10, 14, 24, 210), outline=(*accent, 220), width=2)
        draw.text((pill_x + int(w * 0.025), pill_y + int(h * 0.009)), f"0{scene_idx + 1}/0{total_scenes} • {badge}", fill=(*accent, 255), font=f_badge)
        hy = int(h * 0.19)
        for li, ln in enumerate(textwrap.wrap(headline, width=18)[:2]):
            col = (*accent_alt, 255) if li == 1 else (*text_col, 255)
            draw.text((int(w * 0.08) + slide_in, hy), ln, fill=col, font=f_head, stroke_width=5, stroke_fill=(6, 8, 14))
            hy += int(h * 0.058)

    # Dynamic animated word-by-word subtitles
    _draw_kinetic_subtitles(draw, w, h, scene.get("spoken") or headline, progress, highlight_col, plan["text_position"])

    # Top thin timeline progress bar
    prog_total = (scene_idx + progress) / max(1, total_scenes)
    draw.rectangle([0, 0, int(w * prog_total), max(5, int(h * 0.004))], fill=(*accent, 240))

    composed = Image.alpha_composite(canvas, overlay).convert("RGB")
    return np.asarray(composed)


def render_kinetic_scene_mp4(
    ffmpeg: str,
    clip_src: Path | None,
    scene: dict[str, Any],
    plan: dict[str, Any],
    blueprint: dict[str, Any],
    out_mp4: Path,
    seg_dur: float,
    target_w: int,
    target_h: int,
    fps: int,
    scene_idx: int,
    total_scenes: int,
    offset_sec: float = 0.0,
) -> Path | None:
    """Render a true multi-frame animated scene MP4 using OpenCV + NumPy + FFmpeg."""
    total_frames = max(12, int(round(seg_dur * fps)))
    vig = _make_vignette_mask(target_w, target_h, strength=0.30)

    cap = cv2.VideoCapture(str(clip_src)) if (clip_src and clip_src.exists()) else None
    if cap and cap.isOpened() and offset_sec > 0.1:
        cap.set(cv2.CAP_PROP_POS_MSEC, offset_sec * 1000.0)

    cmd = [
        ffmpeg, "-y",
        "-f", "rawvideo", "-vcodec", "rawvideo",
        "-s", f"{target_w}x{target_h}", "-pix_fmt", "rgb24", "-r", str(fps),
        "-i", "-",
        "-c:v", "libx264", "-preset", "ultrafast", "-tune", "zerolatency",
        "-crf", "24", "-pix_fmt", "yuv420p", "-an",
        str(out_mp4),
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        bg1 = tuple(blueprint["bg_primary"])
        bg2 = tuple(blueprint["bg_secondary"])
        accent = tuple(blueprint["accent"])

        for f_idx in range(total_frames):
            progress = f_idx / max(1, total_frames - 1)
            src_rgb: np.ndarray | None = None
            if cap and cap.isOpened():
                ok, bgr = cap.read()
                if not ok:
                    cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
                    ok, bgr = cap.read()
                if ok and bgr is not None:
                    src_rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)

            if src_rgb is None:
                src_rgb = _procedural_aurora_frame(target_w, target_h, progress * seg_dur, bg1, bg2, accent)
                moved = _apply_camera_motion(src_rgb, target_w, target_h, progress, plan["camera_motion"])
            else:
                moved = _apply_camera_motion(src_rgb, target_w, target_h, progress, plan["camera_motion"])
                # Darken slightly for crisp foreground readability & apply vignette
                moved = np.clip(moved.astype(np.float32) * 0.78 * vig, 0, 255).astype(np.uint8)

            final_rgb = _draw_scene_composition(moved, scene, plan, blueprint, progress, scene_idx, total_scenes)
            if proc.stdin:
                proc.stdin.write(final_rgb.tobytes())

        if proc.stdin:
            proc.stdin.close()
        proc.wait(timeout=45)
    finally:
        if cap:
            cap.release()
        if proc.poll() is None:
            proc.kill()

    return out_mp4 if out_mp4.exists() and out_mp4.stat().st_size > 5000 else None


def ensure_genre_audio_assets(ffmpeg: str, mood: str) -> dict[str, Path | None]:
    """Generate/cache genre-matched procedural music beds and crisp SFX via FFmpeg (zero API cost)."""
    sfx_dir = OUTPUT_DIR / "sfx"
    sfx_dir.mkdir(parents=True, exist_ok=True)
    pop_wav = sfx_dir / "pop.wav"
    whoosh_wav = sfx_dir / "whoosh.wav"
    bass_wav = sfx_dir / "bass_hit.wav"
    tick_wav = sfx_dir / "type_tick.wav"
    bg_wav = sfx_dir / f"bg_{mood}.wav"

    if not pop_wav.exists():
        subprocess.run([ffmpeg, "-y", "-f", "lavfi", "-i", "sine=frequency=920:duration=0.14", "-af", "afade=t=in:d=0.01,afade=t=out:st=0.05:d=0.09,volume=0.35", str(pop_wav)], capture_output=True, timeout=10)
    if not whoosh_wav.exists():
        subprocess.run([ffmpeg, "-y", "-f", "lavfi", "-i", "anoisesrc=color=pink:duration=0.30", "-af", "bandpass=f=900:width_type=h:width=600,afade=t=in:d=0.07,afade=t=out:st=0.14:d=0.16,volume=0.32", str(whoosh_wav)], capture_output=True, timeout=10)
    if not bass_wav.exists():
        subprocess.run([ffmpeg, "-y", "-f", "lavfi", "-i", "sine=frequency=68:duration=0.38", "-af", "afade=t=in:d=0.01,afade=t=out:st=0.08:d=0.30,volume=0.50", str(bass_wav)], capture_output=True, timeout=10)
    if not tick_wav.exists():
        subprocess.run([ffmpeg, "-y", "-f", "lavfi", "-i", "sine=frequency=1650:duration=0.06", "-af", "afade=t=out:st=0.01:d=0.05,volume=0.25", str(tick_wav)], capture_output=True, timeout=10)

    if not bg_wav.exists():
        mood_presets = {
            "docu_drone": ("sine=frequency=98:duration=10", "sine=frequency=147:duration=10", "lowpass=f=320,tremolo=f=1.2:d=0.25,volume=0.14"),
            "thriller_pulse": ("sine=frequency=65:duration=10", "sine=frequency=130:duration=10", "lowpass=f=280,tremolo=f=4.5:d=0.55,volume=0.16"),
            "warm_pad": ("sine=frequency=196:duration=10", "sine=frequency=294:duration=10", "lowpass=f=480,tremolo=f=0.8:d=0.18,volume=0.11"),
            "tech_synth": ("sine=frequency=110:duration=10", "sine=frequency=220:duration=10", "lowpass=f=520,tremolo=f=3.0:d=0.35,volume=0.12"),
            "futuristic_ambient": ("sine=frequency=130:duration=10", "sine=frequency=195:duration=10", "lowpass=f=600,tremolo=f=2.2:d=0.30,volume=0.13"),
            "energetic_beat": ("sine=frequency=123:duration=10", "sine=frequency=246:duration=10", "lowpass=f=560,tremolo=f=5.0:d=0.45,volume=0.13"),
        }
        in1, in2, af = mood_presets.get(mood, mood_presets["tech_synth"])
        subprocess.run(
            [ffmpeg, "-y", "-f", "lavfi", "-i", in1, "-f", "lavfi", "-i", in2, "-filter_complex", f"[0:a][1:a]amix=inputs=2:duration=shortest,{af}[a]", "-map", "[a]", str(bg_wav)],
            capture_output=True, timeout=12,
        )

    return {
        "pop": pop_wav if pop_wav.exists() else None,
        "whoosh": whoosh_wav if whoosh_wav.exists() else None,
        "bass_hit": bass_wav if bass_wav.exists() else None,
        "type_tick": tick_wav if tick_wav.exists() else None,
        "bg": bg_wav if bg_wav.exists() else None,
    }


def concat_with_xfade(
    ffmpeg: str,
    segments: list[Path],
    seg_durs: list[float],
    transitions: list[str],
    out_video_only: Path,
    fade_dur: float = 0.25,
) -> tuple[Path | None, list[float]]:
    """Join animated scene MP4s with FFmpeg xfade transitions and return exact cut timestamps."""
    if not segments:
        return None, []
    if len(segments) == 1:
        return segments[0], [0.0]

    cmd = [ffmpeg, "-y"]
    for seg in segments:
        cmd.extend(["-i", str(seg)])

    filter_parts: list[str] = []
    cut_times: list[float] = [0.0]
    offset_acc = seg_durs[0] - fade_dur
    prev_label = "[0:v]"
    for i in range(1, len(segments)):
        cut_times.append(max(0.0, offset_acc))
        trans = transitions[(i - 1) % len(transitions)]
        out_label = "[vout]" if i == len(segments) - 1 else f"[vx{i}]"
        filter_parts.append(f"{prev_label}[{i}:v]xfade=transition={trans}:duration={fade_dur:.2f}:offset={max(0.1, offset_acc):.2f}{out_label}")
        prev_label = out_label
        offset_acc += seg_durs[i] - fade_dur

    cmd.extend([
        "-filter_complex", ";".join(filter_parts),
        "-map", "[vout]",
        "-c:v", "libx264", "-preset", "ultrafast", "-crf", "23", "-pix_fmt", "yuv420p", "-an",
        str(out_video_only),
    ])
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
    if proc.returncode == 0 and out_video_only.exists():
        return out_video_only, cut_times
    return None, cut_times
