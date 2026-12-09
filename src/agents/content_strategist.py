"""Phase 4: Viral Content Strategist Agent (5-Angle Scoring & Factual Angle Selection)."""

from __future__ import annotations

import json
from typing import Any

from src.agents.deep_research_engine import load_content_history
from src.llm import call_llm_json, is_demo_mode

STORYTELLING_FRAMEWORKS = [
    "Investigative Breakdown (Myth vs Fact)",
    "Live Build Case Study (Problem -> Architecture -> Result)",
    "Behind-the-Scenes Engineering Twist",
    "Contrarian Industry Insight",
    "Step-by-Step Practical Playbook",
    "Timeline Evolution (Old Way vs New Stack)",
]


def select_best_content_angle(
    topic: str,
    factual_dossier: dict[str, Any],
    video_analysis: dict[str, Any],
    perf_feedback: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Generate 5 distinct content angles, score across 9 criteria, and select the strongest fact-backed angle."""
    history = load_content_history()
    recent_patterns = [h.get("storytelling_pattern", "") for h in history[-4:] if h.get("storytelling_pattern")]
    fresh_frameworks = [f for f in STORYTELLING_FRAMEWORKS if f not in recent_patterns] or STORYTELLING_FRAMEWORKS

    if is_demo_mode():
        chosen_fw = fresh_frameworks[0]
        angles = [
            {
                "angle": f"{chosen_fw}: Practical engineering breakdown of {topic}",
                "storytelling_pattern": chosen_fw,
                "factual_support": True,
                "scores": {"audience_relevance": 9, "curiosity": 8, "emotional_appeal": 7, "novelty": 8, "shareability": 8, "search_interest": 8, "available_research": 8, "storytelling_potential": 9, "timeliness": 8},
                "total_score": 73,
            }
        ]
        return {"angles": angles, "selected_angle": angles[0], "reason": "Offline demo mode selection."}

    facts_summary = json.dumps(factual_dossier.get("confirmed_facts", [])[:5], indent=2, ensure_ascii=False)
    gaps_summary = json.dumps(video_analysis.get("patterns", {}).get("missing_gaps_to_beat", []), ensure_ascii=False)
    perf_summary = json.dumps((perf_feedback or {}).get("top_hooks", []), ensure_ascii=False)

    comp_gaps: list[str] = []
    try:
        from src.agents.competitor_intelligence import load_latest_competitor_insights
        ci = load_latest_competitor_insights()
        comp_gaps = (ci.get("landscape") or {}).get("content_gaps", [])[:4]
    except Exception:
        pass

    prompt = f"""You are the Viral Content Strategist Agent.
TOPIC: "{topic}"
VERIFIED FACTS:
{facts_summary}

COMPETITOR VIDEO GAPS TO BEAT: {gaps_summary}
COMPETITOR LANDSCAPE GAPS: {comp_gaps}
RECENT PATTERNS TO AVOID REPEATING: {recent_patterns}
PROVEN TOP HOOKS ON THIS ACCOUNT: {perf_summary}
SUGGESTED FRESH FRAMEWORKS: {fresh_frameworks}

Generate EXACTLY 5 DIFFERENT content angles for a 1-3 minute Instagram Reel.
Score each angle 1-10 on ALL 9 criteria:
- audience_relevance, curiosity, emotional_appeal, novelty, shareability, search_interest, available_research, storytelling_potential, timeliness.
CRITICAL RULE:
- Do NOT pick a sensational angle if `factual_support` is false.
- Do NOT repeat `RECENT PATTERNS TO AVOID REPEATING`.

Return JSON with keys:
- "angles": list of 5 objects, each with:
  - "angle": string
  - "storytelling_pattern": string (choose from fresh frameworks or propose a distinct one)
  - "hook_idea": string (specific non-generic curiosity hook)
  - "factual_support": boolean
  - "scores": {{"audience_relevance": int, "curiosity": int, "emotional_appeal": int, "novelty": int, "shareability": int, "search_interest": int, "available_research": int, "storytelling_potential": int, "timeliness": int}}
  - "total_score": integer (sum of the 9 scores, max 90)
- "selected_index": integer (0-4, index of strongest fact-backed angle)
- "selection_reason": string"""

    try:
        res = call_llm_json(prompt, system_role="You are the Viral Content Strategist Agent.")
        angles = res.get("angles") or []
        valid = [a for a in angles if a.get("factual_support", True)]
        pool = valid or angles
        best = max(pool, key=lambda a: int(a.get("total_score", 0))) if pool else {}
        return {
            "angles": angles,
            "selected_angle": best,
            "reason": res.get("selection_reason", ""),
        }
    except Exception:
        fallback_fw = fresh_frameworks[0]
        best = {
            "angle": f"{fallback_fw} on {topic}",
            "storytelling_pattern": fallback_fw,
            "hook_idea": f"Zyadatar log {topic} mein ek basic galti karte hain — dekho asli system kaise kaam karta hai.",
            "factual_support": True,
            "total_score": 70,
        }
        return {"angles": [best], "selected_angle": best, "reason": "Fallback selection."}
