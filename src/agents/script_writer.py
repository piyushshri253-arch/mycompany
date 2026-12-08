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
    ctx = format_knowledge_context(knowledge, ["brand-voice", "master-strategy", "cinematic-director", "formats", "offers", "scripts", "audience"])
    comp_insight = research.get("competitor_insight", "")
    broll_hints = research.get("broll_keywords", [])

    from src.agents.style_cloner import get_viral_production_blueprint
    from src.config import STATE_FILE
    import json as _json

    seed_id = 0
    if STATE_FILE.exists():
        try:
            seed_id = int(_json.loads(STATE_FILE.read_text(encoding="utf-8")).get("next_id", 0))
        except Exception:
            pass
    blueprint = get_viral_production_blueprint(seed_id, research=research)

    cabin_rule = ""
    if "Office Cabin" in blueprint.get("creative_direction", "") or blueprint.get("visual_theme") == "ai_character_story":
        cabin_rule = (
            "\n5. OFFICE CABIN DISCUSSION MODE: Write the script as a sharp, natural 2-person conversation between TWO young Indian tech founders/women sitting in a sleek modern glass office cabin with laptops & coffee — Girl 1 asks the relatable tech/business myth/problem, Girl 2 reveals the exact Python/AI/GitHub solution. Make every scene's `visual` a detailed 9:16 cinematic camera prompt showing them in that luxury glass office cabin!"
        )
    cta_pool = [
        "Follow for more real-world coding projects — link & breakdown in caption!",
        "Need something like this for your business? DM me 'BUILD'!",
        "Want to automate your business workflow? Let's connect in DMs!",
        "Have a software or AI idea? I can turn it into production code — DM me!",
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

Write an EXACT 30-second Instagram Reel & YouTube Short script strictly in {lang.upper()} (45-60 words TOTAL across all 6 spoken lines, natural conversational Hinglish, simple for non-technical viewers — NEVER invent fake stats like "3x sales" or "35% boost", NEVER promise unbuilt free blueprints, and pick ONE primary CTA).
STRICT 30-SECOND 6-BEAT STRUCTURE (exact timestamps):
- Scene 1 (0-3s) CINEMATIC HOOK: Scroll-stopping first frame + sharp open loop.
- Scene 2 (3-7s) PROBLEM / CONCEPT: Relatable real-world business/dev bottleneck.
- Scene 3 (7-11s) DEVELOPMENT: Quick coding / stack sequence (Python, JS/TS, React/Next.js, PostgreSQL, AI APIs).
- Scene 4 (11-23s) LIVE DEMO: Strongest visual transformation (Input -> Output / Before vs After).
- Scene 5 (23-27s) PRACTICAL BENEFIT: Clear real-world value (no fake revenue claims).
- Scene 6 (27-30s) ONE PRIMARY CTA: "{chosen_cta}" (keep ONE clear CTA in caption too).
KLING VISUAL PROMPT RULE: In `visual`, describe Subject, Environment, Movement, Camera Angle/Push-in, Lighting, Materials/Textures, 9:16 — NEVER ask Kling to draw readable text, code, or complex buttons.{cabin_rule}
Return JSON with keys:
- "title": string
- "cover_text": string (3-5 bold words for Reel cover)
- "duration_seconds": 30
- "music_style": string (e.g. "Upbeat lo-fi tech / electronic pulse")
- "visual_theme": "{blueprint['visual_theme']}" (or one of ["editorial_code_kit", "graph_kinetic", "pycode_ide", "hud_roadmap", "cream_flow_3d", "deep_dive_3d"])
- "voice_effect": "{blueprint['voice_effect']}" (one of ["energetic_creator", "deep_authority", "fast_explainer"])
- "video_effect": "{blueprint['video_effect']}" (one of ["dynamic_pan_zoom", "punch_zoom_shake", "smooth_blueprint_glide"])
- "sfx_style": "{blueprint['sfx_style']}" (one of ["pop_whoosh_every_cut", "whoosh_heavy", "minimal_pop"])
- "modeled_creator": "{blueprint['creator']}"
- "hook": string
- "scenes": list of 6 objects (covering 0-3s, 3-7s, 7-12s, 12-24s, 24-27s, 27-30s), each with:
  - "time": string
  - "spoken": string (exact conversational Hinglish voiceover, 8-16 words matching that time window)
  - "on_screen_text": string (3-5 punchy words)
  - "visual": string (exact visual/UI/coding shot + zoom/transition matching {blueprint['graphics_style']})
  - "broll_query": string (3-4 word English B-roll query matching this scene)
  - "card_badge": string (2-3 uppercase words)
  - "card_title": string (3-5 words)
  - "card_metric": string (short stat/outcome like "3 hrs/day wasted" or "Comment WEB")
- "caption": string (ready to paste on Instagram)
- "hashtags": list of 6-8 hashtag strings"""
    res = call_llm_json(prompt, system_role="You are the Instagram Reel Script Writer Agent.")
    res.setdefault("visual_theme", blueprint["visual_theme"])
    res.setdefault("voice_effect", blueprint["voice_effect"])
    res.setdefault("video_effect", blueprint["video_effect"])
    res.setdefault("sfx_style", blueprint["sfx_style"])
    res.setdefault("modeled_creator", blueprint["creator"])
    return res
