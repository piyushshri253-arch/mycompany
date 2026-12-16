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

from src.agents.hyperframes_renderer import _master_human_voice, _normalize_tts_hinglish, render_hyperframes_nick_style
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
            el_voice = "hpp4J3VqNfWAUOO0d1Us" if is_girl else "2qk7Tgw15D6YNXpGkjo5"
            edge_voice = "en-IN-NeerjaNeural" if is_girl else "en-IN-PrabhatNeural"
            mp3_p = work / f"vo_{idx}.mp3"

            ok_el = False
            if el_key and spoken:
                try:
                    tts_txt = _normalize_tts_hinglish(spoken, use_devanagari=True)
                    r = client.post(
                        f"https://api.elevenlabs.io/v1/text-to-speech/{el_voice}/with-timestamps",
                        headers={"xi-api-key": el_key, "Content-Type": "application/json"},
                        json={"text": tts_txt, "model_id": "eleven_v4", "voice_settings": {"stability": 0.28, "similarity_boost": 0.82, "style": 0.72, "use_speaker_boost": True, "speed": 1.07}},
                    )
                    if r.is_success:
                        mp3_p.write_bytes(base64.b64decode(r.json()["audio_base64"]))
                        ok_el = True
                except Exception:
                    pass
            if not ok_el:
                edge_txt = _normalize_tts_hinglish(spoken, use_devanagari=False)
                asyncio.run(edge_tts.Communicate(edge_txt, edge_voice, rate="+6%").save(str(mp3_p)))
            _master_human_voice(mp3_p)

            pr = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(mp3_p)], capture_output=True, text=True, check=True)
            dur = max(2.0, float(pr.stdout.strip()))
            abs_s = round(cursor, 3)
            abs_e = round(cursor + dur, 3)
            beat_files.append({"idx": idx, "sc": sc, "mp3": mp3_p, "dur": dur, "absStart": abs_s, "absEnd": abs_e, "spoken": spoken, "is_girl": is_girl})
            cursor += dur + 0.18

    total_dur = round(cursor + 0.45, 3)

    # 2. Extract crisp 9:16 portrait frames for HF Wav2Lip & build multi-cam 1080x1920 segments
    import textwrap

    def _lipsync_via_hf_wav2lip(frame_png: Path, audio_mp3: Path, out_ls_mp4: Path, timeout_sec: int = 75) -> bool:
        try:
            from concurrent.futures import ThreadPoolExecutor
            from gradio_client import Client, handle_file

            def _call() -> Any:
                c = Client("pragnakalp/Wav2lip-ZeroGPU")
                return c.predict(
                    input_image=handle_file(str(frame_png)),
                    input_audio=handle_file(str(audio_mp3)),
                    api_name="/run_infrence",
                )

            with ThreadPoolExecutor(max_workers=1) as ex:
                res = ex.submit(_call).result(timeout=timeout_sec)
            src = Path(res["video"] if isinstance(res, dict) and "video" in res else res)
            if src.exists():
                shutil.copy2(src, out_ls_mp4)
                return True
        except Exception as e:
            print(f"[interview_reel_agent] HF Wav2Lip fallback: {e}")
        return False

    boy_hq_png = work / "boy_hq.png"
    girl_hq_png = work / "girl_hq.png"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", "1.0", "-i", str(boy_clip), "-vframes", "1", "-vf", "crop=420:720:190:0,scale=720:1234:flags=lanczos", str(boy_hq_png)], check=True)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", "1.0", "-i", str(girl_clip), "-vframes", "1", "-vf", "crop=420:720:670:0,scale=720:1234:flags=lanczos", str(girl_hq_png)], check=True)

    seg_mp4s: list[Path] = []
    f_badge, f_title, f_sub, f_code = _font(22, True), _font(36, True), _font(25, False), _font(23, False)

    def _draw_wrapped(draw_obj: ImageDraw.ImageDraw, xy: tuple[int, int], text: str, font_obj: Any, fill: tuple[int, int, int], width_chars: int, line_h: int, max_lines: int = 3) -> int:
        lines = textwrap.wrap(text.strip(), width=width_chars)[:max_lines]
        y_cur = xy[1]
        for ln in lines:
            draw_obj.text((xy[0], y_cur), ln, font=font_obj, fill=fill)
            y_cur += line_h
        return y_cur

    def _render_cam_subclip(src_path: Path, ss_sec: float, sub_dur: float, mode: str, out_sub: Path) -> None:
        # mode: 'boy_ls' | 'girl_ls' | 'boy_cu' | 'girl_cu' | 'wide'
        if mode in ("boy_ls", "girl_ls"):
            # Upscale lip-synced 9:16 video cleanly with Lanczos + unsharp so face/lips stay crisp
            vf = (
                "scale=1156:2056:flags=lanczos,"
                "unsharp=5:5:1.1:5:5:0.0,"
                "crop=1080:1920:'(iw-1080)/2':'(ih-1920)/2 - 36*min(1,t/4)',"
                "setsar=1,fps=30,format=yuv420p"
            )
        elif mode == "boy_cu":
            vf = (
                "crop=420:720:190:0,"
                "scale=1156:2056:flags=lanczos,"
                "crop=1080:1920:'(iw-1080)/2':'(ih-1920)/2 - 40*min(1,t/4)',"
                "setsar=1,fps=30,format=yuv420p"
            )
        elif mode == "girl_cu":
            vf = (
                "crop=420:720:670:0,"
                "scale=1156:2056:flags=lanczos,"
                "crop=1080:1920:'(iw-1080)/2':'(ih-1920)/2 - 40*min(1,t/4)',"
                "setsar=1,fps=30,format=yuv420p"
            )
        else:
            vf = (
                "split=2[bg_in][fg_in];"
                "[bg_in]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,boxblur=24:4,eq=brightness=-0.22[bg];"
                "[fg_in]scale=1080:608:flags=lanczos,setsar=1[fg];"
                "[bg][fg]overlay=0:260,fps=30,format=yuv420p"
            )
        subprocess.run(
            [
                "ffmpeg", "-y", "-loglevel", "error",
                "-ss", f"{ss_sec:.2f}", "-stream_loop", "-1", "-i", str(src_path),
                "-t", f"{sub_dur:.3f}",
                "-vf", vf,
                "-an", "-c:v", "libx264", "-preset", "fast", "-crf", "19",
                str(out_sub),
            ],
            check=True,
        )

    wide_cursor = 0.0

    for bi, b in enumerate(beat_files):
        sc = b["sc"]
        idx = b["idx"]
        seg_dur = (beat_files[bi + 1]["absStart"] - b["absStart"]) if (bi + 1 < len(beat_files)) else (total_dur - b["absStart"])

        # Generate exact audio-synced lip-sync MP4 for this beat (with graceful fallback to moving clip)
        ls_mp4 = work / f"ls_beat_{idx}.mp4"
        src_png = girl_hq_png if b["is_girl"] else boy_hq_png
        has_ls = _lipsync_via_hf_wav2lip(src_png, b["mp3"], ls_mp4)

        # Full-frame RGBA glassmorphic overlay (top clear for 3D characters, lower-middle glass card)
        card_png = work / f"card_{idx}.png"
        cimg = Image.new("RGBA", (1080, 1920), (0, 0, 0, 0))
        cd = ImageDraw.Draw(cimg)
        accent = (245, 158, 11, 235) if b["is_girl"] else (56, 189, 248, 235)
        badge_bg = (180, 83, 9, 245) if b["is_girl"] else (29, 78, 216, 245)

        cd.rounded_rectangle([44, 1150, 1036, 1660], radius=26, fill=(15, 23, 42, 222), outline=accent, width=3)
        badge_txt = str(sc.get("card_badge") or sc.get("stage") or "INTERVIEW").upper()[:24]
        cd.rounded_rectangle([76, 1178, 76 + max(190, len(badge_txt) * 15 + 38), 1222], radius=10, fill=badge_bg)
        cd.text((94, 1188), badge_txt, font=f_badge, fill=(255, 255, 255, 255))

        title_txt = str(sc.get("on_screen_text") or sc.get("card_title") or "Tech Interview Q&A")
        y_after_title = _draw_wrapped(cd, (76, 1240), title_txt, f_title, (255, 255, 255, 255), width_chars=38, line_h=44, max_lines=2)

        sub_txt = str(sc.get("card_metric") or sc.get("cta_subtext") or "")
        if sub_txt:
            _draw_wrapped(cd, (76, y_after_title + 4), sub_txt, f_sub, (203, 213, 225, 255), width_chars=56, line_h=32, max_lines=2)

        code_lines = sc.get("code_lines") or []
        if code_lines:
            cd.rounded_rectangle([76, 1368, 1004, 1632], radius=16, fill=(2, 6, 23, 242), outline=(51, 65, 85, 255), width=2)
            for li, cl in enumerate(code_lines[:5]):
                cd.text((98, 1386 + li * 44), f"{li + 1}  {str(cl)[:46]}", font=f_code, fill=(226, 232, 240, 255))
        elif sc.get("before_text") and sc.get("after_text"):
            cd.rounded_rectangle([76, 1378, 524, 1620], radius=16, fill=(69, 10, 10, 235), outline=(239, 68, 68, 255), width=2)
            cd.text((98, 1396), "TRAP:", font=f_badge, fill=(252, 165, 165, 255))
            _draw_wrapped(cd, (98, 1434), str(sc["before_text"]), f_sub, (255, 255, 255, 255), width_chars=24, line_h=34, max_lines=4)

            cd.rounded_rectangle([556, 1378, 1004, 1620], radius=16, fill=(6, 78, 59, 235), outline=(16, 185, 129, 255), width=2)
            cd.text((578, 1396), "FIX:", font=f_badge, fill=(110, 231, 183, 255))
            _draw_wrapped(cd, (578, 1434), str(sc["after_text"]), f_sub, (255, 255, 255, 255), width_chars=24, line_h=34, max_lines=4)

        cimg.save(card_png)

        # Multi-cam sub-cuts synchronized to beat audio timestamps (exact lip-sync + moving wide cutaways)
        sub_clips: list[Path] = []
        offset = 0.0
        ci = 0
        while offset < seg_dur - 0.05:
            rem = seg_dur - offset
            chunk = min(3.8, rem) if rem > 4.8 else rem
            sub_p = work / f"sub_{idx}_{ci}.mp4"
            if has_ls and (ci % 2 == 0):
                # Exact lip-synced close-up sliced at the exact audio offset
                ls_mode = "girl_ls" if b["is_girl"] else "boy_ls"
                _render_cam_subclip(ls_mp4, min(offset, max(0.0, b["dur"] - 0.5)), chunk, ls_mode, sub_p)
            elif ci % 2 == 1:
                _render_cam_subclip(wide_clip, (wide_cursor + ci * 2.5) % 15.0, chunk, "wide", sub_p)
            else:
                fb_src = girl_clip if b["is_girl"] else boy_clip
                fb_mode = "girl_cu" if b["is_girl"] else "boy_cu"
                _render_cam_subclip(fb_src, 0.0, chunk, fb_mode, sub_p)
            sub_clips.append(sub_p)
            offset += chunk
            ci += 1
        wide_cursor = (wide_cursor + 4.5) % 15.0

        sub_list = work / f"sub_list_{idx}.txt"
        sub_list.write_text("\n".join(f"file '{p.resolve().as_posix()}'" for p in sub_clips), encoding="utf-8")
        cam_merged = work / f"cam_merged_{idx}.mp4"
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(sub_list), "-c", "copy", str(cam_merged)], check=True)

        seg_mp4 = work / f"seg_{idx}.mp4"
        subprocess.run(
            [
                "ffmpeg", "-y", "-loglevel", "error",
                "-i", str(cam_merged),
                "-loop", "1", "-i", str(card_png),
                "-filter_complex",
                "[0:v][1:v]overlay=0:0:shortest=1,"
                "drawbox=x=690:y=46:w=330:h=52:color=0x0f172a@0.88:t=fill,"
                "drawbox=x=690:y=46:w=330:h=52:color=0x38bdf8@0.9:t=2,"
                "drawtext=text='@codewithpiyush.ai':fontsize=26:fontcolor=white:x=712:y=60[v]",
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
Style: Default,Arial,62,&H00FFFFFF,&H0000FFFF,&H0009090B,&H90020617,-1,0,0,0,100,100,0,0,1,5,2,2,64,64,135,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    ev: list[str] = []
    for b in beat_files:
        toks = b["spoken"].split()
        for i in range(0, len(toks), 3):
            ch = toks[i : i + 3]
            cs = b["absStart"] + b["dur"] * i / max(1, len(toks))
            ce = b["absStart"] + b["dur"] * (i + len(ch)) / max(1, len(toks))
            ev.append(f"Dialogue: 0,{_ass_t(cs)},{_ass_t(max(cs + 0.28, ce))},Default,,0,0,0,,{' '.join(ch)}")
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
