"""Reference Reel Analysis Engine: extracts reusable pacing & motion principles without copying branding."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any

from src.config import OUTPUT_DIR

STYLE_PROFILE_FILE = OUTPUT_DIR / "reference_style_profile.json"


def analyze_reference_reel(video_path: str | Path) -> dict[str, Any]:
    """Analyze a reference MP4 via ffprobe + ffmpeg scene-cut detection to extract editing principles."""
    vp = Path(video_path)
    if not vp.exists():
        raise FileNotFoundError(f"Reference video not found: {vp}")

    ffprobe = shutil.which("ffprobe") or "ffprobe"
    ffmpeg = shutil.which("ffmpeg") or "ffmpeg"

    duration = 30.0
    width, height = 1080, 1920
    pr = subprocess.run(
        [ffprobe, "-v", "error", "-show_entries", "format=duration:stream=width,height", "-of", "json", str(vp)],
        capture_output=True, text=True, timeout=15,
    )
    if pr.returncode == 0 and pr.stdout.strip():
        try:
            meta = json.loads(pr.stdout)
            duration = float((meta.get("format") or {}).get("duration") or 30.0)
            for st in meta.get("streams") or []:
                if st.get("width") and st.get("height"):
                    width, height = int(st["width"]), int(st["height"])
                    break
        except Exception:
            pass

    # Detect visual scene cuts using ffmpeg scdet/select filter
    cut_times: list[float] = []
    sc_proc = subprocess.run(
        [ffmpeg, "-i", str(vp), "-vf", "select='gt(scene,0.28)',showinfo", "-f", "null", "-"],
        capture_output=True, text=True, timeout=45,
    )
    for m in re.finditer(r"pts_time:([0-9.]+)", sc_proc.stderr or ""):
        t = round(float(m.group(1)), 2)
        if not cut_times or (t - cut_times[-1]) >= 0.8:
            cut_times.append(t)

    scene_count = max(1, len(cut_times) + 1)
    avg_scene_sec = round(duration / scene_count, 2)
    cuts_per_min = round((len(cut_times) / max(1.0, duration)) * 60.0, 1)

    profile = {
        "source_video": vp.name,
        "duration_sec": round(duration, 2),
        "resolution": f"{width}x{height}",
        "detected_cuts": len(cut_times),
        "cut_timestamps": cut_times[:25],
        "avg_scene_duration_sec": avg_scene_sec,
        "cuts_per_minute": cuts_per_min,
        "reusable_principles": {
            "pacing": "fast_educational" if avg_scene_sec <= 6.0 else "deep_explainer",
            "visual_strategy": "interactive_mechanism_simulation_and_3d_objects",
            "motion_rules": [
                "Synchronize object entrance and meter changes directly to spoken word timestamps",
                "Use multi-panel or split-comparison simulations when contrasting two mechanisms",
                "Animate particles, meters, or 3D geometry to explain how a mechanism works",
                "Keep Morena Cream/Navy Figma-Box identity, typography, and safe-zone captions intact",
            ],
            "preserve_morena_brand": True,
        },
    }
    STYLE_PROFILE_FILE.write_text(json.dumps(profile, indent=2, ensure_ascii=False), encoding="utf-8")
    return profile


def load_reference_style_profile() -> dict[str, Any]:
    """Load saved reference style profile if present."""
    if STYLE_PROFILE_FILE.exists():
        try:
            return json.loads(STYLE_PROFILE_FILE.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {}
