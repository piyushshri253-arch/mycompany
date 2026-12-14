"""Morning Viral Tech Interview Q&A Reel Agent (09:00 AM IST)."""

from __future__ import annotations

import asyncio
import base64
import json
import os
import shutil
import subprocess
from datetime import datetime
from pathlib import Path
from typing import Any

import httpx
from PIL import Image, ImageDraw, ImageFont

from src.agents.hyperframes_renderer import _normalize_tts_hinglish, render_hyperframes_nick_style
from src.agents.sound_designer import ensure_sound_library
from src.config import BASE_DIR, ELEVENLABS_API_KEY, OUTPUT_DIR
from src.integrations.instagram_api import is_instagram_configured, post_first_comment, publish_reel, upload_media_public
from src.integrations.youtube_api import is_youtube_configured, upload_youtube_video
from src.llm import call_llm_json, is_demo_mode

INTERVIEW_HISTORY_FILE = OUTPUT_DIR / "interview_history.json"
PENDING_DIR = OUTPUT_DIR / "pending"

_FALLBACK_QUESTIONS: list[dict[str, Any]] = [
    {
        "topic": "React useEffect Infinite Loop & Cleanup Trap",
        "stack": "React.js",
        "difficulty": "Intermediate / Senior",
        "question": "React mein useEffect infinite loop mein kyun chala jata hai aur cleanup function kab run hota hai?",
        "wrong_answer": "Dependency array mein object/array directly pass kar dena ya cleanup sirf unmount par samajhna.",
        "correct_answer": "Har render par naya object reference banta hai, aur cleanup har re-render se pehle aur unmount par run hota hai.",
        "code_lines": [
            "useEffect(() => {",
            "  const id = setInterval(sync, 1000);",
            "  return () => clearInterval(id);",
            "}, [userId]); // primitive dep only",
        ],
    },
    {
        "topic": "Python Mutable Default Argument Trap",
        "stack": "Python",
        "difficulty": "Beginner / Intermediate",
        "question": "Python interview mein 80% log is function ka output galat kyun batate hain: def add(x, items=[])?",
        "wrong_answer": "Har call par naya empty list [] create hota hai.",
        "correct_answer": "Default mutable list function definition ke time sirf ek baar banti hai aur har call mein share hoti hai. Fix: items=None use karo!",
        "code_lines": [
            "def add_item(x, items=None):",
            "    if items is None:",
            "        items = []",
            "    items.append(x); return items",
        ],
    },
    {
        "topic": "PostgreSQL N+1 Query Bottleneck",
        "stack": "PostgreSQL / Backend",
        "difficulty": "Intermediate / Senior",
        "question": "Aapka API local par fast hai par 1000 users aate hi slow kyun ho jata hai? (N+1 Query Trap)",
        "wrong_answer": "Sirf server RAM badha dena ya index ignore karna.",
        "correct_answer": "Loop ke andar DB query chalane se 1000+ roundtrips hote hain. JOIN ya selectinload() se 1 query mein solve karo!",
        "code_lines": [
            "# Bad: for u in users: db.query(Orders)",
            "# Good: Single eager JOIN query",
            "stmt = select(User).options(",
            "    selectinload(User.orders))",
        ],
    },
    {
        "topic": "JavaScript Event Loop: Microtask vs Macrotask",
        "stack": "JavaScript / Node.js",
        "difficulty": "Intermediate",
        "question": "JavaScript interview favourite: setTimeout(0) aur Promise.resolve() mein se pehle kaunsa print hoga?",
        "wrong_answer": "setTimeout(0) kyunki uska delay 0 milliseconds hai.",
        "correct_answer": "Promise.then() Microtask Queue mein jata hai, jo Call Stack khali hote hi Macrotask (setTimeout) se pehle execute hota hai!",
        "code_lines": [
            "setTimeout(() => console.log('A'), 0);",
            "Promise.resolve().then(() =>",
            "  console.log('B'));",
            "// Output: B, then A",
        ],
    },
]


def _load_history() -> list[str]:
    if INTERVIEW_HISTORY_FILE.exists():
        try:
            data = json.loads(INTERVIEW_HISTORY_FILE.read_text(encoding="utf-8"))
            if isinstance(data, list):
                return [str(x) for x in data]
        except Exception:
            pass
    return []


def _save_history(topics: list[str]) -> None:
    INTERVIEW_HISTORY_FILE.parent.mkdir(parents=True, exist_ok=True)
    INTERVIEW_HISTORY_FILE.write_text(json.dumps(topics[-80:], indent=2, ensure_ascii=False), encoding="utf-8")


def generate_interview_qa_script() -> dict[str, Any]:
    """Pick a fresh non-repeated Viral Tech Interview Q&A and format a 35-45s Reel script."""
    used = _load_history()
    qa: dict[str, Any] | None = None

    if not is_demo_mode():
        avoid_txt = ", ".join(used[-15:]) if used else "None"
        prompt = f"""You are a Senior Tech Interviewer & Educator for Piyush Srivastava (@codewithpiyush.ai).
Pick ONE viral, high-retention Tech Interview Question & Answer (rotating across React.js, Next.js, Python, JavaScript/TypeScript, Node.js, PostgreSQL, REST APIs, System Design, AI/RAG).
DO NOT repeat any of these previous topics: {avoid_txt}

Return a strict JSON object:
{{
  "topic": "Short crisp title (max 52 chars)",
  "stack": "e.g. Python / React / PostgreSQL / System Design",
  "difficulty": "Intermediate / Senior",
  "hook_spoken": "0-4s Hinglish scroll-stopping interview hook (NO hello guys, NO jargon overload)",
  "trap_spoken": "4-12s Hinglish explanation of the common wrong answer most candidates give",
  "answer_spoken": "12-26s Hinglish clear explanation of the exact right answer + why it works",
  "tip_spoken": "26-34s Hinglish interviewer bonus tip + CTA: Save this Reel & comment 'INTERVIEW' for full Q&A sheet!",
  "wrong_text": "Short 3-5 word wrong answer",
  "right_text": "Short 3-5 word right answer",
  "code_lines": ["line 1 (max 44 chars)", "line 2", "line 3", "line 4"],
  "caption": "2-3 line crisp caption with Save & Comment 'INTERVIEW' CTA",
  "hashtags": ["#TechInterview", "#CodingInterview", "#Python", "#ReactJS", "#FullStack", "#CodeWithPiyush"]
}}"""
        try:
            res = call_llm_json(prompt, system_role="Output strict JSON only. Accurate technical interview Q&A.")
            if isinstance(res, dict) and res.get("topic") and res.get("hook_spoken") and res.get("answer_spoken"):
                qa = res
        except Exception:
            qa = None

    if qa is None:
        unused = [q for q in _FALLBACK_QUESTIONS if q["topic"] not in used]
        pick = unused[0] if unused else _FALLBACK_QUESTIONS[len(used) % len(_FALLBACK_QUESTIONS)]
        qa = {
            "topic": pick["topic"],
            "stack": pick["stack"],
            "difficulty": pick["difficulty"],
            "hook_spoken": f"{pick['stack']} interview mein 90% candidates is ek sawaal par atak jate hain: {pick['question']}",
            "trap_spoken": f"Zyadaatar log yeh galti karte hain: {pick['wrong_answer']}",
            "answer_spoken": f"Asli jawab yeh hai: {pick['correct_answer']}",
            "tip_spoken": "Is Reel ko save kar lo next interview ke liye, aur comment mein INTERVIEW likho!",
            "wrong_text": "Common Wrong Answer",
            "right_text": "Production-Grade Fix",
            "code_lines": pick["code_lines"],
            "caption": f"{pick['topic']} 🎯\n\nSave this Reel for your next {pick['stack']} interview & comment 'INTERVIEW' for the Q&A sheet!",
            "hashtags": ["#TechInterview", "#CodingInterview", "#Python", "#ReactJS", "#FullStack", "#CodeWithPiyush"],
        }

    scenes = [
        {
            "scene_number": 1,
            "stage": "Interview Hook",
            "visual_mode": "ai_chat",
            "card_badge": f"{str(qa.get('stack', 'TECH')).upper()[:14]} INTERVIEW",
            "on_screen_text": str(qa["topic"])[:44],
            "card_metric": str(qa.get("difficulty", "Senior Level"))[:24],
            "spoken": qa["hook_spoken"],
        },
        {
            "scene_number": 2,
            "stage": "Common Trap",
            "layout_type": "before_after",
            "before_text": str(qa.get("wrong_text") or "Common Mistake")[:30],
            "after_text": str(qa.get("right_text") or "Exact Answer")[:30],
            "card_badge": "90% FAIL HERE",
            "on_screen_text": "Most Candidates Fail Here",
            "card_metric": "Avoid This Trap",
            "spoken": qa["trap_spoken"],
        },
        {
            "scene_number": 3,
            "stage": "Exact Code Answer",
            "layout_type": "terminal_code",
            "visual_mode": "code_editor",
            "code_lines": qa.get("code_lines") or ["// Clean verified solution"],
            "card_badge": "EXACT ANSWER",
            "on_screen_text": "Production Code Answer",
            "card_metric": "Interview Winner",
            "spoken": qa["answer_spoken"],
        },
        {
            "scene_number": 4,
            "stage": "Pro Tip & CTA",
            "layout_type": "cta_card",
            "card_badge": "SAVE + FOLLOW",
            "on_screen_text": "Save For Your Next Interview",
            "card_metric": 'Comment "INTERVIEW"',
            "cta_subtext": "Follow @codewithpiyush.ai for daily Q&A",
            "spoken": qa["tip_spoken"],
        },
    ]

    used.append(str(qa["topic"]))
    _save_history(used)

    return {
        "title": f"{qa['topic']} ({qa.get('stack', 'Tech')} Interview Q&A)",
        "duration_seconds": 38,
        "hook": qa["hook_spoken"],
        "scenes": scenes,
        "caption": qa.get("caption") or f"{qa['topic']}\n\nComment 'INTERVIEW' for full Q&A!",
        "hashtags": qa.get("hashtags") or ["#TechInterview", "#Coding", "#CodeWithPiyush"],
    }


def render_3d_character_interview_reel(script: dict[str, Any], out_mp4: Path) -> Path | None:
    """Compose a 1080x1920 3D Character Interview Reel using Google Flow clips, dual voices & synced cards."""
    clips_dir = BASE_DIR / "assets" / "interview_clips"
    boy_clip = clips_dir / "interviewer_talking.mp4"
    girl_clip = clips_dir / "candidate_talking.mp4"
    wide_clip = clips_dir / "discussion_wide.mp4"
    if not (boy_clip.exists() and girl_clip.exists()):
        return None
    if not wide_clip.exists():
        wide_clip = boy_clip

    import edge_tts

    work = OUTPUT_DIR / f"_i3d_work_{out_mp4.stem}"
    work.mkdir(parents=True, exist_ok=True)
    scenes = script.get("scenes") or []
    if not scenes:
        return None

    # 1. Dual-voice synthesis (Interviewer = Boy, Scene 2 Candidate = Girl)
    el_key = (ELEVENLABS_API_KEY or os.getenv("ELEVENLABS_API_KEY") or "").strip()
    beat_files: list[dict[str, Any]] = []
    cursor = 0.20

    def _font(sz: int, bold: bool = True) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
        for p in ([r"C:\Windows\Fonts\arialbd.ttf" if bold else r"C:\Windows\Fonts\arial.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"]):
            if os.path.exists(p):
                return ImageFont.truetype(p, sz)
        return ImageFont.load_default()

    with httpx.Client(timeout=30.0) as client:
        for idx, sc in enumerate(scenes):
            spoken = (sc.get("spoken") or sc.get("narration") or "").strip()
            is_girl = (idx == 1)
            el_voice = "hpp4J3VqNfWAUOO0d1Us" if is_girl else "dtb2DcRUiZX01F9bvBi0"
            edge_voice = "en-IN-NeerjaNeural" if is_girl else "en-IN-PrabhatNeural"
            mp3_p = work / f"vo_{idx}.mp3"

            ok_el = False
            if el_key and spoken:
                try:
                    tts_txt = _normalize_tts_hinglish(spoken, use_devanagari=True)
                    r = client.post(
                        f"https://api.elevenlabs.io/v1/text-to-speech/{el_voice}/with-timestamps",
                        headers={"xi-api-key": el_key, "Content-Type": "application/json"},
                        json={"text": tts_txt, "model_id": "eleven_multilingual_v2", "voice_settings": {"stability": 0.35, "similarity_boost": 0.78, "style": 0.55, "use_speaker_boost": True, "speed": 1.06}},
                    )
                    if r.is_success:
                        mp3_p.write_bytes(base64.b64decode(r.json()["audio_base64"]))
                        ok_el = True
                except Exception:
                    pass
            if not ok_el:
                edge_txt = _normalize_tts_hinglish(spoken, use_devanagari=False)
                asyncio.run(edge_tts.Communicate(edge_txt, edge_voice, rate="+6%").save(str(mp3_p)))

            pr = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(mp3_p)], capture_output=True, text=True, check=True)
            dur = max(2.0, float(pr.stdout.strip()))
            abs_s = round(cursor, 3)
            abs_e = round(cursor + dur, 3)
            beat_files.append({"idx": idx, "sc": sc, "mp3": mp3_p, "dur": dur, "absStart": abs_s, "absEnd": abs_e, "spoken": spoken, "is_girl": is_girl})
            cursor += dur + 0.18

    total_dur = round(cursor + 0.45, 3)

    # 2. Build scene-by-scene 1080x1920 segments (Top 1080x960 animated 3D clip + Bottom 1080x960 Card)
    seg_mp4s: list[Path] = []
    f_badge, f_title, f_sub, f_code = _font(24, True), _font(42, True), _font(28, False), _font(24, False)

    for bi, b in enumerate(beat_files):
        sc = b["sc"]
        idx = b["idx"]
        seg_dur = (beat_files[bi + 1]["absStart"] - b["absStart"]) if (bi + 1 < len(beat_files)) else (total_dur - b["absStart"])

        # Bottom card PNG (1080x960)
        card_png = work / f"card_{idx}.png"
        cimg = Image.new("RGB", (1080, 960), (15, 23, 42))
        cd = ImageDraw.Draw(cimg)
        accent = (245, 158, 11) if b["is_girl"] else (56, 189, 248)
        badge_bg = (180, 83, 9) if b["is_girl"] else (29, 78, 216)

        cd.rounded_rectangle([48, 36, 1032, 620], radius=26, fill=(30, 41, 59), outline=accent, width=3)
        badge_txt = str(sc.get("card_badge") or sc.get("stage") or "INTERVIEW").upper()[:24]
        cd.rounded_rectangle([84, 72, 84 + max(200, len(badge_txt) * 16 + 40), 120], radius=10, fill=badge_bg)
        cd.text((104, 83), badge_txt, font=f_badge, fill=(255, 255, 255))

        title_txt = str(sc.get("on_screen_text") or sc.get("card_title") or "Tech Interview Q&A")[:44]
        cd.text((84, 150), title_txt, font=f_title, fill=(255, 255, 255))

        sub_txt = str(sc.get("card_metric") or sc.get("cta_subtext") or "")[:48]
        if sub_txt:
            cd.text((84, 214), sub_txt, font=f_sub, fill=(203, 213, 225))

        code_lines = sc.get("code_lines") or []
        if code_lines:
            cd.rounded_rectangle([84, 274, 996, 560], radius=16, fill=(2, 6, 23), outline=(51, 65, 85), width=2)
            for li, cl in enumerate(code_lines[:5]):
                cd.text((108, 300 + li * 48), f"{li + 1}  {str(cl)[:44]}", font=f_code, fill=(226, 232, 240))
        elif sc.get("before_text") and sc.get("after_text"):
            cd.rounded_rectangle([84, 286, 520, 480], radius=16, fill=(69, 10, 10), outline=(239, 68, 68), width=2)
            cd.text((108, 308), "TRAP:", font=f_badge, fill=(252, 165, 165))
            cd.text((108, 354), str(sc["before_text"])[:22], font=f_sub, fill=(255, 255, 255))
            cd.rounded_rectangle([556, 286, 996, 480], radius=16, fill=(6, 78, 59), outline=(16, 185, 129), width=2)
            cd.text((580, 308), "FIX:", font=f_badge, fill=(110, 231, 183))
            cd.text((580, 354), str(sc["after_text"])[:22], font=f_sub, fill=(255, 255, 255))

        cimg.save(card_png)

        if idx == 0:
            src_vid, crop_vf = boy_clip, "crop=720:720:40:0,scale=1080:960,setsar=1"
        elif idx == 1:
            src_vid, crop_vf = girl_clip, "crop=720:720:520:0,scale=1080:960,setsar=1"
        else:
            src_vid, crop_vf = wide_clip, "scale=1080:608,pad=1080:960:0:176:#0f172a,setsar=1"

        seg_mp4 = work / f"seg_{idx}.mp4"
        subprocess.run(
            [
                "ffmpeg", "-y", "-loglevel", "error",
                "-stream_loop", "-1", "-i", str(src_vid),
                "-loop", "1", "-i", str(card_png),
                "-filter_complex",
                f"[0:v]{crop_vf},fps=30,format=yuv420p[top];"
                f"[1:v]fps=30,format=yuv420p[bot];"
                f"[top][bot]vstack=inputs=2,"
                f"drawbox=x=690:y=46:w=330:h=52:color=0x0f172a@0.88:t=fill,"
                f"drawbox=x=690:y=46:w=330:h=52:color=0x38bdf8@0.9:t=2,"
                f"drawtext=text='@codewithpiyush.ai':fontsize=26:fontcolor=white:x=712:y=60[v]",
                "-map", "[v]", "-t", f"{seg_dur:.3f}",
                "-c:v", "libx264", "-preset", "fast", "-crf", "20",
                str(seg_mp4),
            ],
            check=True,
        )
        seg_mp4s.append(seg_mp4)

    # 3. Concatenate segments, build VO track, burn .ass captions, mix ducked BGM
    v_list = work / "v_list.txt"
    v_list.write_text("\n".join(f"file '{p.resolve().as_posix()}'" for p in seg_mp4s), encoding="utf-8")
    merged_v = work / "merged_v.mp4"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(v_list), "-c", "copy", str(merged_v)], check=True)

    vo_inputs: list[str] = []
    vo_filters: list[str] = []
    vo_labels: list[str] = []
    for i, b in enumerate(beat_files):
        vo_inputs.extend(["-i", str(b["mp3"])])
        ms = max(0, int(round(b["absStart"] * 1000)))
        vo_filters.append(f"[{i}:a]aresample=44100,adelay={ms}|{ms}[a{i}]")
        vo_labels.append(f"[a{i}]")
    vo_filters.append(f"{''.join(vo_labels)}amix=inputs={len(beat_files)}:duration=longest:normalize=0[vo_out]")
    vo_full = work / "vo_full.mp3"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *vo_inputs, "-filter_complex", ";".join(vo_filters), "-map", "[vo_out]", "-c:a", "libmp3lame", "-q:a", "2", str(vo_full)], check=True)

    def _ass_t(t: float) -> str:
        return f"{int(t // 3600)}:{int((t % 3600) // 60):02d}:{int(t % 60):02d}.{min(99, int(round((t - int(t)) * 100))):02d}"

    ass_p = work / "caps.ass"
    ass_hdr = """[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,Arial,54,&H00FFFFFF,&H0000FFFF,&H0009090B,&H90020617,-1,0,0,0,100,100,0,0,1,4,2,2,70,70,190,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    ev: list[str] = []
    for b in beat_files:
        toks = b["spoken"].split()
        for i in range(0, len(toks), 4):
            ch = toks[i : i + 4]
            cs = b["absStart"] + b["dur"] * i / max(1, len(toks))
            ce = b["absStart"] + b["dur"] * (i + len(ch)) / max(1, len(toks))
            ev.append(f"Dialogue: 0,{_ass_t(cs)},{_ass_t(max(cs + 0.3, ce))},Default,,0,0,0,,{' '.join(ch)}")
    ass_p.write_text(ass_hdr + "\n".join(ev) + "\n", encoding="utf-8")

    bgm_path = str(ensure_sound_library()["tech_ambient_35s"][0])
    ass_esc = str(ass_p).replace("\\", "/").replace(":", "\\:")
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [
            "ffmpeg", "-y", "-loglevel", "error",
            "-i", str(merged_v), "-i", str(vo_full), "-i", bgm_path,
            "-filter_complex",
            f"[0:v]ass='{ass_esc}'[vout];"
            f"[1:a]aresample=44100,apad=whole_dur={total_dur:.3f},asplit=2[vosc][vomix];"
            f"[2:a]aresample=44100,aloop=loop=-1:size=2000000,atrim=0:{total_dur:.3f},volume=0.14[bgm];"
            f"[bgm][vosc]sidechaincompress=threshold=0.03:ratio=6:attack=50:release=300[bgmd];"
            f"[vomix][bgmd]amix=inputs=2:duration=first:dropout_transition=0,loudnorm=I=-14:TP=-1.5:LRA=7[aout]",
            "-map", "[vout]", "-map", "[aout]",
            "-c:v", "libx264", "-preset", "fast", "-crf", "20", "-c:a", "aac", "-b:a", "192k",
            "-t", f"{total_dur:.3f}", str(out_mp4),
        ],
        check=True,
    )
    shutil.rmtree(work, ignore_errors=True)
    return out_mp4 if out_mp4.exists() else None


def run_morning_interview_reel(publish: bool = True) -> dict[str, Any]:
    """Generate, render (using 3D animated clips if present, else HyperFrames), and publish the 09:00 AM IST Tech Interview Q&A Reel."""
    script = generate_interview_qa_script()
    PENDING_DIR.mkdir(parents=True, exist_ok=True)
    ts_id = int(datetime.now().strftime("%H%M%S")) % 900 + 700
    out_mp4 = PENDING_DIR / f"interview_reel_{ts_id}.mp4"
    reel_data = {"id": ts_id, "script": script}

    rendered = render_3d_character_interview_reel(script, out_mp4) or render_hyperframes_nick_style(reel_data, out_mp4)
    if not rendered or not rendered.exists():
        return {"ok": False, "error": "Interview reel render failed."}

    caption = f"{script.get('caption', '')}\n\n{' '.join(script.get('hashtags', []))}".strip()
    ig_id = None
    yt_res: dict[str, Any] = {}

    if publish and is_instagram_configured():
        pub_url = upload_media_public(rendered)
        cover_file = Path(__file__).resolve().parent.parent.parent / "assets" / "default_reel_cover.png"
        cover_url = upload_media_public(cover_file) if cover_file.exists() else ""
        ig_res = publish_reel(pub_url, caption, cover_url=cover_url)
        ig_id = ig_res.get("id")
        if ig_id:
            post_first_comment(str(ig_id), "Save this Reel & comment 'INTERVIEW' for the full Q&A cheat sheet! 🎯")

    if publish and is_youtube_configured():
        yt_res = upload_youtube_video(
            rendered,
            title=script["title"][:95],
            description=caption,
            tags=["TechInterview", "CodingInterview", "Python", "React", "AI", "Shorts"],
            is_short=True,
        )

    return {
        "ok": True,
        "title": script["title"],
        "mp4": str(rendered),
        "published_ig_id": ig_id,
        "published_yt_url": yt_res.get("url"),
    }
