"""Build Google-Search-Proof -> Live App Solution Reel with Pro Downloads SFX: AI Invoice Fraud Shield."""
from __future__ import annotations

import asyncio
import html
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

import edge_tts
import httpx
from dotenv import load_dotenv

REPO_DIR = Path(r"C:\Users\MORENA\.gemini\antigravity\scratch\social-media-agent-force")
sys.path.insert(0, str(REPO_DIR))
load_dotenv(REPO_DIR / ".env")

from src.agents.hyperframes_renderer import _find_hyperframes_cmd, _master_human_voice, _normalize_tts_hinglish
from src.agents.interview_reel_agent import ensure_sound_library

ART_DIR = Path(r"C:\Users\MORENA\.gemini\antigravity\brain\a906580f-df60-42fe-b50e-c877e7dc4583")
DL_DIR = Path(r"C:\Users\MORENA\Downloads")
OUT_MP4 = ART_DIR / "google_morph_invoice_shield_v5.mp4"
OUT_COVER = ART_DIR / "google_morph_invoice_shield_v5.frame_cover.jpg"

CHAR_FILES = {
    "g1": ART_DIR / "char_3d_g1_shock_1797749008514.jpg",
    "g2": ART_DIR / "char_3d_g2_shield_1797749010209.jpg",
    "g3": ART_DIR / "char_3d_g3_cta_1797749006907.jpg",
}

FACE_CFG = {
    "g1": {"mx": 585, "my": 495, "rx": 36, "ry": 14, "eyes": [(556, 422), (622, 428)]},
    "g2": {"mx": 518, "my": 348, "rx": 42, "ry": 14, "eyes": [(475, 260), (562, 266)]},
    "g3": {"mx": 508, "my": 375, "rx": 46, "ry": 16, "eyes": [(462, 286), (552, 286)]},
}

CUSTOM_SFX_FILES = {
    "typing": "soundreality-keyboard-typing-sfx-525007.mp3",
    "suspense": "kontraa-tense-cinematic-trailer-sfx-181158.mp3",
    "whoosh": "keannix-whoosh-1-522923.mp3",
    "error": "dragon-studio-error-sound-390301.mp3",
    "flick": "u_u2bcnd0rti-flick-sfx-285363.mp3",
    "tech_logo": "tunetank-tech-logo-484253.mp3",
}

SCENES: list[dict[str, Any]] = [
    {
        "id": "g1",
        "part_a": "Google par search karke dekho — aaj India aur US mein fake vendor invoice scams se companies croreon rupaye gawa rahi hain!",
        "part_b": "Edited PDF bills aur fake bank details itne real lagte hain ki finance teams bina check kiye payment transfer kar deti hain!",
    },
    {
        "id": "g2",
        "part_a": "Isliye maine build kiya AI Invoice Fraud Shield — jismein har incoming vendor bill pehle live verify hota hai!",
        "part_b": "System PDF se GST number aur bank account match karta hai, aur mismatch milte hi payment wahin block karke Slack par alert bhejta hai!",
    },
    {
        "id": "g3",
        "part_a": "Is ek guardrail se ek hi click mein lakhon ka scam ruk sakta hai — aur global B2B clients iske liye high retainer dete hain!",
        "part_b": "Agar tumhe is AI Invoice Shield ka architecture aur Python code chahiye, toh save kar lo aur comment mein SHIELD27 likho!",
    },
]


def _esc(s: Any) -> str:
    return html.escape(str(s or ""), quote=True)


def _base_css() -> str:
    return """
    #root {
      width:1080px; height:1920px; background:#ffffff;
      color:#0f172a; font-family:'Inter','Segoe UI',sans-serif; padding:66px 56px; position:relative; overflow:hidden;
    }
    .hdr { display:flex; justify-content:space-between; align-items:center; margin-bottom:26px; }
    .brand { display:flex; align-items:center; gap:12px; font-size:25px; font-weight:900; color:#0f172a; }
    .brand-ic {
      width:44px; height:44px; border-radius:12px; background:#0f172a; color:#fff;
      display:flex; align-items:center; justify-content:center; font-family:'Consolas',monospace; font-size:21px; font-weight:900;
    }
    .pill {
      padding:10px 22px; border-radius:999px; background:#f1f5f9; border:1.5px solid #cbd5e1;
      font-family:'Consolas',monospace; font-size:19px; font-weight:900; color:#334155;
    }
    .cap-box {
      position:absolute; left:56px; right:56px; bottom:74px; z-index:20;
      padding:24px 32px; border-radius:26px; background:rgba(15,23,42,.95);
      color:#ffffff; text-align:center; font-size:32px; font-weight:800; line-height:1.35;
      box-shadow:0 22px 50px rgba(15,23,42,.26);
    }
    .cap-b { opacity:0; position:absolute; left:32px; right:32px; top:24px; }
    .char-stage {
      position:absolute; left:0; right:0; bottom:240px; height:640px;
      display:flex; justify-content:center; align-items:flex-end; pointer-events:none; z-index:5;
    }
    .char-img {
      height:630px; width:auto; object-fit:contain; mix-blend-mode:multiply;
      -webkit-mask-image:linear-gradient(to bottom, #000 84%, transparent 100%);
      mask-image:linear-gradient(to bottom, #000 84%, transparent 100%);
    }
    """


def _scene_1_google_html(comp_id: str, sc: dict[str, Any], dur_a: float, dur_b: float, win_dur: float) -> str:
    tb = round(dur_a + 0.08, 2)
    q = "fake vendor invoice scam India"
    type_lines = []
    for i in range(1, len(q) + 1):
        t = round(0.72 + i * 0.068, 3)
        sub = html.escape(q[:i], quote=True)
        type_lines.append(f'tl.set("#gq", {{ textContent: "{sub}|" }}, {t});')
    end_type_t = round(0.72 + (len(q) + 1) * 0.068, 2)
    type_js = "\n    ".join(type_lines)
    svg_g = '<svg width="46" height="46" viewBox="0 0 24 24"><path fill="#4285F4" d="M23.7 12.3c0-.8-.1-1.6-.2-2.3H12v4.5h6.6c-.3 1.5-1.1 2.8-2.4 3.6v3h3.9c2.3-2.1 3.6-5.2 3.6-8.8z"/><path fill="#34A853" d="M12 24c3.2 0 6-1.1 8-3l-3.9-3c-1.1.7-2.5 1.2-4.1 1.2-3.2 0-5.9-2.1-6.8-5H1.2v3.1C3.2 21.3 7.3 24 12 24z"/><path fill="#FBBC05" d="M5.2 14.2c-.2-.7-.4-1.5-.4-2.2s.1-1.5.4-2.2V6.7H1.2C.4 8.3 0 10.1 0 12s.4 3.7 1.2 5.3l4-3.1z"/><path fill="#EA4335" d="M12 4.8c1.8 0 3.3.6 4.6 1.8l3.4-3.4C17.9 1.2 15.2 0 12 0 7.3 0 3.2 2.7 1.2 6.7l4 3.1c.9-2.9 3.6-5 6.8-5z"/></svg>'
    svg_mic = '<svg width="38" height="38" viewBox="0 0 24 24"><path fill="#4285F4" d="M12 14c1.66 0 3-1.34 3-3V5c0-1.66-1.34-3-3-3S9 3.34 9 5v6c0 1.66 1.34 3 3 3z"/><path fill="#34A853" d="M11 18.92h2V22h-2z"/><path fill="#FBBC05" d="M7 11H5c0 2.76 2.24 5 5 5v-2c-1.66 0-3-1.34-3-3z"/><path fill="#EA4335" d="M17 11c0 1.66-1.34 3-3 3v2c2.76 0 5-2.24 5-5h-2z"/></svg>'
    return f"""<template>
  <style>{_base_css()}
    .g-stage {{
      width:100%; display:flex; flex-direction:column; align-items:center; justify-content:flex-start;
      padding-top:34px; position:relative; z-index:10;
    }}
    .g-pill {{
      width:104px; height:104px; border-radius:999px; background:#ffffff; border:2px solid #e2e8f0;
      box-shadow:0 18px 46px rgba(15,23,42,.12); display:flex; align-items:center;
      padding:0 28px; overflow:hidden; margin-bottom:32px; position:relative;
    }}
    .g-ic {{ flex-shrink:0; display:flex; align-items:center; }}
    .gs-txt {{
      margin-left:22px; font-size:32px; font-weight:700; color:#0f172a; white-space:nowrap;
      flex:1; opacity:0;
    }}
    .g-mic {{ flex-shrink:0; opacity:0; display:flex; align-items:center; }}
    .res-wrap {{ width:100%; display:flex; flex-direction:column; gap:20px; }}
    .res-card {{
      background:#f8fafc; border:2px solid #e2e8f0; border-radius:22px; padding:26px 30px; opacity:0;
      box-shadow:0 12px 30px rgba(15,23,42,.06);
    }}
    .rc-src {{ font-size:19px; font-weight:800; color:#dc2626; margin-bottom:6px; }}
    .rc-t {{ font-size:29px; font-weight:900; color:#1d4ed8; margin-bottom:6px; }}
    .rc-d {{ font-size:22px; font-weight:600; color:#475569; line-height:1.35; }}
  </style>
  <div id="root" data-composition-id="{comp_id}" data-start="0" data-duration="{win_dur:.2f}" data-width="1080" data-height="1920">
    <div class="hdr"><div class="brand"><div class="brand-ic">&lt;/&gt;</div><span>CodeWithPiyush AI</span></div><div class="pill">GOOGLE PROOF</div></div>

    <div class="g-stage">
      <div id="gpill" class="g-pill">
        <div class="g-ic">{svg_g}</div>
        <span id="gq" class="gs-txt">|</span>
        <div id="gmic" class="g-mic">{svg_mic}</div>
      </div>

      <div class="res-wrap">
        <div id="rc1" class="res-card">
          <div class="rc-src">BUSINESS RISK REPORT · 2026–2027</div>
          <div class="rc-t">Fake Vendor Invoice Scams Costing Firms Crores</div>
          <div class="rc-d">Forged PDF bills &amp; altered bank details bypass manual checks.</div>
        </div>
        <div id="rc2" class="res-card" style="border-color:#fca5a5;background:#fff1f2;">
          <div class="rc-src">SECURITY ALERT · FINANCE OPS</div>
          <div class="rc-t" style="color:#991b1b;">AI-Edited PDFs Look 100% Real</div>
          <div class="rc-d">Teams transfer ₹4L–₹15L before noticing GST / IFSC mismatch.</div>
        </div>
      </div>
    </div>

    <div class="char-stage"><video id="ch1" class="clip char-img" src="assets/video/char_g1.mp4" data-start="0" data-duration="{win_dur:.2f}" muted playsinline></video></div>

    <div class="cap-box">
      <div id="capA">{_esc(sc["part_a"])}</div>
      <div id="capB" class="cap-b">{_esc(sc["part_b"])}</div>
    </div>
  </div>
  <script>
    const tl = gsap.timeline({{ paused: true }});
    tl.from("#ch1", {{ y: 40, scale: 0.94, opacity: 0, duration: 0.45, ease: "power2.out" }}, 0.10);
    tl.to("#ch1", {{ y: -12, duration: 2.8, repeat: 4, yoyo: true, ease: "sine.inOut" }}, 0.6);
    tl.from("#gpill", {{ scale: 0, opacity: 0, duration: 0.28, ease: "back.out(1.7)" }}, 0.04);
    tl.to("#gpill", {{ width: 930, duration: 0.36, ease: "power3.out" }}, 0.32);
    tl.to("#gq, #gmic", {{ opacity: 1, duration: 0.16 }}, 0.56);
    {type_js}
    tl.set("#gq", {{ textContent: "{q}" }}, {end_type_t});
    tl.to("#rc1", {{ opacity: 1, y: -6, duration: 0.35 }}, {round(end_type_t + 0.15, 2)});
    tl.to("#capA", {{ opacity: 0, duration: 0.16 }}, {tb});
    tl.to("#capB", {{ opacity: 1, duration: 0.2 }}, {tb});
    tl.to("#rc2", {{ opacity: 1, y: -6, duration: 0.38 }}, {round(tb + 0.15, 2)});
    window.__timelines["{comp_id}"] = tl; tl.seek(0);
  </script>
</template>"""


def _scene_2_app_html(comp_id: str, sc: dict[str, Any], dur_a: float, dur_b: float, win_dur: float) -> str:
    tb = round(dur_a + 0.08, 2)
    return f"""<template>
  <style>{_base_css()}
    .app-win {{
      width:100%; background:#ffffff; border:2.5px solid #cbd5e1; border-radius:28px;
      box-shadow:0 26px 64px rgba(15,23,42,.12); overflow:hidden; margin-top:16px;
    }}
    .ch-bar {{
      background:#0f172a; color:#ffffff; padding:16px 24px; display:flex; align-items:center; justify-content:space-between;
    }}
    .a-body {{ padding:28px; }}
    .inv-card {{
      background:#f8fafc; border:2px solid #cbd5e1; border-radius:22px; padding:24px; margin-bottom:20px;
      display:flex; justify-content:space-between; align-items:center;
    }}
    .chk-row {{
      background:#ffffff; border:2px solid #e2e8f0; border-radius:20px; padding:20px 24px;
      margin-bottom:16px; display:flex; justify-content:space-between; align-items:center; opacity:0.3;
    }}
    .slk {{
      background:#4a154b; color:#ffffff; border-radius:22px; padding:24px;
      display:flex; justify-content:space-between; align-items:center; opacity:0;
    }}
  </style>
  <div id="root" data-composition-id="{comp_id}" data-start="0" data-duration="{win_dur:.2f}" data-width="1080" data-height="1920">
    <div class="hdr"><div class="brand"><div class="brand-ic">&lt;/&gt;</div><span>CodeWithPiyush AI</span></div><div class="pill" style="color:#4338ca;background:#eef2ff;border-color:#c7d2fe;">LIVE SOLUTION</div></div>

    <div class="app-win">
      <div class="ch-bar">
        <span style="font-family:'Consolas',monospace;font-size:20px;font-weight:800;">🔒 app.billshield.ai/verify</span>
        <span style="padding:6px 16px;border-radius:999px;background:#10b981;font-size:17px;font-weight:900;">ACTIVE</span>
      </div>
      <div class="a-body">
        <div class="inv-card">
          <div><div style="font-size:26px;font-weight:900;">Vendor_Bill_892.pdf</div><div style="font-size:20px;color:#64748b;margin-top:4px;">Requested Payout: ₹4,80,000</div></div>
          <div style="padding:10px 20px;border-radius:14px;background:#eef2ff;color:#4338ca;font-size:20px;font-weight:900;">SCANNING...</div>
        </div>

        <div id="ck1" class="chk-row">
          <div><div style="font-size:25px;font-weight:900;">GSTIN + Metadata Check</div><div style="font-size:19px;color:#64748b;">PDF edited 12 mins ago</div></div>
          <div style="padding:10px 18px;border-radius:14px;background:#fee2e2;color:#dc2626;font-size:20px;font-weight:900;">TAMPERED ❌</div>
        </div>
        <div id="ck2" class="chk-row">
          <div><div style="font-size:25px;font-weight:900;">Bank IFSC Cross-Check</div><div style="font-size:19px;color:#64748b;">Does not match verified vendor</div></div>
          <div style="padding:10px 18px;border-radius:14px;background:#fee2e2;color:#dc2626;font-size:20px;font-weight:900;">MISMATCH ❌</div>
        </div>

        <div id="slk" class="slk">
          <div><div style="font-size:24px;font-weight:900;">#finance-alerts · ₹4.8L Blocked</div><div style="font-size:19px;color:#e9d5ff;">Waiting for CFO / Founder check</div></div>
          <div style="padding:12px 22px;border-radius:14px;background:#dc2626;font-size:20px;font-weight:900;">BLOCKED 🛡️</div>
        </div>
      </div>
    </div>

    <div class="char-stage"><video id="ch2" class="clip char-img" src="assets/video/char_g2.mp4" data-start="0" data-duration="{win_dur:.2f}" muted playsinline></video></div>

    <div class="cap-box">
      <div id="capA">{_esc(sc["part_a"])}</div>
      <div id="capB" class="cap-b">{_esc(sc["part_b"])}</div>
    </div>
  </div>
  <script>
    const tl = gsap.timeline({{ paused: true }});
    tl.from("#ch2", {{ y: 36, scale: 0.94, opacity: 0, duration: 0.45, ease: "power2.out" }}, 0.08);
    tl.to("#ch2", {{ y: -12, duration: 2.6, repeat: 4, yoyo: true, ease: "sine.inOut" }}, 0.55);
    tl.to("#capA", {{ opacity: 0, duration: 0.16 }}, {tb});
    tl.to("#capB", {{ opacity: 1, duration: 0.2 }}, {tb});
    tl.to("#ck1", {{ opacity: 1, borderColor: "#dc2626", duration: 0.35 }}, {round(tb + 0.15, 2)});
    tl.to("#ck2", {{ opacity: 1, borderColor: "#dc2626", duration: 0.35 }}, {round(tb + 0.9, 2)});
    tl.to("#slk", {{ opacity: 1, y: -4, duration: 0.35 }}, {round(tb + 1.75, 2)});
    window.__timelines["{comp_id}"] = tl; tl.seek(0);
  </script>
</template>"""


def _scene_3_cta_html(comp_id: str, sc: dict[str, Any], dur_a: float, dur_b: float, win_dur: float) -> str:
    tb = round(dur_a + 0.08, 2)
    return f"""<template>
  <style>{_base_css()}
    .roi {{
      background:#0f172a; color:#ffffff; border-radius:28px; padding:36px; margin-top:20px; margin-bottom:28px;
      display:flex; justify-content:space-between; align-items:center;
      box-shadow:0 24px 56px rgba(15,23,42,.22);
    }}
    .cta-box {{
      background:#f8fafc; border:2.5px solid #cbd5e1; border-radius:28px; padding:32px; text-align:center; opacity:0;
    }}
    .cta-btn {{
      display:inline-block; margin-top:16px; padding:20px 44px; border-radius:999px;
      background:#4338ca; color:#ffffff; font-size:34px; font-weight:900;
    }}
  </style>
  <div id="root" data-composition-id="{comp_id}" data-start="0" data-duration="{win_dur:.2f}" data-width="1080" data-height="1920">
    <div class="hdr"><div class="brand"><div class="brand-ic">&lt;/&gt;</div><span>CodeWithPiyush AI</span></div><div class="pill" style="color:#059669;background:#ecfdf5;border-color:#a7f3d0;">₹4.8L SAVED</div></div>

    <div class="roi">
      <div>
        <div style="font-family:'Consolas',monospace;font-size:21px;color:#34d399;font-weight:800;margin-bottom:8px;">PRODUCTION GUARDRAIL</div>
        <div style="font-size:38px;font-weight:900;margin-bottom:8px;">₹4,80,000 Scam Stopped</div>
        <div style="font-size:22px;color:#94a3b8;">FastAPI + OCR + GST/IFSC Verification</div>
      </div>
      <div style="font-size:74px;">🛡️</div>
    </div>

    <div id="ctab" class="cta-box">
      <div style="font-size:34px;font-weight:900;color:#0f172a;">AI Invoice Shield ka code chahiye?</div>
      <div class="cta-btn">Comment "SHIELD27" 👇</div>
    </div>

    <div class="char-stage"><video id="ch3" class="clip char-img" src="assets/video/char_g3.mp4" data-start="0" data-duration="{win_dur:.2f}" muted playsinline></video></div>

    <div class="cap-box">
      <div id="capA">{_esc(sc["part_a"])}</div>
      <div id="capB" class="cap-b">{_esc(sc["part_b"])}</div>
    </div>
  </div>
  <script>
    const tl = gsap.timeline({{ paused: true }});
    tl.from("#ch3", {{ y: 36, scale: 0.94, opacity: 0, duration: 0.45, ease: "power2.out" }}, 0.08);
    tl.to("#ch3", {{ y: -10, duration: 2.6, repeat: 4, yoyo: true, ease: "sine.inOut" }}, 0.55);
    tl.to("#capA", {{ opacity: 0, duration: 0.16 }}, {tb});
    tl.to("#capB", {{ opacity: 1, duration: 0.2 }}, {tb});
    tl.to("#ctab", {{ opacity: 1, y: -6, duration: 0.4 }}, {round(tb + 0.1, 2)});
    window.__timelines["{comp_id}"] = tl; tl.seek(0);
  </script>
</template>"""


def _tts(text: str, prev_t: str, next_t: str, out_mp3: Path, el_key: str, el_voice: str) -> float:
    tts_hi = _normalize_tts_hinglish(text, use_devanagari=True)
    ok_el = False
    if el_key:
        try:
            payload: dict[str, Any] = {
                "text": tts_hi,
                "model_id": "eleven_v4",
                "voice_settings": {"stability": 0.34, "similarity_boost": 0.85, "style": 0.48, "use_speaker_boost": True, "speed": 1.07},
            }
            if prev_t:
                payload["previous_text"] = _normalize_tts_hinglish(prev_t, use_devanagari=True)
            if next_t:
                payload["next_text"] = _normalize_tts_hinglish(next_t, use_devanagari=True)
            r = httpx.post(
                f"https://api.elevenlabs.io/v1/text-to-speech/{el_voice}",
                headers={"xi-api-key": el_key, "Content-Type": "application/json"},
                json=payload,
                timeout=30.0,
            )
            if r.is_success and len(r.content) > 800:
                out_mp3.write_bytes(r.content)
                ok_el = True
        except Exception as e:
            print(f"ElevenLabs warning: {e}")
    if not ok_el:
        asyncio.run(edge_tts.Communicate(_normalize_tts_hinglish(text, use_devanagari=False), "hi-IN-MadhurNeural", rate="+8%").save(str(out_mp3)))
    _master_human_voice(out_mp3)
    pr = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(out_mp3)], capture_output=True, text=True, check=True)
    return max(1.8, float(pr.stdout.strip()))


def _audio_envelope(mp3_path: Path, fps: int = 30) -> tuple[list[float], list[float]]:
    raw = subprocess.run(
        ["ffmpeg", "-v", "error", "-i", str(mp3_path), "-ac", "1", "-ar", "16000", "-f", "s16le", "pipe:1"],
        capture_output=True, check=True,
    ).stdout
    import numpy as np
    samples = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
    step = 16000 // fps
    n_frames = max(1, len(samples) // step)
    rms_list, zcr_list = [], []
    for i in range(n_frames):
        seg = samples[i * step:(i + 1) * step]
        rms = float(np.sqrt(np.mean(seg * seg))) if len(seg) else 0.0
        zcr = float(np.mean(np.abs(np.diff(np.signbit(seg))))) if len(seg) > 1 else 0.0
        rms_list.append(rms)
        zcr_list.append(zcr)
    peak = max(rms_list) if rms_list else 1.0
    norm_rms = [min(1.0, max(0.0, (r / max(peak, 0.05) - 0.06) / 0.72)) for r in rms_list]
    return norm_rms, zcr_list


def _render_talking_character_mp4(
    img_path: Path,
    mp3_a: Path,
    mp3_b: Path,
    rel_start_a: float,
    rel_start_b: float,
    win_dur: float,
    face_cfg: dict[str, Any],
    out_mp4: Path,
) -> None:
    import cv2
    import numpy as np

    fps = 30
    total_frames = max(1, int(round(win_dur * fps)))
    base = cv2.imread(str(img_path))
    h, w = base.shape[:2]

    rms_a, zcr_a = _audio_envelope(mp3_a, fps)
    rms_b, zcr_b = _audio_envelope(mp3_b, fps)

    amp = np.zeros(total_frames, dtype=np.float32)
    zcr = np.zeros(total_frames, dtype=np.float32)
    fa = int(round(rel_start_a * fps))
    fb = int(round(rel_start_b * fps))
    for i, v in enumerate(rms_a):
        if 0 <= fa + i < total_frames:
            amp[fa + i] = max(amp[fa + i], v)
            zcr[fa + i] = zcr_a[i]
    for i, v in enumerate(rms_b):
        if 0 <= fb + i < total_frames:
            amp[fb + i] = max(amp[fb + i], v)
            zcr[fb + i] = zcr_b[i]

    # Smooth attack/release for natural syllable motion
    sm = np.zeros(total_frames, dtype=np.float32)
    cur = 0.0
    for f in range(total_frames):
        target = float(amp[f])
        cur = cur + (0.62 if target > cur else 0.42) * (target - cur)
        sm[f] = cur

    mx, my = face_cfg["mx"], face_cfg["my"]
    rx, ry = face_cfg["rx"], face_cfg["ry"]
    eyes = face_cfg["eyes"]

    # Local ROI around face/jaw for fast warp
    x0, x1 = max(0, mx - 140), min(w, mx + 140)
    y0, y1 = max(0, my - 150), min(h, my + 160)
    yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float32)

    proc = subprocess.Popen(
        [
            "ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "bgr24",
            "-s", f"{w}x{h}", "-r", str(fps), "-i", "pipe:0",
            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18", "-preset", "fast",
            str(out_mp4),
        ],
        stdin=subprocess.PIPE,
    )
    assert proc.stdin is not None

    for f in range(total_frames):
        o = float(sm[f])
        wide = float(min(1.0, zcr[f] * 3.0)) if o > 0.1 else 0.0
        frame = base.copy()

        # 1. Lip-sync jaw & mouth displacement on ROI
        jaw_dy = (o * 16.0) if o > 0.06 else -2.5
        dx_w = (xx - mx) / float(rx * 1.45)
        dy_w = (yy - (my + 12)) / 36.0
        jaw_mask = np.exp(-(dx_w ** 2 + dy_w ** 2))
        # Only pull pixels near/below mouth center
        below = np.clip((yy - (my - 4)) / 18.0, 0.0, 1.0)
        map_y = yy - jaw_dy * jaw_mask * below
        # Slight horizontal mouth corner widen on high-freq vowels
        corner_x = np.exp(-(((xx - mx) / float(rx * 1.5)) ** 2 + ((yy - my) / 22.0) ** 2))
        map_x = xx - (xx - mx) * (0.06 * wide * o) * corner_x

        roi_warped = cv2.remap(base, map_x, map_y, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)

        # Darken inner mouth cavity proportionally to opening
        if o > 0.12:
            open_ry = max(3.0, ry * (0.25 + 0.95 * o))
            open_rx = rx * (0.78 + 0.14 * wide)
            cy = my + 3 + o * 5.0
            cavity = (((xx - mx) / open_rx) ** 2 + ((yy - cy) / open_ry) ** 2)
            cav_alpha = np.clip((1.0 - cavity) * 1.8, 0.0, 1.0) * min(0.85, o * 0.92)
            # Keep upper teeth hint at top of cavity
            teeth_mask = np.clip(1.0 - np.abs(yy - (cy - open_ry * 0.55)) / 4.5, 0.0, 1.0)
            dark = np.array([26, 20, 44], dtype=np.float32)
            roi_f = roi_warped.astype(np.float32)
            for c in range(3):
                roi_f[:, :, c] = roi_f[:, :, c] * (1.0 - cav_alpha * (1.0 - 0.65 * teeth_mask)) + dark[c] * (cav_alpha * (1.0 - 0.65 * teeth_mask))
            roi_warped = np.clip(roi_f, 0, 255).astype(np.uint8)

        frame[y0:y1, x0:x1] = roi_warped

        # 2. Natural eye blink every ~92 frames
        bm = f % 92
        blink = {0: 0.45, 1: 1.0, 2: 0.65, 3: 0.2}.get(bm, 0.0)
        if blink > 0.0:
            for ex, ey in eyes:
                ex0, ex1 = max(0, ex - 28), min(w, ex + 28)
                ey0, ey1 = max(0, ey - 22), min(h, ey + 22)
                eyy, exx = np.mgrid[ey0:ey1, ex0:ex1].astype(np.float32)
                emask = np.exp(-(((exx - ex) / 22.0) ** 2 + ((eyy - ey) / 14.0) ** 2))
                emap_y = eyy - (16.0 * blink) * emask * np.clip((eyy - (ey - 16)) / 18.0, 0.0, 1.0)
                er_roi = cv2.remap(frame, exx, emap_y, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
                frame[ey0:ey1, ex0:ex1] = er_roi

        # 3. Subtle expressive head-nod / micro-scale synced to vocal stress
        angle = np.sin(f * 0.11) * 0.8 + o * 1.1
        scale = 1.0 + o * 0.012
        M = cv2.getRotationMatrix2D((w * 0.5, h * 0.65), angle, scale)
        frame = cv2.warpAffine(frame, M, (w, h), borderValue=(255, 255, 255))

        proc.stdin.write(frame.tobytes())

    proc.stdin.close()
    proc.wait()
    if proc.returncode != 0:
        raise RuntimeError(f"ffmpeg talking char failed with {proc.returncode}")


def main() -> None:
    hf_cmd = _find_hyperframes_cmd()
    if not hf_cmd:
        raise RuntimeError("HyperFrames CLI not found")

    proj_dir = REPO_DIR / "output" / "_hf_google_invoice_shield"
    if proj_dir.exists():
        shutil.rmtree(proj_dir, ignore_errors=True)
    subprocess.run([*hf_cmd, "init", str(proj_dir), "--skip-skills", "--skill=hyperframes"], check=True)

    comp_dir = proj_dir / "compositions"
    audio_dir = proj_dir / "assets" / "audio"
    vid_dir = proj_dir / "assets" / "video"
    comp_dir.mkdir(parents=True, exist_ok=True)
    audio_dir.mkdir(parents=True, exist_ok=True)
    vid_dir.mkdir(parents=True, exist_ok=True)

    pro_sfx: dict[str, tuple[str, float]] = {}
    for k, fname in CUSTOM_SFX_FILES.items():
        src_p = DL_DIR / fname
        if src_p.exists():
            dst_p = audio_dir / f"pro_{k}.mp3"
            shutil.copy2(src_p, dst_p)
            pr = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(dst_p)], capture_output=True, text=True, check=True)
            pro_sfx[k] = (f"assets/audio/pro_{k}.mp3", float(pr.stdout.strip()))

    el_key = os.getenv("ELEVENLABS_API_KEY", "").strip()
    el_voice = os.getenv("ELEVENLABS_VOICE_ID", "2qk7Tgw15D6YNXpGkjo5").strip()

    chunks: list[str] = []
    for s in SCENES:
        chunks.extend([s["part_a"], s["part_b"]])

    vo_tags, sfx_tags, host_tags = [], [], []
    scene_fns = [_scene_1_google_html, _scene_2_app_html, _scene_3_cta_html]

    cursor = 0.14
    c_idx = 0
    for si, sc in enumerate(SCENES):
        win_start = 0.0 if si == 0 else cursor
        start_a = cursor
        mp3_a = audio_dir / f"vo_{si}_a.mp3"
        dur_a = _tts(chunks[c_idx], chunks[c_idx - 1] if c_idx > 0 else "", chunks[c_idx + 1], mp3_a, el_key, el_voice)
        c_idx += 1

        start_b = round(start_a + dur_a + 0.08, 2)
        mp3_b = audio_dir / f"vo_{si}_b.mp3"
        dur_b = _tts(chunks[c_idx], chunks[c_idx - 1], chunks[c_idx + 1] if c_idx + 1 < len(chunks) else "", mp3_b, el_key, el_voice)
        c_idx += 1

        scene_end = round(start_b + dur_b + (0.35 if si == len(SCENES) - 1 else 0.15), 2)
        win_dur = round(scene_end - win_start, 2)

        cid = sc["id"]
        _render_talking_character_mp4(
            CHAR_FILES[cid], mp3_a, mp3_b,
            start_a - win_start, start_b - win_start,
            win_dur, FACE_CFG[cid], vid_dir / f"char_{cid}.mp4",
        )
        (comp_dir / f"{cid}.html").write_text(scene_fns[si](cid, sc, dur_a, dur_b, win_dur), encoding="utf-8")
        host_tags.append(
            f'<section class="clip scene-host" data-composition-id="{cid}" '
            f'data-composition-src="compositions/{cid}.html" data-start="{win_start:.2f}" '
            f'data-duration="{win_dur:.2f}" data-track-index="0" data-track-kind="graphics"></section>'
        )
        vo_tags.append(f'<audio class="clip" src="assets/audio/vo_{si}_a.mp3" data-start="{start_a:.2f}" data-duration="{dur_a:.2f}" data-volume="1.0" data-track-index="2"></audio>')
        vo_tags.append(f'<audio class="clip" src="assets/audio/vo_{si}_b.mp3" data-start="{start_b:.2f}" data-duration="{dur_b:.2f}" data-volume="1.0" data-track-index="2"></audio>')

        if si == 0:
            if "flick" in pro_sfx:
                sfx_tags.append(f'<audio class="clip" src="{pro_sfx["flick"][0]}" data-start="0.04" data-duration="{min(0.6, pro_sfx["flick"][1]):.2f}" data-volume="0.55" data-track-index="3"></audio>')
            if "typing" in pro_sfx:
                sfx_tags.append(f'<audio class="clip" src="{pro_sfx["typing"][0]}" data-start="0.72" data-duration="{min(2.2, pro_sfx["typing"][1]):.2f}" data-volume="0.62" data-track-index="3"></audio>')
            if "suspense" in pro_sfx:
                sfx_tags.append(f'<audio class="clip" src="{pro_sfx["suspense"][0]}" data-start="2.95" data-duration="{min(3.5, pro_sfx["suspense"][1]):.2f}" data-volume="0.52" data-track-index="3"></audio>')
        elif si == 1:
            if "whoosh" in pro_sfx:
                sfx_tags.append(f'<audio class="clip" src="{pro_sfx["whoosh"][0]}" data-start="{win_start:.2f}" data-duration="{min(1.8, pro_sfx["whoosh"][1]):.2f}" data-volume="0.52" data-track-index="3"></audio>')
            if "error" in pro_sfx:
                sfx_tags.append(f'<audio class="clip" src="{pro_sfx["error"][0]}" data-start="{start_b + 0.15:.2f}" data-duration="{min(1.4, pro_sfx["error"][1]):.2f}" data-volume="0.55" data-track-index="3"></audio>')
        elif si == 2 and "tech_logo" in pro_sfx:
            sfx_tags.append(f'<audio class="clip" src="{pro_sfx["tech_logo"][0]}" data-start="{win_start:.2f}" data-duration="{min(2.4, pro_sfx["tech_logo"][1]):.2f}" data-volume="0.48" data-track-index="3"></audio>')

        cursor = scene_end

    total_dur = cursor
    bgm_tag = ""
    try:
        bgm_src = ensure_sound_library()["tech_ambient_35s"][0]
        shutil.copy2(bgm_src, audio_dir / "bgm.wav")
        bgm_tag = f'<audio class="clip" src="assets/audio/bgm.wav" data-start="0" data-duration="{min(35.0, total_dur):.2f}" data-volume="0.26" data-track-index="4"></audio>'
    except Exception:
        pass

    index_html = f"""<!doctype html>
<html lang="en">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width=1080, height=1920" />
    <title>Google Proof -> AI Invoice Fraud Shield</title>
    <script src="https://cdn.jsdelivr.net/npm/gsap@3.15.0/dist/gsap.min.js"></script>
    <style>
      * {{ margin:0; padding:0; box-sizing:border-box; }}
      html, body {{ width:1080px; height:1920px; overflow:hidden; background:#ffffff; }}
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
</html>"""
    (proj_dir / "index.html").write_text(index_html, encoding="utf-8")

    subprocess.run([*hf_cmd, "render", str(proj_dir), "-o", str(OUT_MP4), "--fps", "30", "--quality", "high", "--workers", "1"], check=True)
    subprocess.run(["ffmpeg", "-y", "-ss", "1.40", "-i", str(OUT_MP4), "-frames:v", "1", "-q:v", "2", str(OUT_COVER)], check=True)
    print(f"DONE_MP4={OUT_MP4}")
    print(f"DONE_COVER={OUT_COVER}")
    print(f"DURATION={total_dur}s")


if __name__ == "__main__":
    main()
