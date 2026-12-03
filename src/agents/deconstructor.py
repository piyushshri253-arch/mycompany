"""Content-OS 'Desmontar' Module: Deconstructs any viral topic or Reel transcript into a 5-card storyboard."""

from __future__ import annotations

from typing import Any

from src.llm import call_llm_json, is_demo_mode


def deconstruct_viral_reel(topic_or_transcript: str) -> dict[str, Any]:
    """Break a viral reference reel or topic into Hook + 5-Card Storyboard + Viral Pattern."""
    if is_demo_mode():
        return {
            "reference": topic_or_transcript,
            "extracted_hook": "Agar aap abhi bhi manual Excel par kaam kar rahe ho, toh aap roz 3 ghante waste kar rahe ho.",
            "why_it_works": "Calls out a daily relatable pain in <3 seconds and contrasts it with a visual solution.",
            "storyboard": [
                {"card": "1. GANCHO (0-3s)", "visual": "Messy Excel sheet vs sleek dark SaaS dashboard", "text": "Stop wasting 3 hrs/day"},
                {"card": "2. PROBLEMA (3-10s)", "visual": "Missed WhatsApp client messages", "text": "Manual tracking loses leads"},
                {"card": "3. GIRO (10-18s)", "visual": "Custom Web App 1-click automation", "text": "1 Custom Dashboard fixes it"},
                {"card": "4. PRUEBA (18-28s)", "visual": "Live KPI cards (+240% auto leads)", "text": "Real ROI for business owners"},
                {"card": "5. CTA (28-35s)", "visual": "Comment box pop-up", "text": "Comment WEB for Free Blueprint"},
            ],
        }

    prompt = f"""Deconstruct this viral Reel topic / transcript like Content-OS 'Desmontar':
"{topic_or_transcript}"

Return JSON with keys:
- "reference": short title
- "extracted_hook": crisp 0-3s Hinglish hook
- "why_it_works": 1-2 sentences explaining the psychological trigger
- "storyboard": list of 5 objects, each with "card" (e.g. "1. GANCHO (0-3s)"), "visual", "text" """
    return call_llm_json(prompt, system_role="You are the Content-OS Desmontar (Reel Deconstructor) Agent.")
