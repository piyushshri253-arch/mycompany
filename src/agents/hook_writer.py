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

Write 5 scroll-stopping 0-3 second Instagram Reel hooks strictly in {lang.upper()}, using 5 DIFFERENT angles:
1. Contrarian / Myth-Buster (e.g. why generic websites fail to convert leads)
2. Real AI Trend / Tool Breakdown (what's viral in AI right now for businesses)
3. Specific Niche Case Study (e.g. Clinic, Real Estate, D2C, Coaching)
4. Financial / Time Loss Callout (specific revenue or hours lost without automation)
5. Behind-the-Scenes Build ("Dekho 48 ghante mein yeh AI system kaise bana...")

CRITICAL: NEVER use cliché hooks like "Agar aapka business abhi bhi Excel par chal raha hai". Make the hook fresh and punchy!
Then pick the single strongest hook.
Return JSON with keys:
- "candidates": list of 5 strings
- "best_hook": string
- "hook_reason": string"""
    return call_llm_json(prompt, system_role="You are the Viral Hook Writer Agent.")
