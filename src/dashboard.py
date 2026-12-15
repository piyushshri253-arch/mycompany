"""Local Web Dashboard server for Social Media Agent Force."""

from __future__ import annotations

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import shutil
import threading
from typing import Any

from datetime import datetime, timedelta, timezone
from src.agents.ab_tester import generate_ab_variants
from src.agents.algo_strategist import PLAN_FILE, auto_tune_daily_strategy, compute_algo_strategy, load_latest_plan, sync_windows_schedule
from src.agents.deconstructor import deconstruct_viral_reel
from src.agents.email_marketer import draft_email_campaign, find_lead_emails, is_smtp_configured, load_email_log, send_cold_email
from src.agents.harness_audit import run_harness_audit
from src.agents.lead_responder import generate_lead_reply, generate_sales_pitch
from src.agents.meeting_room import AGENT_ROLES, handle_meet_message, load_meeting_history, load_tasks, update_task
from src.agents.researcher import fetch_live_signals, run_deep_research
from src.agents.style_cloner import clone_creator_style, load_editing_style
from src.config import APPROVED_DIR, GEMINI_MODEL, GROQ_API_KEY, OUTPUT_DIR, PENDING_DIR, REJECTED_DIR
from src.integrations.instagram_api import auto_reply_dms, auto_reply_to_leads, discover_high_engagement_prospects, is_cloudinary_configured, is_instagram_configured
from src.llm import is_demo_mode
from src.pipeline import load_state, publish_existing_reel, render_reel_markdown, run_pipeline, save_state

UI_HTML = Path(__file__).resolve().parent / "ui" / "index.html"


def _move_reel_by_id(reel_id: int, target_dir: Path, new_status: str, edited_hook: str | None = None) -> bool:
    """Move a pending reel (.json + .md) to approved or rejected."""
    json_path = PENDING_DIR / f"reel_{reel_id:03d}.json"
    if not json_path.exists():
        return False
    data = json.loads(json_path.read_text(encoding="utf-8"))
    data["status"] = new_status
    if edited_hook:
        data["script"]["hook"] = edited_hook
        if data["script"].get("scenes"):
            data["script"]["scenes"][0]["spoken"] = edited_hook

    md_path = json_path.with_suffix(".md")
    json_path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    md_path.write_text(render_reel_markdown(data), encoding="utf-8")
    shutil.move(str(json_path), str(target_dir / json_path.name))
    if md_path.exists():
        shutil.move(str(md_path), str(target_dir / md_path.name))
    return True


def _load_reels_safe(folder: Path) -> list[dict[str, Any]]:
    """Load reel JSON files safely so one corrupt file never 502-crashes /api/status."""
    items: list[dict[str, Any]] = []
    for p in sorted(folder.glob("reel_*.json")):
        try:
            items.append(json.loads(p.read_text(encoding="utf-8")))
        except Exception:
            continue
    return items


def _trigger_github_hyperframes_workflow(workflow_file: str = "hyperframes_daily_reels.yml") -> tuple[bool, str]:
    """Dispatch a 24x7 Cloud workflow on GitHub Actions."""
    import os
    import urllib.request

    token = os.getenv("GITHUB_TOKEN", "").strip()
    repo = os.getenv("GITHUB_REPO", "piyushshri253-arch/mycompany").strip()
    if not token:
        return False, "GITHUB_TOKEN not set"
    url = f"https://api.github.com/repos/{repo}/actions/workflows/{workflow_file}/dispatches"
    req = urllib.request.Request(
        url,
        data=json.dumps({"ref": "main"}).encode("utf-8"),
        method="POST",
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json",
            "User-Agent": "social-media-agent-force",
            "Content-Type": "application/json",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            return resp.status in (200, 201, 204), f"HTTP {resp.status}"
    except Exception as exc:
        return False, str(exc)


def _run_slot_and_mark(slot_time: str, today: str, is_gfx: bool) -> None:
    """Run scheduled pipeline and mark posted_date ONLY when published_ig_id is actually confirmed."""
    log_path = OUTPUT_DIR / "last_run_log.txt"
    try:
        reels = run_pipeline(
            count=1,
            with_image=is_gfx,
            with_carousel=is_gfx,
            with_mp4=not is_gfx,
            auto_approve=True,
        )
        pub_id = (reels[0] or {}).get("published_ig_id") if reels else None
        plan = load_latest_plan()
        if plan:
            for s in plan.get("slots", []):
                if s.get("time") == slot_time:
                    if pub_id:
                        s["posted_date"] = today
                        s["published_ig_id"] = pub_id
                        s.pop("attempt_date", None)
                        s.pop("attempt_ts", None)
                    else:
                        s.pop("attempt_date", None)
                        s.pop("attempt_ts", None)
            PLAN_FILE.write_text(json.dumps(plan, indent=2), encoding="utf-8")
    except Exception as exc:
        try:
            log_path.write_text(f"Scheduled slot {slot_time} error: {exc}\n", encoding="utf-8")
        except Exception:
            pass
        plan = load_latest_plan()
        if plan:
            for s in plan.get("slots", []):
                if s.get("time") == slot_time:
                    s.pop("attempt_date", None)
                    s.pop("attempt_ts", None)
            PLAN_FILE.write_text(json.dumps(plan, indent=2), encoding="utf-8")


_TICK_LOCK = threading.Lock()


def _minutes_since_last_ig_post() -> float | None:
    """Query live Instagram Graph API to enforce a hard 4-hour anti-spam cooldown even across Render restarts."""
    try:
        import httpx
        from src.config import IG_ACCESS_TOKEN, IG_USER_ID
        from src.integrations.instagram_api import _get_graph_base

        base = _get_graph_base(IG_ACCESS_TOKEN)
        r = httpx.get(
            f"{base}/{IG_USER_ID}/media",
            params={"fields": "timestamp", "limit": 1, "access_token": IG_ACCESS_TOKEN},
            timeout=8.0,
        )
        if r.is_success:
            data = r.json().get("data") or []
            if data and data[0].get("timestamp"):
                ts_str = data[0]["timestamp"].replace("Z", "+00:00")
                if ts_str.endswith("+0000"):
                    ts_str = ts_str[:-5] + "+00:00"
                last_dt = datetime.fromisoformat(ts_str)
                return (datetime.now(timezone.utc) - last_dt.astimezone(timezone.utc)).total_seconds() / 60.0
    except Exception:
        pass
    return None


def _handle_tick() -> dict[str, Any]:
    """Process comments/DMs and trigger any due IST schedule slot without double-firing."""
    import re as _re
    import time as _time

    ist_now = datetime.now(timezone(timedelta(hours=5, minutes=30)))
    res: dict[str, Any] = {"ok": True, "ist": ist_now.strftime("%Y-%m-%d %H:%M IST")}
    if not _TICK_LOCK.acquire(blocking=False):
        res["busy"] = True
        return res
    try:
        from src.agents.growth_council import load_auth_policy, maybe_run_autonomous_council

        auth_policy = load_auth_policy()
        threading.Thread(target=maybe_run_autonomous_council, daemon=True).start()
        if is_instagram_configured():
            try:
                c_res = auto_reply_to_leads(dry_run=False) if auth_policy.get("auto_reply_comments", True) else []
                d_res = auto_reply_dms(dry_run=False) if auth_policy.get("auto_reply_dms", True) else []
                res["comments_replied"] = len(c_res)
                res["dms_replied"] = len(d_res)
            except Exception as exc:
                res["reply_err"] = str(exc)
            plan = auto_tune_daily_strategy(ist_now.strftime("%Y-%m-%d")) or load_latest_plan()
            mins_since = _minutes_since_last_ig_post()
            if mins_since is not None:
                res["minutes_since_last_ig_post"] = round(mins_since, 1)
            # One-time 11:00 PM IST test trigger for 2026-12-11 (bypasses 4h cooldown)
            if (
                ist_now.strftime("%Y-%m-%d") == "2026-12-11"
                and 23 * 60 <= (ist_now.hour * 60 + ist_now.minute) <= 23 * 60 + 15
                and plan is not None
                and not plan.get("test_11pm_2026_12_11")
            ):
                import os as _os_test
                if _os_test.getenv("RENDER"):
                    ok_gh, msg_gh = _trigger_github_hyperframes_workflow()
                    if ok_gh:
                        plan["test_11pm_2026_12_11"] = True
                        PLAN_FILE.write_text(json.dumps(plan, indent=2), encoding="utf-8")
                        res["triggered_11pm_test"] = True
            if auth_policy.get("auto_publish_reels", True) and plan and (mins_since is None or mins_since >= 240.0):
                today = ist_now.strftime("%Y-%m-%d")
                now_ts = _time.time()
                changed = False
                for slot in plan.get("slots", []):
                    if slot.get("posted_date") == today:
                        continue
                    if slot.get("attempt_date") == today and (now_ts - float(slot.get("attempt_ts", 0))) < 900:
                        continue
                    m = _re.search(r"(\d{1,2}):(\d{2})\s*(AM|PM)?", slot.get("time", ""), _re.IGNORECASE)
                    if not m:
                        continue
                    hh, mm = int(m.group(1)), int(m.group(2))
                    ampm = (m.group(3) or "").upper()
                    if ampm == "PM" and hh < 12:
                        hh += 12
                    elif ampm == "AM" and hh == 12:
                        hh = 0
                    diff_min = (ist_now.hour * 60 + ist_now.minute) - (hh * 60 + mm)
                    if 0 <= diff_min <= 240:
                        is_gfx = slot.get("type") == "graphic"
                        is_interview = slot.get("type") == "interview_reel"
                        # Render Free (512MB) handles Replies; Reels & Interview Reels dispatch to GitHub Actions HyperFrames
                        import os as _os_tick
                        if _os_tick.getenv("RENDER") and not is_gfx:
                            wf = "morning_interview_reel.yml" if is_interview else "hyperframes_daily_reels.yml"
                            ok_gh, msg_gh = _trigger_github_hyperframes_workflow(wf)
                            if ok_gh:
                                slot["attempt_date"] = today
                                slot["attempt_ts"] = now_ts
                                slot["posted_date"] = today
                                changed = True
                                res["triggered_slot"] = slot
                                res["triggered_github_workflow"] = True
                                break
                            res["github_dispatch_skipped"] = msg_gh
                            continue
                        slot["attempt_date"] = today
                        slot["attempt_ts"] = now_ts
                        changed = True
                        res["triggered_slot"] = slot
                        PLAN_FILE.write_text(json.dumps(plan, indent=2), encoding="utf-8")
                        threading.Thread(
                            target=_run_slot_and_mark,
                            args=(slot.get("time", ""), today, is_gfx),
                            daemon=True,
                        ).start()
                        break
                if changed:
                    PLAN_FILE.write_text(json.dumps(plan, indent=2), encoding="utf-8")
    finally:
        _TICK_LOCK.release()
    return res


class DashboardHandler(BaseHTTPRequestHandler):
    """HTTP handler for dashboard UI and agent APIs."""

    def _send_json(self, payload: Any, status: int = 200) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _read_json(self) -> dict[str, Any]:
        length = int(self.headers.get("Content-Length", "0"))
        if length == 0:
            return {}
        return json.loads(self.rfile.read(length).decode("utf-8"))

    def log_message(self, format: str, *args: Any) -> None:
        return

    def do_GET(self) -> None:
        if self.path == "/" or self.path == "/index.html":
            html = UI_HTML.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(html)))
            self.end_headers()
            self.wfile.write(html)
            return

        if self.path.split("?", 1)[0] == "/privacy":
            priv_html = (
                b"<!DOCTYPE html><html><head><meta charset='utf-8'><title>Privacy Policy - CodeWithPiyush.ai</title></head>"
                b"<body style='font-family:sans-serif;max-width:720px;margin:40px auto;line-height:1.6;padding:0 16px;'>"
                b"<h1>Privacy Policy - Piyush Srivastava (@codewithpiyush.ai)</h1>"
                b"<p>This application automates content publishing, comment replies, and direct message responses exclusively for the connected business account (@codewithpiyush.ai).</p>"
                b"<p>We do not sell, rent, or share user data with third parties. Messages and comments are processed solely to respond to user inquiries. For data deletion requests, contact piyushshri253@gmail.com.</p>"
                b"</body></html>"
            )
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(priv_html)))
            self.end_headers()
            self.wfile.write(priv_html)
            return

        if self.path.startswith("/media/"):
            from urllib.parse import unquote
            rel = unquote(self.path.split("?", 1)[0]).removeprefix("/media/").lstrip("/")
            target = (OUTPUT_DIR / rel).resolve()
            if OUTPUT_DIR.resolve() in target.parents and target.exists() and target.is_file():
                size = target.stat().st_size
                ext = target.suffix.lower()
                ctype = (
                    "video/mp4" if ext == ".mp4"
                    else "image/jpeg" if ext in (".jpg", ".jpeg")
                    else "image/png"
                )
                range_hdr = self.headers.get("Range")
                if range_hdr and range_hdr.startswith("bytes="):
                    try:
                        spec = range_hdr.removeprefix("bytes=").split(",")[0].strip()
                        s_str, e_str = spec.split("-", 1)
                        start = int(s_str) if s_str else 0
                        end = int(e_str) if e_str else size - 1
                        end = min(end, size - 1)
                        if start <= end and start < size:
                            length = end - start + 1
                            self.send_response(206)
                            self.send_header("Content-Type", ctype)
                            self.send_header("Accept-Ranges", "bytes")
                            self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
                            self.send_header("Content-Length", str(length))
                            self.end_headers()
                            with target.open("rb") as fh:
                                fh.seek(start)
                                rem = length
                                while rem > 0:
                                    chunk = fh.read(min(65536, rem))
                                    if not chunk:
                                        break
                                    self.wfile.write(chunk)
                                    rem -= len(chunk)
                            return
                    except Exception:
                        pass
                self.send_response(200)
                self.send_header("Content-Type", ctype)
                self.send_header("Accept-Ranges", "bytes")
                self.send_header("Content-Length", str(size))
                self.end_headers()
                with target.open("rb") as fh:
                    while True:
                        chunk = fh.read(65536)
                        if not chunk:
                            break
                        self.wfile.write(chunk)
                return
            self._send_json({"error": "Media not found"}, status=404)
            return

        if self.path == "/api/competitors":
            from src.agents.competitor_intelligence import collect_competitor_content, load_latest_competitor_insights, load_tracked_competitors

            insights = load_latest_competitor_insights()
            self._send_json({
                "ok": True,
                "competitors": load_tracked_competitors(),
                "recent_content": insights.get("recent_content") or collect_competitor_content(force_refresh=False)[:12],
                "insights": insights,
            })
            return

        if self.path == "/api/research-dashboard":
            from src.agents.deep_research_engine import get_performance_feedback, load_content_history

            reels = _load_reels_safe(APPROVED_DIR) + _load_reels_safe(PENDING_DIR)
            items = []
            for r in sorted(reels, key=lambda x: int(x.get("id", 0)), reverse=True)[:15]:
                res = r.get("research") or {}
                dossier = res.get("factual_dossier") or {}
                vid_an = res.get("video_analysis") or {}
                strat = res.get("strategy") or {}
                items.append({
                    "id": r.get("id"),
                    "title": (r.get("script") or {}).get("title") or res.get("selected_topic", ""),
                    "status": r.get("status", "pending"),
                    "published_ig_id": r.get("published_ig_id"),
                    "research_confidence": dossier.get("research_confidence"),
                    "trend_vs_evergreen": dossier.get("trend_vs_evergreen"),
                    "confirmed_facts": dossier.get("confirmed_facts", [])[:5],
                    "sources": dossier.get("sources", [])[:6],
                    "reference_videos": vid_an.get("videos", [])[:5],
                    "selected_angle": strat.get("selected_angle"),
                    "angles_count": len(strat.get("angles", [])),
                    "script_versions_count": len(r.get("script_versions") or []),
                    "quality_score": (r.get("review") or {}).get("score"),
                    "review_notes": (r.get("review") or {}).get("reviewer_notes", ""),
                })
            self._send_json({
                "ok": True,
                "items": items,
                "history_count": len(load_content_history()),
                "performance_feedback": get_performance_feedback(),
            })
            return

        if self.path == "/api/flow-clips":
            flow_dir = OUTPUT_DIR / "flow_clips"
            flow_dir.mkdir(parents=True, exist_ok=True)
            clips = [
                {"name": p.name, "size_mb": round(p.stat().st_size / (1024 * 1024), 2)}
                for p in sorted(flow_dir.glob("*.mp4"))
                if not p.name.startswith("_")
            ]
            used_dir = flow_dir / "used"
            used_count = len(list(used_dir.glob("*.mp4"))) if used_dir.exists() else 0
            prompt_files = sorted(
                list(PENDING_DIR.glob("*.flow_prompts.txt")) + list(APPROVED_DIR.glob("*.flow_prompts.txt")),
                key=lambda p: p.stat().st_mtime,
                reverse=True,
            )
            latest_prompts = prompt_files[0].read_text(encoding="utf-8", errors="ignore") if prompt_files else ""
            self._send_json({"ok": True, "clips": clips, "used_count": used_count, "latest_prompts": latest_prompts})
            return

        if self.path == "/api/council":
            from src.agents.growth_council import COUNCIL_LOG_FILE, EXPERIMENTS_FILE, _load_json_list, load_auth_policy

            self._send_json({
                "ok": True,
                "council_history": _load_json_list(COUNCIL_LOG_FILE)[-5:],
                "experiments": _load_json_list(EXPERIMENTS_FILE)[-10:],
                "auth_policy": load_auth_policy(),
            })
            return

        if self.path == "/api/status":
            try:
                pending = _load_reels_safe(PENDING_DIR)
                approved = _load_reels_safe(APPROVED_DIR)
                last_log = ""
                if (OUTPUT_DIR / "last_run_log.txt").exists():
                    last_log = (OUTPUT_DIR / "last_run_log.txt").read_text(encoding="utf-8", errors="ignore")
                self._send_json({
                    "state": load_state(),
                    "pending": pending,
                    "approved": approved,
                    "approved_count": len(approved),
                    "rejected_count": len(list(REJECTED_DIR.glob("reel_*.json"))),
                    "demo_mode": is_demo_mode(),
                    "model": GEMINI_MODEL,
                    "ig_configured": is_instagram_configured(),
                    "cloudinary_configured": is_cloudinary_configured(),
                    "groq_configured": bool(GROQ_API_KEY),
                    "schedule_plan": load_latest_plan(),
                    "last_run_log": last_log,
                })
            except Exception as exc:
                self._send_json({"ok": False, "error": str(exc)}, status=500)
            return

        if self.path == "/api/signals":
            signals = [s.to_dict() for s in fetch_live_signals()]
            self._send_json({"signals": signals})
            return

        if self.path == "/api/audit":
            self._send_json(run_harness_audit())
            return

        if self.path == "/api/tick":
            self._send_json(_handle_tick())
            return

        if self.path == "/api/algo-plan":
            self._send_json(load_latest_plan() or compute_algo_strategy())
            return

        if self.path == "/api/studio/state":
            from src.agents.reference_analyzer import load_reference_style_profile

            proj_dirs = sorted(OUTPUT_DIR.glob("_hf_reel_*"), key=lambda p: p.stat().st_mtime, reverse=True)
            latest_proj = proj_dirs[0] if proj_dirs else None
            sb = []
            va = {}
            mp4_url = ""
            if latest_proj:
                sb_f = latest_proj / "storyboard.json"
                va_f = latest_proj / "visual_audit.json"
                if sb_f.exists():
                    sb = json.loads(sb_f.read_text(encoding="utf-8"))
                if va_f.exists():
                    va = json.loads(va_f.read_text(encoding="utf-8"))
                rid_str = latest_proj.name.replace("_hf_reel_", "")
                for cand in (
                    OUTPUT_DIR / "pending" / f"studio_reel_{rid_str}.mp4",
                    OUTPUT_DIR / "pending" / f"reel_{rid_str}.mp4",
                    OUTPUT_DIR / "approved" / f"reel_{rid_str}.mp4",
                ):
                    if cand.exists():
                        mp4_url = "/media/" + cand.relative_to(OUTPUT_DIR).as_posix()
                        break
            if not mp4_url and (OUTPUT_DIR / "pending" / "studio_acceptance_35s.mp4").exists():
                mp4_url = "/media/pending/studio_acceptance_35s.mp4"
                if (OUTPUT_DIR / "_hf_reel_960" / "storyboard.json").exists():
                    latest_proj = OUTPUT_DIR / "_hf_reel_960"
                    sb = json.loads((latest_proj / "storyboard.json").read_text(encoding="utf-8"))
                    va = json.loads((latest_proj / "visual_audit.json").read_text(encoding="utf-8")) if (latest_proj / "visual_audit.json").exists() else {}
            self._send_json({
                "ok": True,
                "style_profile": load_reference_style_profile(),
                "project_dir": str(latest_proj) if latest_proj else "",
                "storyboard": sb,
                "visual_audit": va,
                "mp4_url": mp4_url,
            })
            return

        if self.path.startswith("/api/custom-assets"):
            import base64 as _b64
            from src.config import BASE_DIR

            cust_dir = BASE_DIR / "assets" / "custom_objects"
            cust_dir.mkdir(parents=True, exist_ok=True)
            inc = "include_data=1" in self.path
            items = []
            for p in sorted(cust_dir.iterdir()):
                if p.is_file() and p.suffix.lower() in {".png", ".jpg", ".jpeg", ".webp", ".svg"}:
                    row: dict[str, Any] = {"name": p.name, "size": p.stat().st_size}
                    if inc and p.stat().st_size <= 3_000_000:
                        row["data_b64"] = _b64.b64encode(p.read_bytes()).decode("ascii")
                    items.append(row)
            self._send_json({"ok": True, "files": items})
            return

        if self.path == "/api/tasks":
            sales_file = OUTPUT_DIR / "sales_log.json"
            sales_log = json.loads(sales_file.read_text(encoding="utf-8")) if sales_file.exists() else []
            self._send_json({
                "tasks": load_tasks(),
                "history": load_meeting_history()[-12:],
                "sales_log": sales_log[-15:],
                "email_log": load_email_log()[-15:],
                "smtp_configured": is_smtp_configured(),
            })
            return

        self._send_json({"error": "Not found"}, status=404)

    def do_POST(self) -> None:
        try:
            self._handle_post()
        except Exception as exc:
            self._send_json({"ok": False, "error": str(exc), "reply": f"Sir, server error aaya: {exc}"}, status=500)

    def _handle_post(self) -> None:
        body = self._read_json()

        if self.path == "/api/custom-assets":
            import base64 as _b64
            from src.config import BASE_DIR

            cust_dir = BASE_DIR / "assets" / "custom_objects"
            cust_dir.mkdir(parents=True, exist_ok=True)
            fname = Path(str(body.get("filename") or "scene_1.png")).name
            raw_b64 = str(body.get("data_b64") or "").split(",", 1)[-1]
            if not raw_b64:
                self._send_json({"ok": False, "error": "Missing data_b64"}, status=400)
                return
            dest = cust_dir / fname
            dest.write_bytes(_b64.b64decode(raw_b64))
            self._send_json({"ok": True, "saved": str(dest), "name": fname})
            return

        if self.path == "/api/run":
            def _exec_run() -> list[dict[str, Any]]:
                tid = body.get("task_id")
                try:
                    reels = run_pipeline(
                        count=1,
                        topic_override=body.get("topic"),
                        with_image=bool(body.get("with_image", False)),
                        with_carousel=bool(body.get("with_carousel", body.get("with_image", False))),
                        with_mp4=bool(body.get("with_mp4", False)),
                        auto_approve=bool(body.get("auto_approve", False)),
                        language=body.get("language", "auto"),
                        email_to=body.get("email_to"),
                    )
                    if tid and reels:
                        r0 = reels[0]
                        pub = r0.get("published_ig_id") or r0.get("instagram_post_id")
                        err = r0.get("publish_error")
                        summary = f"Reel #{r0['id']:03d} ({r0.get('script', {}).get('title', '')})"
                        if pub:
                            summary += f" -> Published IG ID {pub}"
                        elif err:
                            summary += f" -> Publish Error: {err}"
                        update_task(int(tid), "done" if not err else "failed", summary)
                    elif tid:
                        update_task(int(tid), "failed", "Pipeline returned no reels")
                    return reels
                except Exception as exc:
                    if tid:
                        update_task(int(tid), "failed", f"Pipeline error: {exc}")
                    return []

            if body.get("async"):
                threading.Thread(target=_exec_run, daemon=True).start()
                self._send_json({"ok": True, "queued": True, "task_id": body.get("task_id")})
                return

            reels = _exec_run()
            self._send_json({"created": len(reels), "reels": reels})
            return

        if self.path == "/api/auto-reply":
            try:
                live = bool(body.get("live", False))
                c_items = auto_reply_to_leads(dry_run=not live)
                d_items = auto_reply_dms(dry_run=not live)
                self._send_json({"ok": True, "items": c_items + [{"username": d["sender"], "comment": d["message"], "reply": d["reply"]} for d in d_items]})
            except Exception as exc:
                self._send_json({"ok": False, "error": str(exc)}, status=400)
            return

        if self.path == "/api/manychat-webhook":
            try:
                from src.agents.lead_responder import generate_lead_reply, generate_short_comment_ack
                from src.integrations.instagram_api import _log_sales_event

                ev_type = str(body.get("type") or "dm").strip().lower()
                username = str(body.get("username") or body.get("ig_username") or body.get("first_name") or "user").strip()
                text = str(body.get("text") or body.get("last_input_text") or body.get("comment") or "").strip()
                post_ctx = str(body.get("post_caption") or "").strip()
                if not text:
                    self._send_json({"ok": False, "error": "Missing text"}, status=400)
                    return

                hist = [f"Post Context: {post_ctx[:220]}"] if post_ctx else None
                dm_reply = generate_lead_reply(text, channel=ev_type, conversation_history=hist, sender_name=username)
                public_reply = generate_short_comment_ack(text, username=username) if ev_type == "comment" else ""
                _log_sales_event(f"manychat_{ev_type}", username, text, dm_reply, "sent")
                self._send_json({"ok": True, "public_reply": public_reply, "dm_reply": dm_reply})
            except Exception as exc:
                self._send_json({"ok": False, "error": str(exc)}, status=400)
            return

        if self.path == "/api/meeting":
            question = body.get("question", "Kya work chal raha hai?")
            participants = body.get("participants") or ["Ananya (HR)"]
            focused_person = body.get("focused_person", "Ananya (HR)")
            history = body.get("history") or []
            ceo_room = body.get("ceo_room", "meeting")
            res = handle_meet_message(question, participants=participants, focused_person=focused_person, history=history, ceo_room=ceo_room)
            self._send_json(res)
            return

        if self.path == "/api/ab-test":
            try:
                res = generate_ab_variants(int(body["id"]))
                self._send_json({"ok": True, **res})
            except Exception as exc:
                self._send_json({"ok": False, "error": str(exc)}, status=400)
            return

        if self.path == "/api/competitors":
            from src.agents.competitor_intelligence import add_tracked_competitor, remove_tracked_competitor, run_competitor_intelligence

            action = str(body.get("action") or "add").lower()
            if action == "analyze":
                report = run_competitor_intelligence(force_refresh=bool(body.get("force", True)))
                self._send_json({"ok": True, "insights": report})
                return
            if action == "delete":
                ok = remove_tracked_competitor(str(body.get("id") or ""))
                self._send_json({"ok": ok})
                return
            handle = str(body.get("handle") or "").strip()
            if not handle:
                self._send_json({"ok": False, "error": "Handle or channel URL required."}, status=400)
                return
            entry = add_tracked_competitor(
                platform=str(body.get("platform") or "instagram"),
                handle_or_url=handle,
                label=str(body.get("label") or ""),
            )
            self._send_json({"ok": True, "competitor": entry})
            return

        if self.path == "/api/flow-clips":
            import base64
            import re as _re

            flow_dir = OUTPUT_DIR / "flow_clips"
            flow_dir.mkdir(parents=True, exist_ok=True)
            raw_name = Path(str(body.get("filename") or "scene_1.mp4")).name
            safe_name = _re.sub(r"[^a-zA-Z0-9._-]+", "_", raw_name)
            if not safe_name.lower().endswith(".mp4"):
                safe_name += ".mp4"
            b64_data = str(body.get("data_b64") or "")
            if "," in b64_data and b64_data.startswith("data:"):
                b64_data = b64_data.split(",", 1)[1]
            try:
                vid_bytes = base64.b64decode(b64_data)
                if len(vid_bytes) < 10_000:
                    self._send_json({"ok": False, "error": "Video file too small or empty."}, status=400)
                    return
                dest = flow_dir / safe_name
                dest.write_bytes(vid_bytes)
                self._send_json({"ok": True, "filename": safe_name, "bytes": len(vid_bytes)})
            except Exception as exc:
                self._send_json({"ok": False, "error": str(exc)}, status=400)
            return

        if self.path == "/api/flow-clips/delete":
            target_name = Path(str(body.get("filename") or "")).name
            target_path = OUTPUT_DIR / "flow_clips" / target_name
            if target_name and target_path.exists() and target_path.is_file():
                target_path.unlink(missing_ok=True)
                self._send_json({"ok": True})
            else:
                self._send_json({"ok": False, "error": "Clip not found"}, status=404)
            return

        if self.path == "/api/council":
            from src.agents.growth_council import run_autonomous_council, save_auth_policy

            if "auth_policy" in body and isinstance(body["auth_policy"], dict):
                saved = save_auth_policy(body["auth_policy"])
                self._send_json({"ok": True, "auth_policy": saved})
                return
            rec = run_autonomous_council(trigger_reason=body.get("trigger") or "dashboard_manual")
            self._send_json({"ok": True, "council": rec})
            return

        if self.path == "/api/deep-research":
            report = run_deep_research(body.get("query") or "Web App Development & AI Automation")
            self._send_json({"report": report})
            return

        if self.path == "/api/deconstruct":
            res = deconstruct_viral_reel(body.get("text") or "Replacing Excel & WhatsApp with Custom Web Apps")
            self._send_json(res)
            return

        if self.path == "/api/tick":
            self._send_json(_handle_tick())
            return

        if self.path == "/api/algo-plan":
            plan = compute_algo_strategy()
            sync_windows_schedule(plan)
            self._send_json(plan)
            return

        if self.path == "/api/set-slot":
            time_24 = (body.get("time") or "18:30").strip()
            post_type = "graphic" if body.get("type") == "graphic" else "reel"
            plan = load_latest_plan() or compute_algo_strategy()
            hh, mm = map(int, time_24.split(":"))
            ampm = "AM" if hh < 12 else "PM"
            h12 = hh % 12 or 12
            label = f"{h12:02d}:{mm:02d} {ampm} IST"
            plan["slots"] = [{"time": label, "type": post_type, "reason": "Custom time set by CEO Piyush."}]
            PLAN_FILE.write_text(json.dumps(plan, indent=2), encoding="utf-8")
            synced = sync_windows_schedule(plan)
            self._send_json({"ok": True, "plan": plan, "synced": synced})
            return

        if self.path == "/api/clone-style":
            res = clone_creator_style(body.get("url") or "Fast-cut dark SaaS showcase with bold yellow 3-word captions")
            self._send_json(res)
            return

        if self.path == "/api/studio/upload-audio":
            import base64 as _b64

            up_dir = OUTPUT_DIR / "studio_uploads"
            up_dir.mkdir(parents=True, exist_ok=True)
            fname = Path(body.get("filename") or "voiceover.mp3").name
            raw_b64 = (body.get("data_b64") or "").split(",", 1)[-1]
            dest = up_dir / f"vo_{int(_time.time())}_{fname}"
            dest.write_bytes(_b64.b64decode(raw_b64))
            self._send_json({"ok": True, "audio_path": str(dest), "filename": dest.name})
            return

        if self.path == "/api/studio/analyze-reference":
            import base64 as _b64
            from src.agents.reference_analyzer import analyze_reference_reel

            up_dir = OUTPUT_DIR / "studio_uploads"
            up_dir.mkdir(parents=True, exist_ok=True)
            fname = Path(body.get("filename") or "ref.mp4").name
            raw_b64 = (body.get("data_b64") or "").split(",", 1)[-1]
            dest = up_dir / f"ref_{int(_time.time())}_{fname}"
            dest.write_bytes(_b64.b64decode(raw_b64))
            prof = analyze_reference_reel(dest)
            self._send_json({"ok": True, "profile": prof})
            return

        if self.path == "/api/studio/build":
            from src.agents.hyperframes_renderer import render_hyperframes_nick_style

            topic = (body.get("topic") or "AI Automation System").strip()
            script_text = (body.get("script_text") or "").strip()
            audio_path = (body.get("audio_path") or "").strip()
            quality = "high" if body.get("quality") == "high" else "draft"
            sid = int(_time.time()) % 9000 + 100
            proj_dir = OUTPUT_DIR / f"_hf_reel_{sid}"
            out_mp4 = OUTPUT_DIR / "pending" / f"studio_reel_{sid}.mp4"

            if script_text:
                import re as _re_sc
                sents = [s.strip() for s in _re_sc.split(r"(?<=[.!?])\s+|\n+", script_text) if s.strip()]
                scenes = [
                    {
                        "stage": f"SCENE {i + 1}",
                        "on_screen_text": s[:44].upper(),
                        "card_metric": "Morena Studio",
                        "spoken": s,
                    }
                    for i, s in enumerate(sents[:10])
                ]
            else:
                scenes = [
                    {"stage": "HOOK", "on_screen_text": topic[:44].upper(), "card_metric": "Live Breakdown", "spoken": f"{topic} explained clearly in thirty seconds."},
                    {"stage": "MECHANISM", "on_screen_text": "HOW IT WORKS", "card_metric": "Real-Time Flow", "spoken": "Data moves through the system, transforms into structured output, and updates live."},
                    {"stage": "NEXT STEP", "on_screen_text": "MORE BREAKDOWNS", "card_metric": "Save & Follow", "spoken": "Save this breakdown and follow for more engineering explanations."},
                ]

            reel_payload = {
                "id": sid,
                "narration_path": audio_path or None,
                "script": {"title": topic, "talking_boy": bool(body.get("talking_boy", False)), "scenes": scenes},
            }
            res_mp4 = render_hyperframes_nick_style(reel_payload, out_mp4, project_dir=proj_dir, quality=quality)
            sb = json.loads((proj_dir / "storyboard.json").read_text(encoding="utf-8")) if (proj_dir / "storyboard.json").exists() else []
            self._send_json({
                "ok": bool(res_mp4 and res_mp4.exists()),
                "project_dir": str(proj_dir),
                "mp4_url": f"/media/pending/{out_mp4.name}" if res_mp4 else "",
                "storyboard": sb,
            })
            return

        if self.path == "/api/studio/regen-scene":
            from src.agents.hyperframes_renderer import regenerate_scene_in_project

            proj_dir = Path(body.get("project_dir") or "")
            scene_index = int(body.get("scene_index", 0))
            visual_mode = (body.get("visual_mode") or "").strip() or None
            on_screen = (body.get("on_screen_text") or "").strip() or None
            quality = "high" if body.get("quality") == "high" else "draft"
            mp4_rel = (body.get("mp4_url") or "/media/pending/studio_acceptance_35s.mp4").removeprefix("/media/").lstrip("/")
            out_mp4 = OUTPUT_DIR / mp4_rel
            res_mp4 = regenerate_scene_in_project(proj_dir, scene_index, out_mp4, visual_mode=visual_mode, on_screen_text=on_screen, quality=quality)
            sb = json.loads((proj_dir / "storyboard.json").read_text(encoding="utf-8")) if (proj_dir / "storyboard.json").exists() else []
            self._send_json({
                "ok": bool(res_mp4 and res_mp4.exists()),
                "mp4_url": f"/media/{mp4_rel}?t={int(_time.time())}",
                "storyboard": sb,
            })
            return

        if self.path == "/api/approve":
            rid = int(body["id"])
            ok = _move_reel_by_id(rid, APPROVED_DIR, "approved", edited_hook=body.get("edited_hook"))
            if ok:
                state = load_state()
                state["approved"] = state.get("approved", 0) + 1
                save_state(state)
            self._send_json({"ok": ok})
            return

        if self.path == "/api/publish-now":
            try:
                res = publish_existing_reel(int(body["id"]))
                self._send_json(res, status=200 if res.get("ok") else 400)
            except Exception as exc:
                self._send_json({"ok": False, "error": str(exc)}, status=400)
            return

        if self.path == "/api/reject":
            rid = int(body["id"])
            ok = _move_reel_by_id(rid, REJECTED_DIR, "rejected")
            if ok:
                state = load_state()
                state["rejected"] = state.get("rejected", 0) + 1
                save_state(state)
            self._send_json({"ok": ok})
            return

        if self.path == "/api/sales-pitch":
            reply = generate_sales_pitch(body.get("target", "Business Owner"))
            self._send_json({"reply": reply})
            return

        if self.path == "/api/lead-reply":
            reply = generate_lead_reply(body.get("message", "WEB"))
            self._send_json({"reply": reply})
            return

        if self.path == "/api/find-prospects":
            items = discover_high_engagement_prospects()
            self._send_json({"ok": True, "prospects": items})
            return

        if self.path == "/api/email-campaign":
            niche = (body.get("niche") or "Dental & Service Businesses").strip()
            to_email = (body.get("to_email") or "").strip()
            send_live = bool(body.get("send", False))
            discovered = []
            if not to_email:
                discovered = find_lead_emails(niche, limit=3)
                if discovered:
                    to_email = discovered[0]["email"]
            draft = draft_email_campaign(niche, to_email=to_email)
            send_res = None
            if send_live and to_email:
                send_res = send_cold_email(to_email, draft.get("subject", ""), draft.get("body", ""), niche=niche)
            self._send_json({
                "ok": True,
                "to_email": to_email,
                "discovered": discovered,
                "draft": draft,
                "send_result": send_res,
                "smtp_configured": is_smtp_configured(),
            })
            return

        self._send_json({"error": "Not found"}, status=404)


import os
import threading
import time

def _background_comment_poller() -> None:
    """Poll @piyushshri253 comments & DMs every 90s and execute due Algo Plan slots."""
    while True:
        try:
            if is_instagram_configured():
                auto_reply_to_leads(dry_run=False)
                auto_reply_dms(dry_run=False)
                # Keep at least 1 pre-rendered Reel ready in queue for 1-click Publish Now (PC/HyperFrames only, never OpenCV on Render)
                if not os.getenv("RENDER") and not list(PENDING_DIR.glob("reel_*.json")):
                    try:
                        run_pipeline(count=1, with_mp4=True, auto_approve=False)
                    except Exception:
                        pass
                plan = load_latest_plan()
                if plan:
                    from datetime import timedelta, timezone

                    now = datetime.now(timezone(timedelta(hours=5, minutes=30)))
                    today = now.strftime("%Y-%m-%d")
                    changed = False
                    for slot in plan.get("slots", []):
                        if slot.get("posted_date") == today:
                            continue
                        import re as _re
                        m = _re.search(r"(\d{1,2}):(\d{2})\s*(AM|PM)?", slot.get("time", ""), _re.IGNORECASE)
                        if not m:
                            continue
                        hh, mm = int(m.group(1)), int(m.group(2))
                        ampm = (m.group(3) or "").upper()
                        if ampm == "PM" and hh < 12:
                            hh += 12
                        elif ampm == "AM" and hh == 12:
                            hh = 0
                        diff_min = (now.hour * 60 + now.minute) - (hh * 60 + mm)
                        if 0 <= diff_min <= 10:
                            is_gfx = slot.get("type") == "graphic"
                            is_interview = slot.get("type") == "interview_reel"
                            if os.getenv("RENDER") and not is_gfx:
                                wf = "morning_interview_reel.yml" if is_interview else "hyperframes_daily_reels.yml"
                                ok_gh, _ = _trigger_github_hyperframes_workflow(wf)
                                if ok_gh:
                                    slot["posted_date"] = today
                                    changed = True
                                continue
                            reels = run_pipeline(count=1, with_image=is_gfx, with_carousel=is_gfx, with_mp4=not is_gfx, auto_approve=True)
                            if reels and (reels[0] or {}).get("published_ig_id"):
                                slot["posted_date"] = today
                                changed = True
                    if changed:
                        PLAN_FILE.write_text(json.dumps(plan, indent=2), encoding="utf-8")
        except Exception:
            pass
        time.sleep(60)


def serve_dashboard(host: str | None = None, port: int = 8765) -> None:
    """Start the local or cloud Web Dashboard server + 90s IG Comment Auto-Replier."""
    t = threading.Thread(target=_background_comment_poller, daemon=True)
    t.start()
    bind_host = host or ("0.0.0.0" if os.getenv("PORT") else "127.0.0.1")
    server = ThreadingHTTPServer((bind_host, port), DashboardHandler)
    print(f"Social Media Agent Force Dashboard running at http://{bind_host}:{port}")
    server.serve_forever()
