"""Hardware capability detector & zero-cost API usage/cost logger."""

from __future__ import annotations

from datetime import datetime, timezone
import json
import shutil
import subprocess
from typing import Any

from src.config import ELEVENLABS_API_KEY, FAL_KEY, GEMINI_API_KEY, GROQ_API_KEY, OUTPUT_DIR

COST_LOG_FILE = OUTPUT_DIR / "api_cost_log.jsonl"
_CAPABILITIES_CACHE: dict[str, Any] | None = None


def check_local_capabilities() -> dict[str, Any]:
    """Detect installed local tools, GPU/VRAM, and free/paid API availability."""
    global _CAPABILITIES_CACHE
    if _CAPABILITIES_CACHE is not None:
        return _CAPABILITIES_CACHE

    caps: dict[str, Any] = {
        "ffmpeg": bool(shutil.which("ffmpeg")),
        "ffprobe": bool(shutil.which("ffprobe")),
        "yt_dlp": bool(shutil.which("yt-dlp")),
        "nvidia_gpu": False,
        "gpu_name": "",
        "cv2": False,
        "numpy": False,
        "pil": False,
        "edge_tts": False,
        "piper": bool(shutil.which("piper")),
        "whisper": False,
        "torch_diffusers": False,
        "comfyui": False,
        "free_llms": bool(GROQ_API_KEY or GEMINI_API_KEY),
        "elevenlabs_key": bool(ELEVENLABS_API_KEY),
        "fal_key": bool(FAL_KEY),
    }

    for mod, key in (
        ("cv2", "cv2"),
        ("numpy", "numpy"),
        ("PIL", "pil"),
        ("edge_tts", "edge_tts"),
        ("whisper", "whisper"),
        ("faster_whisper", "whisper"),
        ("piper", "piper"),
    ):
        try:
            __import__(mod)
            caps[key] = True
        except Exception:
            pass

    try:
        __import__("torch")
        __import__("diffusers")
        caps["torch_diffusers"] = True
    except Exception:
        pass

    try:
        res = subprocess.run(["nvidia-smi", "--query-gpu=name", "--format=csv,noheader"], capture_output=True, text=True, timeout=3)
        if res.returncode == 0 and res.stdout.strip():
            caps["nvidia_gpu"] = True
            caps["gpu_name"] = res.stdout.strip().splitlines()[0]
    except Exception:
        pass

    _CAPABILITIES_CACHE = caps
    return caps


def log_api_call(
    provider: str,
    action: str,
    model: str = "",
    cost_usd: float = 0.0,
    status: str = "ok",
    details: str = "",
) -> None:
    """Append an external API / tool call entry to output/api_cost_log.jsonl."""
    try:
        COST_LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
        entry = {
            "ts": datetime.now(timezone.utc).isoformat(),
            "provider": provider,
            "action": action,
            "model": model,
            "cost_usd": round(float(cost_usd), 6),
            "status": status,
            "details": details[:180],
        }
        with COST_LOG_FILE.open("a", encoding="utf-8") as f:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")
    except Exception:
        pass
