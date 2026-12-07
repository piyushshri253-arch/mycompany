"""Agent 2: Competitor & Viral Pattern Analyst."""

from __future__ import annotations

from typing import Any

from src.knowledge_loader import format_knowledge_context
from src.llm import call_llm_json, is_demo_mode


def run_competitor_analyst(
    research: dict[str, Any],
    knowledge: dict[str, str],
    language: str = "auto",
) -> dict[str, Any]:
    """Choose the best Reel format, viral angle, and target language (auto/hinglish/hindi/english)."""
    chosen_lang = language if language in ("hinglish", "hindi", "english") else "hinglish"
    if is_demo_mode():
        return {
            "chosen_format": "Tool / Workflow Breakdown (35s)",
            "target_language": chosen_lang,
            "viral_angle": f"Show how '{research['selected_topic']}' saves real developer time with a 3-step visual breakdown.",
            "visual_style": "Clean dark/light grid diagram + screen recording + bold 2-4 word captions.",
            "pacing_notes": "Zero intro fluff; hook in 0-3s, 3-step workflow in 3-28s, comment-CTA in 28-35s.",
        }

    ctx = format_knowledge_context(knowledge, ["rivals", "formats", "audience"])
    from src.config import STATE_FILE
    import json as _json
    nid = 1
    if STATE_FILE.exists():
        try:
            nid = int(_json.loads(STATE_FILE.read_text(encoding="utf-8")).get("next_id", 1))
        except Exception:
            pass
    formats_list = [
        "AI Tool / GitHub Breakout Spotlight (30s) — showcase a specific trending AI tool & how it works",
        "Client Transformation Mini-Story (30s) — Before vs After real business workflow",
        "Contrarian Myth-Buster (25s) — challenge a common mistake agencies/owners make",
        "Rapid-Fire 3 Automations Listicle (30s) — 3 crisp takeaways in 25-30s",
        "Behind-The-Scenes System Build (30s) — how a 48-hour MVP is architected",
    ]
    forced_format = formats_list[nid % len(formats_list)]
    lang_rule = (
        "Decide the best 'target_language' ('hinglish', 'hindi', or 'english') based on what gets maximum reach for this topic (Indian local business = hinglish/hindi, global SaaS/AI = english)."
        if language == "auto"
        else f"Set 'target_language' strictly to '{language}'."
    )
    prompt = f"""{ctx}

You are an expert Instagram Reels Trend Researcher & Creative Director.
SELECTED TOPIC: {research['selected_topic']}
WHY VIRAL: {research['why_viral']}

STEP 2 – 9-POINT VIRAL VIDEO ANALYSIS (do NOT copy — extract creative insights to build an ORIGINAL concept):
Analyze the winning approach across:
1. Opening hook (0-3s scroll-stopper)
2. Animation style & transitions
3. Motion graphics & VFX
4. Typography & kinetic text
5. Camera movement / zooms
6. Background, colors & lighting
7. SFX, background music & beat sync
8. Storytelling, pacing & emotion
9. Share-worthy ending & CTA

REQUIRED CREATIVE DIRECTION (NEVER repeat the same template): **{forced_format}**
{lang_rule}
Return JSON with keys:
- "chosen_format": string (based on {forced_format})
- "target_language": "hinglish" | "hindi" | "english"
- "viral_angle": string (fresh, original storytelling angle)
- "visual_style": string (colors, motion graphics, camera & typography notes)
- "pacing_notes": string (0-3s hook, beat sync, SFX & share-worthy CTA)"""
    return call_llm_json(prompt, system_role="You are the Creative Director & Viral Reel Analyst Agent.")
