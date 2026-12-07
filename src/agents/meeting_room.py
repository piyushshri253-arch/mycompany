"""Agent Meeting Room: Google Meet-style CEO <-> HR & Team Standup with Real-Time Task Memory."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import json
import re
import subprocess
from typing import Any

IST = timezone(timedelta(hours=5, minutes=30))

from src.config import APPROVED_DIR, OUTPUT_DIR, PENDING_DIR, REJECTED_DIR
from src.integrations.instagram_api import is_cloudinary_configured, is_instagram_configured
from src.llm import call_llm, is_demo_mode
from src.pipeline import load_state

TASKS_FILE = OUTPUT_DIR / "tasks.json"
HISTORY_FILE = OUTPUT_DIR / "meeting_history.json"

TEAM_DIRECTORY: list[dict[str, Any]] = [
    {
        "name": "Ananya (HR)",
        "key": "hr",
        "team": "hr",
        "role": "HR & Coordinator; summons individuals or teams to Meeting Cabin / CEO Cabin and tracks tasks.",
        "aliases": ("ananya", "hr", "manager", "chief"),
    },
    {
        "name": "Ayush (Research)",
        "key": "res1",
        "team": "research",
        "role": "Deep Researcher (Research Cabin); scans IG trends, HackerNews, Reddit & Dev.to.",
        "aliases": ("ayush", "research", "researcher", "trend"),
    },
    {
        "name": "Riya (Rivals)",
        "key": "res2",
        "team": "research",
        "role": "Competitor Analyst (Research Cabin); studies rival IG Reels, hooks & positioning.",
        "aliases": ("riya", "rival", "rivals", "competitor", "spy"),
    },
    {
        "name": "Kabir (Scripts)",
        "key": "scr1",
        "team": "script",
        "role": "Lead Script Writer (Script Cabin); crafts Hinglish/Hindi/English scripts & captions.",
        "aliases": ("kabir", "script", "scripts", "writer"),
    },
    {
        "name": "Neha (Hooks)",
        "key": "scr2",
        "team": "script",
        "role": "Hook Specialist (Script Cabin); writes 0-3s viral scroll-stopping hooks.",
        "aliases": ("neha", "hook", "hooks"),
    },
    {
        "name": "Vikram (Editor)",
        "key": "ed1",
        "team": "editor",
        "role": "Lead Video Editor (Editor Cabin); directs multi-clip MP4 Reels & pacing.",
        "aliases": ("vikram", "editor", "video", "reel", "mp4"),
    },
    {
        "name": "Rohan (Voice)",
        "key": "ed2",
        "team": "editor",
        "role": "Voice & Audio Studio (Editor Cabin); syncs neural TTS voiceovers & audio timing.",
        "aliases": ("rohan", "voice", "audio", "tts"),
    },
    {
        "name": "Aarav (3D GFX)",
        "key": "ed3",
        "team": "editor",
        "role": "3D Graphic Designer (Editor Cabin); designs 3D perspective SaaS graphics & covers.",
        "aliases": ("aarav", "graphic", "graphics", "3d", "gfx"),
    },
    {
        "name": "Zoya (Motion)",
        "key": "ed4",
        "team": "editor",
        "role": "Motion & Captions Designer (Editor Cabin); crafts synced kinetic captions & themes.",
        "aliases": ("zoya", "motion", "caption", "captions"),
    },
    {
        "name": "Meera (Sales)",
        "key": "sal1",
        "team": "sales",
        "role": "Lead Sales Closer (Sales Cabin); replies to IG comments/DMs & closes Web App deals.",
        "aliases": ("meera", "sales", "lead", "leads", "dm"),
    },
    {
        "name": "Karan (DM Closer)",
        "key": "sal2",
        "team": "sales",
        "role": "DM Qualification Rep (Sales Cabin); handles incoming client DMs & pricing questions.",
        "aliases": ("karan", "closer"),
    },
    {
        "name": "Pooja (Leads)",
        "key": "sal3",
        "team": "sales",
        "role": "Inbound Lead Scout (Sales Cabin); monitors post comments & WEB triggers.",
        "aliases": ("pooja", "inbound"),
    },
    {
        "name": "Dev (Follow-up)",
        "key": "sal4",
        "team": "sales",
        "role": "Follow-up & Pitch Rep (Sales Cabin); prepares cold pitches & WhatsApp handoffs.",
        "aliases": ("dev", "followup", "follow-up"),
    },
    {
        "name": "Arjun (Publish)",
        "key": "pub",
        "team": "publish",
        "role": "Algo Strategist & Auto-Publisher; manages IST schedule slots & live @piyushshri253 uploads.",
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
    """Gather real IST time, slot status (PASSED vs UPCOMING), actual MP4/PNG files, and sales logs."""
    state = load_state()
    now_ist = datetime.now(IST)
    today_str = now_ist.strftime("%Y-%m-%d")
    now_min = now_ist.hour * 60 + now_ist.minute

    approved = sorted(APPROVED_DIR.glob("reel_*.json"))
    pending = sorted(PENDING_DIR.glob("reel_*.json"))
    latest_reels = []
    ready_media_files = []
    publish_errors = []
    for p in (approved + pending)[-6:]:
        try:
            d = json.loads(p.read_text(encoding="utf-8"))
            rid = d["id"]
            pub_id = d.get("published_ig_id")
            mp4_ok = bool(d.get("mp4_video")) or (p.parent / f"reel_{rid:03d}.mp4").exists()
            png_ok = bool(d.get("cover_image")) or (p.parent / f"reel_{rid:03d}_cover.png").exists()
            media_tag = ("MP4 " if mp4_ok else "") + ("3D-GFX" if png_ok else "")
            pub_tag = f" [PUBLISHED IG:{pub_id}]" if pub_id else f" [{d['status'].upper()}]"
            latest_reels.append(f"Reel #{rid:03d}{pub_tag} ({media_tag.strip() or 'Script only'}): {d['script']['title']}")
            if mp4_ok or png_ok:
                ready_media_files.append(f"Reel #{rid:03d}: {media_tag.strip()} -> {d['script']['title']}")
            if d.get("publish_error"):
                publish_errors.append(f"Reel #{rid:03d}: {d['publish_error']}")
        except Exception:
            pass

    # Also list any standalone 3D graphic files created
    for png in sorted(PENDING_DIR.glob("*.png"))[-3:]:
        ready_media_files.append(f"Graphic: {png.name} ({png.stat().st_size // 1024} KB)")

    plan_file = OUTPUT_DIR / "schedule_plan.json"
    schedule_plan = json.loads(plan_file.read_text(encoding="utf-8")) if plan_file.exists() else None
    formatted_slots = []
    if schedule_plan:
        for s in schedule_plan.get("slots", []):
            t_str = s.get("time", "")
            m = re.search(r"(\d{1,2}):(\d{2})\s*(AM|PM)?", t_str, re.IGNORECASE)
            slot_state = "UPCOMING"
            if s.get("posted_date") == today_str and s.get("published_ig_id"):
                slot_state = f"CONFIRMED POSTED TODAY (IG ID: {s['published_ig_id']})"
            elif s.get("posted_date") == today_str or s.get("attempt_date") == today_str:
                slot_state = "ATTEMPTED TODAY (not yet confirmed on IG — check publish_error or retry)"
            elif m:
                hh, mm = int(m.group(1)), int(m.group(2))
                ampm = (m.group(3) or "").upper()
                if ampm == "PM" and hh < 12:
                    hh += 12
                elif ampm == "AM" and hh == 12:
                    hh = 0
                diff = (hh * 60 + mm) - now_min
                if diff < 0:
                    slot_state = "ALREADY PASSED TODAY (missed/over)"
                else:
                    slot_state = f"UPCOMING in {diff // 60}h {diff % 60}m"
            formatted_slots.append(f"{t_str} ({s.get('type', 'reel').upper()}) -> {slot_state}")
    tasks = load_tasks()

    sales_file = OUTPUT_DIR / "sales_log.json"
    sales_log = []
    if sales_file.exists():
        try:
            sales_log = json.loads(sales_file.read_text(encoding="utf-8"))[-6:]
        except Exception:
            pass

    ig_growth_audit = ""
    if is_instagram_configured():
        try:
            from src.agents.researcher import diagnose_ig_growth

            audit = diagnose_ig_growth()
            if audit.get("ok"):
                ig_growth_audit = audit.get("summary", "")
        except Exception:
            pass

    return {
        "now_ist": now_ist.strftime("%I:%M %p IST (%Y-%m-%d)"),
        "scripts_written": state.get("scripts_written", 0),
        "approved_count": len(approved),
        "pending_count": len(pending),
        "rejected_count": len(list(REJECTED_DIR.glob("reel_*.json"))),
        "last_run": state.get("last_run") or "Never",
        "ig_connected": is_instagram_configured(),
        "cloudinary_ready": is_cloudinary_configured(),
        "ig_growth_audit": ig_growth_audit,
        "latest_reels": latest_reels,
        "ready_media_files": ready_media_files,
        "publish_errors": publish_errors,
        "formatted_slots": formatted_slots,
        "schedule_plan": schedule_plan,
        "tasks": tasks[-8:],
        "sales_log": sales_log,
    }


def _find_mentioned_members(text: str) -> list[str]:
    """Return ordered list of team member display names or entire teams mentioned in text."""
    q = text.lower()
    if any(w in q for w in ("poori team", "puri team", "all team", "sabko", "everyone", "saari team", "sari team", "sab log")):
        return [m["name"] for m in TEAM_DIRECTORY]

    found: list[str] = []
    # Team-level group matches
    team_triggers = {
        "sales": ("sales team", "sales wale", "sales vale", "sales cabin", "sales log"),
        "editor": ("editor team", "editing team", "video team", "editor cabin", "graphic team"),
        "research": ("research team", "research cabin", "research wale"),
        "script": ("script team", "script cabin", "script wale"),
    }
    for team_id, phrases in team_triggers.items():
        if any(p in q for p in phrases):
            for m in TEAM_DIRECTORY:
                if m.get("team") == team_id and m["name"] not in found:
                    found.append(m["name"])

    for m in TEAM_DIRECTORY:
        if any(f" {alias}" in f" {q}" or q.startswith(alias) for alias in m["aliases"]):
            if m["name"] not in found:
                found.append(m["name"])
    return found


def _is_summon_command(text: str) -> bool:
    """Detect if CEO is asking to bring/join someone or a team into the room."""
    q = text.lower()
    return any(
        w in q
        for w in (
            "bulao", "bula", "bhula", "bhulau", "lekar aao", "lekr aao", "le aao", "join karwa",
            "join krwa", "join kar", "join kr", "invite", "add ", "meeting mein la",
            "meeting main la", "meeting me la", "cabin mein la", "cabin main la",
        )
    )


def _is_dismiss_command(text: str) -> bool:
    """Detect if CEO is dismissing someone or a team back to their cabin."""
    q = text.lower()
    return any(
        w in q
        for w in ("wapas jao", "wapas ja", "jao", "jaaye", "jaye", "apne cabin", "dismiss", "niklo", "leave meeting", "bhej do")
    )


def _detect_action(question: str) -> str:
    """Detect if CEO Piyush is ordering an immediate executable action (tolerant to Hinglish typos)."""
    q = question.lower()
    has_video = any(k in q for k in ("reel", "video", "vidoe", "vid", "post"))
    has_create = any(k in q for k in ("bna", "bnao", "create", "credate", "naya", "new", "urgent"))
    has_publish = any(k in q for k in ("publish", "live", "upload", "dal", "post kro", "post karo", "post krdo", "post kardo", "krdo", "kardo", "kar do", "kr do"))

    if any(k in q for k in ("mail", "email", "gmail", "piyushshri253")) and any(
        k in q for k in ("report", "share", "bhej", "send", "status", "kaam")
    ) and not has_create:
        return "email_report"
    if any(k in q for k in ("dikhao", "dikha", "show", "watch", "play", "dekhna")) and (
        has_video or any(k in q for k in ("graphic", "photo", "image"))
    ) and not has_create and not has_publish:
        return "show_media"
    is_diagnostic_q = any(w in q for w in ("kyun", "ku ", "ku?", "kab ", "why", "when", "bhul", "kya task", "report", "status", "hua kya")) and not (has_create or has_publish)
    if is_diagnostic_q:
        return "none"
    if any(k in q for k in ("graphic", "carousel", "photo", "image")) and (has_create or has_publish):
        return "post_graphic"
    if has_video and has_publish and ("aur ek" in q or "ek aur" in q or "credate" in q or "create" in q or "naya" in q):
        return "publish_and_create"
    if has_video and has_publish and any(k in q for k in ("jo bnai", "jo bani", "bani hai", "bnai", "ready", "pending", "usko")):
        return "publish_latest"
    if has_video and has_publish:
        return "post_reel"
    if has_video and (has_create or any(k in q for k in ("nikal", "bhej", "jaan", "karn", "krn", "kro", "karo"))):
        return "create_reel_only"
    if "algo" in q and any(k in q for k in ("plan", "check", "bna", "run")):
        return "run_algo"
    if "research" in q and any(k in q for k in ("kro", "karo", "run", "naya")):
        return "deep_research"
    return "none"


def _is_task_assignment(question: str, action: str) -> bool:
    if action in ("create_reel_only", "post_reel", "post_graphic", "publish_latest", "publish_and_create", "run_algo", "deep_research"):
        return True
    q = question.lower()
    return any(w in q for w in ("karo", "kro", "karna", "krna", "banao", "bnao", "taiyar", "ready rakho", "bhej", "check karo")) and "?" not in q


def handle_meet_message(
    question: str,
    participants: list[str] | None = None,
    focused_person: str = "Ananya (HR)",
    history: list[dict[str, str]] | None = None,
    ceo_room: str = "meeting",
) -> dict[str, Any]:
    """Google Meet-style router: CEO moves between Meeting/CEO cabin, HR summons/dismisses, ONLY addressed member replies."""
    current_members = list(participants or ["Ananya (HR)"])
    q_low = question.lower()

    # Check if CEO is moving to Meeting Cabin or back to CEO Cabin
    if any(p in q_low for p in ("apne cabin", "ceo cabin", "mere cabin mein aao", "mere cabin main")):
        ceo_room = "ceo"
    elif any(p in q_low for p in ("meeting room", "meeting cabin", "conference")):
        ceo_room = "meeting"

    mentioned = _find_mentioned_members(question)

    # 0. Dismiss command: send named person(s) / team / all back to their own cabin
    if _is_dismiss_command(question):
        if not mentioned or any(w in q_low for w in ("sab", "all", "poori", "puri", "team")):
            removed = [m for m in current_members if m != "Ananya (HR)"]
            current_members = ["Ananya (HR)"] if "Ananya (HR)" in current_members else []
        else:
            removed = [m for m in mentioned if m in current_members]
            current_members = [m for m in current_members if m not in removed]
        names_str = ", ".join(m.split(" (")[0] for m in removed) or "sab log"
        return {
            "speaker": "Ananya (HR)",
            "reply": f"Ji Sir! {names_str} wapas apne cabin mein ja rahe hain.",
            "action": "none",
            "participants": current_members,
            "added_participants": [],
            "removed_participants": removed,
            "focused_person": "Ananya (HR)",
            "ceo_room": ceo_room,
            "task_id": None,
            "tasks": load_tasks()[-8:],
        }

    # 1. HR Summon flow: CEO asks HR to bring someone or a team into Meeting Cabin or CEO Cabin
    if _is_summon_command(question):
        to_add = [m for m in mentioned if m != "Ananya (HR)"] if mentioned else []
        if not to_add:
            return {
                "speaker": "Ananya (HR)",
                "reply": "Ji Sir, kis member ya team ko bulana hai? (e.g. Kabir, Vikram, Sales team, Editor team, Research team, ya poori team)",
                "action": "none",
                "participants": current_members,
                "added_participants": [],
                "removed_participants": [],
                "focused_person": focused_person,
                "ceo_room": ceo_room,
                "task_id": None,
                "tasks": load_tasks()[-8:],
            }
        added = []
        for m in to_add:
            if m not in current_members:
                current_members.append(m)
                added.append(m)
        new_focus = to_add[0] if len(to_add) == 1 else focused_person
        room_label = "CEO Cabin" if ceo_room == "ceo" else "Meeting Cabin"
        names_str = ", ".join(m.split(" (")[0] for m in to_add)
        return {
            "speaker": "Ananya (HR)",
            "reply": f"Ji Sir! Maine {names_str} ko {room_label} mein bula liya hai. Ab aap directly unse baat kar sakte hain.",
            "action": "none",
            "participants": current_members,
            "added_participants": added,
            "removed_participants": [],
            "focused_person": new_focus,
            "ceo_room": ceo_room,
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
        init_status = "running" if action in ("create_reel_only", "post_reel", "post_graphic", "run_algo", "deep_research") else "assigned"
        t_entry = record_task(assigned_to=speaker, task_text=question, status=init_status)
        task_id = t_entry["id"]

    snap = _collect_live_snapshot()
    role = AGENT_ROLES.get(speaker, "Team Member in Piyush's Agency.")

    if action == "email_report":
        from src.agents.email_marketer import send_cold_email

        subject = f"Agency Live Report — {snap['now_ist']}"
        body = (
            f"Agency Live Status Report ({snap['now_ist']})\n"
            f"==================================================\n"
            f"Scripts Written: {snap['scripts_written']} | Approved/Published: {snap['approved_count']} | Pending Queue: {snap['pending_count']}\n"
            f"Schedule Slots: {snap['formatted_slots'] or 'Not set'}\n\n"
            f"Latest Reels / Posts:\n" + ("\n".join(f"- {r}" for r in snap['latest_reels']) or "- None") + "\n\n"
            f"Ready Media Files:\n" + ("\n".join(f"- {f}" for f in snap['ready_media_files']) or "- None") + "\n\n"
            f"Assigned Tasks:\n" + ("\n".join(f"- #{t['id']} [{t['status']}] {t['assigned_to']}: {t['task']} ({t.get('result') or 'in progress'})" for t in snap['tasks']) or "- None") + "\n\n"
            f"Recent Sales Replies:\n" + ("\n".join(f"- @{s['user']} ({s['channel']}): {s['incoming']}" for s in snap['sales_log']) or "- None")
        )
        em_res = send_cold_email("piyushshri253@gmail.com", subject, body, niche="Agency Report")
        if em_res.get("ok"):
            rep = f"Ji Sir! Maine poori live report ({snap['now_ist']}) aapki Gmail piyushshri253@gmail.com par bhej di hai ✅."
        else:
            rep = f"Sir, report ready karke log kar di hai (Gmail SMTP ke liye `SMTP_APP_PASSWORD` set karna hoga: {em_res.get('error', '')}).\n\n{body[:350]}"
        append_meeting_history("🧑‍💼 Sir", question)
        saved_hist = append_meeting_history(speaker, rep)
        return {
            "speaker": speaker,
            "reply": rep,
            "action": "none",
            "participants": current_members,
            "added_participants": [],
            "removed_participants": [],
            "focused_person": speaker,
            "ceo_room": ceo_room,
            "task_id": task_id,
            "tasks": snap["tasks"],
            "history": saved_hist[-12:],
        }

    if action in ("publish_latest", "publish_and_create", "post_reel", "post_graphic", "show_media"):
        msg_map = {
            "show_media": f"Ji Sir, main {speaker.split(' (')[0]} bol raha hoon — yeh rahi aapki latest Reel video aur graphic, screen par play karke dekh lijiye!",
            "publish_latest": f"Ji Sir! Task #{task_id} start kar diya hai — abhi jo ready Reel pending mein hai use turant @piyushshri253 par publish kar raha hoon!",
            "publish_and_create": f"Ji Sir! Task #{task_id} start — pehle ready Reel turant @piyushshri253 par publish kar raha hoon aur saath hi ek nayi Faceless 3D Reel create karke aapki Gmail par bhi bhej dunga!",
            "post_reel": f"Ji Sir! Task #{task_id} start — abhi nayi Faceless 3D MP4 Reel create karke @piyushshri253 par publish aur piyushshri253@gmail.com par bhej raha hoon!",
            "post_graphic": f"Ji Sir! Task #{task_id} start — abhi naya 4-slide 3D Carousel create karke @piyushshri253 par post karwa raha hoon!",
        }
        rep = msg_map[action]
        append_meeting_history("🧑‍💼 Sir", question)
        saved_hist = append_meeting_history(speaker, rep)
        return {
            "speaker": speaker,
            "reply": rep,
            "action": action,
            "participants": current_members,
            "added_participants": [],
            "removed_participants": [],
            "focused_person": speaker,
            "ceo_room": ceo_room,
            "task_id": task_id,
            "tasks": snap["tasks"],
            "history": saved_hist[-12:],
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
- Current real IST time is **{snap['now_ist']}**. NEVER say a slot marked "ALREADY PASSED TODAY" is still going to post later! Only cite UPCOMING slots as future schedule.
- NEVER make fake future promises like "30 min mein PDF dungi", "15-20 minute mein MP4 ready ho jayega", "main abhi retry kar raha hoon", "kal deck bhej dungi", or "report final touch mein hai".
- NEVER invent fake @usernames (like @founder_ai, @saasguru, @techstartupxyz) or falsely claim you are "manually commenting on other accounts". This system ONLY auto-replies to incoming comments/DMs on @piyushshri253 (logged in Recent Sales Replies below). If Recent Sales Replies says "No replies logged yet", state honestly that 0 comments/DMs have arrived so far.
- Only state what actually exists RIGHT NOW in REAL-TIME ASSIGNED TASK BOARD, LIVE SYSTEM STATE, or LIVE REAL SIGNALS below!
- If Sir asks Arjun (Publish) what was posted vs pending vs schedule, give exact PUBLISHED / PENDING reels and UPCOMING vs PASSED slots.
- If Sir asks Vikram / Aarav / Rohan / Zoya (Editor Studio) what videos or graphics are ready, list exact files from READY MP4 & 3D GRAPHIC FILES below.

REAL-TIME ASSIGNED TASK BOARD:
{tasks_summary}

LIVE SYSTEM STATE:
- Current IST Time: {snap['now_ist']}
- Total Scripts Written: {snap['scripts_written']} | Approved: {snap['approved_count']} | Pending: {snap['pending_count']}
- Last Run: {snap['last_run']}
- Instagram (@piyushshri253): {'Connected' if snap['ig_connected'] else 'Not Connected'} | Cloudinary: {'Ready' if snap['cloudinary_ready'] else 'Not Ready'}
- Today's Schedule Slots (Real-Time Status): {snap['formatted_slots'] or 'Not set'}
- Latest Reels/Posts (Published vs Pending): {snap['latest_reels'] or 'None yet'}
- Ready MP4 & 3D Graphic Files: {snap['ready_media_files'] or 'None yet'}
- Publish Errors: {snap['publish_errors'] or 'None'}
- Recent Sales Replies (Meera Comment + DM Log): {snap['sales_log'] or 'No replies logged yet'}
- @piyushshri253 Growth & Low-Views Diagnostic:
{snap.get('ig_growth_audit') or 'Unavailable'}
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
        "removed_participants": [],
        "focused_person": speaker,
        "ceo_room": ceo_room,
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
