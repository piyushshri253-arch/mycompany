"""Phase 5 & 8: Professional 1-3 Minute Instagram Reel Script Writer & Visual Storyboard Generator."""

from __future__ import annotations

import json
from typing import Any

from src.agents.deep_research_engine import check_repetition, load_content_history
from src.knowledge_loader import format_knowledge_context
from src.llm import call_llm_json, is_demo_mode


def run_script_writer(
    research: dict[str, Any],
    analysis: dict[str, Any],
    hooks: dict[str, Any],
    knowledge: dict[str, str],
) -> dict[str, Any]:
    """Write an original 1-3 minute (65-140s) Instagram Reel script + scene-by-scene storyboard."""
    topic = research.get("selected_topic", "Custom AI & Web Automation")
    dossier = research.get("factual_dossier") or {}
    video_analysis = research.get("video_analysis") or {}
    strategy = research.get("strategy") or {}
    selected_angle = strategy.get("selected_angle") or {}

    if is_demo_mode():
        best_hook = selected_angle.get("hook_idea") or hooks.get("best_hook") or f"Most teams waste hours on {topic[:40]}."
        return {
            "title": f"{topic[:55]}",
            "duration_seconds": 75,
            "story_format": selected_angle.get("storytelling_pattern", "Investigative Breakdown"),
            "editing_genre": "technology_explainer",
            "hook": best_hook,
            "scenes": [
                {
                    "scene_number": 1, "time": "0-5s", "duration": 5, "stage": "Opening Hook",
                    "spoken": best_hook, "narration": best_hook, "subtitle_text": best_hook,
                    "on_screen_text": "THE HIDDEN BOTTLENECK",
                    "visual": "Close-up of engineer staring at cluttered terminal logs in moody studio lighting",
                    "visual_concept": "Moody hook shot revealing the core bottleneck",
                    "camera_angle": "Eye-level close-up", "camera_movement": "Slow push-in",
                    "environment": "Dark developer workstation", "supporting_graphics": "Split Before/After wipe",
                    "sfx": "bass_hit", "transition": "fadeblack",
                    "broll_query": "developer stressed dark screen", "layout_type": "before_after",
                    "before_text": "Manual Workflow", "after_text": "Automated Pipeline",
                    "card_badge": "HOOK", "card_title": "The Real Problem", "card_metric": "0-5s",
                },
                {
                    "scene_number": 2, "time": "5-20s", "duration": 15, "stage": "Context",
                    "spoken": f"Aaj kal har business aur developer {topic[:45]} ke peeche bhaag raha hai, par 80 percent setups sirf surface tools par ruk jaate hain.",
                    "narration": f"Aaj kal har business aur developer {topic[:45]} ke peeche bhaag raha hai, par zyada log surface tools par ruk jaate hain.",
                    "subtitle_text": "Why standard setups fail in production",
                    "on_screen_text": "WHY IT MATTERS",
                    "visual": "Over-the-shoulder shot of architecture diagram lighting up on monitor",
                    "visual_concept": "Context diagram comparing fragile scripts vs production pipelines",
                    "camera_angle": "Over-the-shoulder", "camera_movement": "Pan right",
                    "environment": "Minimalist studio desk", "supporting_graphics": "Minimal lower-third",
                    "sfx": "whoosh", "transition": "slideleft",
                    "broll_query": "software engineer laptop office", "layout_type": "minimal_cinematic_lower_third",
                    "card_badge": "CONTEXT", "card_title": "Production Gap", "card_metric": "Real Impact",
                },
                {
                    "scene_number": 3, "time": "20-45s", "duration": 25, "stage": "Story Development",
                    "spoken": "Asli farq tab aata hai jab aap raw input ko direct structured schema aur verified database pipeline se jodte ho.",
                    "narration": "Asli farq tab aata hai jab aap raw input ko direct structured schema aur verified database pipeline se jodte ho.",
                    "subtitle_text": "Raw input to structured database schema",
                    "on_screen_text": "LIVE ARCHITECTURE",
                    "visual": "Dark glass terminal typing out clean Python validation and database insert code",
                    "visual_concept": "Live animated code execution showing real parsing",
                    "camera_angle": "Straight-on macro", "camera_movement": "Push-in",
                    "environment": "Dark IDE screen", "supporting_graphics": "Animated terminal typing",
                    "sfx": "type_tick", "transition": "wipeup",
                    "broll_query": "python code dark terminal", "layout_type": "terminal_code",
                    "code_lines": ["data = parse_input(payload)", "validated = Schema(**data)", "db.upsert('records', validated)", "STATUS: 200 OK"],
                    "card_badge": "BUILD", "card_title": "Core Pipeline", "card_metric": "Python + SQL",
                },
                {
                    "scene_number": 4, "time": "45-62s", "duration": 17, "stage": "Payoff",
                    "spoken": "Result? Jo kaam pehle ghanton leta tha, woh ab reliable validation ke saath seconds mein complete hota hai.",
                    "narration": "Result? Jo kaam pehle ghanton leta tha, woh ab reliable validation ke saath seconds mein complete hota hai.",
                    "subtitle_text": "Reliable execution in seconds",
                    "on_screen_text": "THE PAYOFF",
                    "visual": "Animated glowing data packets flowing cleanly from Input to Engine to Database",
                    "visual_concept": "Data flow particle animation proving end-to-end speed",
                    "camera_angle": "Wide studio", "camera_movement": "Pull back",
                    "environment": "Sleek analytics command center", "supporting_graphics": "Data flow particles",
                    "sfx": "pop", "transition": "smoothleft",
                    "broll_query": "modern analytics dashboard screen", "layout_type": "data_flow_particles",
                    "card_badge": "PAYOFF", "card_title": "Verified Result", "card_metric": "Production Ready",
                },
                {
                    "scene_number": 5, "time": "62-75s", "duration": 13, "stage": "Ending & CTA",
                    "spoken": "Agar aapko apne business ke liye aisa custom system chahiye, toh comment mein BUILD likho.",
                    "narration": "Agar aapko apne business ke liye aisa custom system chahiye, toh comment mein BUILD likho.",
                    "subtitle_text": "Comment BUILD for custom setup",
                    "on_screen_text": "COMMENT 'BUILD'",
                    "visual": "Clean analytics monitor glowing in studio with subtle call-to-action overlay",
                    "visual_concept": "Memorable ending frame with natural CTA",
                    "camera_angle": "Medium close-up", "camera_movement": "Parallax drift",
                    "environment": "Modern developer workspace", "supporting_graphics": "HUD telemetry overlay",
                    "sfx": "pop", "transition": "dissolve",
                    "broll_query": "tech founder laptop studio", "layout_type": "cta_card",
                    "card_badge": "NEXT STEP", "card_title": "Custom Build", "card_metric": "Comment BUILD",
                },
            ],
            "caption": f"{topic}\n\nVerified breakdown & real architecture.\nComment 'BUILD' if you want this implemented for your business.",
            "hashtags": ["#SoftwareEngineering", "#AIAutomation", "#Python", "#NextJS", "#TechIndia", "#BuildInPublic"],
        }

    lang = analysis.get("target_language", "hinglish")
    ctx = format_knowledge_context(knowledge, ["brand-voice", "cinematic-director"])
    history = load_content_history()
    avoid_summary = [
        {"topic": h.get("topic"), "hook": h.get("hook"), "pattern": h.get("storytelling_pattern"), "conclusion": h.get("conclusion")}
        for h in history[-12:]
    ]
    rep_check = check_repetition(topic, selected_angle.get("hook_idea", ""), selected_angle.get("storytelling_pattern", ""))

    facts_json = json.dumps(dossier.get("confirmed_facts", [])[:6], indent=2, ensure_ascii=False)
    interps_json = json.dumps(dossier.get("expert_interpretations", [])[:3], ensure_ascii=False)
    ref_patterns = json.dumps(video_analysis.get("patterns", {}), indent=2, ensure_ascii=False)

    # Determine Growth & Client Acquisition Script Mode (A: Follow Magnet, B: Client Magnet, C: Authority Builder)
    topic_low = topic.lower()
    if any(k in topic_low for k in ("business", "clinic", "agency", "invoice", "crm", "erp", "chatbot", "receptionist", "lead", "appointment", "ecommerce", "workflow", "automation")):
        script_mode = "MODE B — CLIENT MAGNET (Business Pain -> Working Software Demo -> DM 'AUTOMATION' CTA)"
        mode_cta = "DM 'AUTOMATION' if your business wants to automate this workflow."
    elif any(k in topic_low for k in ("saas", "full-stack", "rag", "platform", "dashboard", "architecture", "system", "pipeline")):
        script_mode = "MODE C — AUTHORITY BUILDER (Complete Software Build -> Live UI/DB/AI -> Comment 'BUILD' or DM 'AUTOMATION')"
        mode_cta = "Comment 'BUILD' for the architecture breakdown, or DM 'AUTOMATION' for custom builds."
    else:
        script_mode = "MODE A — FOLLOW MAGNET (Dev Pain -> Code/Architecture -> Working Solution -> Follow & Comment 'CODE')"
        mode_cta = "Follow @codewithpiyush.ai and comment 'CODE' for the starter repo."

    prompt = f"""{ctx}

BRAND: Piyush Srivastava (@codewithpiyush.ai) — Full Stack Developer | AI Developer | Software Builder
SCRIPT MODE: {script_mode}
RECOMMENDED CTA: "{mode_cta}"
SELECTED TOPIC: "{topic}"
SELECTED CONTENT ANGLE: {json.dumps(selected_angle, ensure_ascii=False)}
CONFIRMED VERIFIED FACTS (ONLY USE THESE OR DOCUMENTED TECH FACTS — NEVER INVENT STATS):
{facts_json}
EXPERT INTERPRETATIONS: {interps_json}
REFERENCE VIDEO PATTERNS TO BEAT (EXTRACT TECHNIQUE ONLY — NEVER COPY):
{ref_patterns}

PREVIOUS REELS HISTORY (DO NOT REPEAT TOPICS, HOOKS, OPENINGS, PATTERNS, OR CONCLUSIONS):
{json.dumps(avoid_summary, ensure_ascii=False)}
REPETITION CHECK FLAGS: {rep_check.get('reasons', [])}

TARGET DURATION: 35 to 60 seconds total (~95-155 spoken words across 6 punchy, high-retention scenes) in conversational {lang.upper()}.

HUMAN STORYTELLING & SERIOUS B2B PROBLEM-SOLVING RULES (MANDATORY — SOUNDS 100% HUMAN & AUTHORITATIVE):
- Write like a sharp Indian AI & SaaS founder speaking directly to business owners, agencies, and builders — short punchy sentences (8-14 words per scene), natural pauses ("—", "...", "!"), and crisp Hinglish ("Sach bataun?", "Dekho asli farq", "Seedha kaam ki baat").
- NEVER use robotic textbook phrasing, childish filler, or "Ruko!" / "Hello guys". Every line must sound serious, credible, and problem-solving.
- Focus on REAL-WORLD 2027 B2B / Agency / International + India AI systems (2027 AI Employees, Service-as-a-Software, Lead-to-Proposal, Client Onboarding, AI Support Triage, Production Guardrails, SaaS Builds) — NEVER generic coding syntax trivia (like var/let/const or useEffect) or outdated 2026 framing.
- Scene 1 MUST hit an immediate, concrete business/career/agency pain or trend hook ("500 ChatGPT-generated fake resumes aate hain...", "Sab Avengers Doomsday ka wait kar rahe hain...") AND pair with real visual objects (Custom 3D Illustrations on #FFFFFF + Inline Vector SVG icons + Chrome/Resume/WhatsApp/GitHub UI — NEVER generic emojis or abstract empty boxes).
- VISUAL & CAPTION STANDARD: Clean #FFFFFF white stage, top word-by-word orange-highlighted captions, STEP progress pills, micro-animated typing/scanning/clicking, and interactive Comment -> DM -> Follow CTA.
- Avoid corporate buzzwords ("ARR", "TTFV", "synergy"); speak in crisp, relatable Hinglish that follows PAIN/TREND HOOK -> LIVE VISUAL SOLUTION -> HELP/CTA.
- Scene 6 MUST include a natural Save/Share + Comment-Keyword trigger ("Save kar lo aur comment mein ...") to maximize algorithm push and leads.

MANDATORY 6-STAGE HIGH-RETENTION STRUCTURE:
- Scene 1 (0-4s) OPENING HOOK: Concrete real-world business/agency/international problem or loss hook. NEVER say "Ruko!" or "Hello guys".
- Scene 2 (4-10s) PROBLEM: Explain why the current manual/naive approach fails in real companies and agencies.
- Scene 3 (10-20s) SYSTEM ARCHITECTURE: Show the real bottleneck step-by-step (manual chaos vs structured automation).
- Scene 4 (20-38s) LIVE SOLUTION DEMO: Demonstrate the working React/Next.js/Python/AI Business OS solution cleanly.
- Scene 5 (38-46s) GLOBAL + INDIA OPPORTUNITY: Show how agencies/founders deploy this for Indian or International clients (practical time/reliability benefits, never fake guarantees).
- Scene 6 (46-54s) ENDING CTA: Deliver "{mode_cta}" naturally.

Return JSON with keys:
- "title": string
- "story_format": "{selected_angle.get('storytelling_pattern', 'Investigative Breakdown')}"
- "opening_structure": string (name the hook technique used)
- "conclusion": string (1-sentence summary of ending takeaway)
- "editing_genre": one of ["cinematic_documentary", "thriller", "emotional_storytelling", "technology_explainer", "futuristic_storytelling", "fast_paced_educational"]
- "cover_text": string (3-5 punchy words)
- "duration_seconds": integer (between 70 and 150)
- "hook": string (Scene 1 spoken hook)
- "scenes": list of 6 scene objects, each containing BOTH Storyboard & Motion Engine fields:
  - "scene_number": integer (1-6)
  - "stage": string ("Opening Hook", "Context", "Story Development", "Retention", "Payoff", "Ending")
  - "time": string (e.g. "0-5s")
  - "duration": integer (seconds, sum ~75-130)
  - "spoken": string (conversational {lang.upper()} narration for this scene)
  - "narration": string (same as spoken)
  - "subtitle_text": string (short punchy subtitle phrase)
  - "on_screen_text": string (2-5 bold words)
  - "visual_concept": string (how visuals explain/strengthen narration)
  - "visual": string (detailed 9:16 visual prompt, no text overlays)
  - "camera_angle": string (e.g. "Close-up", "Over-the-shoulder", "Wide")
  - "camera_movement": string (e.g. "Slow push-in", "Pan right", "Pull-back")
  - "environment": string
  - "supporting_graphics": string
  - "sfx": one of ["bass_hit", "whoosh", "pop", "type_tick"]
  - "transition": one of ["fadeblack", "slideleft", "wipeup", "smoothleft", "dissolve"]
  - "broll_query": string (3-4 word English B-roll query matching narration)
  - "layout_type": one of ["before_after", "terminal_code", "data_flow_particles", "hud_telemetry_overlay", "minimal_cinematic_lower_third", "cta_card"]
  - "code_lines": list of 3-4 short code lines (for "terminal_code" scenes)
  - "before_text": string (for "before_after" scenes)
  - "after_text": string (for "before_after" scenes)
  - "card_badge": string
  - "card_title": string
  - "card_metric": string
- "caption": string
- "hashtags": list of 6-8 hashtags"""

    res = call_llm_json(prompt, system_role="You are the Senior 1-3 Minute Instagram Reel Script Writer & Visual Storyboard Director.")
    res.setdefault("duration_seconds", sum(int(s.get("duration") or 12) for s in (res.get("scenes") or [])) or 80)
    res.setdefault("story_format", selected_angle.get("storytelling_pattern", "Investigative Breakdown"))
    return res
