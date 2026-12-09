"""Phase 6: Independent Script Quality Critic Agent with up to 3 Revision Cycles."""

from __future__ import annotations

import copy
import json
from typing import Any

from src.knowledge_loader import format_knowledge_context
from src.llm import call_llm_json, is_demo_mode


def run_guardrail_reviewer(
    research: dict[str, Any],
    script: dict[str, Any],
    knowledge: dict[str, str],
) -> dict[str, Any]:
    """Evaluate a 1-3 min script across all 10 editorial, factual & retention criteria without inflating scores."""
    if is_demo_mode():
        scenes = script.get("scenes") or []
        has_hook = bool(script.get("hook"))
        return {
            "score": 8 if (has_hook and len(scenes) >= 4) else 6,
            "originality_score": 8,
            "storytelling_score": 8,
            "factual_support_score": 8,
            "passed": has_hook and len(scenes) >= 4,
            "weak_scene_numbers": [],
            "flags": [],
            "reviewer_notes": "Demo mode evaluation: structure, hook, and scene progression verified.",
        }

    ctx = format_knowledge_context(knowledge, ["rules", "approvals", "brand-voice"])
    dossier = research.get("factual_dossier") or {}
    confirmed_facts = dossier.get("confirmed_facts") or research.get("key_facts") or []

    prompt = f"""{ctx}

Evaluate this 1-3 minute Instagram Reel script strictly and honestly. NEVER inflate scores.

TOPIC: {research.get('selected_topic')}
CONFIRMED FACTS: {json.dumps(confirmed_facts[:6], ensure_ascii=False)}
SCRIPT:
Title: {script.get('title')}
Duration: {script.get('duration_seconds')}s
Hook: {script.get('hook')}
Scenes: {json.dumps(script.get('scenes', []), ensure_ascii=False)}

EVALUATE ALL 10 CRITERIA:
1. Is the opening (0-5s) genuinely interesting without generic filler?
2. Is the topic genuinely researched?
3. Are factual claims supported by CONFIRMED FACTS (zero invented stats)?
4. Is the storytelling original?
5. Does the narrative progress logically (Hook -> Context -> Development -> Retention -> Payoff -> Ending)?
6. Are there boring or repetitive sections?
7. Is the language natural & conversational?
8. Does it maintain attention with meaningful curiosity gaps?
9. Does the conclusion deliver the exact payoff promised by the hook?
10. Is the script suitable for a 1-3 minute Reel (65-180s, ~150+ words)?

Return JSON with keys:
- "score": integer 1-10 (overall quality)
- "originality_score": integer 1-10
- "storytelling_score": integer 1-10
- "factual_support_score": integer 1-10
- "passed": boolean (true ONLY if score >= 8 AND originality_score >= 8 AND storytelling_score >= 8 AND factual_support_score >= 8)
- "weak_scene_numbers": list of integers (scene numbers needing rewrite, empty if none)
- "flags": list of specific flaws
- "reviewer_notes": string (actionable rewrite instructions for weak scenes)"""

    try:
        return call_llm_json(prompt, system_role="You are the Independent Script Quality Critic Agent.")
    except Exception as exc:
        return {
            "score": 5,
            "originality_score": 5,
            "storytelling_score": 5,
            "factual_support_score": 5,
            "passed": False,
            "weak_scene_numbers": [1],
            "flags": [f"Critic call failed: {exc}"],
            "reviewer_notes": "Could not verify script quality due to LLM error; requires retry or manual review.",
        }


def critique_and_revise_script(
    research: dict[str, Any],
    initial_script: dict[str, Any],
    knowledge: dict[str, str],
    max_cycles: int = 3,
) -> tuple[dict[str, Any], dict[str, Any], list[dict[str, Any]]]:
    """Run up to 3 Critic -> Weak-Paragraph Rewrite cycles and return (final_script, final_review, versions)."""
    versions: list[dict[str, Any]] = []
    current = copy.deepcopy(initial_script)
    review = run_guardrail_reviewer(research, current, knowledge)
    versions.append({"version": 1, "score": review.get("score", 0), "passed": review.get("passed", False), "notes": review.get("reviewer_notes", ""), "script": copy.deepcopy(current)})

    if is_demo_mode():
        return current, review, versions

    for cycle in range(2, max_cycles + 1):
        if review.get("passed") and int(review.get("score", 0)) >= 8:
            break

        weak_nums = review.get("weak_scene_numbers") or []
        flags = review.get("flags") or []
        notes = review.get("reviewer_notes") or "Strengthen hook, factual grounding, and narrative payoff."
        facts = (research.get("factual_dossier") or {}).get("confirmed_facts") or []

        rewrite_prompt = f"""You are rewriting ONLY the weak parts of this 1-3 minute Reel script to fix the Critic's findings.
CRITIC FLAGS: {flags}
WEAK SCENES: {weak_nums}
CRITIC NOTES: {notes}
CONFIRMED FACTS (DO NOT INVENT STATS): {json.dumps(facts[:6], ensure_ascii=False)}

CURRENT SCRIPT:
{json.dumps(current, indent=2, ensure_ascii=False)}

Return the complete improved script JSON keeping the exact same schema (`title`, `hook`, `duration_seconds`, `scenes` with storyboard fields, `caption`, `hashtags`)."""
        try:
            revised = call_llm_json(rewrite_prompt, system_role="You are the Senior Script Revision Editor.")
            if isinstance(revised, dict) and revised.get("scenes"):
                current = revised
        except Exception:
            break

        review = run_guardrail_reviewer(research, current, knowledge)
        versions.append({
            "version": cycle,
            "score": review.get("score", 0),
            "passed": review.get("passed", False),
            "notes": review.get("reviewer_notes", ""),
            "script": copy.deepcopy(current),
        })

    return current, review, versions
