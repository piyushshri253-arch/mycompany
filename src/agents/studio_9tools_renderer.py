"""Unified 9-Tool Video Studio Renderer (HyperFrames + EarShot + Cutaway/Stickman/Chart/ShotCraft/OpenMotion).

Converts any daily researched `reel_data` script into a deterministic 1080x1920 30fps MP4
combining all 9 studio styles, synced Hinglish voiceover, EarShot SFX, and bold captions.
"""
from __future__ import annotations

import asyncio
import html
import os
import shutil
import subprocess
from pathlib import Path
from typing import Any

from src.agents.hyperframes_renderer import _find_hyperframes_cmd, _normalize_tts_hinglish


def _esc(s: Any) -> str:
    return html.escape(str(s or ""), quote=True)


def _gen_earshot_sfx(audio_dir: Path) -> dict[str, tuple[str, float]]:
    """Generate 5 procedural SFX via EarShot (or fallback to silent/ambient clips)."""
    specs = {
        "whoosh": "a fast cinematic air whoosh transition",
        "alert": "a sharp digital warning alert beep",
        "pop": "a clean UI pop notification",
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


def _scene_html_cutaway(comp_id: str, sc: dict[str, Any], title: str) -> str:
    badge = _esc((sc.get("card_badge") or sc.get("stage") or "STOP DOING THIS").upper()[:28])
    heading = _esc(sc.get("on_screen_text") or sc.get("card_title") or title)[:64]
    metric = _esc(sc.get("card_metric") or "1,240 ms")[:20]
    sub = _esc(sc.get("cta_subtext") or "Real-time architecture bottleneck")[:54]
    return f"""<template>
  <style>
    #root {{ width:1080px; height:1920px; background:radial-gradient(circle at 50% 30%,#1e293b 0%,#070b14 72%,#020617 100%); color:#f8fafc; font-family:'Inter','Segoe UI',sans-serif; padding:120px 76px; overflow:hidden; position:relative; }}
    #gl3d {{ position:absolute; left:0; top:380px; width:1080px; height:760px; z-index:1; pointer-events:none; }}
    .fg {{ position:relative; z-index:5; }}
    .tag {{ display:inline-block; padding:12px 26px; border-radius:999px; background:rgba(239,68,68,.2); border:2px solid rgba(248,113,113,.8); color:#fca5a5; font-size:24px; font-weight:800; letter-spacing:.08em; }}
    .h1 {{ margin-top:24px; font-size:64px; line-height:1.1; font-weight:900; letter-spacing:-0.02em; }}
    .hud-card {{ margin-top:680px; width:100%; padding:32px 38px; border-radius:26px; background:rgba(15,23,42,.82); backdrop-filter:blur(16px); border:2px solid rgba(56,189,248,.5); display:flex; justify-content:space-between; align-items:center; }}
    .pill {{ padding:12px 24px; border-radius:14px; font-size:28px; font-weight:800; background:rgba(239,68,68,.22); color:#fca5a5; border:1px solid rgba(248,113,113,.6); }}
  </style>
  <script src="https://cdn.jsdelivr.net/npm/three@0.160.0/build/three.min.js"></script>
  <div id="root" data-composition-id="{comp_id}" data-start="0" data-duration="10" data-width="1080" data-height="1920">
    <canvas id="gl3d" width="1080" height="760"></canvas>
    <div class="fg">
      <div id="s1-head"><div class="tag">{badge}</div><h1 class="h1">{heading}</h1></div>
      <div id="hud1" class="hud-card">
        <div><div style="font-size:32px;font-weight:800;">System Core Alert</div><div style="font-size:23px;color:#94a3b8;margin-top:6px;">{sub}</div></div>
        <div class="pill">{metric}</div>
      </div>
    </div>
  </div>
  <script>
    const cvs = document.getElementById("gl3d");
    const renderer = new THREE.WebGLRenderer({{ canvas: cvs, alpha: true, antialias: true }});
    renderer.setSize(1080, 760, false);
    const scene = new THREE.Scene();
    const cam = new THREE.PerspectiveCamera(42, 1080 / 760, 0.1, 100);
    cam.position.set(0, 1.4, 6.2);
    cam.lookAt(0, 0, 0);
    scene.add(new THREE.AmbientLight(0xffffff, 0.9));
    const key = new THREE.DirectionalLight(0x38bdf8, 2.4); key.position.set(4, 6, 5); scene.add(key);
    const rim = new THREE.DirectionalLight(0xf43f5e, 1.8); rim.position.set(-5, -2, 3); scene.add(rim);

    const grp = new THREE.Group();
    const core = new THREE.Mesh(
      new THREE.IcosahedronGeometry(1.25, 1),
      new THREE.MeshStandardMaterial({{ color: 0x0ea5e9, metalness: 0.45, roughness: 0.18, wireframe: false }})
    );
    const wire = new THREE.Mesh(
      new THREE.IcosahedronGeometry(1.42, 1),
      new THREE.MeshBasicMaterial({{ color: 0x7dd3fc, wireframe: true, transparent: true, opacity: 0.45 }})
    );
    const ring1 = new THREE.Mesh(
      new THREE.TorusGeometry(2.05, 0.055, 16, 64),
      new THREE.MeshStandardMaterial({{ color: 0x38bdf8, emissive: 0x0284c7, emissiveIntensity: 0.9 }})
    );
    ring1.rotation.x = 1.15;
    const ring2 = new THREE.Mesh(
      new THREE.TorusGeometry(2.45, 0.04, 16, 64),
      new THREE.MeshStandardMaterial({{ color: 0xf43f5e, emissive: 0xe11d48, emissiveIntensity: 0.8 }})
    );
    ring2.rotation.y = 1.1;
    grp.add(core, wire, ring1, ring2);
    scene.add(grp);

    const state = {{ p: 0 }};
    const render3d = () => {{
      grp.rotation.y = state.p * Math.PI * 1.4;
      grp.rotation.x = Math.sin(state.p * Math.PI) * 0.25;
      ring1.rotation.z = state.p * Math.PI * 2.2;
      ring2.rotation.x = state.p * Math.PI * 1.8;
      renderer.render(scene, cam);
    }};
    render3d();

    const tl = gsap.timeline({{ paused: true }});
    tl.to(state, {{ p: 1, duration: 5.5, ease: "none", onUpdate: render3d }}, 0);
    tl.from("#hud1", {{ y: 40, opacity: 0.2, duration: 0.55, ease: "power3.out" }}, 0.1);
    window.__timelines["{comp_id}"] = tl; tl.seek(0);
  </script>
</template>"""


def _scene_html_stickman(comp_id: str, sc: dict[str, Any], title: str) -> str:
    badge = _esc((sc.get("card_badge") or "02 // LIVE DEVICE MONITOR").upper()[:28])
    heading = _esc(sc.get("on_screen_text") or sc.get("card_title") or title)[:64]
    metric = _esc(sc.get("card_metric") or "1,000+")[:16]
    sub = _esc(sc.get("before_text") or sc.get("cta_subtext") or "Requests piling up in queue")[:50]
    return f"""<template>
  <style>
    #root {{ width:1080px; height:1920px; background:radial-gradient(circle at 50% 35%,#172554 0%,#070b14 75%); color:#f8fafc; font-family:'Inter','Segoe UI',sans-serif; padding:120px 76px; overflow:hidden; }}
    .tag {{ display:inline-block; padding:12px 24px; border-radius:999px; background:rgba(245,158,11,.18); border:2px solid rgba(251,191,36,.75); color:#fde68a; font-size:24px; font-weight:800; letter-spacing:.08em; }}
    .h1 {{ margin-top:24px; font-size:60px; line-height:1.1; font-weight:900; }}
    .device-wrap {{ margin-top:58px; perspective:1300px; }}
    .mac-frame {{ background:#0f172a; border:4px solid #475569; border-radius:30px; padding:26px; box-shadow:0 36px 80px rgba(0,0,0,.65); }}
    .mac-bar {{ display:flex; align-items:center; gap:10px; margin-bottom:22px; }}
    .dot {{ width:15px; height:15px; border-radius:50%; }}
    .url {{ margin-left:14px; flex:1; background:#1e293b; border-radius:10px; padding:8px 16px; font-size:20px; color:#94a3b8; font-family:monospace; }}
    .screen {{ background:#020617; border-radius:18px; padding:34px; border:1px solid #1e293b; }}
    .err-row {{ display:flex; align-items:center; justify-content:space-between; padding:22px 26px; border-radius:16px; background:rgba(127,29,29,.35); border:2px solid rgba(239,68,68,.65); margin-bottom:22px; }}
    .log-line {{ font-family:'Consolas',monospace; font-size:22px; color:#94a3b8; line-height:1.7; }}
  </style>
  <div id="root" data-composition-id="{comp_id}" data-start="0" data-duration="10" data-width="1080" data-height="1920">
    <div id="s2-head"><div class="tag">{badge}</div><h1 class="h1">{heading}</h1></div>
    <div class="device-wrap">
      <div id="mac-el" class="mac-frame">
        <div class="mac-bar">
          <div class="dot" style="background:#ef4444;"></div>
          <div class="dot" style="background:#fbbf24;"></div>
          <div class="dot" style="background:#22c55e;"></div>
          <div class="url">app.production.local/dashboard</div>
        </div>
        <div class="screen">
          <div class="err-row">
            <div><div style="font-size:28px;font-weight:800;color:#fca5a5;">WARNING: LATENCY SPIKE</div><div style="font-size:22px;color:#e2e8f0;margin-top:4px;">{sub}</div></div>
            <div style="font-size:50px;font-weight:900;color:#f87171;">{metric}</div>
          </div>
          <div id="logs" class="log-line">
            <div style="color:#fbbf24;">[WARN] 14:02:11 — Active workers saturated (98%)</div>
            <div style="color:#f87171;">[ERR]  14:02:12 — Request timeout after 3,800ms</div>
            <div style="color:#38bdf8;">[INFO] 14:02:13 — Applying production fix...</div>
          </div>
        </div>
      </div>
    </div>
  </div>
  <script>
    const tl = gsap.timeline({{ paused: true }});
    tl.from("#mac-el", {{ rotateX: 16, rotateY: -10, y: 60, opacity: 0, duration: 0.75, ease: "power3.out" }}, 0.15);
    tl.to("#mac-el", {{ rotateY: 4, scale: 1.02, duration: 3.5, ease: "sine.inOut" }}, 0.9);
    tl.from("#logs > div", {{ x: -24, opacity: 0, stagger: 0.35, duration: 0.4 }}, 0.7);
    window.__timelines["{comp_id}"] = tl; tl.seek(0);
  </script>
</template>"""


def _scene_html_chart_code(comp_id: str, sc: dict[str, Any], title: str) -> str:
    badge = _esc((sc.get("card_badge") or "03 // BENCHMARK + CODE").upper()[:28])
    heading = _esc(sc.get("on_screen_text") or sc.get("card_title") or title)[:70]
    before_lbl = _esc(sc.get("before_text") or "Before (Unoptimized)")[:32]
    after_lbl = _esc(sc.get("after_text") or "After (Production Fix)")[:32]
    code_lines = sc.get("code_lines") or [
        "# Production Implementation",
        "result = cache.get(key)",
        "if not result:",
        "    result = compute_and_store()",
    ]
    code_html = "\n".join(f"<div>{_esc(str(ln)[:52])}</div>" for ln in code_lines[:5])
    return f"""<template>
  <style>
    #root {{ width:1080px; height:1920px; background:radial-gradient(circle at 50% 25%,#064e3b 0%,#090d16 70%); color:#f8fafc; font-family:'Inter','Segoe UI',sans-serif; padding:130px 84px; overflow:hidden; }}
    .tag {{ display:inline-block; padding:12px 24px; border-radius:999px; background:rgba(16,185,129,.18); border:2px solid rgba(52,211,153,.75); color:#6ee7b7; font-size:24px; font-weight:700; letter-spacing:.08em; }}
    .h1 {{ margin-top:26px; font-size:58px; line-height:1.12; font-weight:800; }}
    .chart {{ margin-top:48px; background:rgba(15,23,42,.9); border:2px solid rgba(52,211,153,.4); border-radius:28px; padding:38px; }}
    .lbl {{ display:flex; justify-content:space-between; font-size:26px; font-weight:700; margin-bottom:12px; }}
    .trk {{ width:100%; height:40px; background:#1e293b; border-radius:12px; overflow:hidden; }}
    .fr {{ height:100%; width:90%; background:linear-gradient(90deg,#ef4444,#f87171); border-radius:12px; transform-origin:left center; }}
    .fg {{ height:100%; width:18%; background:linear-gradient(90deg,#10b981,#34d399); border-radius:12px; transform-origin:left center; }}
    .code {{ margin-top:36px; background:#020617; border:2px solid #334155; border-radius:24px; padding:34px 38px; font-family:'Consolas','Courier New',monospace; font-size:25px; line-height:1.65; color:#e2e8f0; }}
  </style>
  <div id="root" data-composition-id="{comp_id}" data-start="0" data-duration="10" data-width="1080" data-height="1920">
    <div id="s3-head"><div class="tag">{badge}</div><h1 class="h1">{heading}</h1></div>
    <div id="s3-chart" class="chart">
      <div style="margin-bottom:30px;"><div class="lbl"><span>{before_lbl}</span><span style="color:#f87171;">SLOW</span></div><div class="trk"><div id="bdb" class="fr"></div></div></div>
      <div><div class="lbl"><span>{after_lbl}</span><span style="color:#34d399;">FAST</span></div><div class="trk"><div id="brd" class="fg"></div></div></div>
    </div>
    <div id="s3-code" class="code">{code_html}</div>
  </div>
  <script>
    const tl = gsap.timeline({{ paused: true }});
    tl.from("#s3-chart", {{ y: 40, opacity: 0, duration: 0.55 }}, 0.2);
    tl.from("#bdb", {{ scaleX: 0, duration: 1.0, ease: "power2.out" }}, 0.7);
    tl.from("#brd", {{ scaleX: 0, duration: 0.8, ease: "power2.out" }}, 1.3);
    tl.from("#s3-code", {{ y: 50, opacity: 0, duration: 0.7, ease: "power3.out" }}, 2.0);
    window.__timelines["{comp_id}"] = tl; tl.seek(0);
  </script>
</template>"""


def _scene_html_shotcraft(comp_id: str, sc: dict[str, Any], title: str) -> str:
    badge = _esc((sc.get("card_badge") or "04 // PRODUCTION IMPACT").upper()[:28])
    heading = _esc(sc.get("on_screen_text") or sc.get("card_title") or title)[:70]
    m1 = _esc(sc.get("card_metric") or "-92%")[:12]
    s1 = _esc(sc.get("cta_subtext") or "Measurable production efficiency")[:44]
    return f"""<template>
  <style>
    #root {{ width:1080px; height:1920px; background:radial-gradient(circle at 50% 30%,#312e81 0%,#090d16 75%); color:#f8fafc; font-family:'Inter','Segoe UI',sans-serif; padding:130px 84px; overflow:hidden; }}
    .tag {{ display:inline-block; padding:12px 24px; border-radius:999px; background:rgba(129,140,248,.2); border:2px solid rgba(165,180,252,.75); color:#c7d2fe; font-size:24px; font-weight:700; letter-spacing:.08em; }}
    .h1 {{ margin-top:26px; font-size:58px; line-height:1.12; font-weight:800; }}
    .deck {{ margin-top:60px; perspective:1400px; display:flex; flex-direction:column; gap:30px; }}
    .mc {{ background:linear-gradient(135deg,rgba(30,41,59,.94),rgba(15,23,42,.96)); border:2px solid rgba(56,189,248,.55); border-radius:28px; padding:38px 42px; display:flex; align-items:center; justify-content:space-between; }}
    .mv {{ font-size:64px; font-weight:900; color:#38bdf8; }} .ml {{ font-size:30px; font-weight:700; }} .ms {{ font-size:22px; color:#94a3b8; margin-top:6px; }}
  </style>
  <div id="root" data-composition-id="{comp_id}" data-start="0" data-duration="10" data-width="1080" data-height="1920">
    <div id="s4-head"><div class="tag">{badge}</div><h1 class="h1">{heading}</h1></div>
    <div class="deck">
      <div id="mc1" class="mc"><div><div class="ml">Core Optimization</div><div class="ms">{s1}</div></div><div class="mv">{m1}</div></div>
      <div id="mc2" class="mc" style="border-color:rgba(52,211,153,.65);"><div><div class="ml">Reliability</div><div class="ms">Clean architecture under load</div></div><div class="mv" style="color:#34d399;">99.9%</div></div>
      <div id="mc3" class="mc" style="border-color:rgba(251,191,36,.65);"><div><div class="ml">Production Ready</div><div class="ms">Built by Piyush Srivastava</div></div><div class="mv" style="color:#fbbf24;">LIVE</div></div>
    </div>
  </div>
  <script>
    const tl = gsap.timeline({{ paused: true }});
    tl.from("#mc1", {{ rotateY: -20, rotateX: 10, y: 70, opacity: 0, duration: 0.7, ease: "back.out(1.4)" }}, 0.3);
    tl.from("#mc2", {{ rotateY: 20, rotateX: 10, y: 70, opacity: 0, duration: 0.7, ease: "back.out(1.4)" }}, 0.9);
    tl.from("#mc3", {{ rotateY: -16, rotateX: 10, y: 70, opacity: 0, duration: 0.7, ease: "back.out(1.4)" }}, 1.5);
    window.__timelines["{comp_id}"] = tl; tl.seek(0);
  </script>
</template>"""


def _scene_html_cta(comp_id: str, sc: dict[str, Any]) -> str:
    heading = _esc(sc.get("on_screen_text") or "Apne Project Ko Scale Karna Hai?")[:68]
    cta_btn = _esc(sc.get("card_metric") or "DM 'BUILD' NOW")[:24]
    sub = _esc(sc.get("cta_subtext") or "Save & Share with 1 Dev Friend • Follow @codewithpiyush.ai")[:64]
    return f"""<template>
  <style>
    #root {{ width:1080px; height:1920px; background:radial-gradient(circle at 50% 35%,#0f172a 0%,#020617 80%); color:#f8fafc; font-family:'Inter','Segoe UI',sans-serif; padding:150px 84px; display:flex; align-items:center; justify-content:center; text-align:center; }}
    .box {{ width:100%; padding:70px 52px; border-radius:36px; background:linear-gradient(145deg,rgba(30,41,59,.92),rgba(15,23,42,.98)); border:3px solid rgba(56,189,248,.75); }}
    .btn {{ display:inline-block; margin-top:42px; padding:22px 48px; border-radius:999px; background:linear-gradient(90deg,#2563eb,#06b6d4); color:#fff; font-size:38px; font-weight:900; }}
  </style>
  <div id="root" data-composition-id="{comp_id}" data-start="0" data-duration="10" data-width="1080" data-height="1920">
    <div id="cta-card" class="box">
      <div style="font-size:26px;font-weight:700;color:#38bdf8;letter-spacing:.1em;">PIYUSH SRIVASTAVA // FULL STACK &amp; AI</div>
      <h1 style="margin-top:24px;font-size:58px;line-height:1.15;font-weight:800;">{heading}</h1>
      <div id="dm-btn" class="btn">{cta_btn}</div>
      <div style="margin-top:36px;font-size:32px;font-weight:700;color:#cbd5e1;">@codewithpiyush.ai</div>
      <div style="margin-top:10px;font-size:24px;color:#94a3b8;">{sub}</div>
    </div>
  </div>
  <script>
    const tl = gsap.timeline({{ paused: true }});
    tl.from("#cta-card", {{ scale: 0.92, opacity: 0, duration: 0.6, ease: "back.out(1.4)" }}, 0);
    tl.from("#dm-btn", {{ y: 20, opacity: 0, duration: 0.5, ease: "power3.out" }}, 0.4);
    window.__timelines["{comp_id}"] = tl; tl.seek(0);
  </script>
</template>"""


def _generate_topic_cover_png(out_png: Path, title: str, badge: str, metric: str, seed: int = 0) -> None:
    """Generate a unique, high-contrast 1080x1920 cover image per Reel so the IG grid never looks repetitive."""
    import textwrap
    from PIL import Image, ImageDraw, ImageFont

    palettes = [
        (56, 189, 248),   # cyan
        (99, 102, 241),   # indigo
        (16, 185, 129),   # emerald
        (245, 158, 11),   # amber
    ]
    accent = palettes[seed % len(palettes)]

    def _f(sz: int, bold: bool = False):
        for p in (["C:/Windows/Fonts/arialbd.ttf", "C:/Windows/Fonts/segoeui.ttf"] if bold else ["C:/Windows/Fonts/arial.ttf", "C:/Windows/Fonts/segoeui.ttf"]):
            if Path(p).exists():
                return ImageFont.truetype(p, sz)
        return ImageFont.load_default()

    img = Image.new("RGB", (1080, 1920), (10, 14, 26))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([56, 360, 1024, 1540], radius=40, fill=(18, 25, 44), outline=accent, width=4)
    d.rounded_rectangle([310, 420, 770, 488], radius=34, fill=(30, 41, 59), outline=accent, width=2)
    d.text((370, 438), "@codewithpiyush.ai", font=_f(30, True), fill=(255, 255, 255))
    b_txt = str(badge or "TECH & AI")[:22].upper()
    d.rounded_rectangle([118, 548, 118 + max(260, len(b_txt) * 20 + 48), 614], radius=16, fill=accent)
    d.text((144, 565), b_txt, font=_f(28, True), fill=(15, 23, 42))
    y = 665
    for ln in textwrap.wrap(str(title), width=18)[:3]:
        d.text((118, y), ln, font=_f(78, True), fill=(255, 255, 255))
        y += 96
    d.rounded_rectangle([118, 1160, 962, 1430], radius=26, fill=(9, 13, 24), outline=(51, 65, 85), width=3)
    d.text((160, 1205), str(metric or "SAVE & SHARE")[:18], font=_f(78, True), fill=accent)
    d.text((160, 1320), "Watch till the end • 25s Breakdown", font=_f(34, False), fill=(203, 213, 225))
    img.save(out_png, quality=95)


def render_studio_9tools_reel(reel_data: dict[str, Any], out_mp4: Path) -> Path | None:
    """Render any researched reel_data using the 9-Tool HyperFrames + EarShot Studio pipeline (22-28s high-retention)."""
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

    # Scaffold base HyperFrames project
    subprocess.run([*hf_cmd, "init", str(proj_dir), "--skip-skills", "--skill=hyperframes"], check=True)
    comp_dir = proj_dir / "compositions"
    audio_dir = proj_dir / "assets" / "audio"
    comp_dir.mkdir(parents=True, exist_ok=True)
    audio_dir.mkdir(parents=True, exist_ok=True)

    # 1. Generate per-scene Hinglish voiceover (tight 22-28s high-retention pacing)
    import edge_tts

    beats: list[dict[str, Any]] = []
    cursor = 0.18
    for idx, sc in enumerate(scenes):
        spoken = str(sc.get("narration") or sc.get("voiceover") or sc.get("on_screen_text") or "").strip()
        if not spoken:
            continue
        # Keep each beat punchy so total Reel stays within 22-29s for max completion rate
        words = spoken.split()
        if len(words) > 15:
            spoken = " ".join(words[:15]).rstrip(",;:") + "."
        mp3_p = audio_dir / f"vo_{idx}.mp3"
        tts_txt = _normalize_tts_hinglish(spoken, use_devanagari=False)
        for v_name in ("en-US-AndrewMultilingualNeural", "en-IN-PrabhatNeural", "hi-IN-MadhurNeural"):
            try:
                asyncio.run(edge_tts.Communicate(tts_txt, v_name, rate="+8%").save(str(mp3_p)))
                if mp3_p.exists() and mp3_p.stat().st_size > 1000:
                    break
            except Exception:
                continue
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

    total_dur = round(cursor + 0.55, 2)
    sfx_map = _gen_earshot_sfx(audio_dir)

    # Copy ambient BGM if available
    bgm_tag = ""
    try:
        from src.agents.interview_reel_agent import ensure_sound_library
        bgm_src = ensure_sound_library()["tech_ambient_35s"][0]
        shutil.copy2(bgm_src, audio_dir / "bgm.wav")
        bgm_tag = f'<audio id="bgm-main" class="clip" src="assets/audio/bgm.wav" data-start="0" data-duration="{min(35.0, total_dur):.2f}" data-volume="0.14" data-track-index="4"></audio>'
    except Exception:
        pass

    # 2. Build scene compositions & caption clips
    title = str(script.get("title") or "Tech & AI Insights")
    host_tags: list[str] = []
    vo_tags: list[str] = []
    sfx_tags: list[str] = []
    cap_divs: list[str] = []
    sfx_cycle = ["whoosh", "alert", "pop", "click", "chime"]

    for bi, b in enumerate(beats):
        win_start = 0.0 if bi == 0 else b["start"]
        win_end = total_dur if (bi + 1 == len(beats)) else beats[bi + 1]["start"]
        win_dur = round(max(1.5, win_end - win_start), 2)
        comp_id = f"scene_{bi}"
        sc = b["sc"]

        if bi == 0:
            html_txt = _scene_html_cutaway(comp_id, sc, title)
        elif bi == len(beats) - 1:
            html_txt = _scene_html_cta(comp_id, sc)
        elif bi == 1:
            html_txt = _scene_html_stickman(comp_id, sc, title)
        elif sc.get("code_lines") or (sc.get("before_text") and sc.get("after_text")) or (bi % 2 == 0):
            html_txt = _scene_html_chart_code(comp_id, sc, title)
        else:
            html_txt = _scene_html_shotcraft(comp_id, sc, title)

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
                f'data-duration="{s_dur:.2f}" data-volume="0.50" data-track-index="3"></audio>'
            )

        toks = b["spoken"].split()
        for ci in range(0, len(toks), 5):
            ch = toks[ci : ci + 5]
            cs = b["start"] + b["dur"] * ci / max(1, len(toks))
            ce = b["start"] + b["dur"] * (ci + len(ch)) / max(1, len(toks))
            cdur = max(0.4, ce - cs)
            cap_divs.append(
                f'<div id="cap-{bi}-{ci}" class="clip cap-wrap" data-start="{cs:.2f}" data-duration="{cdur:.2f}">'
                f'<div class="cap-pill">{_esc(" ".join(ch))}</div></div>'
            )

    (comp_dir / "captions.html").write_text(
        f"""<template>
  <style>
    #root {{ width:1080px; height:1920px; position:relative; pointer-events:none; font-family:'Inter','Segoe UI',sans-serif; }}
    .cap-wrap {{ position:absolute; left:72px; right:72px; bottom:165px; display:flex; justify-content:center; text-align:center; }}
    .cap-pill {{ display:inline-block; padding:18px 34px; border-radius:20px; background:rgba(2,6,23,.86); border:2px solid rgba(56,189,248,.55); color:#fff; font-size:44px; font-weight:800; line-height:1.25; }}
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
      html, body {{ width:1080px; height:1920px; overflow:hidden; background:#020617; }}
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
    subprocess.run([*hf_cmd, "render", str(proj_dir), "-o", str(out_mp4.resolve())], check=True)
    try:
        s0 = scenes[0]
        _generate_topic_cover_png(
            out_mp4.with_suffix(".cover.png"),
            title=str(s0.get("on_screen_text") or title),
            badge=str(s0.get("card_badge") or s0.get("stage") or "TECH & AI"),
            metric=str(s0.get("card_metric") or "SAVE THIS"),
            seed=reel_id,
        )
    except Exception:
        pass
    shutil.rmtree(proj_dir, ignore_errors=True)
    return out_mp4 if out_mp4.exists() else None
