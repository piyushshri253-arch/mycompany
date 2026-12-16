"""Unified 9-Tool Video Studio Renderer — Interactive iPhone App Demo & Story Engine.

Inspired by high-retention Hinglish product/dev reels (dark emerald-obsidian studio,
top HUD counters, above-phone bold gold-underlined captions, interactive iPhone 16 Pro
bezel with glowing tap cursor & live updating screens, EarShot SFX, and unique covers).
"""
from __future__ import annotations

import asyncio
import html
import shutil
import subprocess
from pathlib import Path
from typing import Any

from src.agents.hyperframes_renderer import _find_hyperframes_cmd, _master_human_voice, _normalize_tts_hinglish


def _esc(s: Any) -> str:
    return html.escape(str(s or ""), quote=True)


def _gen_earshot_sfx(audio_dir: Path) -> dict[str, tuple[str, float]]:
    """Generate 5 procedural SFX via EarShot (tap, whoosh, alert, pop, chime)."""
    specs = {
        "whoosh": "a fast cinematic air whoosh transition",
        "alert": "a sharp digital warning alert beep",
        "pop": "a clean UI pop tap notification",
        "click": "a crisp mechanical button click",
        "chime": "a bright warm success chime",
    }
    out: dict[str, tuple[str, float]] = {}
    try:
        from earshot.make import make as earshot_make
    except Exception:
        earshot_make = None

    for key, prompt in specs.items():
        wav_p = audio_dir / f"sfx_{key}.wav"
        if earshot_make is not None:
            try:
                earshot_make(prompt, str(wav_p))
            except Exception:
                pass
        if wav_p.exists() and wav_p.stat().st_size > 1000:
            pr = subprocess.run(
                ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(wav_p)],
                capture_output=True, text=True, check=False,
            )
            dur = max(0.25, float(pr.stdout.strip() or "0.45"))
            out[key] = (f"assets/audio/sfx_{key}.wav", round(dur, 2))
    return out


_BASE_PHONE_CSS = """
  #root {
    width:1080px; height:1920px;
    background:radial-gradient(circle at 50% 35%, #0c332f 0%, #06181a 68%, #02080a 100%);
    color:#f8fafc; font-family:'Inter','Segoe UI',sans-serif;
    padding:76px 64px; overflow:hidden; position:relative;
  }
  .hud-row { display:flex; justify-content:space-between; align-items:center; margin-bottom:46px; }
  .hud-pill {
    display:flex; align-items:center; gap:14px;
    padding:12px 24px; border-radius:18px;
    background:rgba(4,20,22,.85); border:2px solid rgba(250,204,21,.55);
    font-size:24px; font-weight:800; color:#fde047;
  }
  .hud-lbl { font-size:15px; color:#94a3b8; font-weight:700; letter-spacing:.08em; }
  .headline {
    text-align:center; font-size:58px; font-weight:900; line-height:1.12;
    letter-spacing:-0.02em; margin-bottom:14px; color:#ffffff;
  }
  .headline .gold { color:#fde047; }
  .sub-cap {
    text-align:center; font-size:34px; font-weight:700; color:#e2e8f0; margin-bottom:42px;
  }
  .sub-cap .u { border-bottom:4px solid #fde047; padding-bottom:4px; }
  .phone-wrap { display:flex; justify-content:center; perspective:1400px; }
  .iphone {
    width:650px; height:1140px; border-radius:64px;
    background:#0f172a; border:14px solid #1e293b;
    box-shadow:0 40px 90px rgba(0,0,0,.75), 0 0 0 3px rgba(255,255,255,.12);
    overflow:hidden; position:relative; display:flex; flex-direction:column;
  }
  .island-bar {
    height:64px; background:#0b3b36; color:#fff; padding:16px 34px 0;
    display:flex; justify-content:space-between; align-items:center; font-size:20px; font-weight:700;
  }
  .island { width:168px; height:36px; background:#020617; border-radius:999px; }
  .app-hdr {
    background:#0b3b36; padding:18px 28px 22px; color:#fff;
    display:flex; justify-content:space-between; align-items:center;
  }
  .app-logo {
    width:46px; height:46px; border-radius:12px; background:#fde047; color:#0b3b36;
    display:flex; align-items:center; justify-content:center; font-weight:900; font-size:26px;
  }
  .app-body { flex:1; background:#f8fafc; color:#0f172a; padding:26px; position:relative; }
  .tap-dot {
    position:absolute; width:64px; height:64px; border-radius:50%;
    background:radial-gradient(circle, rgba(255,255,255,.95) 0%, rgba(56,189,248,.65) 55%, rgba(56,189,248,0) 75%);
    box-shadow:0 0 28px rgba(56,189,248,.85); pointer-events:none; z-index:30;
  }
  .bot-hint {
    text-align:center; margin-top:28px; font-size:28px; font-weight:700; color:#cbd5e1;
  }
"""


def _build_scene_image_prompt(sc: dict[str, Any], title: str, bi: int) -> str:
    """Build a crisp photorealistic / 3D-object visual prompt specific to the scene's topic."""
    vis = str(sc.get("visual") or sc.get("broll_query") or sc.get("on_screen_text") or title).strip()
    stage = str(sc.get("stage") or "").lower()
    if bi == 0 or "hook" in stage or "problem" in stage:
        mood = "dramatic red and teal rim lighting, overloaded glowing server rack or stressed developer desk, photorealistic 3D studio render"
    elif "code" in stage or sc.get("code_lines"):
        mood = "clean futuristic 3D glowing holographic server crystal and high-speed data fiber, emerald and gold studio lighting"
    elif bi >= 3 or "payoff" in stage or "result" in stage:
        mood = "sleek 3D rocket launch and glowing green performance gauge dashboard object, dark obsidian studio, 8k photorealistic"
    else:
        mood = "ultra sharp 3D isometric tech object and glassmorphic hardware render, dark emerald studio lighting, 8k"
    return f"{vis}, {title[:60]}, {mood}, no text, no watermark"


def _scene_html_story_phone(comp_id: str, sc: dict[str, Any], title: str, img_src: str = "") -> str:
    badge = _esc((sc.get("card_badge") or sc.get("stage") or "REAL PROBLEM").upper()[:20])
    heading = _esc(sc.get("on_screen_text") or title)[:48]
    metric = _esc(sc.get("card_metric") or "00:03")[:14]
    sub = _esc(sc.get("cta_subtext") or "Dekho kya ho raha hai")[:42]
    return f"""<template>
  <style>
    {_BASE_PHONE_CSS}
    .shelf-bg {{
      position:absolute; inset:0; background:linear-gradient(180deg,#0e3d38 0%,#082524 62%,#6b4226 62%,#4a2c16 100%);
    }}
    .counter-cards {{ display:flex; gap:18px; justify-content:center; margin-top:340px; }}
    .item-box {{
      width:128px; height:128px; border-radius:24px; background:#f8fafc; color:#0f172a;
      display:flex; flex-direction:column; align-items:center; justify-content:center;
      font-weight:800; font-size:20px; box-shadow:0 16px 32px rgba(0,0,0,.35);
    }}
  </style>
  <div id="root" data-composition-id="{comp_id}" data-start="0" data-duration="10" data-width="1080" data-height="1920">
    <div class="hud-row">
      <div class="hud-pill"><span class="hud-lbl">STATUS</span><span>{badge}</span></div>
      <div class="hud-pill"><span class="hud-lbl">IMPACT</span><span>{metric}</span></div>
    </div>
    <div class="headline">{heading}</div>
    <div class="sub-cap"><span class="u">{sub}</span></div>
    <div class="phone-wrap">
      <div id="ph1" class="iphone">
        <div class="island-bar"><span>11:43</span><div class="island"></div><span>5G</span></div>
        <div class="app-hdr">
          <div style="display:flex;align-items:center;gap:14px;">
            <div class="app-logo">P</div>
            <div><div style="font-size:22px;font-weight:800;">PIYUSH STUDIO</div><div style="font-size:15px;color:#99f6e4;">@codewithpiyush.ai</div></div>
          </div>
          <div style="padding:8px 16px;border-radius:10px;border:1px solid #fde047;color:#fde047;font-size:16px;font-weight:700;">LIVE</div>
        </div>
        <div class="app-body">
          {f'<div style="width:100%;height:330px;border-radius:20px;overflow:hidden;margin-bottom:18px;border:2px solid #cbd5e1;box-shadow:0 12px 28px rgba(0,0,0,.15);"><img id="vis-img" src="{img_src}" style="width:100%;height:100%;object-fit:cover;display:block;" /></div>' if img_src else ''}
          <div style="background:#fee2e2;border:2px solid #ef4444;border-radius:20px;padding:20px 24px;margin-bottom:18px;">
            <div style="font-size:20px;font-weight:800;color:#b91c1c;">BOTTLENECK DETECTED</div>
            <div style="font-size:32px;font-weight:900;color:#7f1d1d;margin-top:6px;">{metric}</div>
          </div>
          <div id="step-1" style="background:#fff;border:2px solid #e2e8f0;border-radius:18px;padding:18px 22px;margin-bottom:14px;display:flex;justify-content:space-between;align-items:center;">
            <span style="font-size:23px;font-weight:700;">1. Incoming Request</span><span style="color:#ef4444;font-weight:800;font-size:22px;">SLOW</span>
          </div>
          <div id="step-2" style="background:#fff;border:2px solid #e2e8f0;border-radius:18px;padding:18px 22px;margin-bottom:14px;display:flex;justify-content:space-between;align-items:center;">
            <span style="font-size:23px;font-weight:700;">2. Manual / Uncached</span><span style="color:#f59e0b;font-weight:800;font-size:22px;">WAIT</span>
          </div>
          <div id="tap1" class="tap-dot" style="left:280px;top:380px;"></div>
        </div>
      </div>
    </div>
  </div>
  <script>
    const tl = gsap.timeline({{ paused: true }});
    tl.from("#ph1", {{ y: 90, scale: 0.92, duration: 0.6, ease: "power3.out" }}, 0.05);
    {f'tl.fromTo("#vis-img", {{ scale: 1.0 }}, {{ scale: 1.12, duration: 4.5, ease: "none" }}, 0);' if img_src else ''}
    tl.to("#tap1", {{ x: 120, y: -120, scale: 0.85, duration: 1.2, ease: "power2.inOut" }}, 0.7);
    tl.from("#step-2", {{ y: 20, opacity: 0, duration: 0.45 }}, 0.9);
    window.__timelines["{comp_id}"] = tl; tl.seek(0);
  </script>
</template>"""


def _scene_html_interactive_app(comp_id: str, sc: dict[str, Any], title: str, img_src: str = "") -> str:
    heading = _esc(sc.get("on_screen_text") or sc.get("card_title") or title)[:48]
    before_txt = _esc(sc.get("before_text") or "Old Manual Flow")[:30]
    after_txt = _esc(sc.get("after_text") or "Automated Fix")[:30]
    metric = _esc(sc.get("card_metric") or "100%")[:14]
    return f"""<template>
  <style>
    {_BASE_PHONE_CSS}
    .opt-card {{
      background:#fff; border:2px solid #cbd5e1; border-radius:20px; padding:24px 26px;
      margin-bottom:18px; display:flex; justify-content:space-between; align-items:center;
      font-size:25px; font-weight:700;
    }}
    .opt-card.active {{ border-color:#f59e0b; background:#fffbeb; }}
    .cta-app {{
      position:absolute; left:26px; right:26px; bottom:32px; padding:24px;
      border-radius:20px; background:#06b6d4; color:#fff; text-align:center;
      font-size:28px; font-weight:900;
    }}
  </style>
  <div id="root" data-composition-id="{comp_id}" data-start="0" data-duration="10" data-width="1080" data-height="1920">
    <div class="hud-row">
      <div class="hud-pill"><span class="hud-lbl">STEP</span><span>LIVE DEMO</span></div>
      <div class="hud-pill"><span class="hud-lbl">RESULT</span><span>{metric}</span></div>
    </div>
    <div class="headline">{heading}</div>
    <div class="sub-cap"><span class="u">Tap &amp; Fix in Real Time</span></div>
    <div class="phone-wrap">
      <div id="ph2" class="iphone">
        <div class="island-bar"><span>11:43</span><div class="island"></div><span>5G</span></div>
        <div class="app-hdr">
          <div style="display:flex;align-items:center;gap:14px;">
            <div class="app-logo">P</div>
            <div><div style="font-size:22px;font-weight:800;">AUTO WORKFLOW</div><div style="font-size:15px;color:#99f6e4;">Production Demo</div></div>
          </div>
          <div style="padding:8px 16px;border-radius:10px;border:1px solid #fde047;color:#fde047;font-size:16px;font-weight:700;">ACTIVE</div>
        </div>
        <div class="app-body">
          {f'<div style="width:100%;height:300px;border-radius:20px;overflow:hidden;margin-bottom:18px;border:2px solid #cbd5e1;box-shadow:0 12px 26px rgba(0,0,0,.15);"><img id="vis-img" src="{img_src}" style="width:100%;height:100%;object-fit:cover;display:block;" /></div>' if img_src else ''}
          <div style="font-size:20px;font-weight:800;color:#64748b;margin-bottom:14px;">SELECT ACTION</div>
          <div id="o1" class="opt-card"><span>❌ {before_txt}</span><span style="color:#ef4444;">FAIL</span></div>
          <div id="o2" class="opt-card active"><span>⚡ {after_txt}</span><span style="color:#10b981;">READY ✓</span></div>
          <div id="o3" class="opt-card"><span>🚀 Auto-Verify &amp; Sync</span><span style="color:#0284c7;">LIVE</span></div>
          <div id="btn-app" class="cta-app">Apply Production Fix</div>
          <div id="tap2" class="tap-dot" style="left:280px;top:300px;"></div>
        </div>
      </div>
    </div>
  </div>
  <script>
    const tl = gsap.timeline({{ paused: true }});
    {f'tl.fromTo("#vis-img", {{ scale: 1.0 }}, {{ scale: 1.12, duration: 4.5, ease: "none" }}, 0);' if img_src else ''}
    tl.from("#o1", {{ x: -30, opacity: 0, duration: 0.45 }}, 0.1);
    tl.from("#o2", {{ x: -30, opacity: 0, duration: 0.45 }}, 0.4);
    tl.from("#o3", {{ x: -30, opacity: 0, duration: 0.45 }}, 0.7);
    tl.to("#tap2", {{ y: 390, scale: 0.8, duration: 1.4, ease: "power2.inOut" }}, 0.8);
    tl.to("#btn-app", {{ scale: 0.96, backgroundColor: "#10b981", duration: 0.35 }}, 2.2);
    window.__timelines["{comp_id}"] = tl; tl.seek(0);
  </script>
</template>"""


def _scene_html_phone_code(comp_id: str, sc: dict[str, Any], title: str, img_src: str = "") -> str:
    heading = _esc(sc.get("on_screen_text") or sc.get("card_title") or title)[:48]
    metric = _esc(sc.get("card_metric") or "14 ms")[:14]
    code_lines = sc.get("code_lines") or [
        "const ctrl = new AbortController();",
        "fetch(url, { signal: ctrl.signal });",
        "return () => ctrl.abort();",
    ]
    code_html = "\n".join(f"<div style='margin-bottom:12px;'>{_esc(str(ln)[:40])}</div>" for ln in code_lines[:5])
    return f"""<template>
  <style>
    {_BASE_PHONE_CSS}
    .code-box {{
      background:#020617; color:#e2e8f0; border-radius:22px; padding:28px;
      font-family:'Consolas','Courier New',monospace; font-size:23px; line-height:1.55;
      border:2px solid #334155; margin-top:18px;
    }}
  </style>
  <div id="root" data-composition-id="{comp_id}" data-start="0" data-duration="10" data-width="1080" data-height="1920">
    <div class="hud-row">
      <div class="hud-pill"><span class="hud-lbl">FIX</span><span>VERIFIED ✓</span></div>
      <div class="hud-pill"><span class="hud-lbl">SPEED</span><span>{metric}</span></div>
    </div>
    <div class="headline">{heading}</div>
    <div class="sub-cap"><span class="u">Exact Production Code</span></div>
    <div class="phone-wrap">
      <div class="iphone">
        <div class="island-bar"><span>11:43</span><div class="island"></div><span>5G</span></div>
        <div class="app-hdr">
          <div style="display:flex;align-items:center;gap:14px;">
            <div class="app-logo">P</div>
            <div><div style="font-size:22px;font-weight:800;">CODE SNIPPET</div><div style="font-size:15px;color:#99f6e4;">Copy-Paste Ready</div></div>
          </div>
          <div style="padding:8px 16px;border-radius:10px;border:1px solid #34d399;color:#34d399;font-size:16px;font-weight:700;">SAVED</div>
        </div>
        <div class="app-body">
          <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:14px;">
            <span style="font-size:26px;font-weight:800;color:#059669;">✓ Build Passed</span>
            <span style="font-size:24px;font-weight:900;color:#0f172a;">{metric}</span>
          </div>
          <div id="cbox" class="code-box">{code_html}</div>
          {f'<div style="width:100%;height:340px;border-radius:20px;overflow:hidden;margin-top:20px;border:2px solid #334155;box-shadow:0 14px 30px rgba(0,0,0,.22);"><img id="vis-img" src="{img_src}" style="width:100%;height:100%;object-fit:cover;display:block;" /></div>' if img_src else ''}
        </div>
      </div>
    </div>
  </div>
  <script>
    const tl = gsap.timeline({{ paused: true }});
    tl.from("#cbox > div", {{ x: -16, stagger: 0.25, duration: 0.35, ease: "power2.out" }}, 0.05);
    {f'tl.fromTo("#vis-img", {{ scale: 1.0 }}, {{ scale: 1.12, duration: 4.5, ease: "none" }}, 0);' if img_src else ''}
    window.__timelines["{comp_id}"] = tl; tl.seek(0);
  </script>
</template>"""


def _scene_html_cta(comp_id: str, sc: dict[str, Any], img_src: str = "") -> str:
    heading = _esc(sc.get("on_screen_text") or "Apne Project Ke Liye Chahiye?")[:54]
    cta_btn = _esc(sc.get("card_metric") or "COMMENT 'BUILD'")[:22]
    sub = _esc(sc.get("cta_subtext") or "Save & Share with 1 Dev Friend")[:52]
    return f"""<template>
  <style>
    {_BASE_PHONE_CSS}
    .cta-card {{
      margin:180px auto 0; width:860px; padding:72px 54px; border-radius:38px;
      background:rgba(4,20,22,.88); border:3px solid rgba(250,204,21,.7); text-align:center;
      box-shadow:0 34px 80px rgba(0,0,0,.65);
    }}
    .cta-pill {{
      display:inline-block; margin-top:38px; padding:24px 52px; border-radius:999px;
      background:linear-gradient(90deg,#fde047,#f59e0b); color:#051618;
      font-size:38px; font-weight:900;
    }}
  </style>
  <div id="root" data-composition-id="{comp_id}" data-start="0" data-duration="10" data-width="1080" data-height="1920">
    <div id="cta-card" class="cta-card">
      {f'<div style="width:100%;height:320px;border-radius:24px;overflow:hidden;margin-bottom:28px;border:2px solid rgba(250,204,21,.5);"><img src="{img_src}" style="width:100%;height:100%;object-fit:cover;display:block;" /></div>' if img_src else ''}
      <div style="font-size:26px;font-weight:800;color:#fde047;letter-spacing:.1em;">PIYUSH SRIVASTAVA // @CODEWITHPIYUSH.AI</div>
      <h1 style="margin-top:24px;font-size:60px;line-height:1.15;font-weight:900;">{heading}</h1>
      <div id="dm-btn" class="cta-pill">{cta_btn}</div>
      <div style="margin-top:36px;font-size:30px;font-weight:700;color:#e2e8f0;">{sub}</div>
    </div>
  </div>
  <script>
    const tl = gsap.timeline({{ paused: true }});
    tl.from("#cta-card", {{ scale: 0.92, opacity: 0, duration: 0.55, ease: "back.out(1.4)" }}, 0);
    tl.from("#dm-btn", {{ y: 18, opacity: 0, duration: 0.45 }}, 0.35);
    window.__timelines["{comp_id}"] = tl; tl.seek(0);
  </script>
</template>"""


def _generate_topic_cover_png(out_png: Path, title: str, badge: str, metric: str, seed: int = 0) -> None:
    """Generate a unique, high-contrast 1080x1920 cover image per Reel."""
    import textwrap
    from PIL import Image, ImageDraw, ImageFont

    palettes = [(250, 204, 21), (56, 189, 248), (52, 211, 153), (129, 140, 248)]
    accent = palettes[seed % len(palettes)]

    def _f(sz: int, bold: bool = False):
        for p in (["C:/Windows/Fonts/arialbd.ttf", "C:/Windows/Fonts/segoeui.ttf"] if bold else ["C:/Windows/Fonts/arial.ttf", "C:/Windows/Fonts/segoeui.ttf"]):
            if Path(p).exists():
                return ImageFont.truetype(p, sz)
        return ImageFont.load_default()

    img = Image.new("RGB", (1080, 1920), (6, 24, 26))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([56, 360, 1024, 1540], radius=40, fill=(10, 38, 40), outline=accent, width=4)
    d.rounded_rectangle([310, 420, 770, 488], radius=34, fill=(15, 23, 42), outline=accent, width=2)
    d.text((370, 438), "@codewithpiyush.ai", font=_f(30, True), fill=(255, 255, 255))
    b_txt = str(badge or "TECH & AI")[:22].upper()
    d.rounded_rectangle([118, 548, 118 + max(260, len(b_txt) * 20 + 48), 614], radius=16, fill=accent)
    d.text((144, 565), b_txt, font=_f(28, True), fill=(6, 24, 26))
    y = 665
    for ln in textwrap.wrap(str(title), width=18)[:3]:
        d.text((118, y), ln, font=_f(78, True), fill=(255, 255, 255))
        y += 96
    d.rounded_rectangle([118, 1160, 962, 1430], radius=26, fill=(4, 15, 17), outline=accent, width=3)
    d.text((160, 1205), str(metric or "LIVE DEMO")[:18], font=_f(78, True), fill=accent)
    d.text((160, 1320), "Watch till the end • Real Demo", font=_f(34, False), fill=(203, 213, 225))
    img.save(out_png, quality=95)


def render_studio_9tools_reel(reel_data: dict[str, Any], out_mp4: Path) -> Path | None:
    """Render any researched reel_data using the Interactive iPhone App Demo + Story Voice pipeline."""
    hf_cmd = _find_hyperframes_cmd()
    if not hf_cmd:
        return None

    script = reel_data.get("script") or reel_data
    scenes = list(script.get("scenes") or [])[:5]
    if not scenes:
        return None

    reel_id = int(reel_data.get("id") or 900)
    proj_dir = out_mp4.parent.parent / f"_hf_9tools_{reel_id}"
    if proj_dir.exists():
        shutil.rmtree(proj_dir, ignore_errors=True)

    subprocess.run([*hf_cmd, "init", str(proj_dir), "--skip-skills", "--skill=hyperframes"], check=True)
    comp_dir = proj_dir / "compositions"
    audio_dir = proj_dir / "assets" / "audio"
    img_dir = proj_dir / "assets" / "images"
    comp_dir.mkdir(parents=True, exist_ok=True)
    audio_dir.mkdir(parents=True, exist_ok=True)
    img_dir.mkdir(parents=True, exist_ok=True)

    # 1. Generate warm human storytelling voiceover (ElevenLabs primary -> Edge TTS fallback)
    import os
    import edge_tts
    import httpx

    el_key = os.getenv("ELEVENLABS_API_KEY", "").strip()
    el_voice = os.getenv("ELEVENLABS_VOICE_ID", "2qk7Tgw15D6YNXpGkjo5").strip()

    beats: list[dict[str, Any]] = []
    cursor = 0.18
    prepared_scenes: list[tuple[int, dict[str, Any], str, str, str]] = []
    for idx, sc in enumerate(scenes):
        spoken = str(sc.get("narration") or sc.get("voiceover") or sc.get("on_screen_text") or "").strip()
        if not spoken:
            continue
        words = spoken.split()
        if len(words) > 16:
            spoken = " ".join(words[:16]).rstrip(",;:") + "."
        tts_hi = _normalize_tts_hinglish(spoken, use_devanagari=True)
        tts_en = _normalize_tts_hinglish(spoken, use_devanagari=False)
        prepared_scenes.append((idx, sc, spoken, tts_hi, tts_en))

    for pos, (idx, sc, spoken, tts_hi, tts_en) in enumerate(prepared_scenes):
        mp3_p = audio_dir / f"vo_{idx}.mp3"
        prev_txt = prepared_scenes[pos - 1][3] if pos > 0 else ""
        next_txt = prepared_scenes[pos + 1][3] if pos + 1 < len(prepared_scenes) else ""

        ok_el = False
        if el_key:
            try:
                payload: dict[str, Any] = {
                    "text": tts_hi,
                    "model_id": "eleven_v4",
                    "voice_settings": {"stability": 0.28, "similarity_boost": 0.82, "style": 0.72, "use_speaker_boost": True, "speed": 1.07},
                }
                if prev_txt:
                    payload["previous_text"] = prev_txt
                if next_txt:
                    payload["next_text"] = next_txt
                resp = httpx.post(
                    f"https://api.elevenlabs.io/v1/text-to-speech/{el_voice}",
                    headers={"xi-api-key": el_key, "Content-Type": "application/json", "Accept": "audio/mpeg"},
                    json=payload,
                    timeout=30.0,
                )
                if resp.is_success and len(resp.content) > 1000:
                    mp3_p.write_bytes(resp.content)
                    ok_el = True
            except Exception:
                ok_el = False

        if not ok_el:
            for v_name, txt_v in (("hi-IN-MadhurNeural", tts_hi), ("en-IN-PrabhatNeural", tts_en), ("en-US-AndrewMultilingualNeural", tts_en)):
                try:
                    asyncio.run(edge_tts.Communicate(txt_v, v_name, rate="+10%").save(str(mp3_p)))
                    if mp3_p.exists() and mp3_p.stat().st_size > 1000:
                        break
                except Exception:
                    continue
        _master_human_voice(mp3_p)
        pr = subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(mp3_p)],
            capture_output=True, text=True, check=True,
        )
        dur = max(1.8, float(pr.stdout.strip()))
        beats.append({"idx": idx, "sc": sc, "spoken": spoken, "src": f"assets/audio/vo_{idx}.mp3", "start": round(cursor, 3), "dur": round(dur, 3)})
        cursor += dur + 0.14
        if cursor > 28.0:
            break

    if not beats:
        return None

    total_dur = round(cursor + 0.5, 2)
    sfx_map = _gen_earshot_sfx(audio_dir)

    bgm_tag = ""
    try:
        from src.agents.interview_reel_agent import ensure_sound_library
        bgm_src = ensure_sound_library()["tech_ambient_35s"][0]
        shutil.copy2(bgm_src, audio_dir / "bgm.wav")
        bgm_tag = f'<audio id="bgm-main" class="clip" src="assets/audio/bgm.wav" data-start="0" data-duration="{min(35.0, total_dur):.2f}" data-volume="0.18" data-track-index="4"></audio>'
    except Exception:
        pass

    title = str(script.get("title") or "Tech & AI Demo")
    # Generate real topic-specific photorealistic/3D visuals sequentially (avoids Pollinations concurrency limits)
    scene_imgs: dict[int, str] = {}
    try:
        from src.agents.media_generator import generate_ai_scene_image

        for bi_k, b_k in enumerate(beats):
            out_img = img_dir / f"scene_{bi_k}.png"
            prompt_k = _build_scene_image_prompt(b_k["sc"], title, bi_k)
            res_img = generate_ai_scene_image(prompt_k, out_img, seed=reel_id * 10 + bi_k + 1)
            if res_img and res_img.exists() and res_img.stat().st_size > 10_000:
                scene_imgs[bi_k] = f"assets/images/scene_{bi_k}.png"
    except Exception:
        pass

    host_tags: list[str] = []
    vo_tags: list[str] = []
    sfx_tags: list[str] = []
    cap_divs: list[str] = []
    sfx_cycle = ["whoosh", "pop", "click", "pop", "chime"]

    for bi, b in enumerate(beats):
        win_start = 0.0 if bi == 0 else b["start"]
        win_end = total_dur if (bi + 1 == len(beats)) else beats[bi + 1]["start"]
        win_dur = round(max(1.5, win_end - win_start), 2)
        comp_id = f"scene_{bi}"
        sc = b["sc"]
        img_src = scene_imgs.get(bi, "")

        if bi == 0:
            html_txt = _scene_html_story_phone(comp_id, sc, title, img_src=img_src)
        elif bi == len(beats) - 1:
            html_txt = _scene_html_cta(comp_id, sc, img_src=img_src)
        elif sc.get("code_lines"):
            html_txt = _scene_html_phone_code(comp_id, sc, title, img_src=img_src)
        else:
            html_txt = _scene_html_interactive_app(comp_id, sc, title, img_src=img_src)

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
        # Mid-scene UI tap/click SFX synced with iPhone tap cursor & code reveal
        if "click" in sfx_map and win_dur > 2.2:
            c_src, c_dur = sfx_map["click"]
            sfx_tags.append(
                f'<audio id="sfx-tap-{bi}" class="clip" src="{c_src}" data-start="{(win_start + 0.90):.2f}" '
                f'data-duration="{c_dur:.2f}" data-volume="0.72" data-track-index="5"></audio>'
            )

        toks = b["spoken"].split()
        for ci in range(0, len(toks), 4):
            ch = toks[ci : ci + 4]
            cs = b["start"] + b["dur"] * ci / max(1, len(toks))
            ce = b["start"] + b["dur"] * (ci + len(ch)) / max(1, len(toks))
            cdur = max(0.35, ce - cs)
            cap_divs.append(
                f'<div id="cap-{bi}-{ci}" class="clip cap-wrap" data-start="{cs:.2f}" data-duration="{cdur:.2f}">'
                f'<div class="cap-pill">{_esc(" ".join(ch))}</div></div>'
            )

    (comp_dir / "captions.html").write_text(
        f"""<template>
  <style>
    #root {{ width:1080px; height:1920px; position:relative; pointer-events:none; font-family:'Inter','Segoe UI',sans-serif; }}
    .cap-wrap {{ position:absolute; left:72px; right:72px; bottom:90px; display:flex; justify-content:center; text-align:center; }}
    .cap-pill {{ display:inline-block; padding:14px 28px; border-radius:16px; background:rgba(2,8,10,.88); border:2px solid rgba(250,204,21,.6); color:#fff; font-size:36px; font-weight:800; line-height:1.25; }}
  </style>
  <div id="root" data-composition-id="captions" data-start="0" data-duration="{total_dur:.2f}" data-width="1080" data-height="1920">
    {"".join(cap_divs)}
  </div>
  <script>
    const tl = gsap.timeline({{ paused: true }});
    window.__timelines["captions"] = tl; tl.seek(0);
  </script>
</template>""",
        encoding="utf-8",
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
      html, body {{ width:1080px; height:1920px; overflow:hidden; background:#02080a; }}
      #root {{ width:1080px; height:1920px; position:relative; }}
      .scene-host {{ position:absolute; inset:0; width:1080px; height:1920px; }}
    </style>
  </head>
  <body>
    <div id="root" data-composition-id="main" data-start="0" data-duration="{total_dur:.2f}" data-width="1080" data-height="1920">
      {"".join(host_tags)}
      <section id="host-caps" class="clip scene-host" data-composition-id="captions" data-composition-src="compositions/captions.html" data-start="0" data-duration="{total_dur:.2f}" data-track-index="1" data-track-kind="captions" style="z-index:20;"></section>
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

    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run([*hf_cmd, "render", str(proj_dir), "-o", str(out_mp4.resolve()), "--workers", "2"], check=True)
    try:
        s0 = scenes[0]
        _generate_topic_cover_png(
            out_mp4.with_suffix(".cover.png"),
            title=str(s0.get("on_screen_text") or title),
            badge=str(s0.get("card_badge") or s0.get("stage") or "TECH & AI"),
            metric=str(s0.get("card_metric") or "LIVE DEMO"),
            seed=reel_id,
        )
    except Exception:
        pass
    shutil.rmtree(proj_dir, ignore_errors=True)
    return out_mp4 if out_mp4.exists() else None
