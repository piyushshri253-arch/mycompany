"""Agent 10: B2B Email Marketing & Cold Outreach Agent (Discovery + English Copy + Gmail SMTP)."""

from __future__ import annotations

from datetime import datetime
from email.message import EmailMessage
import json
from pathlib import Path
import re
import smtplib
import ssl
from typing import Any
import urllib.parse
import httpx

from src.config import OUTPUT_DIR, SMTP_APP_PASSWORD, SMTP_EMAIL
from src.llm import call_llm_json, is_demo_mode

EMAIL_LOG_FILE = OUTPUT_DIR / "email_log.json"
EMAIL_RE = re.compile(r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}")
BAD_DOMAINS = ("example.com", "sentry.io", "wixpress.com", "schema.org", "w3.org", "googleapis.com", "duckduckgo.com", "noreply", "error-lite")


def is_smtp_configured() -> bool:
    return bool(SMTP_EMAIL and SMTP_APP_PASSWORD)


def load_email_log() -> list[dict[str, Any]]:
    if EMAIL_LOG_FILE.exists():
        try:
            return json.loads(EMAIL_LOG_FILE.read_text(encoding="utf-8"))
        except Exception:
            pass
    return []


def _append_email_log(entry: dict[str, Any]) -> None:
    items = load_email_log()
    items.append(entry)
    EMAIL_LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
    EMAIL_LOG_FILE.write_text(json.dumps(items[-50:], indent=2), encoding="utf-8")


def find_lead_emails(niche: str = "Dental Clinic India", limit: int = 5) -> list[dict[str, str]]:
    """Discover public business emails from IG business_discovery & public web pages."""
    found: list[dict[str, str]] = []
    seen: set[str] = set()

    # 1. Check IG prospects first
    try:
        from src.integrations.instagram_api import discover_high_engagement_prospects

        for p in discover_high_engagement_prospects():
            em = (p.get("email") or "").strip().lower()
            if em and em not in seen and not any(b in em for b in BAD_DOMAINS):
                seen.add(em)
                found.append({"email": em, "source": f"IG @{p['username']}", "company": p["username"]})
    except Exception:
        pass

    # 2. Scan public web search results (DuckDuckGo HTML) for contact emails in niche
    try:
        q = urllib.parse.quote(f'"{niche}" "gmail.com" OR "contact@"')
        with httpx.Client(timeout=8.0, follow_redirects=True, headers={"User-Agent": "Mozilla/5.0"}) as client:
            r = client.get(f"https://html.duckduckgo.com/html/?q={q}")
            if r.is_success:
                for em in EMAIL_RE.findall(r.text):
                    em_l = em.lower()
                    if em_l in seen or any(b in em_l for b in BAD_DOMAINS) or em_l.endswith((".png", ".jpg")):
                        continue
                    seen.add(em_l)
                    found.append({"email": em_l, "source": "Web Search", "company": niche})
                    if len(found) >= limit:
                        break
    except Exception:
        pass

    return found[:limit]


def draft_email_campaign(niche: str, to_email: str = "", company_name: str = "") -> dict[str, str]:
    """Write a crisp, executive English B2B cold email tailored to the niche."""
    target_label = company_name or niche
    if is_demo_mode():
        return {
            "subject": f"Quick automation idea for {target_label}",
            "body": (
                f"Hi {target_label} team,\n\n"
                f"I noticed many {niche} businesses lose 2-3 hours daily managing inquiries across spreadsheets and WhatsApp.\n"
                "We build custom Web Apps and AI lead automation dashboards tailored for your workflow.\n\n"
                "Open to a quick 10-minute walkthrough of a 2-min prototype?\n\n"
                "Best,\nPiyush\npiyushshri253@gmail.com | +91 9205876880"
            ),
        }

    prompt = f"""You are Dev, B2B Email Marketing Agent for Piyush (@piyushshri253 — Custom Web Apps, SaaS MVPs & AI Automation).

TARGET NICHE / BUSINESS: {target_label} ({niche})
RECIPIENT EMAIL: {to_email or 'founder@business.com'}

Write a concise, high-converting cold outreach email in fluent executive **ENGLISH**:
- Subject: 4-7 words, curiosity-driven, zero spam words ("FREE", "BUY NOW").
- Body: Under 85 words, 3 short paragraphs:
  1. Specific manual bottleneck in {niche}.
  2. Concrete solution (custom Web App / AI automation dashboard) with clear time/lead benefit.
  3. Soft CTA (10-min call / 2-min mockup) + signature (Piyush | piyushshri253@gmail.com | +91 9205876880).

Return ONLY JSON with keys: "subject", "body"."""
    return call_llm_json(prompt, system_role="You are an executive B2B Email Copywriter.")


def send_cold_email(to_email: str, subject: str, body: str, niche: str = "") -> dict[str, Any]:
    """Send an email via Gmail SMTP SSL and record it in output/email_log.json."""
    to_clean = (to_email or "").strip()
    if not to_clean or "@" not in to_clean:
        return {"ok": False, "error": "Valid recipient email required."}

    if not is_smtp_configured():
        _append_email_log({
            "time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "to": to_clean,
            "niche": niche,
            "subject": subject,
            "body": body,
            "status": "drafted (SMTP_APP_PASSWORD not set)",
        })
        return {
            "ok": False,
            "status": "drafted",
            "error": "SMTP_APP_PASSWORD set nahi hai. Gmail App Password .env aur Render Environment mein add karein.",
        }

    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = SMTP_EMAIL
    msg["To"] = to_clean
    msg.set_content(body)

    try:
        ctx = ssl.create_default_context()
        with smtplib.SMTP_SSL("smtp.gmail.com", 465, context=ctx, timeout=20) as server:
            server.login(SMTP_EMAIL, SMTP_APP_PASSWORD.replace(" ", ""))
            server.send_message(msg)
        _append_email_log({
            "time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "to": to_clean,
            "niche": niche,
            "subject": subject,
            "body": body,
            "status": "sent",
        })
        return {"ok": True, "status": "sent", "to": to_clean, "subject": subject}
    except Exception as exc:
        _append_email_log({
            "time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "to": to_clean,
            "niche": niche,
            "subject": subject,
            "body": body,
            "status": f"error: {exc}",
        })
        return {"ok": False, "status": "error", "error": str(exc)}


def send_media_email(
    to_email: str,
    subject: str,
    body: str,
    attachment_path: str | Path | None = None,
    video_url: str = "",
) -> dict[str, Any]:
    """Send an email with the rendered MP4 Reel (<=22MB) or 3D Graphic attached so CEO can watch directly in Gmail."""
    to_clean = (to_email or SMTP_EMAIL).strip()
    if not is_smtp_configured():
        return {"ok": False, "error": "SMTP_APP_PASSWORD not set"}

    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = SMTP_EMAIL
    msg["To"] = to_clean
    full_body = body + (f"\n\nDirect Watch Link: {video_url}" if video_url else "")
    msg.set_content(full_body)

    attached_name = ""
    if attachment_path:
        ap = Path(attachment_path)
        if ap.exists() and ap.stat().st_size <= 8 * 1024 * 1024:
            is_mp4 = ap.suffix.lower() == ".mp4"
            msg.add_attachment(
                ap.read_bytes(),
                maintype="video" if is_mp4 else "image",
                subtype="mp4" if is_mp4 else "png",
                filename=ap.name,
            )
            attached_name = ap.name
        elif ap.exists() and not video_url:
            try:
                from src.integrations.instagram_api import upload_media_public

                video_url = upload_media_public(ap)
                msg.set_content(body + f"\n\nDirect Watch Link: {video_url}")
            except Exception:
                pass

    try:
        ctx = ssl.create_default_context()
        with smtplib.SMTP_SSL("smtp.gmail.com", 465, context=ctx, timeout=90) as server:
            server.login(SMTP_EMAIL, SMTP_APP_PASSWORD.replace(" ", ""))
            server.send_message(msg)
        _append_email_log({
            "time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "to": to_clean,
            "niche": "CEO Video Delivery",
            "subject": subject,
            "body": f"Attached: {attached_name or 'link only'}",
            "status": "sent",
        })
        return {"ok": True, "to": to_clean, "attached": attached_name}
    except Exception as exc:
        return {"ok": False, "error": str(exc)}
