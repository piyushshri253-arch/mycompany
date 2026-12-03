"""Content-OS style A/B Test Variant Generator (Alternative Hook + Color Theme)."""

from __future__ import annotations

import json
from typing import Any

from src.config import APPROVED_DIR, PENDING_DIR
from src.llm import call_llm_json, is_demo_mode


def generate_ab_variants(reel_id: int) -> dict[str, Any]:
    """Create 2 A/B test variants (new hook + new visual color) for an existing Reel."""
    reel_data = None
    for folder in (APPROVED_DIR, PENDING_DIR):
        p = folder / f"reel_{reel_id:03d}.json"
        if p.exists():
            reel_data = json.loads(p.read_text(encoding="utf-8"))
            break
    if not reel_data:
        raise FileNotFoundError(f"Reel #{reel_id:03d} nahi mili.")

    title = reel_data["script"]["title"]
    orig_hook = reel_data["script"]["hook"]

    if is_demo_mode():
        return {
            "reel_id": reel_id,
            "original_hook": orig_hook,
            "variants": [
                {"name": "Variant A (Curiosity)", "hook": f"Kya aap abhi bhi {title} ke bina kaam kar rahe ho?", "color_theme": "Cyber Cyan (#06b6d4)"},
                {"name": "Variant B (Direct ROI)", "hook": f"Sirf 1 custom Web App aur {title} — result khud dekho.", "color_theme": "Emerald Neon (#10b981)"},
            ],
        }

    prompt = f"""ORIGINAL REEL TITLE: {title}
ORIGINAL HOOK: {orig_hook}

Create 2 A/B test variants for non-followers on Instagram Reels in natural Hinglish:
- Variant A: Contrarian / Question hook + a fresh visual accent color theme
- Variant B: Direct ROI / Proof hook + another fresh visual accent color theme

Return JSON with keys:
- "variants": list of 2 objects, each with "name", "hook", "color_theme" """
    res = call_llm_json(prompt, system_role="You are the A/B Testing & Growth Agent.")
    res["reel_id"] = reel_id
    res["original_hook"] = orig_hook
    return res
