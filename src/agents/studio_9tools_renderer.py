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
    """Build a realistic, relatable real-world photography prompt matching what the script is talking about."""
    spoken = str(sc.get("narration") or sc.get("spoken") or "").strip()
    vis = str(sc.get("visual") or sc.get("broll_query") or sc.get("on_screen_text") or title).strip()
    blob = f"{title} {vis} {spoken}".lower()

    if any(k in blob for k in ("shop", "store", "clinic", "business", "dukaan", "customer", "order", "invoice", "billing")):
        real_ctx = "real modern Indian retail shop owner at counter checking live web dashboard on laptop and smartphone, natural warm shop lighting"
    elif any(k in blob for k in ("instagram", "reel", "dm", "comment", "social", "follower")):
        real_ctx = "real creator hand holding iPhone showing Instagram app notifications and analytics at a clean wooden desk, realistic natural daylight"
    elif any(k in blob for k in ("browser", "chrome", "selenium", "scrape", "form", "website", "web app", "saas", "dashboard")):
        real_ctx = "real developer MacBook Pro on modern office desk displaying clean web application interface and automated browser tabs, realistic office lighting"
    elif sc.get("code_lines") or any(k in blob for k in ("python", "code", "api", "redis", "database", "server")):
        real_ctx = "real software engineer hands typing on mechanical keyboard in front of crisp monitor showing clean dark IDE code, realistic desk setup"
    else:
        real_ctx = "real tech founder working on modern laptop web application in bright realistic studio office"

    return f"{real_ctx}, {vis[:90]}, photorealistic real life photo, 35mm lens, shallow depth of field, no text, no watermark"


def _scene_html_dark_desk_showcase(comp_id: str, sc: dict[str, Any], title: str) -> str:
    """Real MacBook Pro Dark-Desk Photo + Live 3D WebGL & Multi-Layer Parallax Website inside its actual screen."""
    hook_txt = _esc(sc.get("on_screen_text") or "3D Parallax Website")[:44]
    brand_sub = _esc(sc.get("cta_subtext") or "Three.js + GSAP ScrollTrigger")[:44]
    metric = _esc(sc.get("card_metric") or "60 FPS 3D")[:14]
    return f"""<template>
  <style>
    #root {{
      width:1080px; height:1920px; background:#05070a; color:#ffffff;
      font-family:'Inter','Segoe UI',sans-serif; position:relative; overflow:hidden;
    }}
    .mac-bg {{ position:absolute; inset:0; width:1080px; height:1920px; object-fit:cover; }}
    .top-hook {{
      position:absolute; left:80px; right:80px; top:320px; text-align:center; z-index:5;
    }}
    .top-hook h1 {{
      font-size:60px; font-weight:900; line-height:1.1; letter-spacing:-0.02em; color:#ffffff;
      text-shadow:0 8px 30px rgba(0,0,0,.85);
    }}
    .top-hook .sub {{
      display:inline-block; margin-top:16px; padding:10px 24px; border-radius:999px;
      background:rgba(255,255,255,.1); border:1px solid rgba(255,255,255,.22);
      font-size:24px; font-weight:700; color:#bae6fd; backdrop-filter:blur(8px);
    }}
    .screen-slot {{
      position:absolute; left:156px; top:698px; width:768px; height:528px;
      border-radius:12px; overflow:hidden; background:#060913; z-index:4;
      box-shadow:inset 0 0 24px rgba(0,0,0,.85);
    }}
    .browser-bar {{
      height:32px; background:#141824; display:flex; align-items:center; justify-content:space-between;
      padding:0 14px; border-bottom:1px solid #23293a; position:relative; z-index:10;
    }}
    .b-dots {{ display:flex; gap:6px; }}
    .b-dots span {{ width:9px; height:9px; border-radius:50%; display:inline-block; }}
    .b-url {{
      background:#0b0e17; color:#94a3b8; font-family:'Consolas',monospace; font-size:11px;
      padding:3px 28px; border-radius:6px;
    }}
    .viewport {{ width:768px; height:496px; position:relative; overflow:hidden; }}
    .site-scroll {{ width:768px; position:absolute; top:0; left:0; }}
    .sec-hero {{
      height:496px; background:radial-gradient(circle at 70% 48%, #1e1b4b 0%, #070b14 75%);
      padding:24px 32px; position:relative; overflow:hidden; display:flex; align-items:center; justify-content:space-between;
    }}
    .nav-pill {{
      position:absolute; top:16px; left:50%; transform:translateX(-50%);
      display:flex; gap:18px; padding:7px 22px; border-radius:999px;
      background:rgba(255,255,255,.08); border:1px solid rgba(255,255,255,.16);
      font-size:10px; font-weight:700; letter-spacing:.12em; color:#e2e8f0;
    }}
    .sec-parallax {{
      height:496px; background:linear-gradient(180deg,#0f172a 0%,#1e1b4b 55%,#090d16 100%);
      position:relative; overflow:hidden; padding:30px 32px;
    }}
    .p-sun {{
      position:absolute; left:50%; top:110px; transform:translateX(-50%);
      width:180px; height:180px; border-radius:50%;
      background:radial-gradient(circle, #fde047 0%, #f97316 45%, rgba(249,115,22,0) 75%);
      filter:blur(2px);
    }}
    .bento-row {{
      position:relative; z-index:6; display:grid; grid-template-columns:repeat(3,1fr); gap:14px; margin-top:230px;
    }}
    .b-card {{
      background:rgba(15,23,42,.86); backdrop-filter:blur(10px);
      border:1px solid rgba(125,211,252,.35); border-radius:14px; padding:14px;
    }}
    .glass-sheen {{
      position:absolute; inset:0; pointer-events:none; z-index:20;
      background:linear-gradient(125deg, rgba(255,255,255,.07) 0%, rgba(255,255,255,0) 42%);
    }}
  </style>
  <div id="root" data-composition-id="{comp_id}" data-start="0" data-duration="10" data-width="1080" data-height="1920">
    <img class="mac-bg" src="assets/images/real_macbook_desk.jpg" />
    <div id="hk" class="top-hook">
      <h1>{hook_txt}</h1>
      <div class="sub">{brand_sub} · {metric}</div>
    </div>
    <div class="screen-slot">
      <div class="browser-bar">
        <div class="b-dots"><span style="background:#ef4444;"></span><span style="background:#f59e0b;"></span><span style="background:#22c55e;"></span></div>
        <div class="b-url">https://studio-3d.piyush.ai</div>
        <div style="font-size:10px;color:#38bdf8;font-weight:700;">● 60 FPS</div>
      </div>
      <div class="viewport">
        <div id="site-page" class="site-scroll">
          <div class="sec-hero">
            <div class="nav-pill"><span>HOME</span><span>PROJECTS</span><span>3D LAB</span><span>CONTACT</span></div>
            <div style="max-width:380px;z-index:2;margin-top:24px;">
              <div style="font-family:'Consolas',monospace;font-size:12px;color:#38bdf8;letter-spacing:.14em;">● WEBGL + GSAP PARALLAX</div>
              <div style="font-family:Georgia,serif;font-size:40px;line-height:1.08;color:#fff;margin-top:10px;">Building Worlds,<br/><span style="color:#bef264;">Crafting 3D.</span></div>
              <div style="display:inline-block;margin-top:18px;padding:9px 22px;border-radius:999px;background:#bef264;color:#070a08;font-size:13px;font-weight:900;">Explore Showcase →</div>
            </div>
            <canvas id="c3d-hero" width="310" height="310" style="z-index:2;margin-top:20px;"></canvas>
          </div>
          <div class="sec-parallax">
            <div id="psun" class="p-sun"></div>
            <svg id="pmtn" style="position:absolute;left:0;bottom:140px;width:768px;height:220px;z-index:2;" viewBox="0 0 768 220" preserveAspectRatio="none">
              <path d="M0 220 L140 80 L280 155 L420 55 L580 140 L768 70 L768 220 Z" fill="#090d16"/>
            </svg>
            <div style="position:relative;z-index:6;text-align:center;">
              <div style="font-family:Georgia,serif;font-size:34px;color:#fff;">Our Showcase, Your Adventure</div>
              <div style="font-size:13px;color:#cbd5e1;margin-top:6px;">Scroll-triggered depth layers &amp; real-time 3D components</div>
            </div>
            <div class="bento-row">
              <div class="b-card">
                <canvas id="c3d-cube" width="180" height="90"></canvas>
                <div style="font-size:13px;font-weight:800;margin-top:6px;">3D Mesh Spin</div>
              </div>
              <div class="b-card">
                <svg width="180" height="90" viewBox="0 0 180 90">
                  <path d="M10 72 Q 50 65, 85 40 T 170 14" fill="none" stroke="#bef264" stroke-width="4" stroke-linecap="round"/>
                  <circle cx="170" cy="14" r="5" fill="#38bdf8"/>
                </svg>
                <div style="font-size:13px;font-weight:800;margin-top:6px;">GSAP Scrub</div>
              </div>
              <div class="b-card">
                <div style="height:90px;display:flex;align-items:center;justify-content:center;">
                  <div style="width:96px;height:60px;border-radius:10px;background:linear-gradient(135deg,rgba(56,189,248,.45),rgba(190,242,100,.45));border:1.5px solid #7dd3fc;transform:perspective(300px) rotateY(-18deg) rotateX(10deg);"></div>
                </div>
                <div style="font-size:13px;font-weight:800;margin-top:6px;">Liquid Glass</div>
              </div>
            </div>
          </div>
        </div>
      </div>
      <div class="glass-sheen"></div>
    </div>
  </div>
  <script>
    function draw3D(ang) {{
      const c1 = document.getElementById("c3d-hero");
      if (c1) {{
        const ctx = c1.getContext("2d");
        ctx.clearRect(0, 0, 310, 310);
        const cx = 155, cy = 155, R = 88, r = 34;
        ctx.strokeStyle = "#38bdf8"; ctx.lineWidth = 1.4;
        for (let i = 0; i < 18; i++) {{
          const u = (i / 18) * Math.PI * 2;
          ctx.beginPath();
          for (let j = 0; j <= 24; j++) {{
            const v = (j / 24) * Math.PI * 2;
            const x = (R + r * Math.cos(v)) * Math.cos(u);
            const y = (R + r * Math.cos(v)) * Math.sin(u);
            const z = r * Math.sin(v);
            const xr = x * Math.cos(ang) - z * Math.sin(ang);
            const zr = x * Math.sin(ang) + z * Math.cos(ang);
            const yr = y * Math.cos(ang * 0.7) - zr * Math.sin(ang * 0.7);
            const px = cx + xr, py = cy + yr;
            if (j === 0) ctx.moveTo(px, py); else ctx.lineTo(px, py);
          }}
          ctx.stroke();
        }}
      }}
      const c2 = document.getElementById("c3d-cube");
      if (c2) {{
        const ctx = c2.getContext("2d");
        ctx.clearRect(0, 0, 180, 90);
        const pts = [[-1,-1,-1],[1,-1,-1],[1,1,-1],[-1,1,-1],[-1,-1,1],[1,-1,1],[1,1,1],[-1,1,1]].map(([x,y,z]) => {{
          const x1 = x * Math.cos(ang) - z * Math.sin(ang);
          const z1 = x * Math.sin(ang) + z * Math.cos(ang);
          const y1 = y * Math.cos(ang * 0.6) - z1 * Math.sin(ang * 0.6);
          return [90 + x1 * 28, 45 + y1 * 28];
        }});
        ctx.strokeStyle = "#bef264"; ctx.lineWidth = 2;
        [[0,1],[1,2],[2,3],[3,0],[4,5],[5,6],[6,7],[7,4],[0,4],[1,5],[2,6],[3,7]].forEach(([a,b]) => {{
          ctx.beginPath(); ctx.moveTo(pts[a][0], pts[a][1]); ctx.lineTo(pts[b][0], pts[b][1]); ctx.stroke();
        }});
      }}
    }}
    const animState = {{ a: 0 }};
    draw3D(0);
    const tl = gsap.timeline({{ paused: true }});
    tl.from("#hk", {{ y: 18, opacity: 0, duration: 0.45 }}, 0.02);
    tl.to(animState, {{ a: Math.PI * 2.5, duration: 5.0, ease: "none", onUpdate: () => draw3D(animState.a) }}, 0);
    tl.to("#site-page", {{ y: -496, duration: 3.8, ease: "power1.inOut" }}, 0.6);
    tl.to("#psun", {{ y: -45, duration: 3.8, ease: "none" }}, 0.6);
    tl.to("#pmtn", {{ y: 35, duration: 3.8, ease: "none" }}, 0.6);
    window.__timelines["{comp_id}"] = tl; tl.seek(0);
  </script>
</template>"""


def _scene_html_gsap_3d_bento(comp_id: str, sc: dict[str, Any], title: str) -> str:
    """Trending Instagram 3D GSAP Motion Scene: Kinetic 3D Split-Text + Exploding 3D Bento Layers."""
    heading = _esc(sc.get("on_screen_text") or title)[:36]
    metric = _esc(sc.get("card_metric") or "60 FPS 3D")[:14]
    sub = _esc(sc.get("cta_subtext") or "GSAP 3D Perspective + Layer Depth")[:46]
    words_html = "".join(
        f'<span class="k-word" style="display:inline-block;margin:0 10px;">{_esc(w)}</span>'
        for w in heading.split()
    )
    return f"""<template>
  <style>
    #root {{
      width:1080px; height:1920px; background:radial-gradient(circle at 50% 25%, #162436 0%, #070b12 60%, #030508 100%);
      color:#f8fafc; font-family:'Inter','Segoe UI',sans-serif; padding:110px 64px; position:relative; overflow:hidden;
    }}
    .top-hl {{ text-align:center; font-size:66px; font-weight:900; line-height:1.12; margin-bottom:18px; perspective:900px; }}
    .sub-m {{ text-align:center; font-family:'Consolas',monospace; font-size:24px; color:#38bdf8; margin-bottom:58px; }}
    .stage-3d {{
      width:920px; height:860px; margin:0 auto; perspective:1400px; display:flex; align-items:center; justify-content:center;
    }}
    .card-stack {{
      width:820px; height:640px; position:relative; transform-style:preserve-3d;
    }}
    .layer-base {{
      position:absolute; inset:0; border-radius:36px; background:rgba(15,23,42,.92);
      border:2px solid rgba(56,189,248,.45); box-shadow:0 40px 90px rgba(0,0,0,.75);
      padding:36px; transform:translateZ(0px);
    }}
    .layer-mid {{
      position:absolute; left:48px; right:48px; top:140px; height:270px; border-radius:28px;
      background:linear-gradient(135deg, rgba(30,58,138,.85), rgba(15,118,110,.85));
      backdrop-filter:blur(14px); border:2px solid rgba(190,242,100,.65);
      box-shadow:0 30px 60px rgba(0,0,0,.6); padding:32px; transform:translateZ(75px);
    }}
    .layer-top {{
      position:absolute; right:36px; bottom:54px; padding:22px 38px; border-radius:22px;
      background:#bef264; color:#070a08; font-size:34px; font-weight:900;
      box-shadow:0 24px 50px rgba(190,242,100,.4); transform:translateZ(150px);
    }}
    .grid-3 {{ display:grid; grid-template-columns:repeat(3,1fr); gap:16px; margin-top:24px; }}
    .bento-tile {{ background:#090f1d; border:1px solid #334155; border-radius:18px; padding:18px; text-align:center; }}
  </style>
  <div id="root" data-composition-id="{comp_id}" data-start="0" data-duration="10" data-width="1080" data-height="1920">
    <div class="top-hl">{words_html}</div>
    <div class="sub-m">● {sub}</div>
    <div class="stage-3d">
      <div id="stack" class="card-stack">
        <div class="layer-base">
          <div style="display:flex;justify-content:space-between;font-family:'Consolas',monospace;font-size:20px;color:#7dd3fc;">
            <span>GSAP 3.15 // PRESERVE-3D</span><span>Z-DEPTH: 150px</span>
          </div>
          <div class="grid-3" style="margin-top:360px;">
            <div class="bento-tile"><div style="font-size:18px;color:#94a3b8;">EASE</div><div style="font-size:24px;font-weight:900;">power3.out</div></div>
            <div class="bento-tile"><div style="font-size:18px;color:#94a3b8;">SCRUB</div><div style="font-size:24px;font-weight:900;color:#bef264;">TRUE</div></div>
            <div class="bento-tile"><div style="font-size:18px;color:#94a3b8;">FPS</div><div style="font-size:24px;font-weight:900;">60 FPS</div></div>
          </div>
        </div>
        <div id="lmid" class="layer-mid">
          <div style="font-family:'Consolas',monospace;font-size:20px;color:#bef264;">LIQUID GLASS LAYER · Z+75</div>
          <div style="font-size:40px;font-weight:900;color:#fff;margin-top:16px;">Interactive 3D Bento Stack</div>
          <div style="font-size:24px;color:#cbd5e1;margin-top:12px;">Real CSS Perspective + GSAP Timeline</div>
        </div>
        <div id="ltop" class="layer-top">⚡ {metric}</div>
      </div>
    </div>
  </div>
  <script>
    const tl = gsap.timeline({{ paused: true }});
    tl.from(".k-word", {{ rotationX: -85, y: 30, opacity: 0, stagger: 0.08, duration: 0.45, ease: "back.out(1.6)" }}, 0.02);
    tl.fromTo("#stack", {{ rotationX: 28, rotationY: -24, scale: 0.88 }}, {{ rotationX: 12, rotationY: 16, scale: 1.0, duration: 3.4, ease: "power2.inOut" }}, 0.1);
    tl.from("#lmid", {{ y: 40, opacity: 0, duration: 0.5, ease: "power3.out" }}, 0.25);
    tl.from("#ltop", {{ scale: 0.7, opacity: 0, duration: 0.45, ease: "back.out(1.8)" }}, 0.55);
    window.__timelines["{comp_id}"] = tl; tl.seek(0);
  </script>
</template>"""


def _scene_html_repo_runner(comp_id: str, sc: dict[str, Any], title: str, bi: int) -> str:
    """Bespoke GitHub / Repo / Engine runner UI (matches reference video's lime/obsidian REPO card)."""
    heading = _esc(sc.get("on_screen_text") or title)[:44]
    repo_lbl = _esc(sc.get("card_badge") or f"REPO 0{bi} // LIVE ENGINE")[:28]
    repo_url = _esc(sc.get("repo_url") or f"https://github.com/piyush-ai/{title.lower().replace(' ', '-')[:22]}")
    metric = _esc(sc.get("card_metric") or "100%")[:14]
    sub = _esc(sc.get("cta_subtext") or "Open-Source Production Engine")[:46]
    return f"""<template>
  <style>
    #root {{
      width:1080px; height:1920px; background:radial-gradient(circle at 50% 12%, #13210d 0%, #070a08 55%, #040605 100%);
      color:#f8fafc; font-family:'Inter','Segoe UI',sans-serif; padding:110px 64px; position:relative; overflow:hidden;
    }}
    .top-hl {{ text-align:center; font-size:66px; font-weight:900; letter-spacing:-0.02em; line-height:1.1; margin-bottom:18px; }}
    .top-hl .lime {{ color:#bef264; text-shadow:0 0 28px rgba(190,242,100,.45); }}
    .sub-m {{ text-align:center; font-family:'Consolas',monospace; font-size:24px; color:#94a3b8; margin-bottom:46px; }}
    .repo-bar {{
      background:rgba(15,22,16,.92); border:2px solid rgba(190,242,100,.45); border-radius:26px;
      padding:24px 28px; display:flex; align-items:center; justify-content:space-between; gap:20px; margin-bottom:28px;
      box-shadow:0 20px 50px rgba(0,0,0,.6);
    }}
    .url-box {{
      flex:1; background:#050806; border:1px solid #273528; border-radius:16px; padding:18px 22px;
      font-family:'Consolas',monospace; font-size:24px; color:#e2e8f0; white-space:nowrap; overflow:hidden;
    }}
    .run-btn {{
      background:#bef264; color:#070a08; font-size:24px; font-weight:900; padding:18px 34px; border-radius:16px;
      box-shadow:0 0 24px rgba(190,242,100,.4);
    }}
    .panel {{
      background:rgba(14,19,15,.94); border:2px solid #233024; border-radius:30px; padding:34px;
      box-shadow:0 30px 70px rgba(0,0,0,.7);
    }}
    .stat-grid {{ display:grid; grid-template-columns:repeat(3,1fr); gap:18px; margin:28px 0 34px; }}
    .stat-box {{
      background:#090d0a; border:2px solid #2a3a2b; border-radius:20px; padding:22px;
    }}
    .stat-lbl {{ font-family:'Consolas',monospace; font-size:17px; color:#94a3b8; margin-bottom:8px; }}
    .stat-val {{ font-size:38px; font-weight:900; color:#ffffff; }}
    .prog-track {{ width:100%; height:14px; background:#141d15; border-radius:999px; overflow:hidden; margin-top:16px; }}
    .prog-fill {{ width:0%; height:100%; background:#bef264; border-radius:999px; box-shadow:0 0 16px #bef264; }}
    .laser {{ position:absolute; left:0; right:0; bottom:180px; height:2px; background:linear-gradient(90deg,transparent,#bef264,transparent); opacity:.7; }}
  </style>
  <div id="root" data-composition-id="{comp_id}" data-start="0" data-duration="10" data-width="1080" data-height="1920">
    <div class="top-hl"><span class="lime">{heading}</span></div>
    <div class="sub-m">{sub}</div>
    <div id="rbar" class="repo-bar">
      <div style="font-family:'Consolas',monospace;font-size:20px;color:#bef264;font-weight:700;">{repo_lbl}</div>
    </div>
    <div id="rurl" class="repo-bar" style="padding:18px 22px;">
      <div class="url-box">{repo_url}</div>
      <div id="runb" class="run-btn">RUN</div>
    </div>
    <div id="rpan" class="panel">
      <div style="display:flex;justify-content:space-between;align-items:center;">
        <span style="font-family:'Consolas',monospace;font-size:22px;color:#cbd5e1;">GITHUB REPO // ACTIVE</span>
        <span style="padding:8px 20px;border-radius:999px;background:#bef264;color:#070a08;font-size:20px;font-weight:900;">OPEN SOURCE</span>
      </div>
      <div class="stat-grid">
        <div class="stat-box"><div class="stat-lbl">MODE</div><div class="stat-val" style="color:#bef264;">AUTO</div></div>
        <div class="stat-box"><div class="stat-lbl">RESULT</div><div class="stat-val">{metric}</div></div>
        <div class="stat-box"><div class="stat-lbl">COST</div><div class="stat-val">FREE</div></div>
      </div>
      <div style="display:flex;justify-content:space-between;font-family:'Consolas',monospace;font-size:20px;color:#cbd5e1;">
        <span>EXECUTING PIPELINE</span><span style="color:#bef264;">100%</span>
      </div>
      <div class="prog-track"><div id="pfill" class="prog-fill"></div></div>
    </div>
    <div class="laser"></div>
  </div>
  <script>
    const tl = gsap.timeline({{ paused: true }});
    tl.from("#rbar, #rurl", {{ y: 24, opacity: 0, stagger: 0.12, duration: 0.4 }}, 0.05);
    tl.to("#runb", {{ scale: 0.92, duration: 0.18, yoyo: true, repeat: 1 }}, 0.45);
    tl.from("#rpan", {{ y: 30, opacity: 0, duration: 0.45 }}, 0.35);
    tl.to("#pfill", {{ width: "100%", duration: 1.8, ease: "power2.out" }}, 0.65);
    window.__timelines["{comp_id}"] = tl; tl.seek(0);
  </script>
</template>"""


def _scene_html_waveform(comp_id: str, sc: dict[str, Any], title: str) -> str:
    """Bespoke Audio / Voice Waveform Visualizer (matches reference video's LISTENING card)."""
    heading = _esc(sc.get("on_screen_text") or title)[:44]
    badge = _esc(sc.get("card_badge") or "VOICE & AUDIO ENGINE")[:28]
    sub = _esc(sc.get("cta_subtext") or "Real-time studio vocal & SFX sync")[:46]
    bars = "".join(
        f'<div class="wbar" style="height:{38 + ((i * 37) % 130)}px;background:{"#bef264" if i < 14 else "#2d3a2e"};"></div>'
        for i in range(30)
    )
    return f"""<template>
  <style>
    #root {{
      width:1080px; height:1920px; background:radial-gradient(circle at 50% 12%, #13210d 0%, #070a08 55%, #040605 100%);
      color:#f8fafc; font-family:'Inter','Segoe UI',sans-serif; padding:140px 64px; position:relative; overflow:hidden;
    }}
    .top-hl {{ text-align:center; font-size:66px; font-weight:900; line-height:1.1; margin-bottom:20px; }}
    .top-hl .lime {{ color:#bef264; text-shadow:0 0 28px rgba(190,242,100,.45); }}
    .sub-m {{ text-align:center; font-family:'Consolas',monospace; font-size:24px; color:#94a3b8; margin-bottom:64px; }}
    .wave-card {{
      background:rgba(14,19,15,.94); border:2px solid #263528; border-radius:32px; padding:42px;
      box-shadow:0 34px 80px rgba(0,0,0,.75);
    }}
    .wave-row {{
      display:flex; align-items:center; justify-content:space-between; gap:10px;
      height:210px; background:#060907; border-radius:22px; padding:24px 28px; margin-top:34px;
    }}
    .wbar {{ width:12px; border-radius:999px; }}
  </style>
  <div id="root" data-composition-id="{comp_id}" data-start="0" data-duration="10" data-width="1080" data-height="1920">
    <div class="top-hl"><span class="lime">{heading}</span></div>
    <div class="sub-m">{sub}</div>
    <div id="wc" class="wave-card">
      <div style="display:flex;justify-content:space-between;align-items:center;">
        <span style="font-family:'Consolas',monospace;font-size:22px;color:#bef264;">● {badge}</span>
        <span style="padding:8px 22px;border-radius:999px;border:2px solid #bef264;color:#bef264;font-size:20px;font-weight:800;">LISTENING</span>
      </div>
      <div class="wave-row">{bars}</div>
    </div>
  </div>
  <script>
    const tl = gsap.timeline({{ paused: true }});
    tl.from("#wc", {{ scale: 0.94, opacity: 0, duration: 0.45 }}, 0.05);
    tl.to(".wbar", {{ scaleY: 1.35, stagger: {{ each: 0.04, repeat: 3, yoyo: true }}, duration: 0.28, ease: "sine.inOut" }}, 0.2);
    window.__timelines["{comp_id}"] = tl; tl.seek(0);
  </script>
</template>"""


def _scene_html_status_diagnostic(comp_id: str, sc: dict[str, Any], title: str) -> str:
    """Bespoke Red Diagnostic / Failure Card (matches reference video's RESTRICTED / ❌ rows)."""
    heading = _esc(sc.get("on_screen_text") or title)[:44]
    badge = _esc(sc.get("card_badge") or "SYSTEM.STATUS // DEFAULT")[:28]
    metric = _esc(sc.get("card_metric") or "RESTRICTED")[:16]
    before_txt = _esc(sc.get("before_text") or "Manual workflow fails on UI change")[:38]
    sub = _esc(sc.get("cta_subtext") or "90% setups yahin ruk jaate hain")[:46]
    return f"""<template>
  <style>
    #root {{
      width:1080px; height:1920px; background:radial-gradient(circle at 50% 14%, #240d10 0%, #080708 55%, #040405 100%);
      color:#f8fafc; font-family:'Inter','Segoe UI',sans-serif; padding:120px 64px; position:relative; overflow:hidden;
    }}
    .top-hl {{ text-align:center; font-size:64px; font-weight:900; line-height:1.12; margin-bottom:20px; color:#f87171; text-shadow:0 0 28px rgba(248,113,113,.4); }}
    .sub-m {{ text-align:center; font-family:'Consolas',monospace; font-size:24px; color:#94a3b8; margin-bottom:54px; }}
    .diag-card {{
      background:rgba(18,13,14,.94); border:2px solid rgba(248,113,113,.55); border-radius:30px; padding:38px;
      box-shadow:0 34px 80px rgba(0,0,0,.75);
    }}
    .err-row {{
      background:rgba(45,18,20,.65); border:2px solid rgba(248,113,113,.45); border-radius:20px;
      padding:24px 28px; margin-top:20px; font-size:28px; font-weight:800; color:#fca5a5;
      display:flex; align-items:center; gap:18px;
    }}
  </style>
  <div id="root" data-composition-id="{comp_id}" data-start="0" data-duration="10" data-width="1080" data-height="1920">
    <div class="top-hl">{heading}</div>
    <div class="sub-m">{sub}</div>
    <div id="dc" class="diag-card">
      <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:26px;">
        <span style="font-family:'Consolas',monospace;font-size:22px;color:#e2e8f0;">● {badge}</span>
        <span style="padding:8px 22px;border-radius:999px;background:#ef4444;color:#fff;font-size:20px;font-weight:900;">{metric}</span>
      </div>
      <div id="r1" class="err-row"><span>❌</span><span>{before_txt}</span></div>
      <div id="r2" class="err-row"><span>❌</span><span>{sub}</span></div>
      <div id="r3" class="err-row"><span>❌</span><span>Zero auto-recovery</span></div>
    </div>
  </div>
  <script>
    const tl = gsap.timeline({{ paused: true }});
    tl.from("#dc", {{ scale: 0.94, opacity: 0, duration: 0.4 }}, 0.05);
    tl.from("#r1, #r2, #r3", {{ x: -24, opacity: 0, stagger: 0.24, duration: 0.35 }}, 0.25);
    window.__timelines["{comp_id}"] = tl; tl.seek(0);
  </script>
</template>"""


def _scene_html_story_phone(comp_id: str, sc: dict[str, Any], title: str, img_src: str = "") -> str:
    badge = _esc((sc.get("card_badge") or sc.get("stage") or "REAL PROBLEM").upper()[:20])
    heading = _esc(sc.get("on_screen_text") or title)[:48]
    metric = _esc(sc.get("card_metric") or "00:03")[:14]
    sub = _esc(sc.get("cta_subtext") or "Dekho kya ho raha hai")[:46]
    return f"""<template>
  <style>
    {_BASE_PHONE_CSS}
    .hero-stage {{
      width:952px; height:860px; margin:20px auto 0; border-radius:36px; overflow:hidden;
      position:relative; border:3px solid rgba(250,204,21,.5);
      box-shadow:0 36px 90px rgba(0,0,0,.75); background:#041214;
    }}
    .hero-img {{ width:100%; height:100%; object-fit:cover; display:block; }}
    .hero-grad {{ position:absolute; inset:0; background:linear-gradient(180deg, rgba(2,8,10,.08) 40%, rgba(2,8,10,.92) 100%); }}
    .float-alert {{
      position:absolute; left:36px; right:36px; bottom:34px;
      background:rgba(127,29,29,.88); backdrop-filter:blur(12px);
      border:2px solid #f87171; border-radius:24px; padding:24px 30px;
      display:flex; justify-content:space-between; align-items:center;
    }}
  </style>
  <div id="root" data-composition-id="{comp_id}" data-start="0" data-duration="10" data-width="1080" data-height="1920">
    <div class="hud-row">
      <div class="hud-pill"><span class="hud-lbl">STATUS</span><span>{badge}</span></div>
      <div class="hud-pill"><span class="hud-lbl">IMPACT</span><span>{metric}</span></div>
    </div>
    <div class="headline">{heading}</div>
    <div class="sub-cap"><span class="u">{sub}</span></div>
    <div id="ph1" class="hero-stage">
      {f'<img id="vis-img" class="hero-img" src="{img_src}" />' if img_src else ''}
      <div class="hero-grad"></div>
      <div id="step-2" class="float-alert">
        <div>
          <div style="font-size:20px;font-weight:800;color:#fecaca;letter-spacing:.08em;">BOTTLENECK DETECTED</div>
          <div style="font-size:38px;font-weight:900;color:#ffffff;margin-top:4px;">{metric}</div>
        </div>
        <div style="padding:12px 24px;border-radius:16px;background:#ef4444;color:#fff;font-size:24px;font-weight:900;">ALERT</div>
      </div>
    </div>
  </div>
  <script>
    const tl = gsap.timeline({{ paused: true }});
    tl.from("#ph1", {{ y: 60, scale: 0.94, opacity: 0, duration: 0.55, ease: "power3.out" }}, 0.02);
    {f'tl.fromTo("#vis-img", {{ scale: 1.0 }}, {{ scale: 1.12, duration: 4.5, ease: "none" }}, 0);' if img_src else ''}
    tl.from("#step-2", {{ y: 34, opacity: 0, duration: 0.45, ease: "back.out(1.4)" }}, 0.45);
    window.__timelines["{comp_id}"] = tl; tl.seek(0);
  </script>
</template>"""


def _scene_html_interactive_app(comp_id: str, sc: dict[str, Any], title: str, img_src: str = "") -> str:
    heading = _esc(sc.get("on_screen_text") or sc.get("card_title") or title)[:48]
    before_txt = _esc(sc.get("before_text") or "Old Manual Flow")[:32]
    after_txt = _esc(sc.get("after_text") or "Automated Fix")[:32]
    metric = _esc(sc.get("card_metric") or "100%")[:14]
    sub = _esc(sc.get("cta_subtext") or "Dekho asli farq")[:46]
    return f"""<template>
  <style>
    {_BASE_PHONE_CSS}
    .vis-hero {{
      width:952px; height:580px; margin:10px auto 28px; border-radius:32px; overflow:hidden;
      border:3px solid rgba(56,189,248,.45); box-shadow:0 30px 70px rgba(0,0,0,.65); position:relative;
    }}
    .opt-card {{
      width:952px; margin:0 auto 20px; background:rgba(15,23,42,.88); border:2px solid #334155;
      border-radius:24px; padding:28px 34px; display:flex; justify-content:space-between; align-items:center;
      font-size:30px; font-weight:800; color:#f8fafc; box-shadow:0 16px 36px rgba(0,0,0,.45);
    }}
    .opt-card.active {{ border-color:#10b981; background:rgba(6,78,59,.78); }}
    .cta-app {{
      width:952px; margin:16px auto 0; padding:26px; border-radius:24px;
      background:linear-gradient(90deg,#06b6d4,#10b981); color:#021614; text-align:center;
      font-size:32px; font-weight:900; box-shadow:0 20px 44px rgba(16,185,129,.35);
    }}
  </style>
  <div id="root" data-composition-id="{comp_id}" data-start="0" data-duration="10" data-width="1080" data-height="1920">
    <div class="hud-row">
      <div class="hud-pill"><span class="hud-lbl">STEP</span><span>LIVE DEMO</span></div>
      <div class="hud-pill"><span class="hud-lbl">RESULT</span><span>{metric}</span></div>
    </div>
    <div class="headline">{heading}</div>
    <div class="sub-cap"><span class="u">{sub}</span></div>
    <div id="flow-card" style="width:952px;margin:20px auto 30px;background:rgba(10,16,12,.94);border:2px solid rgba(190,242,100,.45);border-radius:30px;padding:38px;box-shadow:0 30px 70px rgba(0,0,0,.7);">
      <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:28px;">
        <span style="font-family:'Consolas',monospace;font-size:21px;color:#bef264;">● LIVE ARCHITECTURE // AUTO-FLOW</span>
        <span style="padding:8px 20px;border-radius:999px;background:#bef264;color:#070a08;font-size:19px;font-weight:900;">ACTIVE</span>
      </div>
      <div style="display:flex;align-items:center;justify-content:space-between;gap:18px;">
        <div style="flex:1;background:#0f172a;border:2px solid #334155;border-radius:22px;padding:26px 20px;text-align:center;">
          <div style="font-size:44px;margin-bottom:10px;">📥</div>
          <div style="font-size:22px;font-weight:900;color:#e2e8f0;">RAW INPUT</div>
          <div style="font-size:16px;color:#94a3b8;margin-top:6px;">Trigger / Query</div>
        </div>
        <div style="font-size:38px;color:#bef264;font-weight:900;">➔</div>
        <div style="flex:1;background:rgba(6,78,59,.55);border:2px solid #34d399;border-radius:22px;padding:26px 20px;text-align:center;">
          <div style="font-size:44px;margin-bottom:10px;">⚡</div>
          <div style="font-size:22px;font-weight:900;color:#bef264;">AI ENGINE</div>
          <div style="font-size:16px;color:#a7f3d0;margin-top:6px;">Parse &amp; Verify</div>
        </div>
        <div style="font-size:38px;color:#bef264;font-weight:900;">➔</div>
        <div style="flex:1;background:#0f172a;border:2px solid #38bdf8;border-radius:22px;padding:26px 20px;text-align:center;">
          <div style="font-size:44px;margin-bottom:10px;">🚀</div>
          <div style="font-size:22px;font-weight:900;color:#7dd3fc;">OUTPUT</div>
          <div style="font-size:16px;color:#bae6fd;margin-top:6px;">{metric}</div>
        </div>
      </div>
    </div>
    <div id="o1" class="opt-card"><span>❌ {before_txt}</span><span style="color:#f87171;">FAIL</span></div>
    <div id="o2" class="opt-card active"><span>⚡ {after_txt}</span><span style="color:#34d399;">READY ✓</span></div>
    <div id="btn-app" class="cta-app">🚀 {metric} — Live Production Result</div>
  </div>
  <script>
    const tl = gsap.timeline({{ paused: true }});
    tl.from("#flow-card", {{ y: 24, opacity: 0, duration: 0.45 }}, 0.04);
    tl.from("#o1", {{ x: -40, opacity: 0, duration: 0.45 }}, 0.2);
    tl.from("#o2", {{ x: 40, opacity: 0, duration: 0.45 }}, 0.5);
    tl.from("#btn-app", {{ y: 26, scale: 0.94, opacity: 0, duration: 0.45, ease: "back.out(1.5)" }}, 0.85);
    window.__timelines["{comp_id}"] = tl; tl.seek(0);
  </script>
</template>"""


def _scene_html_phone_code(comp_id: str, sc: dict[str, Any], title: str, img_src: str = "") -> str:
    heading = _esc(sc.get("on_screen_text") or sc.get("card_title") or title)[:48]
    metric = _esc(sc.get("card_metric") or "14 ms")[:14]
    sub = _esc(sc.get("cta_subtext") or "Exact Production Code")[:46]
    code_lines = sc.get("code_lines") or [
        "const ctrl = new AbortController();",
        "fetch(url, { signal: ctrl.signal });",
        "return () => ctrl.abort();",
    ]
    code_html = "\n".join(f"<div style='margin-bottom:14px;'>{_esc(str(ln)[:44])}</div>" for ln in code_lines[:5])
    return f"""<template>
  <style>
    {_BASE_PHONE_CSS}
    .mac-term {{
      width:952px; margin:8px auto 26px; background:rgba(2,6,23,.94); color:#e2e8f0;
      border-radius:28px; border:2px solid #334155; box-shadow:0 34px 80px rgba(0,0,0,.75);
      overflow:hidden;
    }}
    .mac-bar {{
      height:54px; background:#0f172a; padding:0 24px; display:flex; align-items:center; justify-content:space-between;
      border-bottom:1px solid #1e293b;
    }}
    .mac-dots {{ display:flex; gap:10px; }}
    .mac-dots span {{ width:15px; height:15px; border-radius:50%; display:inline-block; }}
    .code-body {{
      padding:28px 34px; font-family:'Consolas','Courier New',monospace; font-size:28px; line-height:1.5; color:#7dd3fc;
    }}
    .vis-obj {{
      width:952px; height:520px; margin:0 auto; border-radius:30px; overflow:hidden;
      border:3px solid rgba(52,211,153,.55); box-shadow:0 28px 70px rgba(0,0,0,.65);
    }}
  </style>
  <div id="root" data-composition-id="{comp_id}" data-start="0" data-duration="10" data-width="1080" data-height="1920">
    <div class="hud-row">
      <div class="hud-pill"><span class="hud-lbl">FIX</span><span>VERIFIED ✓</span></div>
      <div class="hud-pill"><span class="hud-lbl">SPEED</span><span>{metric}</span></div>
    </div>
    <div class="headline">{heading}</div>
    <div class="sub-cap"><span class="u">{sub}</span></div>
    <div class="mac-term">
      <div class="mac-bar">
        <div class="mac-dots"><span style="background:#ef4444;"></span><span style="background:#f59e0b;"></span><span style="background:#22c55e;"></span></div>
        <div style="font-size:18px;font-weight:800;color:#34d399;">✓ Build Passed · {metric}</div>
      </div>
      <div id="cbox" class="code-body">{code_html}</div>
    </div>
    <div id="exec-card" style="width:952px;margin:26px auto 0;background:rgba(10,18,14,.94);border:2px solid #34d399;border-radius:26px;padding:30px 34px;display:flex;justify-content:space-between;align-items:center;">
      <div>
        <div style="font-family:'Consolas',monospace;font-size:20px;color:#34d399;">● TERMINAL OUTPUT</div>
        <div style="font-size:30px;font-weight:900;color:#ffffff;margin-top:8px;">STATUS: 200 OK · EXECUTED</div>
      </div>
      <div style="padding:14px 28px;border-radius:16px;background:#34d399;color:#021614;font-size:26px;font-weight:900;">{metric}</div>
    </div>
  </div>
  <script>
    const tl = gsap.timeline({{ paused: true }});
    tl.from("#cbox > div", {{ x: -20, opacity: 0, stagger: 0.22, duration: 0.35, ease: "power2.out" }}, 0.05);
    tl.from("#exec-card", {{ y: 24, opacity: 0, duration: 0.45 }}, 0.7);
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
    """Generate a high-impact 1080x1920 cover using the branded Piyush Srivastava studio desk template."""
    import textwrap
    from PIL import Image, ImageDraw, ImageFont

    def _f(sz: int, bold: bool = False):
        paths = (
            [
                "C:/Windows/Fonts/arialbi.ttf",
                "C:/Windows/Fonts/arialbd.ttf",
                "/usr/share/fonts/truetype/dejavu/DejaVuSans-BoldOblique.ttf",
                "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
            ]
            if bold
            else [
                "C:/Windows/Fonts/segoeui.ttf",
                "C:/Windows/Fonts/arial.ttf",
                "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
            ]
        )
        for p in paths:
            if Path(p).exists():
                return ImageFont.truetype(p, sz)
        return ImageFont.load_default()

    base_p = Path("assets/mockups/cover_master_base.png")
    if base_p.exists():
        img = Image.open(base_p).convert("RGB")
        d = ImageDraw.Draw(img)
        words = [w for w in str(title or "AI & Tech Demo").strip().split() if w]
        if len(words) >= 2:
            mid = max(1, len(words) // 2)
            line1 = " ".join(words[:mid])
            line2 = " ".join(words[mid:])
        else:
            line1 = words[0] if words else "AI System"
            line2 = str(badge or "Live Demo").title()

        def _fit_font(txt: str, start_sz: int, max_w: int = 800):
            sz = start_sz
            while sz > 44:
                fnt = _f(sz, True)
                bb = d.textbbox((0, 0), txt, font=fnt)
                if (bb[2] - bb[0]) <= max_w:
                    return fnt, (bb[2] - bb[0]), (bb[3] - bb[1])
                sz -= 6
            fnt = _f(44, True)
            bb = d.textbbox((0, 0), txt, font=fnt)
            return fnt, (bb[2] - bb[0]), (bb[3] - bb[1])

        f1, w1, h1 = _fit_font(line1, 102)
        f2, w2, h2 = _fit_font(line2, 110)
        d.text(((1080 - w1) // 2, 300), line1, font=f1, fill=(255, 255, 255))
        y2 = 300 + h1 + 26
        d.text(((1080 - w2) // 2, y2), line2, font=f2, fill=(28, 176, 246))
        # Subtle cyan swoosh underline under line 2
        arc_y = y2 + h2 + 22
        d.arc([240, arc_y, 840, arc_y + 38], start=185, end=355, fill=(28, 176, 246), width=6)

        sub_txt = f"|  {str(badge or 'AI Builder')[:20].title()}  |  {str(metric or 'Live Demo')[:20].title()}  |"
        fs, ws, _ = _fit_font(sub_txt, 34, max_w=820)
        d.text(((1080 - ws) // 2, arc_y + 42), sub_txt, font=fs, fill=(226, 232, 240))
        img.save(out_png, quality=95)
        return

    palettes = [(250, 204, 21), (56, 189, 248), (52, 211, 153), (129, 140, 248)]
    accent = palettes[seed % len(palettes)]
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
                    "voice_settings": {"stability": 0.35, "similarity_boost": 0.85, "style": 0.45, "use_speaker_boost": True, "speed": 1.00},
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
    scene_imgs: dict[int, str] = {}
    mac_src = Path("assets/mockups/real_macbook_desk.jpg")
    if mac_src.exists():
        shutil.copy2(mac_src, img_dir / "real_macbook_desk.jpg")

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
        blob = f"{sc.get('stage','')} {sc.get('narration','')} {sc.get('on_screen_text','')} {title}".lower()

        if bi == len(beats) - 1:
            html_txt = _scene_html_cta(comp_id, sc, img_src=img_src)
        elif any(k in blob for k in ("website", "brand", "showcase", "ecommerce", "luxury", "saree", "storefront", "portfolio")):
            html_txt = _scene_html_dark_desk_showcase(comp_id, sc, title)
        elif sc.get("code_lines"):
            html_txt = _scene_html_phone_code(comp_id, sc, title, img_src=img_src)
        elif any(k in blob for k in ("gsap", "3d", "bento", "parallax", "scrolltrigger", "splittext", "liquid glass")):
            html_txt = _scene_html_gsap_3d_bento(comp_id, sc, title)
        elif any(k in blob for k in ("github", "repo", "open source", "open-source", "engine", "url", "link")):
            html_txt = _scene_html_repo_runner(comp_id, sc, title, bi + 1)
        elif any(k in blob for k in ("audio", "voice", "sound", "aawaaz", "sunta", "mic", "listen")):
            html_txt = _scene_html_waveform(comp_id, sc, title)
        elif bi == 0 and any(k in blob for k in ("band", "crash", "fail", "slow", "galti", "miss", "nahi", "error")):
            html_txt = _scene_html_status_diagnostic(comp_id, sc, title)
        elif bi == 0:
            html_txt = _scene_html_story_phone(comp_id, sc, title, img_src=img_src)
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
