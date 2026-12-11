"""Raw Audio & Whisper Timestamp Aligner: drives HyperFrames visuals from user-uploaded voiceovers."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any

import httpx

from src.config import GROQ_API_KEY
from src.cost_logger import log_api_call


def _probe_duration(audio_path: Path, default: float = 15.0) -> float:
    ffprobe = shutil.which("ffprobe") or "ffprobe"
    pr = subprocess.run(
        [ffprobe, "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(audio_path)],
        capture_output=True, text=True, timeout=10,
    )
    if pr.returncode == 0 and pr.stdout.strip():
        try:
            return max(1.0, float(pr.stdout.strip()))
        except Exception:
            pass
    return default


def transcribe_audio_with_timestamps(audio_path: str | Path) -> dict[str, Any]:
    """Extract transcript, segments, and word-level timestamps using free Groq Whisper (with fallback)."""
    ap = Path(audio_path)
    if not ap.exists():
        raise FileNotFoundError(f"Audio file not found: {ap}")

    total_dur = _probe_duration(ap)
    words: list[dict[str, Any]] = []
    segments: list[dict[str, Any]] = []
    full_text = ""

    if GROQ_API_KEY:
        try:
            with httpx.Client(timeout=60.0) as client:
                with ap.open("rb") as fh:
                    resp = client.post(
                        "https://api.groq.com/openai/v1/audio/transcriptions",
                        headers={"Authorization": f"Bearer {GROQ_API_KEY}", "User-Agent": "social-media-agent-force/1.0"},
                        files={"file": (ap.name, fh, "audio/mpeg")},
                        data={
                            "model": "whisper-large-v3-turbo",
                            "response_format": "verbose_json",
                            "timestamp_granularities[]": ["word", "segment"],
                        },
                    )
                if resp.is_success:
                    data = resp.json()
                    full_text = (data.get("text") or "").strip()
                    for w in data.get("words") or []:
                        words.append({
                            "text": (w.get("word") or "").strip(),
                            "start": round(float(w.get("start", 0.0)), 3),
                            "end": round(float(w.get("end", 0.0)), 3),
                        })
                    for seg in data.get("segments") or []:
                        segments.append({
                            "text": (seg.get("text") or "").strip(),
                            "start": round(float(seg.get("start", 0.0)), 3),
                            "end": round(float(seg.get("end", 0.0)), 3),
                        })
                    log_api_call("groq", "whisper_transcribe", model="whisper-large-v3-turbo", cost_usd=0.0, status="ok")
        except Exception as exc:
            log_api_call("groq", "whisper_transcribe", model="whisper-large-v3-turbo", cost_usd=0.0, status="error", details=str(exc))

    return {
        "duration": round(total_dur, 3),
        "text": full_text,
        "words": words,
        "segments": segments,
    }


def align_raw_audio_to_scenes(
    audio_path: str | Path,
    scenes: list[dict[str, Any]] | None,
    project_audio_dir: Path,
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Align a single uploaded raw voiceover file into HyperFrames beats + word timestamps."""
    ap = Path(audio_path)
    project_audio_dir.mkdir(parents=True, exist_ok=True)
    dest_audio = project_audio_dir / f"raw_vo{ap.suffix.lower() or '.mp3'}"
    shutil.copyfile(ap, dest_audio)

    tx = transcribe_audio_with_timestamps(dest_audio)
    total_dur = tx["duration"]
    whisper_words = tx["words"]
    whisper_segs = tx["segments"]

    # If user didn't supply pre-split scenes, derive scenes from Whisper segments
    if not scenes:
        if whisper_segs:
            scenes = [
                {"stage": f"PART {i + 1}", "spoken": s["text"], "on_screen_text": s["text"][:42]}
                for i, s in enumerate(whisper_segs) if s.get("text")
            ]
        else:
            sents = [s.strip() for s in re.split(r"(?<=[.!?])\s+", tx["text"] or "AI Automation System") if s.strip()]
            scenes = [{"stage": f"PART {i + 1}", "spoken": s, "on_screen_text": s[:42]} for i, s in enumerate(sents)]

    beats: list[dict[str, Any]] = []
    if whisper_words and len(scenes) >= 1:
        # Partition Whisper words proportionally across scenes by word count
        total_w = len(whisper_words)
        scene_word_counts = [max(1, len((sc.get("spoken") or sc.get("narration") or "").split())) for sc in scenes]
        sum_wc = max(1, sum(scene_word_counts))
        w_idx = 0
        for idx, sc in enumerate(scenes):
            share = round((scene_word_counts[idx] / sum_wc) * total_w)
            next_idx = total_w if idx == len(scenes) - 1 else min(total_w, max(w_idx + 1, w_idx + share))
            slice_w = whisper_words[w_idx:next_idx] or whisper_words[-1:]
            w_idx = next_idx
            abs_s = float(slice_w[0]["start"])
            abs_e = total_dur if idx == len(scenes) - 1 else float(slice_w[-1]["end"])
            b_words = [
                {
                    "text": w["text"],
                    "start": round(max(0.0, float(w["start"]) - abs_s), 3),
                    "end": round(max(0.05, float(w["end"]) - abs_s), 3),
                    "absStart": round(float(w["start"]), 3),
                    "absEnd": round(float(w["end"]), 3),
                }
                for w in slice_w
            ]
            beats.append({
                "id": f"beat{idx}",
                "file": f"assets/audio/{dest_audio.name}",
                "single_audio": idx == 0,
                "duration": round(max(0.8, abs_e - abs_s), 3),
                "absStart": round(abs_s, 3),
                "absEnd": round(abs_e, 3),
                "words": b_words,
            })
    else:
        # Proportional fallback if Whisper unavailable
        weights = [max(4, len((sc.get("spoken") or sc.get("narration") or "").split())) for sc in scenes]
        tot_w = max(1, sum(weights))
        cur = 0.0
        for idx, sc in enumerate(scenes):
            dur = round(total_dur * (weights[idx] / tot_w), 3)
            raw_tokens = (sc.get("spoken") or sc.get("narration") or "").split()
            step = dur / max(1, len(raw_tokens))
            b_words = [
                {
                    "text": tok,
                    "start": round(ti * step, 3),
                    "end": round((ti + 1) * step, 3),
                    "absStart": round(cur + ti * step, 3),
                    "absEnd": round(cur + (ti + 1) * step, 3),
                }
                for ti, tok in enumerate(raw_tokens)
            ]
            beats.append({
                "id": f"beat{idx}",
                "file": f"assets/audio/{dest_audio.name}",
                "single_audio": idx == 0,
                "duration": dur,
                "absStart": round(cur, 3),
                "absEnd": round(cur + dur, 3),
                "words": b_words,
            })
            cur += dur

    vo_data = {"totalDuration": round(total_dur + 0.35, 2), "singleAudioFile": f"assets/audio/{dest_audio.name}", "beats": beats}
    (project_audio_dir / "vo_timings.json").write_text(json.dumps(vo_data, indent=2), encoding="utf-8")
    return vo_data, scenes
