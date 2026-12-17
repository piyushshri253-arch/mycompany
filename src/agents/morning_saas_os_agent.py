"""24x7 Morning Smart SaaS OS Reel Agent (09:00 AM IST) — replaces Interview Reel.

Replicates the high-retention @codewithpiyush.ai CAFE OS style (Dg_q2ovOOMW):
- Bright #F5F6FA SaaS canvas + Electric Indigo #5046E5 highlight pills
- Persistent top bar (@codewithpiyush.ai | • <OS TAG>)
- Numbered chapters (01..05) with live animated UI state transitions in center dark stage
- Floating #1E2433 Hinglish caption pill + solid #4338CA Indigo CTA flip at the end
- Neil (eleven_v4) natural human voiceover + FFmpeg studio mastering + EarShot SFX
"""
from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone
import html
import json
import os
from pathlib import Path
import shutil
import subprocess
from typing import Any

from src.agents.hyperframes_renderer import _find_hyperframes_cmd, _master_human_voice, _normalize_tts_hinglish
from src.agents.studio_9tools_renderer import _gen_earshot_sfx, _generate_topic_cover_png
from src.config import OUTPUT_DIR

HISTORY_FILE = OUTPUT_DIR / "morning_saas_history.json"

CURATED_OS_TOPICS: list[dict[str, Any]] = [
    {
        "slug": "clinic_os",
        "os_tag": "CLINIC OS",
        "title": "Poore clinic ka kaam bas ek website pe!",
        "hook_line1": "Poore clinic ka kaam",
        "hook_pill": "bas ek website pe!",
        "cta_question": "Aapke clinic ke liye aisa system chahiye?",
        "cta_keyword": "WEBSITE",
        "caption_intro": "Paper slip aur register band karo! Dekho kaise ek custom Clinic OS poora patient flow automate karta hai.",
        "beats": [
            {"num": "01", "kicker": "01 · OWNER DASHBOARD", "h1": "Aaj ke patients aur", "pill": "live collection!", "narration": "Subah se shaam tak kitne patients aaye aur kitni billing hui — sab live dashboard par!", "card_title": "Daily Clinic Pulse", "before_lbl": "Today's OPD", "val_start": "0", "val_end": "₹42,800", "btn_from": "Sync OPD", "btn_to": "✓ Synced", "status_tag": "48 PATIENTS"},
            {"num": "02", "kicker": "02 · AUTO APPOINTMENT", "h1": "WhatsApp se booking,", "pill": "seedha queue mein!", "narration": "Patient WhatsApp par slot book kare, aur doctor ki screen par token number khud aa jaye!", "card_title": "Live Token Queue", "before_lbl": "Token #14 · Rahul", "val_start": "WAIT", "val_end": "CONFIRMED ✓", "btn_from": "Send to Doctor", "btn_to": "✓ Doctor Notified", "status_tag": "INSTANT SYNC"},
            {"num": "03", "kicker": "03 · 1-CLICK BILLING", "h1": "UPI ya Cash bill,", "pill": "2 second mein!", "narration": "Checkup khatam hote hi ek click mein UPI QR aur WhatsApp invoice customer ko chala jata hai!", "card_title": "Smart Billing Modal", "before_lbl": "Consultation + Lab", "val_start": "PENDING", "val_end": "PAID · ₹1,200", "btn_from": "Generate Bill", "btn_to": "✓ Paid via UPI", "status_tag": "AUTO RECEIPT"},
            {"num": "04", "kicker": "04 · MONTHLY PROFIT", "h1": "Poore mahine ka hisaab", "pill": "ek click mein!", "narration": "Doctor payout, lab expense aur net profit — mahine ke end mein zero math tension!", "card_title": "Monthly Net Profit", "before_lbl": "Net Margin", "val_start": "0%", "val_end": "₹3,84,500", "btn_from": "Export Report", "btn_to": "✓ PDF Ready", "status_tag": "+28% GROWTH"},
        ],
    },
    {
        "slug": "agency_crm_os",
        "os_tag": "AGENCY OS",
        "title": "Poore agency ka kaam bas ek website pe!",
        "hook_line1": "Poore agency ka kaam",
        "hook_pill": "bas ek system pe!",
        "cta_question": "Apni agency ke liye aisa CRM chahiye?",
        "cta_keyword": "WEBSITE",
        "caption_intro": "Excel sheets aur missed leads band karo! Dekho kaise ek custom Agency OS leads ko paid clients mein convert karta hai.",
        "beats": [
            {"num": "01", "kicker": "01 · LEAD PIPELINE", "h1": "Instagram DM se lead,", "pill": "seedha CRM mein!", "narration": "Reel par comment aate hi lead ka naam aur requirement khud pipeline mein save ho jati hai!", "card_title": "Inbound Leads", "before_lbl": "IG Auto-Capture", "val_start": "0", "val_end": "24 LEADS", "btn_from": "Qualify Lead", "btn_to": "✓ Qualified", "status_tag": "LIVE SYNC"},
            {"num": "02", "kicker": "02 · AUTO PROPOSAL", "h1": "Client ko proposal", "pill": "10 second mein!", "narration": "Ek button dabao — custom scope, timeline aur pricing PDF client ko email ho jati hai!", "card_title": "Proposal Builder", "before_lbl": "Web + AI Package", "val_start": "DRAFT", "val_end": "SENT ✓", "btn_from": "Send Proposal", "btn_to": "✓ Opened by Client", "status_tag": "AUTO FOLLOWUP"},
            {"num": "03", "kicker": "03 · MILESTONE PAY", "h1": "Advance payment aur", "pill": "invoice automatic!", "narration": "Client approve kare aur Razorpay ya UPI link se advance turant verify ho jata hai!", "card_title": "Client Billing", "before_lbl": "50% Advance", "val_start": "DUE", "val_end": "₹45,000 PAID", "btn_from": "Verify Payment", "btn_to": "✓ Invoice Sent", "status_tag": "ZERO DELAY"},
            {"num": "04", "kicker": "04 · REVENUE PULSE", "h1": "Monthly recurring", "pill": "profit live dekho!", "narration": "Active retainers, team cost aur net profit — sab kuch ek clean screen par!", "card_title": "Agency Net Profit", "before_lbl": "Monthly Profit", "val_start": "₹0", "val_end": "₹2,95,000", "btn_from": "View Analytics", "btn_to": "✓ Report Exported", "status_tag": "ALL GREEN"},
        ],
    },
    {
        "slug": "gym_os",
        "os_tag": "GYM OS",
        "title": "Poore gym ka kaam bas ek website pe!",
        "hook_line1": "Poore gym ka kaam",
        "hook_pill": "bas ek website pe!",
        "cta_question": "Aapke gym ke liye aisa system chahiye?",
        "cta_keyword": "WEBSITE",
        "caption_intro": "Fees reminder aur register entry band karo! Dekho kaise ek custom Gym OS memberships aur renewals double karta hai.",
        "beats": [
            {"num": "01", "kicker": "01 · QR CHECK-IN", "h1": "Member aate hi", "pill": "instant attendance!", "narration": "Gate par QR scan hote hi member ki attendance aur plan validity screen par dikh jati hai!", "card_title": "Live Check-In", "before_lbl": "Member #108 · Aman", "val_start": "SCANNING", "val_end": "ACTIVE ✓", "btn_from": "Verify Pass", "btn_to": "✓ Checked In", "status_tag": "94 IN GYM"},
            {"num": "02", "kicker": "02 · AUTO RENEWAL", "h1": "Fees khatam hone par", "pill": "khud WhatsApp alert!", "narration": "Membership expire hone se 3 din pehle member ko automatic WhatsApp payment link chala jata hai!", "card_title": "Renewal Engine", "before_lbl": "Expiring Soon (12)", "val_start": "PENDING", "val_end": "RENEWED ✓", "btn_from": "Send Reminder", "btn_to": "✓ 9 Paid Today", "status_tag": "AUTO REMINDER"},
            {"num": "03", "kicker": "03 · TRAINER & DIET", "h1": "Workout aur diet plan", "pill": "phone par live!", "narration": "Har member ko uska custom diet aur workout chart seedha mobile browser par milta hai!", "card_title": "Client Portal", "before_lbl": "Push/Pull Split", "val_start": "LOCKED", "val_end": "SYNCED ✓", "btn_from": "Assign Plan", "btn_to": "✓ Sent to App", "status_tag": "HIGH RETENTION"},
            {"num": "04", "kicker": "04 · MONTHLY COLLECTION", "h1": "Poore mahine ki", "pill": "kamai ek jagah!", "narration": "New joins, renewals aur PT commission — sabka exact hisaab 1 click mein ready!", "card_title": "Monthly Revenue", "before_lbl": "Net Collection", "val_start": "₹0", "val_end": "₹3,18,000", "btn_from": "Close Month", "btn_to": "✓ Audited", "status_tag": "+32% RENEWALS"},
        ],
    },
    {
        "slug": "d2c_store_os",
        "os_tag": "STORE OS",
        "title": "Poore store ka kaam bas ek website pe!",
        "hook_line1": "Poore store ka kaam",
        "hook_pill": "bas ek website pe!",
        "cta_question": "Apne store ke liye aisa system chahiye?",
        "cta_keyword": "WEBSITE",
        "caption_intro": "Fake COD orders aur manual tracking band karo! Dekho kaise ek custom Store OS orders, inventory aur profit handle karta hai.",
        "beats": [
            {"num": "01", "kicker": "01 · LIVE ORDERS", "h1": "Order aate hi", "pill": "COD auto-verify!", "narration": "Naya order aate hi WhatsApp par ek tap mein COD confirm hota hai — fake orders zero!", "card_title": "Order Verification", "before_lbl": "Order #4921 · Delhi", "val_start": "COD CHECK", "val_end": "VERIFIED ✓", "btn_from": "Verify Order", "btn_to": "✓ Ready to Ship", "status_tag": "ZERO RTO"},
            {"num": "02", "kicker": "02 · SMART INVENTORY", "h1": "Stock kam hone par", "pill": "turant alert!", "narration": "Kaunsa product bik raha hai aur kaunsa khatam hone wala hai — live stock bar mein dikhta hai!", "card_title": "Live Inventory", "before_lbl": "Best Seller SKU", "val_start": "LOW", "val_end": "RESTOCKED ✓", "btn_from": "Update Stock", "btn_to": "✓ Synced Store", "status_tag": "REAL-TIME"},
            {"num": "03", "kicker": "03 · 1-CLICK LABEL", "h1": "Shipping label aur", "pill": "tracking link auto!", "narration": "Ek click mein courier label print aur customer ko live tracking link DM ho jata hai!", "card_title": "Dispatch Desk", "before_lbl": "28 Pending Parcels", "val_start": "PACKING", "val_end": "DISPATCHED ✓", "btn_from": "Ship All", "btn_to": "✓ 28 Shipped", "status_tag": "FAST DISPATCH"},
            {"num": "04", "kicker": "04 · PROFIT TRACKER", "h1": "Ad spend ke baad", "pill": "asli net profit!", "narration": "Product cost, shipping aur ad spend kaat kar aapka exact net profit live dikhta hai!", "card_title": "Net Profit Pulse", "before_lbl": "This Month", "val_start": "₹0", "val_end": "₹2,46,900", "btn_from": "Export Sheet", "btn_to": "✓ Saved", "status_tag": "CLEAR MARGIN"},
        ],
    },
]


def _esc(s: Any) -> str:
    return html.escape(str(s or ""), quote=True)


def _load_history() -> dict[str, Any]:
    if HISTORY_FILE.exists():
        try:
            data = json.loads(HISTORY_FILE.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                return data
        except Exception:
            pass
    return {"used_slugs": [], "last_published_date_ist": ""}


def _save_history(slug: str, date_ist: str) -> None:
    data = _load_history()
    used = list(data.get("used_slugs") or [])
    if slug not in used:
        used.append(slug)
    HISTORY_FILE.parent.mkdir(parents=True, exist_ok=True)
    HISTORY_FILE.write_text(
        json.dumps(
            {
                "used_slugs": used[-30:],
                "last_published_date_ist": date_ist,
                "updated_at": datetime.now(timezone(timedelta(hours=5, minutes=30))).isoformat(),
            },
            indent=2,
        ),
        encoding="utf-8",
    )


def _already_published_recently(today_ist: str) -> str:
    """Return reason string if morning reel already published today or any IG reel posted within 4h."""
    hist = _load_history()
    if hist.get("last_published_date_ist") == today_ist:
        return f"Already published morning reel for {today_ist}"
    try:
        import httpx
        ig_id = os.getenv("IG_USER_ID", "").strip()
        tok = os.getenv("IG_ACCESS_TOKEN", "").strip()
        if ig_id and tok:
            r = httpx.get(
                f"https://graph.facebook.com/v21.0/{ig_id}/media",
                params={"fields": "id,timestamp", "limit": 2, "access_token": tok},
                timeout=10.0,
            )
            if r.is_success:
                for m in r.json().get("data") or []:
                    ts_str = str(m.get("timestamp") or "")
                    if ts_str:
                        ts = datetime.fromisoformat(ts_str.replace("Z", "+00:00"))
                        age_h = (datetime.now(timezone.utc) - ts).total_seconds() / 3600.0
                        if age_h < 4.0:
                            return f"IG reel {m.get('id')} was posted {age_h:.2f}h ago (<4h cooldown)"
    except Exception:
        pass
    return ""


def _pick_next_os_topic() -> dict[str, Any]:
    used = set(_load_history().get("used_slugs") or [])
    for item in CURATED_OS_TOPICS:
        if item["slug"] not in used:
            return item
    idx = len(used) % len(CURATED_OS_TOPICS)
    return CURATED_OS_TOPICS[idx]


def _scene_saas_beat_html(comp_id: str, os_tag: str, beat: dict[str, Any], caption_text: str) -> str:
    """Render one crisp Dg_q2ovOOMW-style SaaS OS beat on light #F5F6FA canvas + dark center UI stage."""
    kicker = _esc(beat["kicker"])
    h1 = _esc(beat["h1"])
    pill = _esc(beat["pill"])
    card_title = _esc(beat["card_title"])
    before_lbl = _esc(beat["before_lbl"])
    val_start = _esc(beat["val_start"])
    val_end = _esc(beat["val_end"])
    btn_from = _esc(beat["btn_from"])
    btn_to = _esc(beat["btn_to"])
    status_tag = _esc(beat["status_tag"])
    cap = _esc(caption_text)

    return f"""<template>
  <style>
    #root {{
      width:1080px; height:1920px; background:linear-gradient(180deg,#f5f6fa 0%,#eceff7 100%);
      color:#111827; font-family:'Inter','Segoe UI',sans-serif; padding:78px 60px; position:relative; overflow:hidden;
    }}
    .top-bar {{ display:flex; justify-content:space-between; align-items:center; margin-bottom:58px; }}
    .top-pill {{
      padding:14px 26px; border-radius:999px; background:#ffffff; border:1.5px solid #e2e8f0;
      box-shadow:0 8px 20px rgba(15,23,42,.06); font-size:24px; font-weight:800; color:#1e293b;
    }}
    .top-pill.tag {{ color:#4338ca; letter-spacing:.06em; }}
    .kicker {{
      text-align:center; font-family:'Consolas',monospace; font-size:24px; font-weight:800;
      color:#4338ca; letter-spacing:.12em; margin-bottom:18px;
    }}
    .hl-wrap {{ text-align:center; font-size:64px; font-weight:900; line-height:1.18; color:#111827; margin-bottom:48px; }}
    .hl-pill {{
      display:inline-block; margin-top:8px; padding:10px 30px; border-radius:20px;
      background:#5046e5; color:#ffffff; box-shadow:0 16px 34px rgba(80,70,229,.35);
    }}
    .stage-box {{
      width:950px; height:810px; margin:0 auto; border-radius:36px; background:#141118;
      padding:36px; box-shadow:0 34px 80px rgba(15,23,42,.28); border:2px solid #272330;
      display:flex; flex-direction:column; justify-content:space-between;
    }}
    .stage-hdr {{ display:flex; justify-content:space-between; align-items:center; }}
    .st-pill {{
      padding:10px 22px; border-radius:999px; background:#231f2b; color:#a5b4fc;
      font-family:'Consolas',monospace; font-size:20px; font-weight:800;
    }}
    .ui-card {{
      background:#faf7f0; color:#111827; border-radius:26px; padding:34px;
      box-shadow:0 18px 40px rgba(0,0,0,.35);
    }}
    .ui-row {{
      display:flex; justify-content:space-between; align-items:center;
      padding:22px 26px; background:#ffffff; border:2px solid #e5e7eb; border-radius:18px; margin-top:20px;
    }}
    .prog-bg {{ width:100%; height:16px; background:#e5e7eb; border-radius:999px; overflow:hidden; margin-top:24px; }}
    .prog-fg {{ width:15%; height:100%; background:#16a34a; border-radius:999px; }}
    .action-btn {{
      width:100%; margin-top:26px; padding:24px; border-radius:18px; text-align:center;
      background:#5046e5; color:#ffffff; font-size:30px; font-weight:900;
    }}
    .cap-pill {{
      position:absolute; left:68px; right:68px; bottom:110px;
      background:#1e2433; color:#ffffff; border-radius:24px; padding:24px 32px;
      text-align:center; font-size:32px; font-weight:700; line-height:1.3;
      box-shadow:0 20px 44px rgba(15,23,42,.25);
    }}
  </style>
  <div id="root" data-composition-id="{comp_id}" data-start="0" data-duration="10" data-width="1080" data-height="1920">
    <div class="top-bar">
      <div class="top-pill">@codewithpiyush.ai</div>
      <div class="top-pill tag">• {_esc(os_tag)}</div>
    </div>
    <div id="kck" class="kicker">{kicker}</div>
    <div id="hl" class="hl-wrap">
      <div>{h1}</div>
      <div class="hl-pill">{pill}</div>
    </div>
    <div id="stg" class="stage-box">
      <div class="stage-hdr">
        <span style="font-size:28px;font-weight:800;color:#ffffff;">{card_title}</span>
        <span class="st-pill">{status_tag}</span>
      </div>
      <div class="ui-card">
        <div style="font-size:20px;font-weight:800;color:#6b7280;letter-spacing:.06em;">LIVE STATE</div>
        <div class="ui-row">
          <span style="font-size:28px;font-weight:800;">{before_lbl}</span>
          <span id="v-before" style="font-size:28px;font-weight:900;color:#ef4444;">{val_start}</span>
        </div>
        <div id="r-after" class="ui-row" style="border-color:#16a34a;background:#ecfdf5;">
          <span style="font-size:28px;font-weight:800;color:#065f46;">Auto-Synced Output</span>
          <span style="font-size:30px;font-weight:900;color:#16a34a;">{val_end}</span>
        </div>
        <div class="prog-bg"><div id="pfg" class="prog-fg"></div></div>
        <div style="position:relative;margin-top:26px;">
          <div id="abtn" class="action-btn" style="margin-top:0;">{btn_from}</div>
          <div id="abtn-done" class="action-btn" style="margin-top:0;position:absolute;inset:0;background:#16a34a;opacity:0;">{btn_to}</div>
        </div>
      </div>
    </div>
    <div class="cap-pill">{cap}</div>
  </div>
  <script>
    const tl = gsap.timeline({{ paused: true }});
    tl.from("#kck, #hl", {{ y: 18, opacity: 0, stagger: 0.08, duration: 0.35 }}, 0.02);
    tl.from("#stg", {{ y: 30, scale: 0.96, opacity: 0, duration: 0.4 }}, 0.08);
    tl.from("#r-after", {{ x: -24, opacity: 0, duration: 0.4 }}, 0.65);
    tl.to("#pfg", {{ width: "100%", duration: 1.4, ease: "power2.out" }}, 0.5);
    tl.to("#abtn-done", {{ opacity: 1, duration: 0.25 }}, 1.35);
    window.__timelines["{comp_id}"] = tl; tl.seek(0);
  </script>
</template>"""


def _scene_saas_cta_html(comp_id: str, os_tag: str, topic: dict[str, Any]) -> str:
    """Full-canvas Electric Indigo #4338CA CTA flip (matches Dg_q2ovOOMW ending slide)."""
    q = _esc(topic["cta_question"])
    kw = _esc(topic["cta_keyword"])
    tiles = "".join(
        f'<div class="tile"><div style="font-family:Consolas,monospace;font-size:18px;color:#a5b4fc;">{b["num"]}</div>'
        f'<div style="font-size:22px;font-weight:800;margin-top:6px;">{_esc(b["card_title"])}</div></div>'
        for b in topic["beats"]
    )
    return f"""<template>
  <style>
    #root {{
      width:1080px; height:1920px; background:linear-gradient(180deg,#4338ca 0%,#312e81 100%);
      color:#ffffff; font-family:'Inter','Segoe UI',sans-serif; padding:90px 64px; position:relative; overflow:hidden;
    }}
    .top-bar {{ display:flex; justify-content:space-between; align-items:center; margin-bottom:70px; }}
    .top-pill {{
      padding:14px 26px; border-radius:999px; background:rgba(255,255,255,.14);
      border:1.5px solid rgba(255,255,255,.28); font-size:24px; font-weight:800; color:#ffffff;
    }}
    .cta-h1 {{ text-align:center; font-size:66px; font-weight:900; line-height:1.15; margin-bottom:46px; }}
    .grid-recap {{ display:grid; grid-template-columns:1fr 1fr; gap:20px; margin-bottom:64px; }}
    .tile {{
      background:rgba(15,23,42,.38); border:2px solid rgba(255,255,255,.2); border-radius:24px; padding:28px;
    }}
    .cta-btn {{
      width:760px; margin:0 auto; padding:30px; border-radius:999px; background:#ffffff; color:#312e81;
      text-align:center; font-size:44px; font-weight:900; box-shadow:0 24px 60px rgba(0,0,0,.35);
    }}
  </style>
  <div id="root" data-composition-id="{comp_id}" data-start="0" data-duration="10" data-width="1080" data-height="1920">
    <div class="top-bar">
      <div class="top-pill">@codewithpiyush.ai</div>
      <div class="top-pill">• {_esc(os_tag)}</div>
    </div>
    <div id="ch1" class="cta-h1">{q}</div>
    <div id="cgrid" class="grid-recap">{tiles}</div>
    <div id="cbtn" class="cta-btn">Comment "{kw}"</div>
    <div style="text-align:center;margin-top:34px;font-size:28px;font-weight:700;color:#c7d2fe;">Follow @codewithpiyush.ai for live demo link</div>
  </div>
  <script>
    const tl = gsap.timeline({{ paused: true }});
    tl.from("#ch1", {{ y: 24, opacity: 0, duration: 0.45 }}, 0.05);
    tl.from(".tile", {{ scale: 0.9, opacity: 0, stagger: 0.1, duration: 0.35 }}, 0.2);
    tl.from("#cbtn", {{ y: 24, scale: 0.92, opacity: 0, duration: 0.45, ease: "back.out(1.5)" }}, 0.65);
    window.__timelines["{comp_id}"] = tl; tl.seek(0);
  </script>
</template>"""


def run_morning_saas_os_reel(publish: bool = True) -> dict[str, Any]:
    """Generate, render, and optionally publish the 09:00 AM IST Smart SaaS OS showcase reel."""
    import edge_tts
    import httpx
    from src.agents.interview_reel_agent import ensure_sound_library

    today_ist = datetime.now(timezone(timedelta(hours=5, minutes=30))).strftime("%Y-%m-%d")
    if publish:
        skip_reason = _already_published_recently(today_ist)
        if skip_reason:
            return {"ok": True, "skipped": True, "reason": skip_reason}

    hf_cmd = _find_hyperframes_cmd()
    if not hf_cmd:
        return {"ok": False, "error": "HyperFrames CLI not found"}

    topic = _pick_next_os_topic()
    proj_dir = OUTPUT_DIR / f"_hf_morning_{topic['slug']}"
    if proj_dir.exists():
        shutil.rmtree(proj_dir, ignore_errors=True)
    subprocess.run([*hf_cmd, "init", str(proj_dir), "--skip-skills", "--skill=hyperframes"], check=True)

    comp_dir = proj_dir / "compositions"
    audio_dir = proj_dir / "assets" / "audio"
    comp_dir.mkdir(parents=True, exist_ok=True)
    audio_dir.mkdir(parents=True, exist_ok=True)

    el_key = os.getenv("ELEVENLABS_API_KEY", "").strip()
    el_voice = os.getenv("ELEVENLABS_VOICE_ID", "2qk7Tgw15D6YNXpGkjo5").strip()

    all_steps = list(topic["beats"]) + [{
        "is_cta": True,
        "narration": f"{topic['cta_question']} Toh abhi comment mein {topic['cta_keyword']} likho!",
    }]
    norm_lines = [_normalize_tts_hinglish(s["narration"], use_devanagari=True) for s in all_steps]

    beats: list[dict[str, Any]] = []
    cursor = 0.2
    for idx, (step, tts_hi) in enumerate(zip(all_steps, norm_lines)):
        mp3_p = audio_dir / f"vo_{idx}.mp3"
        ok_el = False
        if el_key:
            try:
                payload: dict[str, Any] = {
                    "text": tts_hi,
                    "model_id": "eleven_v4",
                    "voice_settings": {"stability": 0.35, "similarity_boost": 0.85, "style": 0.45, "use_speaker_boost": True, "speed": 1.00},
                }
                if idx > 0:
                    payload["previous_text"] = norm_lines[idx - 1]
                if idx + 1 < len(norm_lines):
                    payload["next_text"] = norm_lines[idx + 1]
                r = httpx.post(
                    f"https://api.elevenlabs.io/v1/text-to-speech/{el_voice}",
                    headers={"xi-api-key": el_key, "Content-Type": "application/json"},
                    json=payload,
                    timeout=30.0,
                )
                if r.is_success and len(r.content) > 1000:
                    mp3_p.write_bytes(r.content)
                    ok_el = True
            except Exception:
                ok_el = False
        if not ok_el:
            asyncio.run(edge_tts.Communicate(_normalize_tts_hinglish(step["narration"], use_devanagari=False), "hi-IN-MadhurNeural", rate="+6%").save(str(mp3_p)))
        _master_human_voice(mp3_p)
        pr = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(mp3_p)], capture_output=True, text=True, check=True)
        dur = max(2.2, float(pr.stdout.strip()))
        beats.append({"idx": idx, "step": step, "src": f"assets/audio/vo_{idx}.mp3", "start": round(cursor, 2), "dur": round(dur, 2)})
        cursor += dur + 0.16

    total_dur = round(cursor + 0.5, 2)
    sfx_map = _gen_earshot_sfx(audio_dir)

    bgm_tag = ""
    try:
        bgm_src = ensure_sound_library()["tech_ambient_35s"][0]
        shutil.copy2(bgm_src, audio_dir / "bgm.wav")
        bgm_tag = f'<audio id="bgm-main" class="clip" src="assets/audio/bgm.wav" data-start="0" data-duration="{min(35.0, total_dur):.2f}" data-volume="0.35" data-track-index="4"></audio>'
    except Exception:
        pass

    host_tags, vo_tags, sfx_tags = [], [], []
    sfx_cycle = ["whoosh", "pop", "click", "pop", "chime"]
    for bi, b in enumerate(beats):
        win_start = 0.0 if bi == 0 else b["start"]
        win_end = total_dur if (bi + 1 == len(beats)) else beats[bi + 1]["start"]
        win_dur = round(max(1.8, win_end - win_start), 2)
        comp_id = f"scene_{bi}"
        st = b["step"]
        if st.get("is_cta"):
            html_txt = _scene_saas_cta_html(comp_id, topic["os_tag"], topic)
        else:
            html_txt = _scene_saas_beat_html(comp_id, topic["os_tag"], st, st["narration"])
        (comp_dir / f"{comp_id}.html").write_text(html_txt, encoding="utf-8")
        host_tags.append(
            f'<section id="host-{bi}" class="clip scene-host" data-composition-id="{comp_id}" '
            f'data-composition-src="compositions/{comp_id}.html" data-start="{win_start:.2f}" '
            f'data-duration="{win_dur:.2f}" data-track-index="0" data-track-kind="graphics"></section>'
        )
        vo_tags.append(
            f'<audio id="vo-{bi}" class="clip" src="{b["src"]}" data-start="{b["start"]:.2f}" '
            f'data-duration="{b["dur"]:.2f}" data-volume="1.0" data-track-index="2"></audio>'
        )
        sk = sfx_cycle[min(bi, len(sfx_cycle) - 1)]
        if sk in sfx_map:
            s_src, s_dur = sfx_map[sk]
            sfx_tags.append(
                f'<audio id="sfx-{bi}" class="clip" src="{s_src}" data-start="{win_start:.2f}" '
                f'data-duration="{s_dur:.2f}" data-volume="0.85" data-track-index="3"></audio>'
            )

    (proj_dir / "index.html").write_text(
        f"""<!doctype html>
<html lang="en">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width=1080, height=1920" />
    <script src="https://cdn.jsdelivr.net/npm/gsap@3.15.0/dist/gsap.min.js"></script>
    <style>
      * {{ margin:0; padding:0; box-sizing:border-box; }}
      html, body {{ width:1080px; height:1920px; overflow:hidden; background:#f5f6fa; }}
      #root {{ width:1080px; height:1920px; position:relative; }}
      .scene-host {{ position:absolute; inset:0; width:1080px; height:1920px; }}
    </style>
  </head>
  <body>
    <div id="root" data-composition-id="main" data-start="0" data-duration="{total_dur:.2f}" data-width="1080" data-height="1920">
      {"".join(host_tags)}
      {"".join(vo_tags)}
      {"".join(sfx_tags)}
      {bgm_tag}
    </div>
    <script>
      const tl = gsap.timeline({{ paused: true }});
      window.__timelines["main"] = tl; tl.seek(0);
    </script>
  </body>
</html>""",
        encoding="utf-8",
    )

    out_mp4 = OUTPUT_DIR / "pending" / f"morning_{topic['slug']}.mp4"
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run([*hf_cmd, "render", str(proj_dir), "-o", str(out_mp4.resolve()), "--workers", "1"], check=True)
    shutil.rmtree(proj_dir, ignore_errors=True)

    out_cov = out_mp4.with_suffix(".cover.png")
    _generate_topic_cover_png(out_cov, title=topic["title"], badge=topic["os_tag"], metric=f"COMMENT {topic['cta_keyword']}", seed=len(topic["slug"]) * 7)

    result: dict[str, Any] = {"ok": True, "slug": topic["slug"], "title": topic["title"], "mp4": str(out_mp4), "duration": total_dur}
    if publish:
        from src.integrations.instagram_api import post_first_comment, publish_reel, upload_to_cloudinary
        from src.integrations.youtube_api import is_youtube_configured, upload_youtube_video

        vid_url = upload_to_cloudinary(out_mp4)
        cov_url = upload_to_cloudinary(out_cov)
        caption = (
            f"{topic['caption_intro']}\n\n"
            f"Comment '{topic['cta_keyword']}' agar aapko iska live demo aur custom setup chahiye! 👇\n\n"
            "#saas #webapp #python #nextjs #automation #businessautomation #codewithpiyush #techindia"
        )
        ig_res = publish_reel(vid_url, caption, cover_url=cov_url, force=True)
        ig_id = str(ig_res.get("id") or "")
        if ig_id:
            try:
                post_first_comment(ig_id, f"Live demo chahiye? Comment '{topic['cta_keyword']}' aur DM check karo! 🚀")
            except Exception:
                pass
        result["ig_id"] = ig_id
        if is_youtube_configured():
            try:
                yt_res = upload_youtube_video(
                    out_mp4,
                    title=f"{topic['title']} #Shorts",
                    description=caption,
                    tags=["SaaS", "WebApp", "Automation", "Python", "NextJS", "Shorts"],
                    is_short=True,
                )
                result["yt_url"] = yt_res.get("url")
            except Exception as exc:
                result["yt_error"] = str(exc)
        _save_history(topic["slug"], today_ist)
    return result
