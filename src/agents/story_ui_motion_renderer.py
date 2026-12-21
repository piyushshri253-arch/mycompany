"""Automated 5-Beat Story + 2027 SaaS/Tool-Stack Clean UI Motion Reel Renderer.

Combines:
1. Story-driven Hinglish script (Character -> Shock/Loss -> Pain -> Tool Solution -> Profit + CTA)
2. ElevenLabs eleven_v4 human voiceover (with edge-tts fallback)
3. Minimalist V2/V3 UI Motion Graphics (dotted off-white canvas, neon-lime highlighters,
   red suspense overlay on loss beats, live workflow diagram, word-highlighted captions)
4. Real pro SFX from assets/sfx_pro/ + tech_ambient_35s.wav mixed via FFmpeg.
"""

from __future__ import annotations

import asyncio
import html as _html
import json
import shutil
import subprocess
from pathlib import Path
from typing import Any

from src.agents.hyperframes_renderer import (
    _find_hyperframes_cmd,
    _generate_elevenlabs_with_timestamps,
    _master_human_voice,
    is_hyperframes_available,
)
from src.config import BASE_DIR, ELEVENLABS_API_KEY, OUTPUT_DIR
from src.llm import call_llm_json, is_demo_mode

SFX_PRO_DIR = BASE_DIR / "assets" / "sfx_pro"
MUSIC_BED = BASE_DIR / "assets" / "music" / "tech_ambient_35s.wav"


def _build_5beat_story_spec(reel_data: dict[str, Any]) -> dict[str, Any]:
    """Convert pipeline research + script into a tight 5-beat Story + 2027 SaaS UI spec."""
    script = reel_data.get("script") or {}
    research = reel_data.get("research") or {}
    topic = str(script.get("title") or research.get("selected_topic") or "2027 AI SaaS Automation").strip()
    cta_word = str(script.get("cta_keyword") or "SYSTEM").strip().upper()[:12] or "SYSTEM"

    if not is_demo_mode():
        prompt = f"""Turn this topic into a 5-beat viral Hinglish Instagram Reel story (30-35 seconds total).
Topic: {topic}
Key facts: {json.dumps(research.get('key_facts') or [])}

Rules:
- Story arc: Real Indian friend/founder character ("Mere dost [Name]...") -> Sudden shock/loss in ₹ (or wasted money on costly paid APIs/manual staff) -> Why SaaS & AI Automation is necessary (what problem people face) -> Exact Free AI Tool & API Stack (e.g., Gemini Free API, Groq Free, Python, WhatsApp Cloud API, Supabase Free, Vercel Free Hosting — NEVER mention "Antigravity") -> Real Profit Math (show India ₹50K+/mo AND/OR International $1,000-$2,000/mo potential) + "Kaise banana hai? DM karo ya Comment '{cta_word}' likho" CTA.
- If the topic is a viral sports/entertainment Google Trend (e.g. Arsenal vs Man Utd, IPL, Concert), bridge it via a friend's ticket/booking failure -> explain the tech bug (no slot lock) -> show how to sell that exact Booking SaaS to local Turfs, Clinics & Salons or International clients for ₹50K+ / $1,000+/mo!
- Keep each `spoken` line 10-16 words in natural conversational Hinglish.
- Return STRICT JSON with keys:
  "cta_word": "{cta_word}",
  "b1": {{"spoken": "...", "head_top": "...", "head_hl": "...", "card_head": "...", "metric": "...", "sub": "...", "badge": "...", "cap_pre": "...", "cap_hl": "...", "cap_post": "..."}},
  "b2": {{"spoken": "...", "head_top": "...", "head_hl": "...", "card_head": "...", "metric": "-₹...", "sub": "...", "badge": "...", "cap_pre": "...", "cap_hl": "...", "cap_post": "..."}},
  "b3": {{"spoken": "...", "head_top": "...", "head_hl": "...", "card_head": "...", "metric": "...", "sub": "...", "badge": "...", "cap_pre": "...", "cap_hl": "...", "cap_post": "..."}},
  "b4": {{"spoken": "...", "head_top": "...", "head_hl": "...", "card_head": "WORKFLOW / LIVE · RUNNING", "n1": "TOOL 1", "n2": "AI AGENT", "n3": "PROFIT", "c1": "...", "c2": "...", "cap_pre": "...", "cap_hl": "...", "cap_post": "..."}},
  "b5": {{"spoken": "...", "head_top": "...", "head_hl": "...", "card_head": "2027 SAAS PROFIT", "metric": "₹50,000+", "sub": "...", "cap_pre": "Comment", "cap_hl": "{cta_word}", "cap_post": "for guide."}}
"""
        try:
            spec = call_llm_json("You are a viral Indian tech-SaaS reel scriptwriter. Return valid JSON only.\n\n" + prompt)
            if isinstance(spec, dict) and all(k in spec for k in ("b1", "b2", "b3", "b4", "b5")):
                return spec
        except Exception as exc:
            print(f"[StoryUIMotion] LLM spec fallback: {exc}", flush=True)

    # Deterministic fallback built from topic
    short_t = topic[:36]
    return {
        "cta_word": cta_word,
        "b1": {
            "spoken": f"Mere dost Aarav ne 2027 ke liye {short_t} start kiya, par shuru mein zero clients the.",
            "head_top": "Aarav's", "head_hl": "2027 SaaS",
            "card_head": "MONTH 1 · LAUNCH", "metric": "₹0", "sub": short_t, "badge": "NO TRACTION YET",
            "cap_pre": "Aarav ne", "cap_hl": "2027 SaaS", "cap_post": "shuru kiya.",
        },
        "b2": {
            "spoken": "Achanak mahine ke end mein uske chalis hazaar rupaye tools aur manual kaam mein doob gaye!",
            "head_top": "Sudden", "head_hl": "₹40,000 Loss!",
            "card_head": "⚠ COST ALERT", "metric": "-₹40,000", "sub": "Manual Work + Costly Tools", "badge": "PROFIT DRAIN",
            "cap_pre": "Achanak", "cap_hl": "₹40,000", "cap_post": "ka loss!",
        },
        "b3": {
            "spoken": "Kyunki log abhi bhi purane spreadsheets aur slow coding se build kar rahe the.",
            "head_top": "Old Method", "head_hl": "Too Slow!",
            "card_head": "MANUAL BOTTLENECK", "metric": "4 WEEKS", "sub": "Slow Coding & Zero Automation", "badge": "✗ OUTDATED",
            "cap_pre": "Purana tarika", "cap_hl": "fail", "cap_post": "ho gaya.",
        },
        "b4": {
            "spoken": "Tab usne Python, WhatsApp API aur free hosting jod kar apna custom AI SaaS bana liya!",
            "head_top": "2027 AI", "head_hl": "Custom SaaS",
            "card_head": "WORKFLOW / LIVE · RUNNING", "n1": "WHATSAPP API", "n2": "AI SAAS", "n3": "CLIENT ₹",
            "c1": "Automated Workflow: Zero Manual Work", "c2": "Free Cloud Hosting: ₹0 Server Cost",
            "cap_pre": "Free stack +", "cap_hl": "AI SaaS", "cap_post": "ready!",
        },
        "b5": {
            "spoken": f"Agle hi mahine paanch clients se pachaas hazaar profit! Kaise banana hai? DM karo ya {cta_word} comment karo.",
            "head_top": "2027 SaaS", "head_hl": "Profit Live.",
            "card_head": "MONTHLY RECURRING REVENUE", "metric": "₹50,000+", "sub": "5 Clients · ₹0 Server Cost",
            "cap_pre": "DM / Comment", "cap_hl": cta_word, "cap_post": "for setup.",
        },
    }


def _synth_elevenlabs_story_beat(text: str, out_mp3: Path, prev_text: str = "", next_text: str = "", voice_id: str = "2qk7Tgw15D6YNXpGkjo5") -> float:
    """Synthesize warm, expressive Hinglish storytelling beat via ElevenLabs multilingual_v2 with context continuity."""
    if not ELEVENLABS_API_KEY or not text.strip():
        return 0.0
    import httpx

    ffprobe = shutil.which("ffprobe") or "ffprobe"
    url = f"https://api.elevenlabs.io/v1/text-to-speech/{voice_id}"
    payload: dict[str, Any] = {
        "text": text.strip(),
        "model_id": "eleven_multilingual_v2",
        "voice_settings": {"stability": 0.48, "similarity_boost": 0.82, "style": 0.25, "use_speaker_boost": True, "speed": 0.90},
    }
    if prev_text:
        payload["previous_text"] = prev_text.strip()
    if next_text:
        payload["next_text"] = next_text.strip()
    try:
        with httpx.Client(timeout=25.0) as client:
            r = client.post(url, headers={"xi-api-key": ELEVENLABS_API_KEY, "Content-Type": "application/json"}, json=payload)
            if r.is_success and len(r.content) > 1000:
                out_mp3.parent.mkdir(parents=True, exist_ok=True)
                out_mp3.write_bytes(r.content)
                _master_human_voice(out_mp3)
                pr = subprocess.run([ffprobe, "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(out_mp3)], capture_output=True, text=True, timeout=10)
                if pr.returncode == 0 and pr.stdout.strip():
                    return max(1.0, float(pr.stdout.strip()))
    except Exception as exc:
        print(f"[StoryUIMotion] multilingual_v2 warning: {exc}", flush=True)
    dur, _ = _generate_elevenlabs_with_timestamps(text, out_mp3, voice_id=voice_id)
    return dur


def _synth_vo_beats(spec: dict[str, Any], vo_dir: Path) -> tuple[float, dict[str, dict[str, Any]], Path]:
    """Synthesize 5 beats using ElevenLabs (edge-tts fallback) and concat into full_vo.mp3."""
    vo_dir.mkdir(parents=True, exist_ok=True)
    ffmpeg = shutil.which("ffmpeg") or "ffmpeg"
    ffprobe = shutil.which("ffprobe") or "ffprobe"

    keys = ("b1", "b2", "b3", "b4", "b5")
    texts = [str((spec.get(k) or {}).get("spoken") or "").strip() for k in keys]
    timings: dict[str, dict[str, Any]] = {}
    concat_files: list[str] = []
    t = 0.0

    for idx, (key, text) in enumerate(zip(keys, texts)):
        mp3 = vo_dir / f"{key}.mp3"
        prev_t = texts[idx - 1] if idx > 0 else ""
        next_t = texts[idx + 1] if idx < len(texts) - 1 else ""
        dur = _synth_elevenlabs_story_beat(text, mp3, prev_text=prev_t, next_text=next_t)
        provider = "elevenlabs_multilingual_v2"
        if dur <= 0.4:
            provider = "edge_tts_fallback"
            import edge_tts

            async def _edge(tx: str, p: Path) -> None:
                await edge_tts.Communicate(tx, "hi-IN-MadhurNeural", rate="+14%").save(str(p))

            asyncio.run(_edge(text, mp3))
            dur = float(
                subprocess.check_output(
                    [ffprobe, "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", str(mp3)]
                ).decode().strip()
            )
        print(f"[StoryUIMotion] {key}: {provider} ({dur:.2f}s)", flush=True)
        timings[key] = {"id": key, "start": round(t, 3), "end": round(t + dur, 3), "dur": round(dur, 3)}
        concat_files.append(str(mp3))
        t += dur + 0.32

    inputs: list[str] = []
    filter_parts: list[str] = []
    for i, fpath in enumerate(concat_files):
        inputs += ["-i", fpath]
        filter_parts.append(f"[{i}:a]apad=pad_dur=0.32[a{i}]")
    concat_in = "".join(f"[a{i}]" for i in range(len(concat_files)))
    full_vo = vo_dir / "full_vo.mp3"
    subprocess.run(
        [ffmpeg, "-y", *inputs, "-filter_complex", ";".join(filter_parts) + f";{concat_in}concat=n={len(concat_files)}:v=0:a=1[out]", "-map", "[out]", str(full_vo)],
        check=True, capture_output=True,
    )
    total_dur = float(
        subprocess.check_output(
            [ffprobe, "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", str(full_vo)]
        ).decode().strip()
    )
    return total_dur, timings, full_vo


def _mix_real_sfx(vid_mp4: Path, vo_mp3: Path, timings: dict[str, dict[str, Any]], total_dur: float) -> None:
    """Mux ElevenLabs VO + tech_ambient_35s.wav + real pro SFX from assets/sfx_pro/."""
    ffmpeg = shutil.which("ffmpeg") or "ffmpeg"
    tmp_out = vid_mp4.with_suffix(".sfx_tmp.mp4")

    tracks: list[tuple[Path, int, float, float | None]] = [
        (vo_mp3, 0, 1.25, None),
        (MUSIC_BED, 0, 0.14, total_dur),
        (SFX_PRO_DIR / "keannix-whoosh-1-522923.mp3", 120, 0.36, 1.5),
        (SFX_PRO_DIR / "kontraa-tense-cinematic-trailer-sfx-181158.mp3", int(timings["b2"]["start"] * 1000), 0.18, 11.5),
        (SFX_PRO_DIR / "dragon-studio-error-sound-390301.mp3", int((timings["b2"]["start"] + 0.35) * 1000), 0.42, 1.8),
        (SFX_PRO_DIR / "u_u2bcnd0rti-flick-sfx-285363.mp3", int(timings["b3"]["start"] * 1000), 0.45, 0.9),
        (SFX_PRO_DIR / "tunetank-tech-logo-484253.mp3", int(timings["b4"]["start"] * 1000), 0.32, 2.5),
        (SFX_PRO_DIR / "u_u2bcnd0rti-flick-sfx-285363.mp3", int((timings["b4"]["start"] + 2.5) * 1000), 0.42, 0.8),
        (SFX_PRO_DIR / "u_u2bcnd0rti-flick-sfx-285363.mp3", int((timings["b4"]["start"] + 4.2) * 1000), 0.42, 0.8),
        (SFX_PRO_DIR / "tunetank-tech-logo-484253.mp3", int(timings["b5"]["start"] * 1000), 0.34, 2.8),
    ]

    inputs = ["-i", str(vid_mp4)]
    filters: list[str] = []
    labels: list[str] = []
    idx = 1
    for path, delay_ms, vol, trim_s in tracks:
        if not path.exists():
            continue
        inputs += ["-i", str(path)]
        lbl = f"a{idx}"
        chain = f"[{idx}:a]aresample=44100,aformat=channel_layouts=mono"
        if trim_s is not None:
            chain += f",atrim=0:{trim_s},afade=t=out:st={max(0.1, trim_s - 0.25)}:d=0.25"
        if delay_ms > 0:
            chain += f",adelay={delay_ms}|{delay_ms}"
        chain += f",volume={vol}[{lbl}]"
        filters.append(chain)
        labels.append(f"[{lbl}]")
        idx += 1

    if len(labels) < 1:
        return
    fgraph = ";".join(filters) + f";{''.join(labels)}amix=inputs={len(labels)}:duration=first:normalize=0,alimiter=limit=0.95[aout]"
    pr = subprocess.run(
        [ffmpeg, "-y", *inputs, "-filter_complex", fgraph, "-map", "0:v", "-map", "[aout]", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest", str(tmp_out)],
        capture_output=True, text=True, timeout=60,
    )
    if pr.returncode == 0 and tmp_out.exists() and tmp_out.stat().st_size > 10_000:
        tmp_out.replace(vid_mp4)
    elif tmp_out.exists():
        tmp_out.unlink(missing_ok=True)


def _esc(val: Any) -> str:
    return _html.escape(str(val or ""))


def render_story_ui_motion_reel(reel_data: dict[str, Any], out_mp4: Path, project_dir: Path | None = None) -> Path | None:
    """Render a 5-beat Story + 2027 SaaS Clean UI Motion reel via HyperFrames + ElevenLabs + real SFX."""
    if not is_hyperframes_available():
        return None
    hf_cmd = _find_hyperframes_cmd()
    if not hf_cmd:
        return None

    reel_id = int(reel_data.get("id", 1))
    proj_dir = project_dir or (OUTPUT_DIR / f"_hf_story_ui_{reel_id:03d}")
    if proj_dir.exists():
        shutil.rmtree(proj_dir, ignore_errors=True)
    proj_dir.mkdir(parents=True, exist_ok=True)

    spec = _build_5beat_story_spec(reel_data)
    total_dur, timings, full_vo = _synth_vo_beats(spec, proj_dir / "vo")
    dur_total = round(total_dur + 0.25, 2)

    b1, b2, b3, b4, b5 = spec["b1"], spec["b2"], spec["b3"], spec["b4"], spec["b5"]
    t2, t3, t4, t5 = timings["b2"]["start"], timings["b3"]["start"], timings["b4"]["start"], timings["b5"]["start"]

    def cap_html(b: dict[str, Any]) -> str:
        return f"{_esc(b.get('cap_pre'))} <span class='cap-hl'>{_esc(b.get('cap_hl'))}</span> {_esc(b.get('cap_post'))}"

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=1080, height=1920, initial-scale=1.0" />
<title>Story UI Motion</title>
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  html, body {{ width: 1080px; height: 1920px; overflow: hidden; background: #f7f9f7; font-family: 'Inter', 'Roboto', system-ui, sans-serif; color: #111827; }}
  #stage {{
    position: relative; width: 1080px; height: 1920px; background-color: #f7f9f7;
    background-image: radial-gradient(circle at 55% 42%, rgba(190,242,100,0.28) 0%, rgba(190,242,100,0) 52%), radial-gradient(#cbd5e1 2.2px, transparent 2.2px);
    background-size: 100% 100%, 44px 44px; overflow: hidden;
  }}
  #dangerOverlay {{ position: absolute; inset: 0; background: radial-gradient(circle at 50% 45%, rgba(239,68,68,0.22), rgba(153,27,27,0.10)); opacity: 0; pointer-events: none; }}
  .top-track-wrap {{ position: absolute; top: 96px; left: 64px; right: 64px; height: 32px; display: flex; flex-direction: column; align-items: center; gap: 22px; }}
  .track-line {{ position: relative; width: 100%; height: 6px; background: #d1d5db; border-radius: 999px; }}
  .track-fill {{ position: absolute; left: 0; top: 0; height: 6px; width: 0%; background: #111827; border-radius: 999px; }}
  .track-dot {{ position: absolute; top: 50%; left: 0%; width: 24px; height: 24px; background: #c8ff4d; border: 5px solid #111827; border-radius: 50%; transform: translate(-50%, -50%); }}
  .step-dots {{ display: flex; gap: 14px; }}
  .s-dot {{ width: 64px; height: 8px; border-radius: 999px; background: #d1d5db; }}
  .s-dot.active {{ background: #111827; }}
  .scene {{ position: absolute; inset: 0; opacity: 0; pointer-events: none; }}
  .headline {{ position: absolute; top: 220px; left: 70px; right: 70px; text-align: center; font-size: 82px; font-weight: 800; line-height: 1.12; letter-spacing: -2px; }}
  .hl {{ display: inline-block; position: relative; font-style: italic; padding: 0 18px; }}
  .hl::before {{ content: ''; position: absolute; left: 0; right: 0; bottom: 6px; height: 44px; background: #c8ff4d; border-radius: 12px; z-index: -1; }}
  .hl-red::before {{ background: #fca5a5; }}
  .card {{ position: absolute; left: 50%; top: 510px; width: 860px; transform: translateX(-50%); background: #ffffff; border: 2px solid #e5e7eb; border-radius: 36px; box-shadow: 0 24px 60px rgba(17,24,39,0.09); overflow: hidden; text-align: center; }}
  .card-head {{ background: #1f2428; color: #ffffff; padding: 26px; font-size: 30px; font-weight: 800; letter-spacing: 2px; }}
  .card-head-red {{ background: #dc2626; }}
  .card-body {{ padding: 48px 40px; }}
  .big-num {{ font-size: 98px; font-weight: 900; color: #111827; line-height: 1.05; }}
  .sub-txt {{ font-size: 34px; font-weight: 700; color: #6b7280; margin-top: 14px; }}
  .pill-badge {{ display: inline-block; margin-top: 28px; padding: 18px 44px; border-radius: 999px; font-size: 36px; font-weight: 900; background: #c8ff4d; color: #111827; border: 4px solid #111827; }}
  .pill-red {{ background: #fee2e2; color: #b91c1c; border: 4px solid #dc2626; }}
  .wf-box {{ display: flex; align-items: center; justify-content: space-between; padding: 36px; }}
  .wf-node {{ display: flex; flex-direction: column; align-items: center; gap: 12px; }}
  .wf-sq {{ width: 136px; height: 136px; border-radius: 30px; display: flex; align-items: center; justify-content: center; font-size: 40px; font-weight: 900; border: 2px solid #e5e7eb; background: #f8fafc; }}
  .wf-line {{ position: relative; flex: 1; height: 5px; background: #111827; margin: 0 18px 34px; }}
  .pulse-dot {{ position: absolute; top: 50%; left: 0%; width: 22px; height: 22px; background: #c8ff4d; border: 4px solid #111827; border-radius: 50%; transform: translate(-50%, -50%); }}
  .check-list {{ position: absolute; left: 50%; top: 960px; width: 860px; transform: translateX(-50%); display: flex; flex-direction: column; gap: 18px; }}
  .check-row {{ background: #ffffff; border: 2px solid #e5e7eb; border-radius: 24px; padding: 22px 34px; display: flex; align-items: center; gap: 24px; font-size: 32px; font-weight: 800; opacity: 0; transform: translateY(16px); }}
  .chk-dot {{ width: 48px; height: 48px; border-radius: 50%; background: #c8ff4d; display: flex; align-items: center; justify-content: center; font-size: 28px; font-weight: 900; }}
  .cta-pill {{ position: absolute; left: 50%; top: 960px; transform: translateX(-50%); background: #c8ff4d; border: 5px solid #111827; border-radius: 28px; padding: 26px 64px; font-size: 50px; font-weight: 900; color: #111827; box-shadow: 0 12px 0 #111827; white-space: nowrap; }}
  .cap-bar {{ position: absolute; left: 50%; bottom: 290px; transform: translateX(-50%); width: 940px; text-align: center; font-size: 52px; font-weight: 900; line-height: 1.35; }}
  .cap-hl {{ display: inline-block; background: #c8ff4d; border: 4px solid #111827; border-radius: 18px; padding: 2px 22px; margin: 0 6px; }}
</style>
</head>
<body>
<div id="stage" data-duration="{dur_total}">
  <div id="dangerOverlay"></div>
  <div class="top-track-wrap">
    <div class="track-line"><div id="trackFill" class="track-fill"></div><div id="trackDot" class="track-dot"></div></div>
    <div class="step-dots"><div id="sd1" class="s-dot active"></div><div id="sd2" class="s-dot"></div><div id="sd3" class="s-dot"></div><div id="sd4" class="s-dot"></div></div>
  </div>

  <div id="s1" class="scene" style="opacity:1;">
    <div class="headline">{_esc(b1['head_top'])}<br><span class="hl">{_esc(b1['head_hl'])}</span></div>
    <div class="card"><div class="card-head">{_esc(b1['card_head'])}</div><div class="card-body"><div class="big-num">{_esc(b1['metric'])}</div><div class="sub-txt">{_esc(b1['sub'])}</div><div class="pill-badge">{_esc(b1['badge'])}</div></div></div>
  </div>

  <div id="s2" class="scene">
    <div class="headline">{_esc(b2['head_top'])}<br><span class="hl hl-red">{_esc(b2['head_hl'])}</span></div>
    <div class="card"><div class="card-head card-head-red">{_esc(b2['card_head'])}</div><div class="card-body"><div class="big-num" style="color:#dc2626;">{_esc(b2['metric'])}</div><div class="sub-txt">{_esc(b2['sub'])}</div><div class="pill-badge pill-red">{_esc(b2['badge'])}</div></div></div>
  </div>

  <div id="s3" class="scene">
    <div class="headline">{_esc(b3['head_top'])}<br><span class="hl hl-red">{_esc(b3['head_hl'])}</span></div>
    <div class="card"><div class="card-head">{_esc(b3['card_head'])}</div><div class="card-body"><div class="big-num" style="color:#ea580c;">{_esc(b3['metric'])}</div><div class="sub-txt">{_esc(b3['sub'])}</div><div class="pill-badge pill-red">{_esc(b3['badge'])}</div></div></div>
  </div>

  <div id="s4" class="scene">
    <div class="headline">{_esc(b4['head_top'])}<br><span class="hl">{_esc(b4['head_hl'])}</span></div>
    <div class="card">
      <div class="card-head">{_esc(b4['card_head'])}</div>
      <div class="wf-box">
        <div class="wf-node"><div class="wf-sq" style="background:#dcfce7;color:#16a34a;">⚡</div><span style="font-size:22px;font-weight:800;">{_esc(b4['n1'])}</span></div>
        <div class="wf-line"><div id="pulseDot" class="pulse-dot"></div></div>
        <div class="wf-node"><div class="wf-sq" style="background:#1f2428;color:#c8ff4d;">AI</div><span style="font-size:22px;font-weight:800;">{_esc(b4['n2'])}</span></div>
        <div class="wf-line"><div id="pulseDot2" class="pulse-dot"></div></div>
        <div class="wf-node"><div class="wf-sq" style="background:#c8ff4d;color:#111827;">₹</div><span style="font-size:22px;font-weight:800;">{_esc(b4['n3'])}</span></div>
      </div>
    </div>
    <div class="check-list">
      <div id="c1" class="check-row"><div class="chk-dot">✓</div><span>{_esc(b4['c1'])}</span></div>
      <div id="c2" class="check-row"><div class="chk-dot">✓</div><span>{_esc(b4['c2'])}</span></div>
    </div>
  </div>

  <div id="s5" class="scene">
    <div class="headline">{_esc(b5['head_top'])}<br><span class="hl">{_esc(b5['head_hl'])}</span></div>
    <div class="card"><div class="card-head">{_esc(b5['card_head'])}</div><div class="card-body"><div class="big-num" style="color:#16a34a;">{_esc(b5['metric'])}</div><div class="sub-txt">{_esc(b5['sub'])}</div></div></div>
    <div id="ctaBtn" class="cta-pill">COMMENT "{_esc(spec.get('cta_word', 'SYSTEM'))}" 👇</div>
  </div>

  <div id="capBar" class="cap-bar">{cap_html(b1)}</div>
</div>
<script src="https://cdnjs.cloudflare.com/ajax/libs/gsap/3.12.5/gsap.min.js"></script>
<script>
(function() {{
  const tl = gsap.timeline({{ paused: true }});
  tl.to('#trackFill', {{ width: '100%', duration: {dur_total}, ease: 'none' }}, 0);
  tl.to('#trackDot', {{ left: '100%', duration: {dur_total}, ease: 'none' }}, 0);

  tl.to('#s1', {{ opacity: 0, duration: 0.2 }}, {t2 - 0.15});
  tl.to('#s2', {{ opacity: 1, duration: 0.25 }}, {t2});
  tl.to('#dangerOverlay', {{ opacity: 1, duration: 0.4 }}, {t2});
  tl.set('#sd2', {{ className: 's-dot active' }}, {t2});
  tl.set('#capBar', {{ innerHTML: {json.dumps(cap_html(b2))} }}, {t2});

  tl.to('#s2', {{ opacity: 0, duration: 0.2 }}, {t3 - 0.15});
  tl.to('#s3', {{ opacity: 1, duration: 0.25 }}, {t3});
  tl.set('#sd3', {{ className: 's-dot active' }}, {t3});
  tl.set('#capBar', {{ innerHTML: {json.dumps(cap_html(b3))} }}, {t3});

  tl.to('#dangerOverlay', {{ opacity: 0, duration: 0.4 }}, {t4});
  tl.to('#s3', {{ opacity: 0, duration: 0.2 }}, {t4 - 0.15});
  tl.to('#s4', {{ opacity: 1, duration: 0.25 }}, {t4});
  tl.set('#sd4', {{ className: 's-dot active' }}, {t4});
  tl.set('#capBar', {{ innerHTML: {json.dumps(cap_html(b4))} }}, {t4});
  tl.to('#pulseDot', {{ left: '100%', duration: 1.4, repeat: 2, ease: 'power1.inOut' }}, {t4 + 0.5});
  tl.to('#pulseDot2', {{ left: '100%', duration: 1.4, repeat: 2, ease: 'power1.inOut' }}, {t4 + 1.0});
  tl.to('#c1', {{ opacity: 1, y: 0, duration: 0.35, ease: 'back.out(1.5)' }}, {t4 + 2.4});
  tl.to('#c2', {{ opacity: 1, y: 0, duration: 0.35, ease: 'back.out(1.5)' }}, {t4 + 4.0});

  tl.to('#s4', {{ opacity: 0, duration: 0.2 }}, {t5 - 0.15});
  tl.to('#s5', {{ opacity: 1, duration: 0.25 }}, {t5});
  tl.set('#capBar', {{ innerHTML: {json.dumps(cap_html(b5))} }}, {t5});
  tl.from('#ctaBtn', {{ scale: 0.85, duration: 0.4, ease: 'back.out(1.8)' }}, {t5 + 0.4});

  window.__timelines = {{ main: tl }};
}})();
</script>
</body>
</html>
"""
    (proj_dir / "index.html").write_text(html, encoding="utf-8")
    (proj_dir / "hyperframes.json").write_text(
        json.dumps({"name": f"hf_story_ui_{reel_id}", "width": 1080, "height": 1920, "fps": 30, "duration": dur_total}, indent=2),
        encoding="utf-8",
    )

    out_mp4 = out_mp4.resolve()
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    out_mp4.unlink(missing_ok=True)

    ren = subprocess.run(
        [*hf_cmd, "render", str(proj_dir), "--output", str(out_mp4), "--workers", "1"],
        capture_output=True, text=True, timeout=240,
    )
    if ren.returncode != 0 or not out_mp4.exists():
        print(f"[StoryUIMotion] Render failed: {ren.stdout[:300]} {ren.stderr[:300]}", flush=True)
        return None

    _mix_real_sfx(out_mp4, full_vo, timings, total_dur)
    return out_mp4 if out_mp4.exists() and out_mp4.stat().st_size > 10_000 else None
