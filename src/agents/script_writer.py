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
    ctx = format_knowledge_context(knowledge, ["brand-voice", "cinematic-director"])
    comp_insight = research.get("competitor_insight", "")
    broll_hints = research.get("broll_keywords", [])

    from src.agents.style_cloner import get_viral_production_blueprint
    from src.config import OUTPUT_DIR, STATE_FILE
    import json as _json

    seed_id = 0
    if STATE_FILE.exists():
        try:
            seed_id = int(_json.loads(STATE_FILE.read_text(encoding="utf-8")).get("next_id", 0))
        except Exception:
            pass
    blueprint = get_viral_production_blueprint(seed_id, research=research)

    history_file = OUTPUT_DIR / "reel_history_20.json"
    last_20: list[dict[str, Any]] = []
    if history_file.exists():
        try:
            last_20 = _json.loads(history_file.read_text(encoding="utf-8"))[-20:]
        except Exception:
            last_20 = []
    used_formats = {h.get("story_format", "") for h in last_20[-5:]}
    diverse_formats = [
        "Cinematic micro-story", "Psychological twist", "Mystery & suspense",
        "Unexpected comedy", "Futuristic concept", "Visual experiment",
        "POV storytelling", "Miniature world", "Before-and-after transformation",
        "Unexpected tech fact", "Surreal AI visual", "Documentary-style",
        "Creative visual metaphor", "Character-driven office story",
    ]
    fresh_formats = [f for f in diverse_formats if f not in used_formats] or diverse_formats
    chosen_format = fresh_formats[seed_id % len(fresh_formats)]
    history_summary = [f"{h.get('story_format')}: {h.get('hook', '')[:65]}" for h in last_20[-10:]]

    cabin_rule = ""
    if "Office Cabin" in blueprint.get("creative_direction", "") or chosen_format == "Character-driven office story":
        cabin_rule = (
            "\nOFFICE CABIN MODE: Show TWO young Indian tech founders sitting in a sleek glass office cabin with laptops & coffee — quick 10s sharp exchange revealing the real tech/AI solution."
        )
    cta_pool = [
        "Follow for more real-world builds!",
        "Need this for your business? DM 'BUILD'!",
        "Which one: Manual or AI? Comment below!",
        "Share with a founder who needs this!",
    ]
    chosen_cta = cta_pool[seed_id % len(cta_pool)]

    prompt = f"""{ctx}

MODELED VIRAL REEL PRODUCTION BLUEPRINT ({blueprint['creator']} — {blueprint['style']}):
- Visual Theme: {blueprint['visual_theme']}
- Graphics Style: {blueprint['graphics_style']}
- Editing Pace: {blueprint['editing_pace']}
- Voice Effect: {blueprint['voice_effect']}
- Video Effect: {blueprint['video_effect']}
- SFX Style: {blueprint['sfx_style']}
- Winning Hook Pattern: {blueprint['hook_pattern']}
- Why It Went Viral: {blueprint['why_viral']}

TOPIC: {research['selected_topic']}
COMPETITOR INSIGHT: {comp_insight}
KEY FACTS: {research.get('key_facts', [])}
B-ROLL VISUAL HINTS: {broll_hints}
FORMAT: {analysis['chosen_format']}
VISUAL STYLE: {analysis['visual_style']}
CHOSEN HOOK: {hooks['best_hook']}
TARGET LANGUAGE: {lang.upper()}

SELECTED CREATIVE FORMAT (MANDATORY — DO NOT REPEAT LAST 10): {chosen_format}
PREVIOUS REELS TO AVOID REPEATING (hook, story, opening, ending): {history_summary}

Write an EXACT ~10-second Instagram Reel & YouTube Short script strictly in {lang.upper()} (20-28 words TOTAL across 3 tight scenes, natural conversational Hinglish — NEVER repeat previous hooks/endings, NEVER invent fake stats, and use ONE clear CTA).
STRICT 10-SECOND 3-SCENE STRUCTURE:
- Scene 1 (0-3s) BEGINNING / SCROLL-STOP HOOK: Visual surprise, character action, camera movement, SFX.
- Scene 2 (3-7s) MIDDLE / ESCALATION: Transformation, live concept/demo, transition, camera movement, SFX.
- Scene 3 (7-10s) PAYOFF / TWIST / ENDING: Memorable reveal + "{chosen_cta}".
KLING VISUAL PROMPT RULE: In `visual`, specify Subject & Environment, Character consistency, Camera Angle & Movement, Lighting, Visual Style, Motion, Background, 9:16, and Negative instructions (`no text, no watermark`) — NEVER ask Kling to draw readable code or buttons.{cabin_rule}
Return JSON with keys:
- "title": string
- "story_format": "{chosen_format}"
- "editing_genre": one of ["cinematic_documentary", "thriller", "emotional_storytelling", "technology_explainer", "futuristic_storytelling", "fast_paced_educational"] (pick the genre that best fits the story — DO NOT use the same genre repeatedly)
- "cover_text": string (3-5 bold words for Reel cover)
- "duration_seconds": 10
- "music_style": string
- "visual_theme": "{blueprint['visual_theme']}" (or one of ["editorial_code_kit", "graph_kinetic", "pycode_ide", "hud_roadmap", "cream_flow_3d", "ai_character_story"])
- "voice_effect": "{blueprint['voice_effect']}" (one of ["energetic_creator", "deep_authority", "fast_explainer"])
- "video_effect": "{blueprint['video_effect']}" (one of ["dynamic_pan_zoom", "punch_zoom_shake", "smooth_blueprint_glide"])
- "sfx_style": "{blueprint['sfx_style']}" (one of ["pop_whoosh_every_cut", "whoosh_heavy", "minimal_pop"])
- "modeled_creator": "{blueprint['creator']}"
- "hook": string
- "scenes": list of 3 objects (0-3s, 3-7s, 7-10s), each with:
  - "time": string
  - "spoken": string (6-10 conversational Hinglish words matching that time window)
  - "on_screen_text": string (2-4 punchy words)
  - "visual": string (detailed 9:16 Kling prompt: subject, environment, camera angle/motion, lighting, continuity, no text)
  - "broll_query": string (3-4 word English B-roll query matching this scene)
  - "layout_type": one of ["reference_split", "terminal_code", "before_after", "cta_card"] (Scene 1: "reference_split" or "before_after", Scene 2: "terminal_code", Scene 3: "before_after" or "cta_card")
  - "code_lines": list of 3-4 short real code/CLI lines for "terminal_code" scene (e.g. ["from fastapi import FastAPI", "data = ai.parse(pdf_bytes)", "db.save(data)"])
  - "before_text": short problem string for "before_after" (e.g. "Manual 2 hrs typing")
  - "after_text": short outcome string for "before_after" (e.g. "1-click automated JSON")
  - "card_badge": string (2-3 uppercase words)
  - "card_title": string (3-5 words)
  - "card_metric": string (short outcome or CTA)
- "caption": string (ready to paste on Instagram)
- "hashtags": list of 6-8 hashtag strings"""
    res = call_llm_json(prompt, system_role="You are the Instagram Reel Script Writer & Creative Director Agent.")
    res.setdefault("visual_theme", blueprint["visual_theme"])
    res.setdefault("story_format", chosen_format)
    res.setdefault("voice_effect", blueprint["voice_effect"])
    res.setdefault("video_effect", blueprint["video_effect"])
    res.setdefault("sfx_style", blueprint["sfx_style"])
    res.setdefault("modeled_creator", blueprint["creator"])
    try:
        last_20.append({
            "title": res.get("title", ""),
            "story_format": res.get("story_format", chosen_format),
            "hook": res.get("hook", ""),
            "visual_theme": res.get("visual_theme", ""),
            "cta": chosen_cta,
        })
        history_file.parent.mkdir(parents=True, exist_ok=True)
        history_file.write_text(_json.dumps(last_20[-20:], indent=2, ensure_ascii=False), encoding="utf-8")
    except Exception:
        pass
    return res
