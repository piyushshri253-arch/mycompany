"""Continuous Learning Memory Store (saves winning hooks & scores)."""

from __future__ import annotations

import json
from typing import Any

from src.config import OUTPUT_DIR

MEMORY_FILE = OUTPUT_DIR / "memory.json"


def record_learning(reel_data: dict[str, Any]) -> None:
    """Save high-scoring reels (>= 8/10) into continuous memory."""
    score = int(reel_data.get("review", {}).get("score", 0))
    if score < 8:
        return
    items: list[dict[str, Any]] = []
    if MEMORY_FILE.exists():
        try:
            items = json.loads(MEMORY_FILE.read_text(encoding="utf-8"))
        except Exception:
            items = []
    items.append({
        "id": reel_data["id"],
        "title": reel_data["script"]["title"],
        "hook": reel_data["script"]["hook"],
        "score": score,
    })
    MEMORY_FILE.write_text(json.dumps(items[-20:], indent=2, ensure_ascii=False), encoding="utf-8")


def get_top_learnings(limit: int = 3) -> list[dict[str, Any]]:
    """Return the most recent high-performing hooks from memory."""
    if not MEMORY_FILE.exists():
        return []
    try:
        items = json.loads(MEMORY_FILE.read_text(encoding="utf-8"))
        return items[-limit:]
    except Exception:
        return []
