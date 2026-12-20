"""Multi-agent orchestration pipeline for Social Media Agent Force."""

from __future__ import annotations

from datetime import datetime
import json
from pathlib import Path
from typing import Any, Callable

from src.agents.competitor_analyst import run_competitor_analyst
from src.agents.guardrail_reviewer import run_guardrail_reviewer
from src.agents.hook_writer import run_hook_writer
from src.agents.media_generator import generate_carousel_images, generate_cover_image, generate_reel_clip
from src.agents.memory_store import record_learning
from src.agents.researcher import TrendSignal, fetch_live_signals, run_deep_research, run_researcher
from src.agents.script_writer import run_script_writer
from src.agents.video_assembler import assemble_reel_mp4
from src.config import APPROVED_DIR, PENDING_DIR, STATE_FILE
from src.integrations.instagram_api import (
    is_cloudinary_configured,
    is_instagram_configured,
    is_r2_configured,
    publish_carousel,
    publish_photo,
    publish_reel,
    upload_media_public,
)
from src.knowledge_loader import load_knowledge_base
from src.llm import is_demo_mode


def load_state() -> dict[str, Any]:
    """Load pipeline counters and metadata from output/state.json."""
    if STATE_FILE.exists():
        return json.loads(STATE_FILE.read_text(encoding="utf-8"))
    return {"next_id": 1, "scripts_written": 0, "approved": 0, "rejected": 0, "last_run": None}


def save_state(state: dict[str, Any]) -> None:
    """Persist pipeline state to output/state.json."""
    STATE_FILE.write_text(json.dumps(state, indent=2), encoding="utf-8")


def render_reel_markdown(reel: dict[str, Any]) -> str:
    """Render a generated reel package into a clean readable Markdown script."""
    script = reel["script"]
    review = reel["review"]
    lines = [
        f"# Reel #{reel['id']:03d}: {script['title']}",
        "",
        f"- **Created:** {reel['created_at']}",
        f"- **Mode:** {'Demo Mode (Offline)' if reel['demo_mode'] else 'Gemini Live'}",
        f"- **Source:** {reel['research']['source']} ({reel['research'].get('source_url') or 'custom'})",
        f"- **Format:** {reel['analysis']['chosen_format']} (~{script.get('duration_seconds', 35)}s)",
        f"- **Guardrail Score:** {review.get('score', 9)}/10 ({'PASS' if review.get('passed', True) else 'NEEDS REVIEW'})",
        "",
        "## Hook (0-3s)",
        f"> {script['hook']}",
        "",
        "## Script & Visual Cues",
    ]
    for scene in script.get("scenes", []):
        lines.extend([
            f"### [{scene['time']}] {scene['on_screen_text']}",
            f"- **Spoken:** {scene['spoken']}",
            f"- **Visual:** {scene['visual']}",
            "",
        ])
    lines.extend([
        "## Instagram Caption",
        script.get("caption", ""),
        "",
        f"**Hashtags:** {' '.join(script.get('hashtags', []))}",
        "",
        "## Guardrail Notes",
        f"- {review.get('reviewer_notes', '')}",
    ])
    if review.get("flags"):
        lines.append(f"- **Flags:** {', '.join(review['flags'])}")
    return "\n".join(lines).strip() + "\n"


def run_pipeline(
    count: int = 1,
    topic_override: str | None = None,
    with_image: bool = False,
    with_carousel: bool = False,
    with_video: bool = False,
    with_mp4: bool = False,
    auto_approve: bool = False,
    language: str = "auto",
    email_to: str | None = None,
    on_step: Callable[[str], None] | None = None,
) -> list[dict[str, Any]]:
    """Run the 5-agent pipeline and save pending reels for human approval."""
    from datetime import timedelta, timezone
    from src.config import BASE_DIR, OUTPUT_DIR

    ist_today = datetime.now(timezone(timedelta(hours=5, minutes=30))).strftime("%Y-%m-%d")
    queued_path = OUTPUT_DIR / "queued_script.json"
    if with_mp4 and auto_approve and not topic_override and queued_path.exists():
        try:
            qdata = json.loads(queued_path.read_text(encoding="utf-8"))
            if qdata.get("queued_date") == ist_today and (qdata.get("script") or {}).get("scenes"):
                # Pull any custom scene images/icons Piyush uploaded to Render Dashboard
                try:
                    import base64 as _b64
                    import httpx as _hx

                    cust_dir = BASE_DIR / "assets" / "custom_objects"
                    cust_dir.mkdir(parents=True, exist_ok=True)
                    r_ca = _hx.get("https://social-media-agent-force.onrender.com/api/custom-assets?include_data=1", timeout=15)
                    if r_ca.is_success:
                        for item in r_ca.json().get("files") or []:
                            fname = Path(str(item.get("name") or "")).name
                            b64_s = item.get("data_b64") or ""
                            if fname and b64_s:
                                (cust_dir / fname).write_bytes(_b64.b64decode(b64_s))
                except Exception:
                    pass

                qid = int(qdata.get("id") or 1)
                PENDING_DIR.mkdir(parents=True, exist_ok=True)
                (PENDING_DIR / f"reel_{qid:03d}.json").write_text(json.dumps(qdata, indent=2, ensure_ascii=False), encoding="utf-8")
                q_mp4 = assemble_reel_mp4(qdata, PENDING_DIR / f"reel_{qid:03d}.mp4")
                if q_mp4 and q_mp4.exists():
                    qdata["mp4_video"] = str(q_mp4)
                    (PENDING_DIR / f"reel_{qid:03d}.json").write_text(json.dumps(qdata, indent=2, ensure_ascii=False), encoding="utf-8")
                    pub = publish_existing_reel(qid)
                    queued_path.unlink(missing_ok=True)
                    if pub.get("ok") and pub.get("reel"):
                        return [pub["reel"]]
        except Exception:
            pass

    log_path = OUTPUT_DIR / "last_run_log.txt"
    log_lines: list[str] = []

    def log(msg: str) -> None:
        line = f"[{datetime.now().strftime('%H:%M:%S')}] {msg}"
        log_lines.append(line)
        try:
            log_path.write_text("\n".join(log_lines[-30:]), encoding="utf-8")
        except Exception:
            pass
        if on_step:
            on_step(msg)

    knowledge = load_knowledge_base()
    state = load_state()

    log("Agent 1/5 (Deep Researcher): Scanning IG competitors & running Deep Research...")
    signals: list[TrendSignal] = [] if topic_override else fetch_live_signals()
    deep_cache = OUTPUT_DIR / "deep_research_cache.json"
    deep_report = ""
    if not topic_override:
        if deep_cache.exists():
            try:
                dc = json.loads(deep_cache.read_text(encoding="utf-8"))
                if (datetime.now().timestamp() - float(dc.get("ts", 0))) < 10800 and dc.get("report"):
                    deep_report = dc["report"]
            except Exception:
                pass
        if not deep_report:
            try:
                deep_report = run_deep_research("Python, React, JavaScript, AI Tools & Web App Tutorials", signals=signals)
                deep_cache.write_text(json.dumps({"ts": datetime.now().timestamp(), "report": deep_report}, ensure_ascii=False), encoding="utf-8")
            except Exception:
                deep_report = "\n".join(f"- [{s.source}] {s.title}" for s in signals[:6])

    created_reels: list[dict[str, Any]] = []
    for i in range(count):
        selected_signals = signals[i:] if i < len(signals) else signals
        log(f"Agent 1/5 (Researcher): Selecting best Deep-Research topic (#{i + 1})...")
        batch_avoid = [r.get("script", {}).get("title", "") for r in created_reels]
        try:
            import time as _t

            from src.agents.content_strategist import select_best_content_angle
            from src.agents.deep_research_engine import (
                analyze_topic_reference_videos,
                conduct_deep_factual_research,
                get_performance_feedback,
                record_content_history,
            )
            from src.agents.guardrail_reviewer import critique_and_revise_script

            max_topic_tries = 2 if not topic_override else 1
            for topic_try in range(max_topic_tries):
                attempt_signals = signals[i + topic_try :] if (i + topic_try) < len(signals) else signals
                research = run_researcher(attempt_signals, knowledge, topic_override=topic_override, deep_report=deep_report, avoid_topics=batch_avoid)
                _t.sleep(1.5)
                log(f"Phase 2/3 (Deep Research & 5-Video Analyzer): Researching '{research['selected_topic'][:48]}'...")
                video_analysis = analyze_topic_reference_videos(research["selected_topic"], limit=5)
                factual_dossier = conduct_deep_factual_research(research["selected_topic"])
                perf_feedback = get_performance_feedback()
                log("Phase 4 (Content Strategist): Scoring 5 distinct content angles across 9 criteria...")
                strategy = select_best_content_angle(research["selected_topic"], factual_dossier, video_analysis, perf_feedback)
                research["video_analysis"] = video_analysis
                research["factual_dossier"] = factual_dossier
                research["strategy"] = strategy
                research["perf_feedback"] = perf_feedback

                _t.sleep(1.5)
                log("Agent 2/5 (Competitor Analyst): Picking winning Reel format, angle & language...")
                analysis = run_competitor_analyst(research, knowledge, language=language)
                _t.sleep(1.5)
                log("Agent 3/5 (Hook Writer): Crafting curiosity-driven opening hooks...")
                hooks = run_hook_writer(research, analysis, knowledge)
                _t.sleep(1.5)
                log("Phase 5/8 (Script Writer & Storyboard): Writing 1-3 min Reel script & storyboard...")
                script = run_script_writer(research, analysis, hooks, knowledge)
                _t.sleep(1.5)
                log("Phase 6 (Script Quality Critic): Evaluating & revising (up to 3 cycles)...")
                script, review, script_versions = critique_and_revise_script(research, script, knowledge, max_cycles=3)
                if not factual_dossier.get("sufficient_for_reel", True):
                    review["passed"] = False
                    review.setdefault("flags", []).append("Insufficient factual research — flagged for review.")
                if review.get("passed", False) or topic_try == max_topic_tries - 1:
                    break
                failed_t = research.get("selected_topic", "")
                if failed_t:
                    batch_avoid.append(failed_t)
                log(f"🔄 Topic '{failed_t[:40]}' failed Critic/Research after 3 cycles — auto-retrying with fresh trending topic...")

            record_content_history({
                "topic": research.get("selected_topic", ""),
                "hook": script.get("hook", ""),
                "opening_structure": script.get("opening_structure", ""),
                "storytelling_pattern": script.get("story_format", ""),
                "angle": (strategy.get("selected_angle") or {}).get("angle", ""),
                "conclusion": script.get("conclusion", ""),
                "source_urls": [s.get("url", "") for s in factual_dossier.get("sources", []) if s.get("url")],
            })
        except Exception as exc:
            log(f"🛑 LLM Quota/Timeout ({exc}) — holding in pending, NEVER auto-publishing repetitive fallback!")
            sig = selected_signals[0] if selected_signals else TrendSignal("GitHub Viral AI", "Python & AI Agent Workflow Automation", "https://github.com", 500, 20)
            from src.agents.style_cloner import get_viral_production_blueprint
            bp = get_viral_production_blueprint(state["next_id"])
            import re as _re
            raw_title = _re.sub(r"^\[[^\]]+\]\s*", "", sig.title).strip()
            research = {
                "selected_topic": topic_override or raw_title[:85] or "Build AI Agent Workflow with Python",
                "source": sig.source,
                "source_url": sig.url,
                "why_viral": f"Trending across {sig.source} with strong developer & builder demand.",
                "competitor_insight": f"Modeled on {bp['creator']} ({bp['style']}).",
                "broll_keywords": ["developer coding dark screen", "software dashboard ui", "ai workflow automation", "programmer laptop workspace"],
                "key_facts": [sig.title[:90]],
            }
            analysis = {"chosen_format": bp["style"], "target_language": "hinglish" if language == "auto" else language, "viral_angle": bp["why_viral"], "visual_style": bp["graphics_style"], "pacing_notes": bp["editing_pace"]}
            hook_line = f"{research['selected_topic'][:55]}"
            hooks = {"candidates": [hook_line], "best_hook": hook_line, "hook_reason": "Fallback hold."}
            script = {
                "title": research["selected_topic"][:60],
                "duration_seconds": 10,
                "visual_theme": bp["visual_theme"],
                "voice_effect": bp["voice_effect"],
                "video_effect": bp["video_effect"],
                "sfx_style": bp["sfx_style"],
                "modeled_creator": bp["creator"],
                "hook": hook_line,
                "scenes": [
                    {"time": "0-3s", "spoken": hook_line, "on_screen_text": "PENDING REVIEW", "visual": bp["graphics_style"], "broll_query": "developer coding dark screen", "card_badge": "HOLD", "card_title": research["selected_topic"][:36], "card_metric": "LLM Fallback"},
                ],
                "caption": f"{research['selected_topic']}",
                "hashtags": ["#Python", "#AI", "#Coding"],
            }
            review = {"passed": False, "score": 3, "flags": [f"LLM fallback triggered: {exc}"], "reviewer_notes": "Blocked auto-publish so repetitive fallback template never posts to IG/YT."}
            script_versions = []

        reel_id = state["next_id"]
        state["next_id"] += 1
        state["scripts_written"] += 1
        state["last_run"] = datetime.now().isoformat(timespec="seconds")

        is_auto = auto_approve and bool(review.get("passed", False))
        target_dir = APPROVED_DIR if is_auto else PENDING_DIR
        status_val = "approved" if is_auto else "pending"

        reel_data = {
            "id": reel_id,
            "created_at": state["last_run"],
            "status": status_val,
            "demo_mode": is_demo_mode(),
            "research": research,
            "analysis": analysis,
            "hooks": hooks,
            "script": script,
            "script_versions": script_versions,
            "review": review,
        }
        if is_auto:
            state["approved"] = state.get("approved", 0) + 1

        base_name = f"reel_{reel_id:03d}"
        if with_image:
            log("Agent 6/7 (Image Generator): Creating 3D Graphic...")
            img_path = generate_cover_image(script, target_dir / f"{base_name}_cover.png")
            reel_data["cover_image"] = str(img_path) if img_path else None

        if with_carousel:
            log("Agent 6/7 (Carousel Studio): Creating 4-slide 3D Instagram Carousel...")
            slides = generate_carousel_images(script, target_dir, base_name)
            reel_data["carousel_images"] = [str(s) for s in slides]
            if slides and not reel_data.get("cover_image"):
                reel_data["cover_image"] = str(slides[0])

        if with_video:
            log("Agent 6/7 (Video Generator): Creating 9:16 B-roll video clip...")
            vid_path = generate_reel_clip(script, target_dir / f"{base_name}_clip.mp4")
            reel_data["video_clip"] = str(vid_path) if vid_path else None

        if with_mp4 and review.get("passed", False):
            log("Agent 8 (Video Assembler): Rendering full 1080x1920 MP4 Reel...")
            mp4_path = assemble_reel_mp4(reel_data, target_dir / f"{base_name}.mp4")
            reel_data["mp4_video"] = str(mp4_path) if mp4_path else None

        if is_auto and (is_cloudinary_configured() or is_r2_configured()) and is_instagram_configured():
            caption = f"{script.get('caption', '')}\n\n{' '.join(script.get('hashtags', []))}".strip()
            if reel_data.get("mp4_video"):
                log("Agent 9 (Auto-Publisher): Uploading MP4 & publishing Reel to @piyushshri253...")
                try:
                    public_url = upload_media_public(reel_data["mp4_video"])
                    custom_cov = Path(reel_data["mp4_video"]).with_suffix(".cover.png")
                    cover_file = custom_cov if custom_cov.exists() else (Path(__file__).resolve().parent.parent / "assets" / "default_reel_cover.png")
                    cover_url = upload_media_public(cover_file) if cover_file.exists() else ""
                    pub_res = publish_reel(public_url, caption, cover_url=cover_url)
                    reel_data["published_ig_id"] = pub_res.get("id")
                    reel_data["public_video_url"] = public_url
                    if pub_res.get("id"):
                        from src.integrations.instagram_api import post_first_comment

                        first_c = f"Would you use this in your workflow? Drop your thoughts or comment 'CODE' 👇"
                        reel_data["first_comment"] = post_first_comment(str(pub_res["id"]), first_c)
                except Exception as exc:
                    reel_data["publish_error"] = str(exc)

                from datetime import datetime as _dt, timedelta as _td, timezone as _tz
                from src.integrations.youtube_api import is_youtube_configured, upload_youtube_video
                _ist_wd = _dt.now(_tz(_td(hours=5, minutes=30))).weekday()
                if is_youtube_configured() and _ist_wd in (6, 0, 4):
                    log("Agent 9 (YouTube Shorts): Auto-uploading MP4 to YouTube Channel...")
                    try:
                        yt_res = upload_youtube_video(
                            reel_data["mp4_video"],
                            title=script.get("title", "Tech & AI Breakdown"),
                            description=caption,
                            tags=script.get("hashtags", []),
                            is_short=True,
                        )
                        reel_data["published_yt_id"] = yt_res.get("youtube_id")
                        reel_data["youtube_url"] = yt_res.get("url")
                    except Exception as exc:
                        reel_data["youtube_error"] = str(exc)
            elif reel_data.get("carousel_images") and len(reel_data["carousel_images"]) >= 2:
                log("Agent 9 (Auto-Publisher): Uploading 4-slide Carousel to @piyushshri253...")
                try:
                    urls = [upload_media_public(p) for p in reel_data["carousel_images"]]
                    pub_res = publish_carousel(urls, caption)
                    reel_data["published_ig_id"] = pub_res.get("id")
                except Exception as exc:
                    reel_data["publish_error"] = str(exc)
            elif reel_data.get("cover_image"):
                log("Agent 9 (Auto-Publisher): Uploading Graphic & publishing Photo to @piyushshri253...")
                try:
                    public_url = upload_media_public(reel_data["cover_image"])
                    pub_res = publish_photo(public_url, caption)
                    reel_data["published_ig_id"] = pub_res.get("id")
                    reel_data["public_image_url"] = public_url
                except Exception as exc:
                    reel_data["publish_error"] = str(exc)

        json_path: Path = target_dir / f"{base_name}.json"
        md_path: Path = target_dir / f"{base_name}.md"
        json_path.write_text(json.dumps(reel_data, indent=2, ensure_ascii=False), encoding="utf-8")
        md_path.write_text(render_reel_markdown(reel_data), encoding="utf-8")

        created_reels.append(reel_data)
        record_learning(reel_data)
        save_state(state)

        if email_to:
            try:
                from src.agents.email_marketer import send_media_email

                att = reel_data.get("mp4_video") or reel_data.get("cover_image")
                send_media_email(
                    email_to,
                    f"Urgent Reel #{reel_id:03d} Ready: {script.get('title', '')}",
                    f"Sir,\n\nAapka urgent Reel #{reel_id:03d} ready hai!\nHook: {script.get('hook', '')}\nGuardrail Score: {review.get('score')}/10\n\nVideo attached hai — Gmail mein hi play karke dekh sakte hain.",
                    attachment_path=att,
                    video_url=reel_data.get("public_video_url") or reel_data.get("public_image_url") or "",
                )
            except Exception:
                pass

    return created_reels


def publish_existing_reel(reel_id: int) -> dict[str, Any]:
    """1-Click Publish an already-rendered Reel or Carousel from pending/approved to @piyushshri253."""
    for folder in (PENDING_DIR, APPROVED_DIR):
        jp = folder / f"reel_{reel_id:03d}.json"
        if jp.exists():
            data = json.loads(jp.read_text(encoding="utf-8"))
            script = data.get("script", {})
            caption = f"{script.get('caption', '')}\n\n{' '.join(script.get('hashtags', []))}".strip()
            if data.get("mp4_video") and Path(data["mp4_video"]).exists():
                if not data.get("published_ig_id"):
                    url = upload_media_public(data["mp4_video"])
                    custom_cov = Path(data["mp4_video"]).with_suffix(".cover.png")
                    cover_file = custom_cov if custom_cov.exists() else (Path(__file__).resolve().parent.parent / "assets" / "default_reel_cover.png")
                    cover_url = upload_media_public(cover_file) if cover_file.exists() else ""
                    res = publish_reel(url, caption, cover_url=cover_url)
                    data["published_ig_id"] = res.get("id")
                    data["public_video_url"] = url
                if not data.get("published_yt_id"):
                    try:
                        from src.integrations.youtube_api import is_youtube_configured, upload_youtube_video
                        if is_youtube_configured():
                            yt_title = (script.get("title") or "AI & Full-Stack Automation")[:95]
                            yt_res = upload_youtube_video(
                                Path(data["mp4_video"]),
                                title=yt_title,
                                description=caption,
                                tags=[h.lstrip("#") for h in (script.get("hashtags") or [])],
                            )
                            data["published_yt_id"] = yt_res.get("id")
                            data["published_yt_url"] = yt_res.get("url")
                    except Exception as yt_exc:
                        data["yt_error"] = str(yt_exc)
            elif data.get("carousel_images") and len(data["carousel_images"]) >= 2:
                urls = [upload_media_public(p) for p in data["carousel_images"] if Path(p).exists()]
                res = publish_carousel(urls, caption)
                data["published_ig_id"] = res.get("id")
            elif data.get("cover_image") and Path(data["cover_image"]).exists():
                url = upload_media_public(data["cover_image"])
                res = publish_photo(url, caption)
                data["published_ig_id"] = res.get("id")
                data["public_image_url"] = url
            else:
                return {"ok": False, "error": "No rendered MP4/Carousel/Image file found for this reel."}
            data["status"] = "approved"
            APPROVED_DIR.mkdir(parents=True, exist_ok=True)
            out_jp = APPROVED_DIR / jp.name
            out_jp.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
            if jp != out_jp:
                jp.unlink(missing_ok=True)
                mp = folder / f"reel_{reel_id:03d}.md"
                if mp.exists():
                    (APPROVED_DIR / mp.name).write_text(mp.read_text(encoding="utf-8"), encoding="utf-8")
                    mp.unlink(missing_ok=True)
            return {"ok": True, "published_ig_id": data.get("published_ig_id"), "published_yt_id": data.get("published_yt_id"), "published_yt_url": data.get("published_yt_url"), "reel": data}
    return {"ok": False, "error": f"Reel #{reel_id:03d} not found."}


def prepare_pre_reel_script_and_email() -> dict[str, Any]:
    """Generate script 1h before publish, queue it for rendering, and email scenes to Piyush for optional asset upload."""
    from datetime import timedelta, timezone
    from src.agents.email_marketer import send_media_email
    from src.config import OUTPUT_DIR

    reels = run_pipeline(count=1, with_mp4=False, auto_approve=False)
    if not reels:
        return {"ok": False, "error": "No script generated."}

    reel = reels[0]
    ist_today = datetime.now(timezone(timedelta(hours=5, minutes=30))).strftime("%Y-%m-%d")
    reel["queued_date"] = ist_today
    queued_path = OUTPUT_DIR / "queued_script.json"
    queued_path.write_text(json.dumps(reel, indent=2, ensure_ascii=False), encoding="utf-8")

    sc = reel.get("script") or {}
    scenes = sc.get("scenes") or []
    lines = [
        f"Title: {sc.get('title', 'AI Tech Reel')}",
        f"Hook: {sc.get('hook', '')}",
        "",
        "--- SCENES (Upload custom images/icons within 1 hour if you want!) ---",
    ]
    for idx, s in enumerate(scenes, start=1):
        lines.append(f"Scene {idx} (name file: scene_{idx}.png): {s.get('spoken') or s.get('narration', '')}")
    lines.extend([
        "",
        "Kahan dalna hai (Optional):",
        "1. Phone/Browser se upload karo: https://social-media-agent-force.onrender.com (Custom Scene Assets)",
        "2. Ya repo folder mein daalo: assets/custom_objects/scene_1.png, scene_2.png ...",
        "",
        "Agar aap kuch upload nahi karoge, toh 1 ghante baad AI Visual Engine khud render & publish kar dega!",
    ])
    em = send_media_email(
        to_email="",
        subject=f"Script Ready (1h Before Publish): {str(sc.get('title') or 'Reel')[:55]}",
        body="\n".join(lines),
    )
    return {"ok": True, "reel_id": reel.get("id"), "title": sc.get("title"), "email": em}
