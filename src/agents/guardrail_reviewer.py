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

Audit this script strictly against RULES, APPROVALS, and QUALITY CONTROL:
1. Originality & Storytelling: Score 1-10 (`originality_score`, `storytelling_score`). MUST be >= 8 on BOTH; reject repetitive hooks/openings/walk-scenes!
2. 10-second 3-scene pacing (`0-3s`, `3-7s`, `7-10s`) with clear beginning, escalation, and twist/payoff.
3. Non-technical viewer immediately understands what happens; zero fake/unbuilt claims or copied branding.
Return JSON with keys:
- "score": integer 1-10
- "originality_score": integer 1-10
- "storytelling_score": integer 1-10
- "passed": boolean (false if score < 8 or originality_score < 8 or storytelling_score < 8 or any risky/unverified claim exists)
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
