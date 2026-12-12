"""Reference Reel Analysis Engine: extracts reusable pacing & motion principles without copying branding."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

from src.config import OUTPUT_DIR

STYLE_PROFILE_FILE = OUTPUT_DIR / "reference_style_profile.json"
REA_VIDEO_OUT_DIR = OUTPUT_DIR / "rea_video_reports"


def run_rea_video_decompose(
    video_path: str | Path,
    out_dir: str | Path | None = None,
    with_vlm: bool = False,
) -> dict[str, Any]:
    """Run JuneYaooo/rea-video shot-level forensic decomposition on a reference video."""
    vp = Path(video_path)
    if not vp.exists():
        return {"ok": False, "error": f"Video not found: {vp}"}

    rea_exe = Path(sys.executable).parent / ("rea-video.exe" if sys.platform == "win32" else "rea-video")
    cmd_base = [str(rea_exe)] if rea_exe.exists() else [sys.executable, "-m", "rea_video.cli"]

    target_dir = Path(out_dir) if out_dir else (REA_VIDEO_OUT_DIR / re.sub(r"[^a-zA-Z0-9_-]+", "_", vp.stem)[:40])
    target_dir.mkdir(parents=True, exist_ok=True)

    cmd = [
        *cmd_base,
        "decompose",
        str(vp),
        "-o",
        str(target_dir),
        "--lang",
        "en",
        "--no-stems",
        "--no-ocr",
        "--no-asr",
        "--no-speakers",
        "--no-packaging",
    ]
    if not with_vlm:
        cmd.append("--no-vlm")

    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
    except Exception as exc:
        return {"ok": False, "error": str(exc)}

    report_html = target_dir / "report.html"
    video_md = target_dir / "VIDEO.md"
    shots_summary: list[dict[str, Any]] = []
    for cand in (target_dir / "shots.json", target_dir / "meta.json", target_dir / "analysis.json"):
        if cand.exists():
            try:
                parsed = json.loads(cand.read_text(encoding="utf-8"))
                if isinstance(parsed, dict) and isinstance(parsed.get("shots"), list):
                    shots_summary = parsed["shots"]
                    break
                if isinstance(parsed, list):
                    shots_summary = parsed
                    break
            except Exception:
                pass

    return {
        "ok": proc.returncode == 0 and (report_html.exists() or video_md.exists()),
        "returncode": proc.returncode,
        "out_dir": str(target_dir),
        "report_html": str(report_html) if report_html.exists() else None,
        "video_md": str(video_md) if video_md.exists() else None,
        "shots_count": len(shots_summary),
        "shots": shots_summary[:30],
        "stderr_tail": (proc.stderr or "")[-400:],
    }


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

    rea_info = run_rea_video_decompose(vp, with_vlm=False)

    profile = {
        "source_video": vp.name,
        "duration_sec": round(duration, 2),
        "resolution": f"{width}x{height}",
        "detected_cuts": len(cut_times),
        "cut_timestamps": cut_times[:25],
        "avg_scene_duration_sec": avg_scene_sec,
        "cuts_per_minute": cuts_per_min,
        "rea_video": {
            "ok": rea_info.get("ok", False),
            "report_html": rea_info.get("report_html"),
            "video_md": rea_info.get("video_md"),
            "shots_count": rea_info.get("shots_count", 0),
        },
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
