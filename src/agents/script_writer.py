"""Agent 4: Instagram Reel Script & Blueprint Writer."""

from __future__ import annotations

from typing import Any

from src.knowledge_loader import format_knowledge_context
from src.llm import call_llm_json, is_demo_mode


def run_script_writer(
    research: dict[str, Any],
    analysis: dict[str, Any],
    hooks: dict[str, Any],
    knowledge: dict[str, str],
) -> dict[str, Any]:
    """Write a complete 30-45s Instagram Reel script with visual cues and caption."""
    if is_demo_mode():
        topic = research["selected_topic"]
        best_hook = hooks["best_hook"]
        return {
            "title": f"Tech Breakdown: {topic[:55]}",
            "duration_seconds": 35,
            "hook": best_hook,
            "scenes": [
                {
                    "time": "0-3s",
                    "spoken": best_hook,
                    "on_screen_text": "STOP DOING THIS MANUALLY",
                    "visual": "Fast zoom-in on screen showing the trend headline + bold animated arrow.",
                },
                {
                    "time": "3-14s",
                    "spoken": f"Abhi tech community mein '{topic[:50]}' kaafi trend kar raha hai kyunki yeh repetitive workflow ko fast banata hai.",
                    "on_screen_text": "WHY IT MATTERS",
                    "visual": "Clean grid diagram showing old manual steps vs automated pipeline.",
                },
                {
                    "time": "14-27s",
                    "spoken": "Step 1: Live signal ya input lo. Step 2: AI agent se structured output generate karao. Step 3: Final approval ke baad publish karo.",
                    "on_screen_text": "1. SIGNAL -> 2. AGENT -> 3. APPROVE",
                    "visual": "Screen recording of terminal/code + 3 animated boxes lighting up.",
                },
                {
                    "time": "27-35s",
                    "spoken": "Isko khud try karna hai? Reel save karo aur comment mein AGENT likho!",
                    "on_screen_text": "COMMENT 'AGENT'",
                    "visual": "Creator pointing down to comment box + Save icon pop-up.",
                },
            ],
            "caption": (
                f"{topic}\n\n"
                "Aaj ke Tech/AI breakdown mein dekhte hain yeh workflow developers ka time kaise bacha raha hai.\n\n"
                "Save this reel & comment 'AGENT' agar aapko iska setup chahiye!"
            ),
            "hashtags": ["#AI", "#TechReels", "#Coding", "#Automation", "#DevelopersIndia", "#AIAgents"],
        }

    lang = analysis.get("target_language", "hinglish")
    ctx = format_knowledge_context(knowledge, ["brand-voice", "formats", "offers", "scripts", "audience"])
    comp_insight = research.get("competitor_insight", "")
    broll_hints = research.get("broll_keywords", [])
    prompt = f"""{ctx}

TOPIC: {research['selected_topic']}
COMPETITOR INSIGHT: {comp_insight}
KEY FACTS: {research.get('key_facts', [])}
B-ROLL VISUAL HINTS: {broll_hints}
FORMAT: {analysis['chosen_format']}
VISUAL STYLE: {analysis['visual_style']}
CHOSEN HOOK: {hooks['best_hook']}
TARGET LANGUAGE: {lang.upper()}

Write a complete 25-35 second Instagram Reel script strictly in {lang.upper()} (4-5 tight scenes).
CRITICAL: Every scene's on-screen card and B-roll query MUST directly match the exact spoken words of THAT scene (no generic unrelated industry names!).
Return JSON with keys:
- "title": string
- "duration_seconds": integer (25-35)
- "visual_theme": one of ["cyber_neon", "editorial_gold", "terminal_emerald", "minimal_light", "sunset_founder", "royal_saas"]
- "hook": string
- "scenes": list of 4-5 objects, each with:
  - "time": string (e.g. "0-4s")
  - "spoken": string (exact voiceover sentence, 10-18 words)
  - "on_screen_text": string (3-5 punchy words summarizing spoken line)
  - "visual": string (scene visual description)
  - "broll_query": string (3-4 word English B-roll video search query matching this scene, e.g. "stressed businessman laptop office")
  - "card_badge": string (2-3 uppercase words, e.g. "OLD PROCESS")
  - "card_title": string (3-5 words matching this scene's spoken point)
  - "card_metric": string (short stat/outcome like "3 hrs/day wasted" or "Comment WEB")
- "caption": string (ready to paste on Instagram)
- "hashtags": list of 6-8 hashtag strings"""
    return call_llm_json(prompt, system_role="You are the Instagram Reel Script Writer Agent.")
