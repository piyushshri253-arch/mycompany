"""Agent 10: Instagram Algorithm & Posting Strategist (decides Reels vs Graphics & optimal times)."""

from __future__ import annotations

from datetime import datetime
import json
from pathlib import Path
import re
import subprocess
from typing import Any
import httpx

from src.config import BASE_DIR, IG_ACCESS_TOKEN, IG_USER_ID, OUTPUT_DIR
from src.integrations.instagram_api import _get_graph_base, is_instagram_configured
from src.llm import call_llm_json, is_demo_mode

PLAN_FILE = OUTPUT_DIR / "schedule_plan.json"


def _fetch_ig_performance() -> dict[str, Any]:
    """Pull real @piyushshri253 account & recent media metrics if connected."""
    if not is_instagram_configured():
        return {"connected": False, "followers": 0, "media_count": 0, "recent_posts": []}

    base = _get_graph_base(IG_ACCESS_TOKEN)
    info: dict[str, Any] = {"connected": True, "followers": 0, "media_count": 0, "recent_posts": []}
    try:
        with httpx.Client(timeout=15.0) as client:
            u = client.get(
                f"{base}/{IG_USER_ID}",
                params={"fields": "followers_count,media_count,username", "access_token": IG_ACCESS_TOKEN},
            )
            if u.is_success:
                ud = u.json()
                info["followers"] = ud.get("followers_count", 0)
                info["media_count"] = ud.get("media_count", 0)

            m = client.get(
                f"{base}/{IG_USER_ID}/media",
                params={"fields": "id,media_type,like_count,comments_count,timestamp", "limit": 10, "access_token": IG_ACCESS_TOKEN},
            )
            if m.is_success:
                info["recent_posts"] = m.json().get("data", [])
    except Exception:
        pass
    return info


def compute_algo_strategy() -> dict[str, Any]:
    """Analyze @piyushshri253 metrics + Instagram algorithm to decide today's posting plan."""
    perf = _fetch_ig_performance()
    day_name = datetime.now().strftime("%A")

    if is_demo_mode():
        plan = {
            "generated_at": datetime.now().isoformat(timespec="seconds"),
            "day": day_name,
            "followers": perf["followers"],
            "reels_per_day": 1,
            "graphics_per_day": 1,
            "slots": [
                {"time": "12:30 PM IST", "type": "reel", "reason": "Lunch-hour peak for Indian founders/business owners (Reels maximize non-follower discovery)."},
                {"time": "07:30 PM IST", "type": "graphic", "reason": "Evening high-save window for carousel/graphic blueprints & DM lead conversion."},
            ],
            "algo_notes": "New/growing account (<1K followers): prioritize 1 high-retention Reel + 1 saveable Graphic daily.",
        }
        PLAN_FILE.write_text(json.dumps(plan, indent=2), encoding="utf-8")
        return plan

    prompt = f"""You are the Instagram Algorithm & Growth Strategist for @piyushshri253 (Python, React, JS, AI Tools & Custom Web Apps creator targeting developers, founders & tech learners).

REAL ACCOUNT DATA:
- Today: {day_name}
- Followers: {perf['followers']}
- Total Posts: {perf['media_count']}
- Recent Posts Engagement: {perf['recent_posts'][:5]}

INSTAGRAM 2026 GROWTH RULES (MANDATORY):
1. Enforce an 80% Educational Tutorial/Roadmap (Python, React, JS, Next.js, AI tools, how-to setup) + 20% Agency Proof mix.
2. NEVER schedule back-to-back burst posts — keep at least a 6-7 hour gap between slots (e.g. 12:30 PM IST Graphic/Carousel + 07:30 PM IST Reel).
3. Optimize Carousels for Saves & Swipes (seamless Neon Mind-Map guides) and Reels for Watch Time + Comment-Keyword DM triggers ("Comment CODE / PROMPT / SETUP").

Decide today's optimal posting plan.
Return JSON with keys:
- "reels_per_day": integer (1)
- "graphics_per_day": integer (1)
- "slots": list of objects, each with "time" (e.g. "12:30 PM IST"), "type" ("reel" or "graphic"), "reason" (1 short sentence)
- "algo_notes": 1-2 sentence strategy summary"""
    plan = call_llm_json(prompt, system_role="You are the Instagram Algorithm Strategist Agent.")
    plan["generated_at"] = datetime.now().isoformat(timespec="seconds")
    plan["day"] = day_name
    plan["followers"] = perf["followers"]
    PLAN_FILE.write_text(json.dumps(plan, indent=2, ensure_ascii=False), encoding="utf-8")
    return plan


def load_latest_plan() -> dict[str, Any] | None:
    """Load the most recently computed algorithm schedule plan, syncing tracked default_schedule.json updates."""
    default_file = Path(__file__).resolve().parent.parent.parent / "knowledge" / "default_schedule.json"
    default_plan = json.loads(default_file.read_text(encoding="utf-8")) if default_file.exists() else None
    if PLAN_FILE.exists():
        plan = json.loads(PLAN_FILE.read_text(encoding="utf-8"))
        if default_plan and int(plan.get("schedule_version", 1)) < int(default_plan.get("schedule_version", 1)):
            old_posted = {s.get("time"): s.get("posted_date") for s in plan.get("slots", []) if s.get("posted_date")}
            for s in default_plan.get("slots", []):
                if s.get("time") in old_posted:
                    s["posted_date"] = old_posted[s["time"]]
            PLAN_FILE.write_text(json.dumps(default_plan, indent=2), encoding="utf-8")
            return default_plan
        return plan
    if default_plan:
        PLAN_FILE.parent.mkdir(parents=True, exist_ok=True)
        PLAN_FILE.write_text(json.dumps(default_plan, indent=2), encoding="utf-8")
        return default_plan
    return None


def auto_tune_daily_strategy(today: str) -> dict[str, Any] | None:
    """Inspect @piyushshri253's real post performance once per day and bias future topics toward what works."""
    plan = load_latest_plan()
    if not plan or plan.get("auto_tuned_date") == today:
        return plan

    perf = _fetch_ig_performance()
    posts = perf.get("recent_posts") or []
    scored = sorted(
        posts,
        key=lambda p: (int(p.get("comments", 0)) * 3 + int(p.get("likes", 0))),
        reverse=True,
    )
    winning_focus = [p.get("caption", "")[:80] for p in scored[:3] if p.get("caption")]

    reel_eng = sum(int(p.get("likes", 0)) + int(p.get("comments", 0)) * 3 for p in posts if p.get("type") in ("REEL", "VIDEO", "REELS"))
    car_eng = sum(int(p.get("likes", 0)) + int(p.get("comments", 0)) * 3 for p in posts if p.get("type") in ("CAROUSEL_ALBUM", "IMAGE", "FEED"))

    plan["auto_tuned_date"] = today
    plan["followers"] = perf.get("followers", 0)
    plan["winning_focus"] = winning_focus
    plan["best_format"] = "reel" if reel_eng >= car_eng else "graphic"
    PLAN_FILE.parent.mkdir(parents=True, exist_ok=True)
    PLAN_FILE.write_text(json.dumps(plan, indent=2, ensure_ascii=False), encoding="utf-8")
    return plan


def sync_windows_schedule(plan: dict[str, Any]) -> list[str]:
    """Register exact Windows Task Scheduler jobs for each slot in the Algo Plan."""
    synced: list[str] = []
    py_exe = str(BASE_DIR / ".venv" / "Scripts" / "python.exe")
    for idx, slot in enumerate(plan.get("slots", []), start=1):
        raw_time = slot.get("time", "")
        m = re.search(r"(\d{1,2}):(\d{2})\s*(AM|PM)?", raw_time, re.IGNORECASE)
        if not m:
            continue
        hh, mm = int(m.group(1)), int(m.group(2))
        ampm = (m.group(3) or "").upper()
        if ampm == "PM" and hh < 12:
            hh += 12
        elif ampm == "AM" and hh == 12:
            hh = 0
        time_24 = f"{hh:02d}:{mm:02d}"
        post_type = "graphic" if slot.get("type") == "graphic" else "reel"
        task_name = f"PiyushIGSlot_{idx}"
        ps_cmd = (
            f"$a = New-ScheduledTaskAction -Execute '{py_exe}' "
            f"-Argument '-m src.cli post-now --type {post_type}' "
            f"-WorkingDirectory '{BASE_DIR}'; "
            f"$t = New-ScheduledTaskTrigger -Daily -At '{time_24}'; "
            f"$s = New-ScheduledTaskSettingsSet -Hidden -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries; "
            f"Register-ScheduledTask -TaskName '{task_name}' -Action $a -Trigger $t -Settings $s -Force"
        )
        proc = subprocess.run(["powershell", "-NoProfile", "-Command", ps_cmd], capture_output=True, text=True)
        if proc.returncode == 0:
            synced.append(f"{task_name} -> {time_24} ({post_type})")
    return synced
