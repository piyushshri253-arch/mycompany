"""Automatic @nick_saraev Style HyperFrames Project Generator & 9:16 Renderer."""

from __future__ import annotations

import asyncio
import base64
import html
import json
from pathlib import Path
import re
import shutil
import subprocess
from typing import Any

from src.config import ELEVENLABS_API_KEY, OUTPUT_DIR
from src.cost_logger import log_api_call

_ONES = ("zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine",
         "ten", "eleven", "twelve", "thirteen", "fourteen", "fifteen", "sixteen", "seventeen", "eighteen", "nineteen")
_TENS = ("", "", "twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety")


def _num_to_words(n: int) -> str:
    if n < 0:
        return "minus " + _num_to_words(-n)
    if n < 20:
        return _ONES[n]
    if n < 100:
        return _TENS[n // 10] + ("" if n % 10 == 0 else " " + _ONES[n % 10])
    if n < 1000:
        return _ONES[n // 100] + " hundred" + ("" if n % 100 == 0 else " " + _num_to_words(n % 100))
    if n < 1_000_000:
        return _num_to_words(n // 1000) + " thousand" + ("" if n % 1000 == 0 else " " + _num_to_words(n % 1000))
    return str(n)


def _normalize_tts_hinglish(text: str) -> str:
    """Convert raw digits, %, $, and tech acronyms into clean spoken words for natural Hinglish TTS."""
    t = (text or "").strip()
    t = re.sub(r"\$(\d[\d,]*)", lambda m: _num_to_words(int(m.group(1).replace(",", ""))) + " dollars", t)
    t = re.sub(r"(\d+)%", lambda m: _num_to_words(int(m.group(1))) + " percent", t)
    t = re.sub(r"\b20(\d{2})\b", lambda m: "twenty " + _num_to_words(int(m.group(1))), t)
    t = re.sub(r"\b(\d+)\.(\d+)\s*s\b", lambda m: f"{_num_to_words(int(m.group(1)))} point {_num_to_words(int(m.group(2)))} seconds", t)
    t = re.sub(r"\b(\d[\d,]*)\b", lambda m: _num_to_words(int(m.group(1).replace(",", ""))) if len(m.group(1).replace(",", "")) <= 6 else m.group(1), t)
    for acr, spoken in (
        (r"\bAPI\b", "A P I"), (r"\bAPIs\b", "A P Is"), (r"\bSQL\b", "S Q L"),
        (r"\bDB\b", "database"), (r"\bUI\b", "U I"), (r"\bPDF\b", "P D F"),
        (r"\bSaaS\b", "Sass"), (r"\bSMEs\b", "small businesses"), (r"\bSME\b", "small business"),
        (r"\bAP\b", "accounts payable"), (r"\bROI\b", "R O I"),
    ):
        t = re.sub(acr, spoken, t)
    return t


def _words_from_elevenlabs_alignment(alignment: dict[str, Any]) -> list[dict[str, Any]]:
    """Group ElevenLabs character-level timestamps into exact word start/end timings."""
    chars = alignment.get("characters") or []
    starts = alignment.get("character_start_times_seconds") or []
    ends = alignment.get("character_end_times_seconds") or []
    words: list[dict[str, Any]] = []
    cur_chars: list[str] = []
    w_start: float | None = None
    w_end: float = 0.0
    for ch, st, en in zip(chars, starts, ends):
        if ch.isspace():
            if cur_chars and w_start is not None:
                words.append({"text": "".join(cur_chars), "start": round(w_start, 3), "end": round(w_end, 3)})
                cur_chars = []
                w_start = None
        else:
            if w_start is None:
                w_start = float(st)
            cur_chars.append(ch)
            w_end = float(en)
    if cur_chars and w_start is not None:
        words.append({"text": "".join(cur_chars), "start": round(w_start, 3), "end": round(w_end, 3)})
    return words


def _generate_elevenlabs_with_timestamps(tts_text: str, out_mp3: Path, voice_id: str = "N09NFwYJJG9VSSgdLQbT") -> tuple[float, list[dict[str, Any]]]:
    """Generate ElevenLabs multilingual audio + exact word-level timestamps."""
    if not ELEVENLABS_API_KEY or not tts_text.strip():
        return 0.0, []
    import httpx

    url = f"https://api.elevenlabs.io/v1/text-to-speech/{voice_id}/with-timestamps"
    try:
        with httpx.Client(timeout=25.0) as client:
            resp = client.post(
                url,
                headers={"xi-api-key": ELEVENLABS_API_KEY, "Content-Type": "application/json"},
                json={
                    "text": tts_text.strip(),
                    "model_id": "eleven_multilingual_v2",
                    "voice_settings": {"stability": 0.28, "similarity_boost": 0.80, "style": 0.75, "use_speaker_boost": True, "speed": 1.12},
                },
            )
            if resp.is_success:
                data = resp.json()
                raw_audio = base64.b64decode(data.get("audio_base64") or "")
                if len(raw_audio) > 1000:
                    out_mp3.parent.mkdir(parents=True, exist_ok=True)
                    out_mp3.write_bytes(raw_audio)
                    log_api_call("elevenlabs", "tts_with_timestamps", model="eleven_multilingual_v2", cost_usd=0.0, status="ok", details=f"chars={len(tts_text)}")
                    words = _words_from_elevenlabs_alignment(data.get("alignment") or {})
                    ffprobe = shutil.which("ffprobe") or "ffprobe"
                    pr = subprocess.run([ffprobe, "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(out_mp3)], capture_output=True, text=True, timeout=10)
                    dur = float(pr.stdout.strip()) if (pr.returncode == 0 and pr.stdout.strip()) else (words[-1]["end"] if words else 4.0)
                    return max(1.2, dur), words
    except Exception as exc:
        log_api_call("elevenlabs", "tts_with_timestamps", model="eleven_multilingual_v2", cost_usd=0.0, status="error", details=str(exc))
    return 0.0, []

HYPERFRAMES_CLI_JS = Path(r"C:\Users\MORENA\.gemini\config\skills\hyperframes\scripts\plugin-cli.mjs")


def _find_hyperframes_cmd() -> list[str] | None:
    """Resolve HyperFrames CLI across Windows local skill and Linux/GitHub Actions."""
    hf_bin = shutil.which("hyperframes")
    if hf_bin:
        return [hf_bin]
    node = shutil.which("node")
    if node and HYPERFRAMES_CLI_JS.exists():
        return [node, str(HYPERFRAMES_CLI_JS)]
    return None


def is_hyperframes_available() -> bool:
    """Return True if HyperFrames CLI and FFmpeg are available."""
    return bool(_find_hyperframes_cmd() and shutil.which("ffmpeg"))


def _run_hf(args: list[str], cwd: Path, timeout: int = 240) -> subprocess.CompletedProcess[str]:
    base = _find_hyperframes_cmd() or ["hyperframes"]
    return subprocess.run(
        [*base, *args],
        cwd=str(cwd),
        capture_output=True,
        text=True,
        timeout=timeout,
    )


def _make_sfx(audio_dir: Path, ffmpeg: str) -> None:
    audio_dir.mkdir(parents=True, exist_ok=True)
    click_wav = audio_dir / "sfx_click.wav"
    whoosh_wav = audio_dir / "sfx_whoosh.wav"
    pop_wav = audio_dir / "sfx_pop.wav"
    if not click_wav.exists():
        subprocess.run(
            [ffmpeg, "-y", "-f", "lavfi", "-i", "sine=frequency=1100:duration=0.045",
             "-af", "afade=t=in:st=0:d=0.004,afade=t=out:st=0.015:d=0.03,volume=0.35", str(click_wav)],
            capture_output=True, timeout=10,
        )
    if not whoosh_wav.exists():
        subprocess.run(
            [ffmpeg, "-y", "-f", "lavfi", "-i", "anoisesrc=color=pink:duration=0.18:amplitude=0.4",
             "-af", "bandpass=f=900:w=600,afade=t=in:st=0:d=0.05,afade=t=out:st=0.08:d=0.10,volume=0.28", str(whoosh_wav)],
            capture_output=True, timeout=10,
        )
    if not pop_wav.exists():
        subprocess.run(
            [ffmpeg, "-y", "-f", "lavfi", "-i", "sine=frequency=820:duration=0.06",
             "-af", "afade=t=in:st=0:d=0.005,afade=t=out:st=0.02:d=0.04,volume=0.30", str(pop_wav)],
            capture_output=True, timeout=10,
        )


async def _synth_beats_audio(scenes: list[dict[str, Any]], audio_dir: Path, voice: str = "en-IN-PrabhatNeural", rate: str = "+4%") -> dict[str, Any]:
    import edge_tts

    ffmpeg = shutil.which("ffmpeg") or "ffmpeg"
    ffprobe = shutil.which("ffprobe") or "ffprobe"
    _make_sfx(audio_dir, ffmpeg)

    results: list[dict[str, Any]] = []
    cursor = 0.25
    for idx, sc in enumerate(scenes):
        raw_txt = (sc.get("spoken") or sc.get("narration") or sc.get("on_screen_text") or "AI Automation").strip()
        tts_txt = _normalize_tts_hinglish(raw_txt)
        bid = f"beat{idx}"
        out_mp3 = audio_dir / f"{bid}.mp3"
        words: list[dict[str, Any]] = []
        dur = 0.0

        # 1. Prefer ElevenLabs multilingual_v2 WITH EXACT TIMESTAMPS
        if ELEVENLABS_API_KEY and tts_txt:
            dur, words = _generate_elevenlabs_with_timestamps(tts_txt, out_mp3)

        # 2. Fallback to Indian Neural edge-tts at natural +4% cadence
        if dur <= 0.0:
            try:
                comm = edge_tts.Communicate(tts_txt, voice, rate=rate)
                with out_mp3.open("wb") as f:
                    async for chunk in comm.stream():
                        if chunk["type"] == "audio":
                            f.write(chunk["data"])
                        elif chunk["type"] == "WordBoundary":
                            st = chunk["offset"] / 10_000_000.0
                            du = chunk["duration"] / 10_000_000.0
                            words.append({"text": chunk["text"], "start": round(st, 3), "end": round(st + du, 3)})
                log_api_call("edge_tts", "hyperframes_vo", model=voice, cost_usd=0.0, status="ok")
            except Exception:
                pass

        if dur <= 0.0:
            dur = 4.0
            if out_mp3.exists() and out_mp3.stat().st_size > 500:
                pr = subprocess.run([ffprobe, "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(out_mp3)], capture_output=True, text=True, timeout=10)
                if pr.returncode == 0 and pr.stdout.strip():
                    dur = max(1.5, float(pr.stdout.strip()))

        if not words:
            toks = tts_txt.split() or ["Build"]
            weights = [max(2, len(t)) + 1.5 for t in toks]
            total_w = sum(weights)
            t_cur = 0.0
            for tk, wt in zip(toks, weights):
                w_dur = dur * (wt / total_w)
                words.append({"text": tk, "start": round(t_cur, 3), "end": round(t_cur + w_dur, 3)})
                t_cur += w_dur

        abs_start = round(cursor, 3)
        abs_end = round(cursor + dur, 3)
        for w in words:
            w["absStart"] = round(abs_start + w["start"], 3)
            w["absEnd"] = round(abs_start + w["end"], 3)

        results.append({
            "id": bid,
            "file": f"assets/audio/{bid}.mp3",
            "duration": round(dur, 3),
            "absStart": abs_start,
            "absEnd": abs_end,
            "words": words,
        })
        cursor += dur + 0.18

    total_duration = round(cursor + 0.45, 2)
    payload = {"totalDuration": total_duration, "beats": results}
    (audio_dir / "vo_timings.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return payload


def _build_scene_card_html(idx: int, sc: dict[str, Any], is_dark: bool, is_last: bool) -> str:
    """Build @nick_saraev style Figma-boxed UI card HTML mapped dynamically to scene content."""
    dark_cls = " dark" if is_dark else ""
    badge = html.escape((sc.get("card_badge") or sc.get("stage") or f"STEP {idx + 1}").upper()[:22])
    headline = html.escape((sc.get("on_screen_text") or sc.get("card_title") or "LIVE SYSTEM")[:46])
    metric = html.escape((sc.get("card_metric") or "100% Automated")[:28])
    layout = (sc.get("layout_type") or "").lower()

    handles = (
        '<span class="handle h-tl"></span><span class="handle h-tc"></span><span class="handle h-tr"></span>'
        '<span class="handle h-ml"></span><span class="handle h-mr"></span>'
        '<span class="handle h-bl"></span><span class="handle h-bc"></span><span class="handle h-br"></span>'
    )

    if idx == 0:
        inner = f"""
        <div class="tag-pill">{badge}</div>
        <div class="hook-headline">{headline}</div>
        <div class="hook-subline">{metric}</div>
        <div class="bar-chart">
          <div id="bar-0-1" class="bar" style="height:32%;"></div>
          <div id="bar-0-2" class="bar" style="height:48%;"></div>
          <div id="bar-0-3" class="bar" style="height:66%;"></div>
          <div id="bar-0-4" class="bar active" style="height:96%;"></div>
        </div>"""
    elif layout == "terminal_code" or sc.get("code_lines"):
        lines = sc.get("code_lines") or ["data = ai.parse(input_bytes)", "validated = Schema(**data)", "db.insert('records', validated)", "STATUS: 200 OK"]
        lines_html = "".join(
            f'<div id="tl-{idx}-{li}" class="term-line">$ {html.escape(str(ln)[:54])}</div>'
            for li, ln in enumerate(lines[:4])
        )
        inner = f"""
        <div class="mac-header">
          <span class="mac-dot" style="background:#ef4444;"></span>
          <span class="mac-dot" style="background:#f59e0b;"></span>
          <span class="mac-dot" style="background:#10b981;"></span>
          <span style="margin-left:10px;font-family:var(--font-mono);font-size:20px;color:#94a3b8;">pipeline.py • {badge}</span>
        </div>
        <div style="font-size:34px;font-weight:900;margin-bottom:18px;">{headline}</div>
        <div class="term-box">{lines_html}</div>
        <div class="status-pill"><span class="pulse-dot"></span>{metric}</div>"""
    elif layout == "before_after" or sc.get("before_text"):
        b_txt = html.escape((sc.get("before_text") or "Manual Copy-Paste")[:32])
        a_txt = html.escape((sc.get("after_text") or metric or "Automated Pipeline")[:32])
        inner = f"""
        <div style="font-size:36px;font-weight:900;margin-bottom:26px;">{headline}</div>
        <div class="cmp-grid">
          <div id="cmp-b-{idx}" class="cmp-card cmp-bad">
            <div class="cmp-tag">BEFORE</div>
            <div class="cmp-val">{b_txt}</div>
          </div>
          <div id="cmp-a-{idx}" class="cmp-card cmp-good">
            <div class="cmp-tag">AFTER</div>
            <div class="cmp-val">{a_txt}</div>
          </div>
        </div>
        <div class="status-pill" style="margin-top:24px;">{metric}</div>"""
    elif is_last or layout == "cta_card":
        inner = f"""
        <div class="tag-pill" style="background:var(--blue);">{badge}</div>
        <div style="font-size:44px;font-weight:900;line-height:1.12;margin-bottom:28px;">{headline}</div>
        <div id="cta-pill" class="cta-pill">💬 {metric}</div>
        <div style="margin-top:26px;font-size:24px;color:#64748b;font-weight:700;">Full architecture &amp; code sent directly</div>"""
    else:
        inner = f"""
        <div style="font-size:36px;font-weight:900;margin-bottom:28px;">{headline}</div>
        <div class="node-row">
          <div id="nd-{idx}-1" class="node-chip">1. INPUT</div>
          <svg width="70" height="24"><line id="ln-{idx}-1" x1="0" y1="12" x2="70" y2="12" stroke="#007BFF" stroke-width="4" stroke-dasharray="10 8"/></svg>
          <div id="nd-{idx}-2" class="node-chip node-active">2. AI ENGINE</div>
          <svg width="70" height="24"><line id="ln-{idx}-2" x1="0" y1="12" x2="70" y2="12" stroke="#007BFF" stroke-width="4" stroke-dasharray="10 8"/></svg>
          <div id="nd-{idx}-3" class="node-chip">3. LIVE DB</div>
        </div>
        <div class="check-list">
          <div id="ck-{idx}-1" class="check-item">✅ Verified Architecture</div>
          <div id="ck-{idx}-2" class="check-item">✅ Zero Manual Work</div>
          <div id="ck-{idx}-3" class="check-item">✅ {metric}</div>
        </div>"""

    return f"""
      <div id="beat-{idx}" class="stage-beat">
        <div class="beat-inner">
          <div class="figma-box{dark_cls}">
            <div class="figma-label">{badge}</div>
            {handles}
            {inner}
          </div>
        </div>
      </div>"""


def build_hyperframes_html(script: dict[str, Any], vo_data: dict[str, Any], out_html: Path) -> None:
    """Generate a self-contained 1080x1920 HyperFrames index.html following PRODUCTION_RULES.md."""
    beats = vo_data["beats"]
    total_dur = vo_data["totalDuration"]
    scenes = script.get("scenes") or []

    beat_cards_html: list[str] = []
    audio_tags: list[str] = []
    bg_tweens: list[str] = []
    beat_tweens: list[str] = []
    micro_tweens: list[str] = []
    cap_divs: list[str] = []
    cap_arr: list[str] = []

    cap_id = 0
    for idx, b in enumerate(beats):
        sc = scenes[idx] if idx < len(scenes) else {}
        start = b["absStart"]
        end = beats[idx + 1]["absStart"] if idx + 1 < len(beats) else total_dur
        is_dark = (idx % 2 == 1)
        is_last = (idx == len(beats) - 1)

        beat_cards_html.append(_build_scene_card_html(idx, sc, is_dark, is_last))
        audio_tags.append(f'<audio id="vo-{idx}" class="clip" src="{b["file"]}" data-start="{start:.3f}" data-duration="{b["duration"]:.3f}"></audio>')
        if idx > 0:
            sfx = "assets/audio/sfx_whoosh.wav" if idx % 2 == 1 else "assets/audio/sfx_click.wav"
            sfx_dur = "0.18" if idx % 2 == 1 else "0.045"
            audio_tags.append(f'<audio id="sfx-{idx}" class="clip" src="{sfx}" data-start="{max(0.0, start - 0.05):.3f}" data-duration="{sfx_dur}"></audio>')

        if idx > 0:
            bg_tweens.append(f'tl.to("#bg-navy", {{ opacity: {1 if is_dark else 0}, duration: 0.25 }}, {start:.2f});')

        beat_tweens.append(f'{{ sel: "#beat-{idx} .beat-inner", start: {start:.2f}, end: {end:.2f}, holdStart: {"true" if idx == 0 else "false"}, holdEnd: {"true" if is_last else "false"} }}')

        layout = (sc.get("layout_type") or "").lower()
        if idx == 0:
            for bi in range(1, 5):
                micro_tweens.append(f'tl.fromTo("#bar-0-{bi}", {{ scaleY: 0.15 }}, {{ scaleY: 1, duration: 0.45, ease: "power2.out" }}, {start + bi * 0.35:.2f});')
        elif layout == "terminal_code" or sc.get("code_lines"):
            for li in range(4):
                micro_tweens.append(f'tl.fromTo("#tl-{idx}-{li}", {{ opacity: 0, x: -16 }}, {{ opacity: 1, x: 0, duration: 0.28 }}, {start + 0.35 + li * 0.75:.2f});')
        elif layout == "before_after" or sc.get("before_text"):
            micro_tweens.append(f'tl.fromTo("#cmp-b-{idx}", {{ opacity: 0, x: -24 }}, {{ opacity: 1, x: 0, duration: 0.30 }}, {start + 0.25:.2f});')
            micro_tweens.append(f'tl.fromTo("#cmp-a-{idx}", {{ opacity: 0, x: 24 }}, {{ opacity: 1, x: 0, duration: 0.35, ease: "back.out(1.4)" }}, {start + 0.90:.2f});')
        elif is_last or layout == "cta_card":
            micro_tweens.append(f'tl.set("#cursor", {{ opacity: 1, x: 760, y: 950 }}, {start + 0.4:.2f});')
            micro_tweens.append(f'tl.to("#cursor", {{ x: 540, y: 760, duration: 0.65, ease: "power2.inOut" }}, {start + 0.45:.2f});')
            micro_tweens.append(f'tl.to("#cta-pill", {{ scale: 0.94, duration: 0.1 }}, {start + 1.15:.2f});')
            micro_tweens.append(f'tl.to("#cta-pill", {{ scale: 1.06, duration: 0.25, ease: "back.out(1.8)" }}, {start + 1.25:.2f});')
            micro_tweens.append(f'tl.to("#cursor", {{ opacity: 0, duration: 0.25 }}, {start + 2.2:.2f});')
        else:
            micro_tweens.append(f'tl.to("#ln-{idx}-1", {{ strokeDashoffset: -36, duration: 1.4, ease: "none" }}, {start + 0.4:.2f});')
            micro_tweens.append(f'tl.to("#ln-{idx}-2", {{ strokeDashoffset: -36, duration: 1.4, ease: "none" }}, {start + 0.8:.2f});')
            for ci in range(1, 4):
                micro_tweens.append(f'tl.fromTo("#ck-{idx}-{ci}", {{ opacity: 0, x: -20 }}, {{ opacity: 1, x: 0, duration: 0.26 }}, {start + 0.5 + ci * 0.65:.2f});')

        # Build 2-3 word kinetic caption chunks with #007BFF blue pill on last word
        words = b.get("words") or []
        for wi in range(0, len(words), 3):
            chunk = words[wi : wi + 3]
            if not chunk:
                continue
            c_start = chunk[0]["absStart"]
            c_end = max(c_start + 0.35, chunk[-1]["absEnd"] + 0.08)
            spans = []
            for ci_w, wobj in enumerate(chunk):
                wtxt = html.escape(wobj["text"])
                if ci_w == len(chunk) - 1:
                    spans.append(f'<span class="cap-pill">{wtxt}</span>')
                else:
                    spans.append(f'<span>{wtxt}</span>')
            cap_divs.append(f'<div id="cg-{cap_id}" class="cap-group">{" ".join(spans)}</div>')
            cap_arr.append(f'["#cg-{cap_id}", {c_start:.3f}, {c_end:.3f}]')
            cap_id += 1

    html_doc = f"""<!doctype html>
<html lang="en">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width=1080, height=1920" />
    <script src="https://cdn.jsdelivr.net/npm/gsap@3.15.0/dist/gsap.min.js"></script>
    <style>
      :root {{
        --cream: #f8f7f3;
        --navy: #0f2942;
        --ink: #0f172a;
        --blue: #007bff;
        --red: #ef4444;
        --green: #10b981;
        --font-display: "Inter", "Segoe UI", system-ui, sans-serif;
        --font-mono: "Consolas", monospace;
      }}
      * {{ margin: 0; padding: 0; box-sizing: border-box; }}
      html, body {{ width: 1080px; height: 1920px; overflow: hidden; background: var(--cream); font-family: var(--font-display); color: var(--ink); }}
      #root {{ position: relative; width: 1080px; height: 1920px; overflow: hidden; }}
      .bg-layer {{ position: absolute; inset: 0; z-index: 0; }}
      .bg-cream {{
        background-color: var(--cream);
        background-image: linear-gradient(to right, rgba(148,163,184,0.2) 1px, transparent 1px), linear-gradient(to bottom, rgba(148,163,184,0.2) 1px, transparent 1px),
          linear-gradient(to right, rgba(148,163,184,0.08) 1px, transparent 1px), linear-gradient(to bottom, rgba(148,163,184,0.08) 1px, transparent 1px);
        background-size: 144px 144px, 144px 144px, 36px 36px, 36px 36px;
      }}
      .bg-navy {{
        background-color: var(--navy);
        background-image: linear-gradient(to right, rgba(148,163,184,0.16) 1px, transparent 1px), linear-gradient(to bottom, rgba(148,163,184,0.16) 1px, transparent 1px);
        background-size: 144px 144px; opacity: 0;
      }}
      .compass-arc-1 {{ position: absolute; width: 1100px; height: 1100px; border: 2px dashed rgba(148,163,184,0.24); border-radius: 50%; top: -280px; right: -360px; z-index: 1; }}
      .ruler-left, .ruler-right {{ position: absolute; top: 0; bottom: 0; width: 24px; background-image: repeating-linear-gradient(to bottom, rgba(100,116,139,0.35) 0px, rgba(100,116,139,0.35) 2px, transparent 2px, transparent 24px); z-index: 2; }}
      .ruler-left {{ left: 0; }} .ruler-right {{ right: 0; }}
      .stage-beat {{ position: absolute; left: 110px; width: 860px; top: 230px; height: 860px; z-index: 10; }}
      .beat-inner {{ width: 100%; height: 100%; display: flex; flex-direction: column; justify-content: center; opacity: 0; }}
      #beat-0 .beat-inner {{ opacity: 1; }}
      .figma-box {{ position: relative; width: 100%; border: 3px solid var(--blue); background: #ffffff; padding: 40px; box-shadow: 0 24px 55px rgba(15,23,42,0.14); }}
      .figma-box.dark {{ background: #0b1628; color: #f8fafc; }}
      .handle {{ position: absolute; width: 14px; height: 14px; background: #ffffff; border: 3px solid var(--blue); }}
      .h-tl {{ top: -8px; left: -8px; }} .h-tc {{ top: -8px; left: 50%; margin-left: -7px; }} .h-tr {{ top: -8px; right: -8px; }}
      .h-ml {{ top: 50%; margin-top: -7px; left: -8px; }} .h-mr {{ top: 50%; margin-top: -7px; right: -8px; }}
      .h-bl {{ bottom: -8px; left: -8px; }} .h-bc {{ bottom: -8px; left: 50%; margin-left: -7px; }} .h-br {{ bottom: -8px; right: -8px; }}
      .figma-label {{ position: absolute; top: -36px; left: -3px; background: var(--blue); color: #ffffff; font-size: 20px; font-weight: 800; padding: 5px 14px; }}
      .tag-pill {{ display: inline-block; background: #0f172a; color: #ffffff; font-size: 22px; font-weight: 800; padding: 10px 20px; border-radius: 8px; margin-bottom: 18px; }}
      .hook-headline {{ font-size: 54px; font-weight: 900; line-height: 1.08; margin-bottom: 16px; }}
      .hook-subline {{ display: inline-block; background: var(--red); color: #ffffff; font-size: 40px; font-weight: 900; padding: 10px 24px; border-radius: 12px; margin-bottom: 36px; }}
      .bar-chart {{ display: flex; align-items: flex-end; gap: 20px; height: 210px; border-bottom: 3px solid #cbd5e1; }}
      .bar {{ flex: 1; background: #cbd5e1; border-radius: 10px 10px 0 0; transform-origin: bottom center; }}
      .bar.active {{ background: var(--blue); }}
      .mac-header {{ display: flex; align-items: center; gap: 10px; margin-bottom: 20px; }}
      .mac-dot {{ width: 14px; height: 14px; border-radius: 50%; display: inline-block; }}
      .term-box {{ background: #050a14; border: 1px solid #1e293b; border-radius: 12px; padding: 24px; font-family: var(--font-mono); font-size: 24px; line-height: 1.65; color: #e2e8f0; margin-bottom: 22px; }}
      .term-line {{ white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }}
      .status-pill {{ display: inline-flex; align-items: center; gap: 10px; background: rgba(16,185,129,0.16); color: #10b981; font-size: 24px; font-weight: 800; padding: 10px 20px; border-radius: 999px; }}
      .pulse-dot {{ width: 12px; height: 12px; border-radius: 50%; background: #10b981; }}
      .cmp-grid {{ display: grid; grid-template-columns: 1fr 1fr; gap: 20px; }}
      .cmp-card {{ padding: 26px; border-radius: 14px; }}
      .cmp-bad {{ background: rgba(239,68,68,0.14); border: 2px solid #ef4444; }}
      .cmp-good {{ background: rgba(16,185,129,0.16); border: 2px solid #10b981; }}
      .cmp-tag {{ font-size: 18px; font-weight: 800; letter-spacing: 0.08em; margin-bottom: 10px; }}
      .cmp-val {{ font-size: 32px; font-weight: 900; line-height: 1.2; }}
      .node-row {{ display: flex; align-items: center; justify-content: center; gap: 10px; margin: 26px 0 34px; }}
      .node-chip {{ background: #f1f5f9; color: #0f172a; border: 2px solid #cbd5e1; padding: 16px 20px; border-radius: 12px; font-size: 22px; font-weight: 800; }}
      .node-active {{ background: var(--blue); color: #ffffff; border-color: var(--blue); }}
      .check-list {{ display: flex; flex-direction: column; gap: 14px; font-size: 28px; font-weight: 800; }}
      .cta-pill {{ display: inline-block; background: var(--blue); color: #ffffff; font-size: 42px; font-weight: 900; padding: 18px 34px; border-radius: 16px; }}
      #cursor {{ position: absolute; z-index: 30; opacity: 0; pointer-events: none; }}
      #captions-layer {{ position: absolute; left: 90px; right: 90px; top: 1220px; height: 220px; display: flex; align-items: center; justify-content: center; z-index: 25; }}
      .cap-group {{ position: absolute; display: flex; flex-wrap: wrap; justify-content: center; align-items: center; gap: 14px; font-size: 52px; font-weight: 900; text-align: center; visibility: hidden; opacity: 0; color: #ffffff; background: rgba(15, 23, 42, 0.90); padding: 12px 26px; border-radius: 18px; box-shadow: 0 10px 28px rgba(15, 23, 42, 0.25); }}
      .cap-pill {{ background: var(--blue); color: #ffffff; padding: 6px 22px; border-radius: 14px; }}
    </style>
  </head>
  <body>
    <div id="root" data-composition-id="main" data-width="1080" data-height="1920" data-fps="30" data-duration="{total_dur:.2f}">
      <div class="bg-layer bg-cream"></div>
      <div id="bg-navy" class="bg-layer bg-navy"></div>
      <div class="compass-arc-1"></div>
      <div class="ruler-left"></div>
      <div class="ruler-right"></div>

      {"".join(beat_cards_html)}

      <div id="cursor">
        <svg width="48" height="48" viewBox="0 0 24 24" fill="#0f172a" stroke="#ffffff" stroke-width="1.5">
          <path d="M5 3l14 9-6 2-3 6z"/>
        </svg>
      </div>

      <div id="captions-layer">
        {"".join(cap_divs)}
      </div>

      {"".join(audio_tags)}
    </div>

    <script>
      window.__timelines = window.__timelines || {{}};
      const tl = gsap.timeline({{ paused: true }});
      {chr(10).join(bg_tweens)}
      const beats = [{", ".join(beat_tweens)}];
      beats.forEach((b) => {{
        if (!b.holdStart) {{
          tl.fromTo(b.sel, {{ opacity: 0, y: 34, scale: 0.96 }}, {{ opacity: 1, y: 0, scale: 1, duration: 0.25, ease: "power3.out" }}, b.start);
        }}
        if (!b.holdEnd) {{
          tl.to(b.sel, {{ opacity: 0, y: -20, duration: 0.16, ease: "power2.in" }}, b.end - 0.16);
        }}
      }});
      {chr(10).join(micro_tweens)}
      const caps = [{", ".join(cap_arr)}];
      caps.forEach(([sel, s, e]) => {{
        tl.set(sel, {{ visibility: "visible", opacity: 0, y: 12 }}, s);
        tl.to(sel, {{ opacity: 1, y: 0, duration: 0.10, ease: "power2.out" }}, s);
        tl.to(sel, {{ opacity: 0, duration: 0.08 }}, e - 0.08);
        tl.set(sel, {{ opacity: 0, visibility: "hidden" }}, e);
      }});
      window.__timelines["main"] = tl;
      tl.seek(0);
    </script>
  </body>
</html>"""
    out_html.write_text(html_doc, encoding="utf-8")


def render_hyperframes_nick_style(reel_data: dict[str, Any], out_mp4: Path, project_dir: Path | None = None, quality: str = "draft") -> Path | None:
    """Build a HyperFrames @nick_saraev blueprint project, validate via `check`, and render 9:16 MP4."""
    if not is_hyperframes_available():
        return None

    reel_id = int(reel_data.get("id", 1))
    script = reel_data.get("script") or {}
    scenes = script.get("scenes") or []
    if not scenes:
        return None

    proj_dir = project_dir or (OUTPUT_DIR / f"_hf_reel_{reel_id:03d}")
    proj_dir.mkdir(parents=True, exist_ok=True)
    audio_dir = proj_dir / "assets" / "audio"

    hf_json = proj_dir / "hyperframes.json"
    if not hf_json.exists():
        hf_json.write_text(json.dumps({"paths": {"blocks": "compositions", "components": "compositions/components", "assets": "assets"}, "media": {"autoProxy": True}, "authoringSkill": "hyperframes"}, indent=2), encoding="utf-8")

    vo_data = asyncio.run(_synth_beats_audio(scenes, audio_dir))
    build_hyperframes_html(script, vo_data, proj_dir / "index.html")

    chk = _run_hf(["check", "--json"], cwd=proj_dir, timeout=90)
    if chk.returncode != 0:
        return None

    out_mp4 = out_mp4.resolve()
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    out_mp4.unlink(missing_ok=True)
    ren = _run_hf(["render", "--quality", quality, "-o", str(out_mp4)], cwd=proj_dir, timeout=240)
    if ren.returncode == 0 and out_mp4.exists() and out_mp4.stat().st_size > 10_000:
        return out_mp4
    return None
