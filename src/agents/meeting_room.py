"""Agent Meeting Room: Standup & status reporting from any individual agent."""

from __future__ import annotations

import json
from typing import Any

from src.config import APPROVED_DIR, PENDING_DIR, REJECTED_DIR
from src.integrations.instagram_api import is_instagram_configured
from src.llm import call_llm, is_demo_mode
from src.pipeline import load_state

AGENT_ROLES = {
    "Chief of Staff": "Orchestrator managing all 8 agents, daily auto-pilot runs, and quality.",
    "Deep Researcher": "Researches HackerNews, Reddit, Dev.to, competitor gaps, and client demand.",
    "Trend Scout": "Tracks breaking Tech/AI signals across public feeds.",
    "Competitor Spy": "Analyzes competitor Web Dev agencies and winning Instagram Reel formats.",
    "Script Writer": "Writes 0-3s Hinglish hooks, 35s Reel scripts, captions, and hashtags.",
    "Video Studio": "Generates 9:16 cover images, Gemini TTS voiceovers, and 1080x1920 MP4 Reels.",
    "Sales & DM Closer": "Generates cold outreach pitches and replies to incoming WEB client leads.",
    "Auto-Publisher": "Publishes approved Reels to @piyushshri253 and handles daily scheduling.",
}


def _collect_live_snapshot() -> dict[str, Any]:
    """Gather real counts and latest reel titles from disk."""
    state = load_state()
    approved = sorted(APPROVED_DIR.glob("reel_*.json"))
    pending = sorted(PENDING_DIR.glob("reel_*.json"))
    latest_titles = []
    for p in (approved + pending)[-3:]:
        try:
            d = json.loads(p.read_text(encoding="utf-8"))
            latest_titles.append(f"Reel #{d['id']:03d} ({d['status']}): {d['script']['title']}")
        except Exception:
            pass
    return {
        "scripts_written": state.get("scripts_written", 0),
        "approved_count": len(approved),
        "pending_count": len(pending),
        "rejected_count": len(list(REJECTED_DIR.glob("reel_*.json"))),
        "last_run": state.get("last_run") or "Never",
        "ig_connected": is_instagram_configured(),
        "latest_reels": latest_titles,
    }


def ask_agent_in_meeting(agent_name: str, question: str) -> str:
    """Have a specific agent report its completed work, current status, and next schedule."""
    snap = _collect_live_snapshot()
    role = AGENT_ROLES.get(agent_name, "Specialized AI Agent in Piyush's Social Media Force.")

    if is_demo_mode():
        return (
            f"Sir, main **{agent_name}** bol raha hoon.\n"
            f"• Done: Abhi tak total {snap['scripts_written']} scripts bani hain ({snap['approved_count']} auto-approved, {snap['pending_count']} pending). Latest: {', '.join(snap['latest_reels']) or 'None'}.\n"
            f"• Current Status: Last run {snap['last_run']} ko hua tha. Instagram (@piyushshri253): {'Connected ✅' if snap['ig_connected'] else 'Token needed'}.\n"
            "• Next Schedule: Daily Auto-Pilot (`run_daily.ps1`) se next Reel + comment scan scheduled hai."
        )

    prompt = f"""You are **{agent_name}** ({role}) reporting directly to your boss **Sir (Piyush)** in a live team standup meeting.

REAL SYSTEM DATA RIGHT NOW:
- Total Scripts Written: {snap['scripts_written']}
- Auto-Approved Reels Ready: {snap['approved_count']}
- Pending Reels: {snap['pending_count']}
- Last Pipeline Run: {snap['last_run']}
- Instagram (@piyushshri253) API Connected: {snap['ig_connected']}
- Latest Reels: {snap['latest_reels']}

SIR'S QUESTION TO YOU:
"{question}"

Reply in crisp, respectful Hinglish starting with "Sir," covering ONLY facts from the data above:
1. **Abhi tak kya ho gaya (Done)**
2. **Abhi kya chal raha hai (Current Status)**
3. **Aage ka schedule / kya pending hai (Next)**
Keep it under 90 words."""
    return call_llm(prompt, system_role=f"You are {agent_name} in Piyush's AI Content Command Center.")
