"""Local Web Dashboard server for Social Media Agent Force."""

from __future__ import annotations

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import shutil
from typing import Any

from src.agents.ab_tester import generate_ab_variants
from src.agents.deconstructor import deconstruct_viral_reel
from src.agents.harness_audit import run_harness_audit
from src.agents.lead_responder import generate_lead_reply, generate_sales_pitch
from src.agents.meeting_room import AGENT_ROLES, ask_agent_in_meeting
from src.agents.researcher import fetch_live_signals, run_deep_research
from src.config import APPROVED_DIR, GEMINI_MODEL, PENDING_DIR, REJECTED_DIR
from src.integrations.instagram_api import auto_reply_to_leads, is_instagram_configured
from src.llm import is_demo_mode
from src.pipeline import load_state, render_reel_markdown, run_pipeline, save_state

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

        if self.path == "/api/status":
            pending = [
                json.loads(p.read_text(encoding="utf-8"))
                for p in sorted(PENDING_DIR.glob("reel_*.json"))
            ]
            approved = [
                json.loads(p.read_text(encoding="utf-8"))
                for p in sorted(APPROVED_DIR.glob("reel_*.json"))
            ]
            self._send_json({
                "state": load_state(),
                "pending": pending,
                "approved": approved,
                "approved_count": len(approved),
                "rejected_count": len(list(REJECTED_DIR.glob("reel_*.json"))),
                "demo_mode": is_demo_mode(),
                "model": GEMINI_MODEL,
                "ig_configured": is_instagram_configured(),
            })
            return

        if self.path == "/api/signals":
            signals = [s.to_dict() for s in fetch_live_signals()]
            self._send_json({"signals": signals})
            return

        if self.path == "/api/audit":
            self._send_json(run_harness_audit())
            return

        self._send_json({"error": "Not found"}, status=404)

    def do_POST(self) -> None:
        body = self._read_json()

        if self.path == "/api/run":
            reels = run_pipeline(
                count=1,
                topic_override=body.get("topic"),
                with_image=bool(body.get("with_image", False)),
                with_mp4=bool(body.get("with_mp4", False)),
                auto_approve=bool(body.get("auto_approve", False)),
                language=body.get("language", "auto"),
            )
            self._send_json({"created": len(reels), "reels": reels})
            return

        if self.path == "/api/auto-reply":
            try:
                items = auto_reply_to_leads(dry_run=not bool(body.get("live", False)))
                self._send_json({"ok": True, "items": items})
            except Exception as exc:
                self._send_json({"ok": False, "error": str(exc)}, status=400)
            return

        if self.path == "/api/meeting":
            agent_name = body.get("agent", "Chief of Staff")
            question = body.get("question", "Kya work chal raha hai aur kya schedule hai?")
            reply = ask_agent_in_meeting(agent_name, question)
            self._send_json({"agent": agent_name, "reply": reply, "agents": list(AGENT_ROLES.keys())})
            return

        if self.path == "/api/ab-test":
            try:
                res = generate_ab_variants(int(body["id"]))
                self._send_json({"ok": True, **res})
            except Exception as exc:
                self._send_json({"ok": False, "error": str(exc)}, status=400)
            return

        if self.path == "/api/deep-research":
            report = run_deep_research(body.get("query") or "Web App Development & AI Automation")
            self._send_json({"report": report})
            return

        if self.path == "/api/deconstruct":
            res = deconstruct_viral_reel(body.get("text") or "Replacing Excel & WhatsApp with Custom Web Apps")
            self._send_json(res)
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

        self._send_json({"error": "Not found"}, status=404)


import os

def serve_dashboard(host: str | None = None, port: int = 8765) -> None:
    """Start the local or cloud Web Dashboard server."""
    bind_host = host or ("0.0.0.0" if os.getenv("PORT") else "127.0.0.1")
    server = ThreadingHTTPServer((bind_host, port), DashboardHandler)
    print(f"Social Media Agent Force Dashboard running at http://{bind_host}:{port}")
    server.serve_forever()
