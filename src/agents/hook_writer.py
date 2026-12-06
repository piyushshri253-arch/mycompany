"""Agent 3: Hook & Angle Generator (0-3 Second Scroll-Stoppers)."""

from __future__ import annotations

from typing import Any

from src.knowledge_loader import format_knowledge_context
from src.llm import call_llm_json, is_demo_mode


def run_hook_writer(
    research: dict[str, Any],
    analysis: dict[str, Any],
    knowledge: dict[str, str],
) -> dict[str, Any]:
    """Generate 5 Hinglish/English hooks and select the strongest one."""
    if is_demo_mode():
        topic = research["selected_topic"]
        hooks = [
            f"Developers abhi bhi manually yeh kar rahe hain, jabki '{topic[:42]}' isko automate kar sakta hai.",
            f"AI mein ek naya update aaya hai — '{topic[:45]}' har builder ko try karna chahiye.",
            f"Sirf 3 steps mein samjho '{topic[:40]}' aapka ghanton ka kaam kaise bachayega.",
            f"Agar aap coding ya AI workflows banate ho, toh is naye trend ko miss mat karna.",
            f"Log is naye AI workflow ko dekh kar shocked hain — dekho yeh kaise kaam karta hai.",
        ]
        return {
            "candidates": hooks,
            "best_hook": hooks[0],
            "hook_reason": "Calls out the developer's daily manual pain point in natural Hinglish within 3 seconds.",
        }

    lang = analysis.get("target_language", "hinglish")
    ctx = format_knowledge_context(knowledge, ["hooks", "brand-voice", "audience"])
    prompt = f"""{ctx}

TOPIC: {research['selected_topic']}
ANGLE: {analysis['viral_angle']}
FORMAT: {analysis['chosen_format']}
TARGET LANGUAGE: {lang.upper()}

Write 5 scroll-stopping 0-3 second Instagram Reel hooks strictly in {lang.upper()}, using 5 DIFFERENT high-reach educational angles:
1. Practical How-To / Prompt Hack ("How to do [Skill] using [AI/Python/React] — BEST setup/prompt!")
2. New Market AI / GitHub Feature Reveal ("Developers/Founders miss kar rahe hain yeh naya [Tool/Framework] update...")
3. Step-by-Step Roadmap / Setup Guide ("[Tech Stack] sikhne ya install karne ka sabse fast 3-step roadmap")
4. Common Dev/Builder Mistake ("90% log [React/Python/AI Agent] build karte waqt yeh galti karte hain...")
5. Live System Build ("Dekho sirf 1 workflow se yeh full [App/Agent] kaise kaam karta hai...")

CRITICAL: NEVER use cliché hooks about Excel, WhatsApp, or generic templates. Make the hook educational, practical, and share/save-worthy!
Then pick the single strongest hook.
Return JSON with keys:
- "candidates": list of 5 strings
- "best_hook": string
- "hook_reason": string"""
    return call_llm_json(prompt, system_role="You are the Viral Hook Writer Agent.")
