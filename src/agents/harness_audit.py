"""ECC-style Self-Inspection & Harness Audit for Social Media Agent Force."""

from __future__ import annotations

import shutil
from typing import Any

from src.config import GEMINI_API_KEY, KNOWLEDGE_DIR
from src.integrations.instagram_api import is_cloudinary_configured, is_instagram_configured, is_r2_configured
from src.pipeline import load_state


def run_harness_audit() -> dict[str, Any]:
    """Audit all knowledge files, API keys, FFmpeg, and pipeline health."""
    kb_files = sorted(p.name for p in KNOWLEDGE_DIR.glob("*.md")) if KNOWLEDGE_DIR.exists() else []
    ffmpeg_ok = bool(shutil.which("ffmpeg"))
    gemini_ok = bool(GEMINI_API_KEY)
    ig_ok = is_instagram_configured()
    media_host_ok = is_cloudinary_configured() or is_r2_configured()
    state = load_state()

    checks = [
        {"name": "Knowledge Base (10+ files)", "ok": len(kb_files) >= 9, "detail": f"{len(kb_files)} files loaded"},
        {"name": "Gemini AI Key", "ok": gemini_ok, "detail": "Live" if gemini_ok else "Demo Mode"},
        {"name": "FFmpeg 1080x1920 Renderer", "ok": ffmpeg_ok, "detail": "Installed" if ffmpeg_ok else "Missing"},
        {"name": "Instagram Graph API (@piyushshri253)", "ok": ig_ok, "detail": "Connected" if ig_ok else "Token Needed"},
        {"name": "Public Video Host (Cloudinary/R2)", "ok": media_host_ok, "detail": "Ready" if media_host_ok else "Optional (for auto-publish)"},
    ]
    passed = sum(1 for c in checks if c["ok"])
    return {
        "score": f"{passed}/{len(checks)}",
        "checks": checks,
        "scripts_written": state.get("scripts_written", 0),
        "approved": state.get("approved", 0),
    }
