"""Phase 5/6: Automatic Sound Design Engine (Contextual SFX + Ducked BGM Mixing)."""

from __future__ import annotations

from pathlib import Path
import shutil
import subprocess
from typing import Any

from src.agents.asset_manager import ensure_asset_dirs


def ensure_sound_library(ffmpeg: str | None = None) -> dict[str, tuple[Path, float]]:
    """Synthesize and cache 10+ royalty-free procedural SFX & music beds via FFmpeg."""
    ff = ffmpeg or shutil.which("ffmpeg")
    dirs = ensure_asset_dirs()
    sfx_dir = dirs["sound-effects"]
    music_dir = dirs["music"]
    if not ff:
        return {}

    specs: list[tuple[Path, float, list[str]]] = [
        (sfx_dir / "keyboard_typing.wav", 0.90, [
            "-f", "lavfi", "-i", "anoisesrc=color=white:duration=0.90",
            "-af", "bandpass=f=2400:w=1200,tremolo=f=11:d=0.92,afade=t=in:d=0.02,afade=t=out:st=0.75:d=0.15,volume=0.22",
        ]),
        (sfx_dir / "keypress.wav", 0.04, [
            "-f", "lavfi", "-i", "anoisesrc=color=white:duration=0.04",
            "-af", "bandpass=f=2800:w=900,afade=t=out:st=0.01:d=0.03,volume=0.28",
        ]),
        (sfx_dir / "mouse_click.wav", 0.045, [
            "-f", "lavfi", "-i", "sine=frequency=1250:duration=0.045",
            "-af", "afade=t=in:st=0:d=0.003,afade=t=out:st=0.012:d=0.033,volume=0.35",
        ]),
        (sfx_dir / "button_click.wav", 0.06, [
            "-f", "lavfi", "-i", "sine=frequency=960:duration=0.06",
            "-af", "afade=t=in:st=0:d=0.004,afade=t=out:st=0.018:d=0.042,volume=0.36",
        ]),
        (sfx_dir / "notification.wav", 0.24, [
            "-f", "lavfi", "-i", "sine=frequency=880:duration=0.12",
            "-f", "lavfi", "-i", "sine=frequency=1320:duration=0.14",
            "-filter_complex", "[0:a]afade=t=out:st=0.04:d=0.08[a0];[1:a]adelay=85|85,afade=t=out:st=0.05:d=0.09[a1];[a0][a1]amix=inputs=2:duration=longest,volume=0.30[out]",
            "-map", "[out]",
        ]),
        (sfx_dir / "whoosh.wav", 0.22, [
            "-f", "lavfi", "-i", "anoisesrc=color=pink:duration=0.22:amplitude=0.45",
            "-af", "bandpass=f=950:w=700,afade=t=in:st=0:d=0.05,afade=t=out:st=0.10:d=0.12,volume=0.28",
        ]),
        (sfx_dir / "swipe.wav", 0.16, [
            "-f", "lavfi", "-i", "anoisesrc=color=pink:duration=0.16:amplitude=0.40",
            "-af", "highpass=f=1200,lowpass=f=3800,afade=t=in:d=0.03,afade=t=out:st=0.07:d=0.09,volume=0.24",
        ]),
        (sfx_dir / "pop.wav", 0.07, [
            "-f", "lavfi", "-i", "sine=frequency=760:duration=0.07",
            "-af", "afade=t=in:st=0:d=0.004,afade=t=out:st=0.02:d=0.05,volume=0.32",
        ]),
        (sfx_dir / "impact.wav", 0.34, [
            "-f", "lavfi", "-i", "sine=frequency=64:duration=0.34",
            "-af", "afade=t=in:st=0:d=0.01,afade=t=out:st=0.06:d=0.28,volume=0.45",
        ]),
        (sfx_dir / "glitch.wav", 0.14, [
            "-f", "lavfi", "-i", "anoisesrc=color=white:duration=0.14",
            "-af", "bandpass=f=1800:w=1500,tremolo=f=28:d=0.9,volume=0.20",
        ]),
        (music_dir / "tech_ambient_35s.wav", 35.0, [
            "-f", "lavfi", "-i", "sine=frequency=110:duration=35",
            "-f", "lavfi", "-i", "sine=frequency=165:duration=35",
            "-f", "lavfi", "-i", "sine=frequency=220:duration=35",
            "-filter_complex", "[0:a][1:a][2:a]amix=inputs=3:duration=shortest,lowpass=f=380,tremolo=f=2.0:d=0.30,afade=t=in:d=1.0,afade=t=out:st=33.5:d=1.5,volume=0.06[out]",
            "-map", "[out]",
        ]),
    ]

    catalog: dict[str, tuple[Path, float]] = {}
    for path, dur, args in specs:
        if not path.exists() or path.stat().st_size < 200:
            try:
                subprocess.run([ff, "-y", *args, str(path)], capture_output=True, timeout=12)
            except Exception:
                pass
        if path.exists():
            catalog[path.stem] = (path, dur)
    return catalog


def plan_scene_sfx(ui_component: str, start: float, dur: float) -> list[dict[str, Any]]:
    """Return contextual, non-random SFX cues aligned to exact UI animation timestamps."""
    events: list[dict[str, Any]] = []
    if start > 0.15:
        events.append({"sfx": "whoosh" if ui_component != "split_compare" else "swipe", "at": round(max(0.0, start - 0.05), 3)})

    if ui_component == "code_editor":
        events.append({"sfx": "keyboard_typing", "at": round(start + 0.35, 3)})
        events.append({"sfx": "button_click", "at": round(start + min(dur - 0.3, 2.2), 3)})
    elif ui_component == "mobile_ui":
        events.append({"sfx": "notification", "at": round(start + 0.55, 3)})
        events.append({"sfx": "pop", "at": round(start + min(dur - 0.3, 1.8), 3)})
    elif ui_component in ("browser_mockup", "ai_chat"):
        events.append({"sfx": "mouse_click", "at": round(start + 0.85, 3)})
        events.append({"sfx": "pop", "at": round(start + min(dur - 0.3, 2.0), 3)})
    elif ui_component in ("saas_dashboard", "finance_chart"):
        events.append({"sfx": "impact", "at": round(start + 0.30, 3)})
        events.append({"sfx": "pop", "at": round(start + min(dur - 0.3, 1.6), 3)})
    elif ui_component == "cta_card":
        events.append({"sfx": "mouse_click", "at": round(start + 1.15, 3)})
    else:
        events.append({"sfx": "pop", "at": round(start + 0.45, 3)})
    return events
