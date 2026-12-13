"""Morning Viral Tech Interview Q&A Reel Agent (09:00 AM IST)."""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any

from src.agents.hyperframes_renderer import render_hyperframes_nick_style
from src.config import OUTPUT_DIR
from src.integrations.instagram_api import is_instagram_configured, post_first_comment, publish_reel, upload_media_public
from src.integrations.youtube_api import is_youtube_configured, upload_youtube_video
from src.llm import call_llm_json, is_demo_mode

INTERVIEW_HISTORY_FILE = OUTPUT_DIR / "interview_history.json"
PENDING_DIR = OUTPUT_DIR / "pending"

_FALLBACK_QUESTIONS: list[dict[str, Any]] = [
    {
        "topic": "React useEffect Infinite Loop & Cleanup Trap",
        "stack": "React.js",
        "difficulty": "Intermediate / Senior",
        "question": "React mein useEffect infinite loop mein kyun chala jata hai aur cleanup function kab run hota hai?",
        "wrong_answer": "Dependency array mein object/array directly pass kar dena ya cleanup sirf unmount par samajhna.",
        "correct_answer": "Har render par naya object reference banta hai, aur cleanup har re-render se pehle aur unmount par run hota hai.",
        "code_lines": [
            "useEffect(() => {",
            "  const id = setInterval(sync, 1000);",
            "  return () => clearInterval(id);",
            "}, [userId]); // primitive dep only",
        ],
    },
    {
        "topic": "Python Mutable Default Argument Trap",
        "stack": "Python",
        "difficulty": "Beginner / Intermediate",
        "question": "Python interview mein 80% log is function ka output galat kyun batate hain: def add(x, items=[])?",
        "wrong_answer": "Har call par naya empty list [] create hota hai.",
        "correct_answer": "Default mutable list function definition ke time sirf ek baar banti hai aur har call mein share hoti hai. Fix: items=None use karo!",
        "code_lines": [
            "def add_item(x, items=None):",
            "    if items is None:",
            "        items = []",
            "    items.append(x); return items",
        ],
    },
    {
        "topic": "PostgreSQL N+1 Query Bottleneck",
        "stack": "PostgreSQL / Backend",
        "difficulty": "Intermediate / Senior",
        "question": "Aapka API local par fast hai par 1000 users aate hi slow kyun ho jata hai? (N+1 Query Trap)",
        "wrong_answer": "Sirf server RAM badha dena ya index ignore karna.",
        "correct_answer": "Loop ke andar DB query chalane se 1000+ roundtrips hote hain. JOIN ya selectinload() se 1 query mein solve karo!",
        "code_lines": [
            "# Bad: for u in users: db.query(Orders)",
            "# Good: Single eager JOIN query",
            "stmt = select(User).options(",
            "    selectinload(User.orders))",
        ],
    },
    {
        "topic": "JavaScript Event Loop: Microtask vs Macrotask",
        "stack": "JavaScript / Node.js",
        "difficulty": "Intermediate",
        "question": "JavaScript interview favourite: setTimeout(0) aur Promise.resolve() mein se pehle kaunsa print hoga?",
        "wrong_answer": "setTimeout(0) kyunki uska delay 0 milliseconds hai.",
        "correct_answer": "Promise.then() Microtask Queue mein jata hai, jo Call Stack khali hote hi Macrotask (setTimeout) se pehle execute hota hai!",
        "code_lines": [
            "setTimeout(() => console.log('A'), 0);",
            "Promise.resolve().then(() =>",
            "  console.log('B'));",
            "// Output: B, then A",
        ],
    },
]


def _load_history() -> list[str]:
    if INTERVIEW_HISTORY_FILE.exists():
        try:
            data = json.loads(INTERVIEW_HISTORY_FILE.read_text(encoding="utf-8"))
            if isinstance(data, list):
                return [str(x) for x in data]
        except Exception:
            pass
    return []


def _save_history(topics: list[str]) -> None:
    INTERVIEW_HISTORY_FILE.parent.mkdir(parents=True, exist_ok=True)
    INTERVIEW_HISTORY_FILE.write_text(json.dumps(topics[-80:], indent=2, ensure_ascii=False), encoding="utf-8")


def generate_interview_qa_script() -> dict[str, Any]:
    """Pick a fresh non-repeated Viral Tech Interview Q&A and format a 35-45s Reel script."""
    used = _load_history()
    qa: dict[str, Any] | None = None

    if not is_demo_mode():
        avoid_txt = ", ".join(used[-15:]) if used else "None"
        prompt = f"""You are a Senior Tech Interviewer & Educator for Piyush Srivastava (@codewithpiyush.ai).
Pick ONE viral, high-retention Tech Interview Question & Answer (rotating across React.js, Next.js, Python, JavaScript/TypeScript, Node.js, PostgreSQL, REST APIs, System Design, AI/RAG).
DO NOT repeat any of these previous topics: {avoid_txt}

Return a strict JSON object:
{{
  "topic": "Short crisp title (max 52 chars)",
  "stack": "e.g. Python / React / PostgreSQL / System Design",
  "difficulty": "Intermediate / Senior",
  "hook_spoken": "0-4s Hinglish scroll-stopping interview hook (NO hello guys, NO jargon overload)",
  "trap_spoken": "4-12s Hinglish explanation of the common wrong answer most candidates give",
  "answer_spoken": "12-26s Hinglish clear explanation of the exact right answer + why it works",
  "tip_spoken": "26-34s Hinglish interviewer bonus tip + CTA: Save this Reel & comment 'INTERVIEW' for full Q&A sheet!",
  "wrong_text": "Short 3-5 word wrong answer",
  "right_text": "Short 3-5 word right answer",
  "code_lines": ["line 1 (max 44 chars)", "line 2", "line 3", "line 4"],
  "caption": "2-3 line crisp caption with Save & Comment 'INTERVIEW' CTA",
  "hashtags": ["#TechInterview", "#CodingInterview", "#Python", "#ReactJS", "#FullStack", "#CodeWithPiyush"]
}}"""
        try:
            res = call_llm_json(prompt, system_role="Output strict JSON only. Accurate technical interview Q&A.")
            if isinstance(res, dict) and res.get("topic") and res.get("hook_spoken") and res.get("answer_spoken"):
                qa = res
        except Exception:
            qa = None

    if qa is None:
        unused = [q for q in _FALLBACK_QUESTIONS if q["topic"] not in used]
        pick = unused[0] if unused else _FALLBACK_QUESTIONS[len(used) % len(_FALLBACK_QUESTIONS)]
        qa = {
            "topic": pick["topic"],
            "stack": pick["stack"],
            "difficulty": pick["difficulty"],
            "hook_spoken": f"{pick['stack']} interview mein 90% candidates is ek sawaal par atak jate hain: {pick['question']}",
            "trap_spoken": f"Zyadaatar log yeh galti karte hain: {pick['wrong_answer']}",
            "answer_spoken": f"Asli jawab yeh hai: {pick['correct_answer']}",
            "tip_spoken": "Is Reel ko save kar lo next interview ke liye, aur comment mein INTERVIEW likho!",
            "wrong_text": "Common Wrong Answer",
            "right_text": "Production-Grade Fix",
            "code_lines": pick["code_lines"],
            "caption": f"{pick['topic']} 🎯\n\nSave this Reel for your next {pick['stack']} interview & comment 'INTERVIEW' for the Q&A sheet!",
            "hashtags": ["#TechInterview", "#CodingInterview", "#Python", "#ReactJS", "#FullStack", "#CodeWithPiyush"],
        }

    scenes = [
        {
            "scene_number": 1,
            "stage": "Interview Hook",
            "visual_mode": "ai_chat",
            "card_badge": f"{str(qa.get('stack', 'TECH')).upper()[:14]} INTERVIEW",
            "on_screen_text": str(qa["topic"])[:44],
            "card_metric": str(qa.get("difficulty", "Senior Level"))[:24],
            "spoken": qa["hook_spoken"],
        },
        {
            "scene_number": 2,
            "stage": "Common Trap",
            "layout_type": "before_after",
            "before_text": str(qa.get("wrong_text") or "Common Mistake")[:30],
            "after_text": str(qa.get("right_text") or "Exact Answer")[:30],
            "card_badge": "90% FAIL HERE",
            "on_screen_text": "Most Candidates Fail Here",
            "card_metric": "Avoid This Trap",
            "spoken": qa["trap_spoken"],
        },
        {
            "scene_number": 3,
            "stage": "Exact Code Answer",
            "layout_type": "terminal_code",
            "visual_mode": "code_editor",
            "code_lines": qa.get("code_lines") or ["// Clean verified solution"],
            "card_badge": "EXACT ANSWER",
            "on_screen_text": "Production Code Answer",
            "card_metric": "Interview Winner",
            "spoken": qa["answer_spoken"],
        },
        {
            "scene_number": 4,
            "stage": "Pro Tip & CTA",
            "layout_type": "cta_card",
            "card_badge": "SAVE + FOLLOW",
            "on_screen_text": "Save For Your Next Interview",
            "card_metric": 'Comment "INTERVIEW"',
            "cta_subtext": "Follow @codewithpiyush.ai for daily Q&A",
            "spoken": qa["tip_spoken"],
        },
    ]

    used.append(str(qa["topic"]))
    _save_history(used)

    return {
        "title": f"{qa['topic']} ({qa.get('stack', 'Tech')} Interview Q&A)",
        "duration_seconds": 38,
        "hook": qa["hook_spoken"],
        "scenes": scenes,
        "caption": qa.get("caption") or f"{qa['topic']}\n\nComment 'INTERVIEW' for full Q&A!",
        "hashtags": qa.get("hashtags") or ["#TechInterview", "#Coding", "#CodeWithPiyush"],
    }


def run_morning_interview_reel(publish: bool = True) -> dict[str, Any]:
    """Generate, render via HyperFrames, and publish the 09:00 AM IST Tech Interview Q&A Reel."""
    script = generate_interview_qa_script()
    PENDING_DIR.mkdir(parents=True, exist_ok=True)
    ts_id = int(datetime.now().strftime("%H%M%S")) % 900 + 700
    out_mp4 = PENDING_DIR / f"interview_reel_{ts_id}.mp4"
    reel_data = {"id": ts_id, "script": script}

    rendered = render_hyperframes_nick_style(reel_data, out_mp4)
    if not rendered or not rendered.exists():
        return {"ok": False, "error": "HyperFrames interview reel render failed."}

    caption = f"{script.get('caption', '')}\n\n{' '.join(script.get('hashtags', []))}".strip()
    ig_id = None
    yt_res: dict[str, Any] = {}

    if publish and is_instagram_configured():
        pub_url = upload_media_public(rendered)
        cover_file = Path(__file__).resolve().parent.parent.parent / "assets" / "default_reel_cover.png"
        cover_url = upload_media_public(cover_file) if cover_file.exists() else ""
        ig_res = publish_reel(pub_url, caption, cover_url=cover_url)
        ig_id = ig_res.get("id")
        if ig_id:
            post_first_comment(str(ig_id), "Save this Reel & comment 'INTERVIEW' for the full Q&A cheat sheet! 🎯")

    if publish and is_youtube_configured():
        yt_res = upload_youtube_video(
            rendered,
            title=script["title"][:95],
            description=caption,
            tags=["TechInterview", "CodingInterview", "Python", "React", "AI", "Shorts"],
            is_short=True,
        )

    return {
        "ok": True,
        "title": script["title"],
        "mp4": str(rendered),
        "published_ig_id": ig_id,
        "published_yt_url": yt_res.get("url"),
    }
