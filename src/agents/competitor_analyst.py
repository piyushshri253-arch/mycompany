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
    lang_rule = (
        "Decide the best 'target_language' ('hinglish', 'hindi', or 'english') based on what gets maximum reach for this topic (Indian local business = hinglish/hindi, global SaaS/AI = english)."
        if language == "auto"
        else f"Set 'target_language' strictly to '{language}'."
    )
    prompt = f"""{ctx}

SELECTED TOPIC:
{research['selected_topic']}
Why viral: {research['why_viral']}

Analyze competitor patterns and choose the best Instagram Reel format, viral angle, and language.
{lang_rule}
Return JSON with keys:
- "chosen_format": string
- "target_language": "hinglish" | "hindi" | "english"
- "viral_angle": string
- "visual_style": string
- "pacing_notes": string"""
    return call_llm_json(prompt, system_role="You are the Competitor & Viral Pattern Analyst Agent.")
