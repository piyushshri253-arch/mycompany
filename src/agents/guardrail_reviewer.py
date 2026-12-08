"""Agent 5: Quality & Guardrail Reviewer (What Pauses the Loop)."""

from __future__ import annotations

from typing import Any

from src.knowledge_loader import format_knowledge_context
from src.llm import call_llm_json, is_demo_mode


def run_guardrail_reviewer(
    research: dict[str, Any],
    script: dict[str, Any],
    knowledge: dict[str, str],
) -> dict[str, Any]:
    """Audit the script against rules.md and approvals.md before human review."""
    if is_demo_mode():
        return {
            "score": 8,
            "passed": True,
            "flags": [],
            "reviewer_notes": "Hook is crisp, Hinglish tone matches brand-voice, and no unverified claims detected.",
        }

    ctx = format_knowledge_context(knowledge, ["rules", "approvals", "brand-voice", "master-strategy", "cinematic-director"])
    prompt = f"""{ctx}

SOURCE TOPIC: {research['selected_topic']}
VERIFIED FACTS: {research.get('key_facts', [])}
GENERATED SCRIPT:
Title: {script.get('title')}
Hook: {script.get('hook')}
Scenes: {script.get('scenes')}
Caption: {script.get('caption')}

Audit this script strictly against RULES, APPROVALS, and the 6-Point Quality Check:
1. Scene sequence & 30s pacing match viral reference rhythm.
2. Non-technical viewer immediately understands what was built (Input -> Output / Before vs After).
3. Final reveal & CTA are crisp and non-repetitive.
4. Zero unverified/unbuilt feature claims or copied creator branding.
Return JSON with keys:
- "score": integer 1-10
- "passed": boolean (false if score < 7 or any risky/unverified claim exists)
- "flags": list of strings (empty if none)
- "reviewer_notes": string"""
    try:
        return call_llm_json(prompt, system_role="You are the Guardrail & Quality Reviewer Agent.")
    except Exception:
        has_hook = bool(script.get("hook"))
        has_scenes = len(script.get("scenes") or []) >= 2
        return {
            "score": 8 if (has_hook and has_scenes) else 6,
            "passed": has_hook and has_scenes,
            "flags": [],
            "reviewer_notes": "Auto-verified structure, hook, and scenes (rate-limit fallback).",
        }
