"""Agent Meeting Room: Google Meet-style CEO <-> HR & Team Standup with Real-Time Task Memory."""

from __future__ import annotations

from datetime import datetime
import json
import subprocess
from typing import Any

from src.config import APPROVED_DIR, OUTPUT_DIR, PENDING_DIR, REJECTED_DIR
from src.integrations.instagram_api import is_cloudinary_configured, is_instagram_configured
from src.llm import call_llm, is_demo_mode
from src.pipeline import load_state

TASKS_FILE = OUTPUT_DIR / "tasks.json"
HISTORY_FILE = OUTPUT_DIR / "meeting_history.json"

TEAM_DIRECTORY: list[dict[str, Any]] = [
    {
        "name": "Ananya (HR)",
        "key": "chief",
        "role": "HR & Meeting Coordinator reporting to CEO Piyush; summons team members and tracks overall agency tasks.",
        "aliases": ("ananya", "hr", "manager", "chief"),
    },
    {
        "name": "Ayush (Research)",
        "key": "trend",
        "role": "Deep Researcher & Trend Scout; scans Instagram competitors, HackerNews, Reddit, and Dev.to.",
        "aliases": ("ayush", "research", "researcher", "trend"),
    },
    {
        "name": "Riya (Rivals)",
        "key": "spy",
        "role": "Competitor Analyst; studies rival Web App agencies and winning Reel formats.",
        "aliases": ("riya", "rival", "rivals", "competitor", "spy"),
    },
    {
        "name": "Kabir (Scripts)",
        "key": "script",
        "role": "Hook & Script Writer; writes Hinglish/Hindi/English Reel scripts, hooks, and captions.",
        "aliases": ("kabir", "script", "scripts", "writer", "hook"),
    },
    {
        "name": "Vikram (Editor)",
        "key": "mp4",
        "role": "Video Studio & B-Roll Editor; renders 1080x1920 audio-synced MP4 Reels with dynamic themes.",
        "aliases": ("vikram", "video", "editor", "edit", "mp4", "reel"),
    },
    {
        "name": "Rohan (Voice)",
        "key": "clip",
        "role": "Voice & Visual Media Designer; handles edge-tts neural voiceovers and 9:16 graphics.",
        "aliases": ("rohan", "voice", "audio", "graphic", "image"),
    },
    {
        "name": "Meera (Sales)",
        "key": "sales",
        "role": "Sales & IG Lead Closer; replies to comments & DMs and converts WEB leads.",
        "aliases": ("meera", "sales", "lead", "leads", "dm", "client"),
    },
    {
        "name": "Arjun (Publish)",
        "key": "pub",
        "role": "Algo Strategist & Auto-Publisher; manages @piyushshri253 schedule slots and live IG publishing.",
        "aliases": ("arjun", "publish", "publisher", "post", "schedule", "algo"),
    },
]

AGENT_ROLES = {m["name"]: m["role"] for m in TEAM_DIRECTORY}


def load_tasks() -> list[dict[str, Any]]:
    """Load persistent real-time tasks assigned by CEO Piyush."""
    if TASKS_FILE.exists():
        try:
            return json.loads(TASKS_FILE.read_text(encoding="utf-8"))
        except Exception:
            pass
    return []


def save_tasks(tasks: list[dict[str, Any]]) -> None:
    TASKS_FILE.parent.mkdir(parents=True, exist_ok=True)
    TASKS_FILE.write_text(json.dumps(tasks[-50:], indent=2), encoding="utf-8")


def load_meeting_history() -> list[dict[str, str]]:
    """Load persistent Google Meet conversation history across reloads."""
    if HISTORY_FILE.exists():
        try:
            return json.loads(HISTORY_FILE.read_text(encoding="utf-8"))
        except Exception:
            pass
    return []


def append_meeting_history(role: str, text: str) -> list[dict[str, str]]:
    hist = load_meeting_history()
    hist.append({"role": role, "text": text, "time": datetime.now().strftime("%H:%M")})
    HISTORY_FILE.parent.mkdir(parents=True, exist_ok=True)
    HISTORY_FILE.write_text(json.dumps(hist[-40:], indent=2), encoding="utf-8")
    return hist


def record_task(assigned_to: str, task_text: str, status: str = "assigned", result: str = "") -> dict[str, Any]:
    """Record a new task given by CEO Piyush for real-time tracking."""
    tasks = load_tasks()
    next_id = (tasks[-1]["id"] + 1) if tasks else 1
    entry = {
        "id": next_id,
        "assigned_to": assigned_to,
        "task": task_text,
        "status": status,
        "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "completed_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S") if status == "done" else None,
        "result": result,
    }
    tasks.append(entry)
    save_tasks(tasks)
    return entry


def update_task(task_id: int, status: str, result: str = "") -> dict[str, Any] | None:
    """Update status/result of an existing task in real time."""
    tasks = load_tasks()
    for t in tasks:
        if t.get("id") == task_id:
            t["status"] = status
            if status in ("done", "failed"):
                t["completed_at"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            if result:
                t["result"] = result
            save_tasks(tasks)
            return t
    return None


def _collect_live_snapshot() -> dict[str, Any]:
    """Gather real counts, schedule plan, publish status, and recent tasks."""
    state = load_state()
    approved = sorted(APPROVED_DIR.glob("reel_*.json"))
    pending = sorted(PENDING_DIR.glob("reel_*.json"))
    latest_reels = []
    publish_errors = []
    for p in (approved + pending)[-4:]:
        try:
            d = json.loads(p.read_text(encoding="utf-8"))
            latest_reels.append(f"Reel #{d['id']:03d} ({d['status']}): {d['script']['title']}")
            if d.get("publish_error"):
                publish_errors.append(f"Reel #{d['id']:03d}: {d['publish_error']}")
        except Exception:
            pass

    plan_file = OUTPUT_DIR / "schedule_plan.json"
    schedule_plan = json.loads(plan_file.read_text(encoding="utf-8")) if plan_file.exists() else None
    tasks = load_tasks()

    sales_file = OUTPUT_DIR / "sales_log.json"
    sales_log = []
    if sales_file.exists():
        try:
            sales_log = json.loads(sales_file.read_text(encoding="utf-8"))[-6:]
        except Exception:
            pass

    return {
        "scripts_written": state.get("scripts_written", 0),
        "approved_count": len(approved),
        "pending_count": len(pending),
        "rejected_count": len(list(REJECTED_DIR.glob("reel_*.json"))),
        "last_run": state.get("last_run") or "Never",
        "ig_connected": is_instagram_configured(),
        "cloudinary_ready": is_cloudinary_configured(),
        "latest_reels": latest_reels,
        "publish_errors": publish_errors,
        "schedule_plan": schedule_plan,
        "tasks": tasks[-8:],
        "sales_log": sales_log,
    }


def _find_mentioned_members(text: str) -> list[str]:
    """Return ordered list of team member display names explicitly mentioned in text."""
    q = text.lower()
    if any(w in q for w in ("poori team", "puri team", "all team", "sabko", "everyone", "saari team", "sari team")):
        return [m["name"] for m in TEAM_DIRECTORY]

    found: list[str] = []
    for m in TEAM_DIRECTORY:
        if any(f" {alias}" in f" {q}" or q.startswith(alias) for alias in m["aliases"]):
            if m["name"] not in found:
                found.append(m["name"])
    return found


def _is_summon_command(text: str) -> bool:
    """Detect if CEO is asking HR to bring/join someone or a team into the Google Meet."""
    q = text.lower()
    return any(
        w in q
        for w in (
            "bulao", "bula", "lekar aao", "lekr aao", "le aao", "join karwa",
            "join krwa", "join kar", "join kr", "invite", "add ", "meeting mein la",
            "meeting main la", "meeting me la",
        )
    )


def _detect_action(question: str) -> str:
    """Detect if CEO Piyush is ordering an immediate executable action."""
    q = question.lower()
    if any(k in q for k in ("dikhao", "dikha", "show", "watch", "play", "dekhna")) and any(
        k in q for k in ("video", "reel", "graphic", "photo", "image")
    ):
        return "show_media"
    is_diagnostic_q = any(w in q for w in ("kyun", "ku ", "ku?", "kab ", "why", "when", "bhul", "kya task", "report", "status", "hua kya")) and not any(
        w in q for w in ("abhi", "urgent", "turant", "naya bna", "create", "jaani", "karni", "krni")
    )
    if is_diagnostic_q:
        return "none"
    if any(k in q for k in ("graphic", "photo", "image")) and any(k in q for k in ("post", "bna", "create", "dal", "urgent", "bhej", "jaan", "karn", "krn")):
        return "post_graphic"
    if any(k in q for k in ("reel", "video", "urgent", "post")):
        if any(k in q for k in ("urgent", "bna", "create", "dal", "upload", "nikal", "bhej", "jaan", "karn", "krn", "kro", "karo")):
            return "post_reel"
    if "algo" in q and any(k in q for k in ("plan", "check", "bna", "run")):
        return "run_algo"
    if "research" in q and any(k in q for k in ("kro", "karo", "run", "naya")):
        return "deep_research"
    return "none"


def _is_task_assignment(question: str, action: str) -> bool:
    if action in ("post_reel", "post_graphic", "run_algo", "deep_research"):
        return True
    q = question.lower()
    return any(w in q for w in ("karo", "kro", "karna", "krna", "banao", "bnao", "taiyar", "ready rakho", "bhej", "check karo")) and "?" not in q


def handle_meet_message(
    question: str,
    participants: list[str] | None = None,
    focused_person: str = "Ananya (HR)",
    history: list[dict[str, str]] | None = None,
) -> dict[str, Any]:
    """Google Meet-style router: HR summons members; ONLY the addressed member replies."""
    current_members = list(participants or ["Ananya (HR)"])
    if "Ananya (HR)" not in current_members:
        current_members.insert(0, "Ananya (HR)")

    mentioned = _find_mentioned_members(question)

    # 1. HR Summon flow: CEO asks HR to bring someone or a team into the Meet
    if _is_summon_command(question):
        to_add = [m for m in mentioned if m != "Ananya (HR)"]
        if not to_add:
            return {
                "speaker": "Ananya (HR)",
                "reply": "Ji Sir, kis member ya team ko meeting mein join karwana hai? (e.g. Kabir, Vikram, Meera, Ayush, Arjun, ya poori team)",
                "action": "none",
                "participants": current_members,
                "added_participants": [],
                "focused_person": focused_person,
                "task_id": None,
                "tasks": load_tasks()[-8:],
            }
        added = []
        for m in to_add:
            if m not in current_members:
                current_members.append(m)
                added.append(m)
        new_focus = to_add[0] if len(to_add) == 1 else focused_person
        names_str = ", ".join(m.split(" (")[0] for m in to_add)
        return {
            "speaker": "Ananya (HR)",
            "reply": f"Ji Sir! Maine {names_str} ko Google Meet mein join karwa diya hai. Ab aap directly unse baat kar sakte hain.",
            "action": "none",
            "participants": current_members,
            "added_participants": added,
            "focused_person": new_focus,
            "task_id": None,
            "tasks": load_tasks()[-8:],
        }

    # 2. Pick exact speaker: explicitly mentioned member > currently focused non-HR member > HR
    if mentioned:
        speaker = mentioned[0]
        if speaker not in current_members:
            current_members.append(speaker)
    elif focused_person in current_members:
        speaker = focused_person
    else:
        speaker = "Ananya (HR)"

    # 3. Detect action & record real-time task if CEO assigned one
    action = _detect_action(question)
    task_id = None
    if _is_task_assignment(question, action):
        init_status = "running" if action in ("post_reel", "post_graphic", "run_algo", "deep_research") else "assigned"
        t_entry = record_task(assigned_to=speaker, task_text=question, status=init_status)
        task_id = t_entry["id"]

    snap = _collect_live_snapshot()
    role = AGENT_ROLES.get(speaker, "Team Member in Piyush's Agency.")

    if action == "show_media":
        return {
            "speaker": speaker,
            "reply": f"Ji Sir, main {speaker.split(' (')[0]} bol raha hoon — yeh rahi aapki latest Reel video aur graphic, screen par play karke dekh lijiye!",
            "action": "show_media",
            "participants": current_members,
            "added_participants": [],
            "focused_person": speaker,
            "task_id": task_id,
            "tasks": snap["tasks"],
        }
    if action == "post_reel":
        return {
            "speaker": speaker,
            "reply": f"Ji Sir! Task #{task_id} note kar liya hai — main abhi urgent research + 1080x1920 MP4 Reel bana kar @piyushshri253 par publish karwa raha hoon!",
            "action": "post_reel",
            "participants": current_members,
            "added_participants": [],
            "focused_person": speaker,
            "task_id": task_id,
            "tasks": snap["tasks"],
        }
    if action == "post_graphic":
        return {
            "speaker": speaker,
            "reply": f"Ji Sir! Task #{task_id} start kar diya hai — urgent Graphic bana kar @piyushshri253 par post karwa raha hoon!",
            "action": "post_graphic",
            "participants": current_members,
            "added_participants": [],
            "focused_person": speaker,
            "task_id": task_id,
            "tasks": snap["tasks"],
        }

    tasks_summary = "\n".join(
        f"- Task #{t['id']} [{t['status'].upper()}] -> {t['assigned_to']}: \"{t['task']}\" | Result: {t.get('result') or 'In progress/Recorded'} ({t['created_at']})"
        for t in snap["tasks"]
    ) or "Abhi koi task assign nahi hua hai."

    if is_demo_mode():
        reply = (
            f"Sir, main {speaker.split(' (')[0]} bol raha hoon.\n"
            f"• Recent Tasks:\n{tasks_summary}\n"
            f"• Reels: {snap['scripts_written']} scripts ({snap['approved_count']} approved, {snap['pending_count']} pending)."
        )
        return {
            "speaker": speaker,
            "reply": reply,
            "action": action,
            "participants": current_members,
            "added_participants": [],
            "focused_person": speaker,
            "task_id": task_id,
            "tasks": snap["tasks"],
        }

    hist_text = ""
    if history:
        hist_text = "\n".join(f"{m['role']}: {m['text']}" for m in history[-6:])

    live_signals_block = ""
    if any(k in speaker for k in ("Riya", "Ayush")):
        try:
            from src.agents.researcher import fetch_live_signals

            sigs = fetch_live_signals()[:5]
            live_signals_block = "\nLIVE REAL SIGNALS RIGHT NOW:\n" + "\n".join(
                f"- [{s.source}] {s.title}" for s in sigs
            )
        except Exception:
            pass

    prompt = f"""You are **{speaker}** ({role}) inside a live Google Meet call with CEO **Sir (Piyush)**.
IMPORTANT: ONLY YOU ({speaker}) are speaking right now. Other team members (including HR if you are not HR) are silent.

STRICT HONESTY RULE (MANDATORY):
- NEVER make fake future promises like "30 min mein PDF dungi", "kal deck bhej dungi", "report final touch mein hai", or "spreadsheet bana raha hoon".
- Only state what actually exists RIGHT NOW in REAL-TIME ASSIGNED TASK BOARD, LIVE SYSTEM STATE, or LIVE REAL SIGNALS below!
- If Sir asks for competitor/research report, quote the exact live signals & Reel topics directly right here in your answer.

REAL-TIME ASSIGNED TASK BOARD:
{tasks_summary}

LIVE SYSTEM STATE:
- Total Scripts Written: {snap['scripts_written']} | Approved: {snap['approved_count']} | Pending: {snap['pending_count']}
- Last Run: {snap['last_run']}
- Instagram (@piyushshri253): {'Connected' if snap['ig_connected'] else 'Not Connected'} | Cloudinary: {'Ready' if snap['cloudinary_ready'] else 'Not Ready'}
- Scheduled Slots Today: {snap['schedule_plan'].get('slots') if snap['schedule_plan'] else 'Not set'}
- Latest Reels: {snap['latest_reels']}
- Publish Errors: {snap['publish_errors'] or 'None'}
- Recent Sales Replies (Meera Comment + DM Log): {snap['sales_log'] or 'No replies logged yet'}
{live_signals_block}

RECENT MEET CHAT:
{hist_text}

CEO PIYUSH SAID TO YOU:
"{question}"

Reply concisely in Hinglish starting with "Sir," strictly in character as {speaker}. Keep reply under 80 words."""
    try:
        reply = call_llm(prompt, system_role=f"You are {speaker} in a live Google Meet with CEO Piyush.")
    except Exception as exc:
        reply = (
            f"Sir, main {speaker.split(' (')[0]} bol raha hoon (LLM fallback: {exc}).\n"
            f"Live Reels: {snap['scripts_written']} scripts ({snap['approved_count']} approved, {snap['pending_count']} pending).\n"
            f"Tasks:\n{tasks_summary}"
        )
    append_meeting_history("🧑‍💼 Sir", question)
    saved_hist = append_meeting_history(speaker, reply)
    return {
        "speaker": speaker,
        "reply": reply,
        "action": action,
        "participants": current_members,
        "added_participants": [],
        "focused_person": speaker,
        "task_id": task_id,
        "tasks": snap["tasks"],
        "history": saved_hist[-12:],
    }


def ask_agent_in_meeting(
    agent_name: str,
    question: str,
    history: list[dict[str, str]] | None = None,
) -> dict[str, Any]:
    """Backward-compatible wrapper for CLI/external callers."""
    return handle_meet_message(question, participants=["Ananya (HR)", agent_name], focused_person=agent_name, history=history)
