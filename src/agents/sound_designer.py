"""Automatic Sound Design Engine: contextual SFX, ducked BGM & synchronized Audio Event Timeline."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path
from typing import Any

from src.config import BASE_DIR

SFX_DIR = BASE_DIR / "assets" / "sound-effects"
MUSIC_DIR = BASE_DIR / "assets" / "music"


def _synth_wav(ffmpeg: str, out_path: Path, lavfi: str, af: str) -> None:
    if out_path.exists() and out_path.stat().st_size > 800:
        return
    out_path.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [ffmpeg, "-y", "-f", "lavfi", "-i", lavfi, "-af", af, "-ar", "44100", "-ac", "1", str(out_path)],
        capture_output=True, timeout=12,
    )


def ensure_sound_library() -> dict[str, tuple[Path, float]]:
    """Build or verify local royalty-free procedural SFX & ducked ambient BGM tracks."""
    ffmpeg = shutil.which("ffmpeg")
    ffprobe = shutil.which("ffprobe") or "ffprobe"
    catalog: dict[str, tuple[Path, float]] = {}
    if not ffmpeg:
        return catalog

    specs = {
        "keyboard_typing": ("sine=frequency=1400:duration=0.36", "tremolo=f=18:d=0.85,afade=t=in:st=0:d=0.01,afade=t=out:st=0.28:d=0.08,volume=0.20"),
        "mouse_click": ("sine=frequency=1150:duration=0.045", "afade=t=in:st=0:d=0.004,afade=t=out:st=0.015:d=0.03,volume=0.24"),
        "button_click": ("sine=frequency=960:duration=0.06", "afade=t=in:st=0:d=0.005,afade=t=out:st=0.02:d=0.04,volume=0.24"),
        "notification": ("sine=frequency=1320:duration=0.24", "aecho=0.6:0.4:60:0.3,afade=t=in:st=0:d=0.01,afade=t=out:st=0.14:d=0.10,volume=0.22"),
        "whoosh": ("anoisesrc=color=pink:duration=0.24:amplitude=0.45", "bandpass=f=850:w=550,afade=t=in:st=0:d=0.06,afade=t=out:st=0.12:d=0.12,volume=0.20"),
        "swipe": ("anoisesrc=color=white:duration=0.16:amplitude=0.35", "highpass=f=1200,afade=t=in:st=0:d=0.03,afade=t=out:st=0.08:d=0.08,volume=0.18"),
        "pop": ("sine=frequency=780:duration=0.07", "afade=t=in:st=0:d=0.005,afade=t=out:st=0.02:d=0.05,volume=0.22"),
        "impact": ("sine=frequency=95:duration=0.35", "afade=t=in:st=0:d=0.01,afade=t=out:st=0.12:d=0.23,volume=0.28"),
        "digital_data": ("sine=frequency=1680:duration=0.28", "tremolo=f=14:d=0.75,bandpass=f=1600:w=700,afade=t=in:st=0:d=0.02,afade=t=out:st=0.18:d=0.10,volume=0.20"),
        "mechanical_gear": ("anoisesrc=color=brown:duration=0.42:amplitude=0.4", "bandpass=f=340:w=220,tremolo=f=10:d=0.6,afade=t=in:st=0:d=0.05,afade=t=out:st=0.28:d=0.14,volume=0.22"),
        "scientific_pulse": ("sine=frequency=520:duration=0.45", "tremolo=f=8:d=0.5,afade=t=in:st=0:d=0.06,afade=t=out:st=0.28:d=0.17,volume=0.18"),
        "heartbeat_pulse": ("sine=frequency=72:duration=0.38", "tremolo=f=4:d=0.85,afade=t=in:st=0:d=0.02,afade=t=out:st=0.22:d=0.16,volume=0.26"),
    }
    for name, (lavfi, af) in specs.items():
        p = SFX_DIR / f"{name}.wav"
        _synth_wav(ffmpeg, p, lavfi, af)

    bgm = MUSIC_DIR / "tech_ambient_35s.wav"
    if bgm.exists():
        bgm.unlink()
    _synth_wav(
        ffmpeg, bgm,
        "sine=frequency=110:duration=35",
        "tremolo=f=0.45:d=0.25,lowpass=f=360,afade=t=in:st=0:d=1.2,afade=t=out:st=33.0:d=2.0,volume=0.055",
    )

    for path in list(SFX_DIR.glob("*.wav")) + ([bgm] if bgm.exists() else []):
        dur = 0.25
        pr = subprocess.run([ffprobe, "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)], capture_output=True, text=True, timeout=6)
        if pr.returncode == 0 and pr.stdout.strip():
            try:
                dur = float(pr.stdout.strip())
            except Exception:
                pass
        if path.exists():
            catalog[path.stem] = (path, dur)
    return catalog


def plan_scene_sfx(
    ui_component: str,
    start: float,
    dur: float,
    sync_cues: dict[str, float] | None = None,
) -> list[dict[str, Any]]:
    """Return contextual, non-random SFX events aligned to exact visual & voiceover cues."""
    cues = sync_cues or {}
    t1 = float(cues.get("primary_at", start + 0.25))
    t2 = float(cues.get("action_at", start + min(dur * 0.4, 1.4)))
    t3 = float(cues.get("outcome_at", start + min(dur * 0.72, 2.4)))
    events: list[dict[str, Any]] = []

    if start > 0.15:
        events.append({
            "timestamp": round(max(0.0, start - 0.05), 3),
            "at": round(max(0.0, start - 0.05), 3),
            "event_type": "camera_transition",
            "sfx": "swipe" if ui_component == "split_compare" else "whoosh",
            "sfx_category": "transition",
            "duration": 0.24,
            "volume": 0.18,
            "fade_in": 0.04,
            "fade_out": 0.10,
            "voiceover_priority": True,
        })

    if ui_component in ("database_3d", "database_flow", "api_network_3d", "api_exchange"):
        events.append({
            "timestamp": round(t2, 3), "at": round(t2, 3),
            "event_type": "data_transfer_in", "sfx": "digital_data", "sfx_category": "digital_data",
            "duration": 0.28, "volume": 0.20, "fade_in": 0.02, "fade_out": 0.10, "voiceover_priority": True,
        })
        events.append({
            "timestamp": round(t3, 3), "at": round(t3, 3),
            "event_type": "data_retrieval_out", "sfx": "pop", "sfx_category": "ui_reveal",
            "duration": 0.07, "volume": 0.20, "fade_in": 0.01, "fade_out": 0.04, "voiceover_priority": True,
        })
    elif ui_component in ("magnetic_field_3d", "ml_pipeline", "mechanism_sim"):
        events.append({
            "timestamp": round(t1, 3), "at": round(t1, 3),
            "event_type": "particle_field_activation", "sfx": "scientific_pulse", "sfx_category": "scientific_electronic",
            "duration": 0.45, "volume": 0.18, "fade_in": 0.06, "fade_out": 0.15, "voiceover_priority": True,
        })
        events.append({
            "timestamp": round(t3, 3), "at": round(t3, 3),
            "event_type": "alignment_complete", "sfx": "pop", "sfx_category": "scientific_confirm",
            "duration": 0.07, "volume": 0.18, "fade_in": 0.01, "fade_out": 0.04, "voiceover_priority": True,
        })
    elif ui_component in ("mri_scanner_3d", "mechanical_gears_3d"):
        events.append({
            "timestamp": round(t1, 3), "at": round(t1, 3),
            "event_type": "mechanical_motion_start", "sfx": "mechanical_gear", "sfx_category": "mechanical_movement",
            "duration": 0.42, "volume": 0.22, "fade_in": 0.05, "fade_out": 0.14, "voiceover_priority": True,
        })
        events.append({
            "timestamp": round(t2, 3), "at": round(t2, 3),
            "event_type": "scanner_sweep", "sfx": "scientific_pulse", "sfx_category": "scientific_electronic",
            "duration": 0.45, "volume": 0.18, "fade_in": 0.05, "fade_out": 0.15, "voiceover_priority": True,
        })
    elif ui_component == "heart_pump_3d":
        events.append({
            "timestamp": round(t2, 3), "at": round(t2, 3),
            "event_type": "cardiac_pump", "sfx": "heartbeat_pulse", "sfx_category": "biomedical_pulse",
            "duration": 0.38, "volume": 0.24, "fade_in": 0.02, "fade_out": 0.15, "voiceover_priority": True,
        })
    elif ui_component == "code_editor":
        events.append({
            "timestamp": round(t1, 3), "at": round(t1, 3),
            "event_type": "code_typing", "sfx": "keyboard_typing", "sfx_category": "typing",
            "duration": 0.36, "volume": 0.20, "fade_in": 0.01, "fade_out": 0.08, "voiceover_priority": True,
        })
    elif ui_component == "saas_dashboard":
        events.append({
            "timestamp": round(t1, 3), "at": round(t1, 3),
            "event_type": "metric_reveal", "sfx": "impact", "sfx_category": "cinematic_impact",
            "duration": 0.35, "volume": 0.24, "fade_in": 0.01, "fade_out": 0.20, "voiceover_priority": True,
        })
    elif ui_component == "cta_card":
        events.append({
            "timestamp": round(t2, 3), "at": round(t2, 3),
            "event_type": "cta_button_click", "sfx": "mouse_click", "sfx_category": "ui_click",
            "duration": 0.05, "volume": 0.22, "fade_in": 0.005, "fade_out": 0.03, "voiceover_priority": True,
        })
    return events
