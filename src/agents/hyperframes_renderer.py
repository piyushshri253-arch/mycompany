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


def _normalize_tts_hinglish(text: str, use_devanagari: bool = True) -> str:
    """Convert raw digits, %, $, tech tokens, and Hinglish spellings into clean spoken phonetics."""
    t = (text or "").strip()
    t = re.sub(r"\b24/7\b", "twenty four seven", t)
    t = re.sub(r"\b(\d+)x\b", lambda m: _num_to_words(int(m.group(1))) + " X", t, flags=re.IGNORECASE)
    t = re.sub(r"\b(\d+)k\b", lambda m: _num_to_words(int(m.group(1))) + " thousand", t, flags=re.IGNORECASE)
    t = re.sub(r"\$(\d[\d,]*)", lambda m: _num_to_words(int(m.group(1).replace(",", ""))) + " dollars", t)
    t = re.sub(r"(\d+)%", lambda m: _num_to_words(int(m.group(1))) + " percent", t)
    t = re.sub(r"\b20(\d{2})\b", lambda m: "twenty " + _num_to_words(int(m.group(1))), t)
    t = re.sub(r"\b(\d+)\.(\d+)\s*s\b", lambda m: f"{_num_to_words(int(m.group(1)))} point {_num_to_words(int(m.group(2)))} seconds", t)
    t = re.sub(r"\b(\d[\d,]*)\b", lambda m: _num_to_words(int(m.group(1).replace(",", ""))) if len(m.group(1).replace(",", "")) <= 6 else m.group(1), t)
    t = re.sub(r"\bNext\.?js\b", "Next J S", t, flags=re.IGNORECASE)
    t = re.sub(r"\bNode\.?js\b", "Node J S", t, flags=re.IGNORECASE)
    t = re.sub(r"\bReact\.?js\b", "React J S", t, flags=re.IGNORECASE)
    t = re.sub(r"\bPostgreSQL\b", "Postgres Q L", t, flags=re.IGNORECASE)
    t = re.sub(r"\bGitHub\b", "Git Hub", t, flags=re.IGNORECASE)
    t = re.sub(r"\bChatGPT\b", "Chat G P T", t, flags=re.IGNORECASE)
    t = re.sub(r"\bn8n\b", "n 8 n", t, flags=re.IGNORECASE)
    t = re.sub(r"\bJSON\b", "Jayson", t, flags=re.IGNORECASE)
    t = re.sub(r"\bvs\.?\b", "versus", t, flags=re.IGNORECASE)
    for acr, spoken in (
        (r"\bAI\b", "A I"), (r"\bML\b", "M L"), (r"\bPR\b", "P R"),
        (r"\bAPI\b", "A P I"), (r"\bAPIs\b", "A P Is"), (r"\bSQL\b", "S Q L"),
        (r"\bCLI\b", "C L I"), (r"\bLLM\b", "L L M"), (r"\bAWS\b", "A W S"),
        (r"\bDB\b", "database"), (r"\bUI\b", "U I"), (r"\bUX\b", "U X"), (r"\bPDF\b", "P D F"),
        (r"\bSaaS\b", "Sass"), (r"\bSMEs\b", "small businesses"), (r"\bSME\b", "small business"),
        (r"\bAP\b", "accounts payable"), (r"\bROI\b", "R O I"), (r"\bCAC\b", "C A C"), (r"\bROAS\b", "R O A S"),
    ):
        t = re.sub(acr, spoken, t)

    if not use_devanagari:
        return t
    # Convert Romanized Hindi words to Devanagari so ElevenLabs uses authentic Indian Hindi
    # phonetics instead of English pronunciation on Hindi words.
    _ROMAN_TO_DEV = {
        "yeh": "ये", "ye": "ये", "woh": "वो", "wo": "वो", "hai": "है", "hain": "हैं", "ho": "हो",
        "hua": "हुआ", "hui": "हुई", "hue": "हुए", "tha": "था", "thi": "थी", "the": "थे",
        "mera": "मेरा", "meri": "मेरी", "mere": "मेरे", "aapka": "आपका", "aapki": "आपकी", "aapke": "आपके",
        "humara": "हमारा", "hamara": "हमारा", "tumhara": "तुम्हारा", "tumhe": "तुम्हें",
        "aapko": "आपको", "mujhe": "मुझे", "hume": "हमें", "unhe": "उन्हें", "unko": "उनको", "isko": "इसको", "usko": "उसको",
        "kaise": "कैसे", "kaisa": "कैसा", "kaisi": "कैसी", "kya": "क्या", "kyu": "क्यूँ", "kyun": "क्यूँ",
        "kyuki": "क्यूँकि", "kyunki": "क्यूँकि", "kab": "कब", "kaun": "कौन", "kahan": "कहाँ", "kaha": "कहा",
        "kitna": "कितना", "kitni": "कितनी", "kitne": "कितने", "kisne": "किसने", "kisko": "किसको", "kiska": "किसका",
        "aur": "और", "ya": "या", "par": "पर", "mein": "में", "me": "में", "se": "से", "ko": "को",
        "ka": "का", "ki": "की", "ke": "के", "ne": "ने", "nahi": "नहीं", "na": "ना", "mat": "मत", "bhi": "भी",
        "sabse": "सबसे", "pehle": "पहले", "phir": "फिर", "fir": "फिर", "abhi": "अभी", "ab": "अब", "tabhi": "तभी",
        "karo": "करो", "karna": "करना", "karne": "करने", "karke": "करके", "karta": "करता", "karti": "करती", "karte": "करते",
        "kiya": "किया", "kiye": "किये", "liya": "लिया", "diya": "दिया", "gaya": "गया", "gayi": "गई", "gaye": "गये",
        "hota": "होता", "hoti": "होती", "hote": "होते", "rha": "रहा", "raha": "रहा", "rahi": "रही", "rahe": "रहे",
        "wala": "वाला", "waala": "वाला", "wali": "वाली", "wale": "वाले", "liye": "लिए", "saath": "साथ", "sath": "साथ",
        "bina": "बिना", "bilkul": "बिल्कुल", "ekdum": "एकदम", "seedha": "सीधा", "seedhe": "सीधे", "turant": "तुरंत",
        "poora": "पूरा", "puri": "पूरी", "poori": "पूरी", "pura": "पूरा", "saara": "सारा", "saari": "सारी", "saare": "सारे",
        "roz": "रोज़", "subah": "सुबह", "raat": "रात", "din": "दिन", "aaj": "आज", "kal": "कल", "samay": "समय", "waqt": "वक़्त",
        "apne": "अपने", "apna": "अपना", "apni": "अपनी", "aap": "आप", "aapne": "आपने", "maine": "मैंने", "humne": "हमने", "khud": "खुद",
        "dekh": "देख", "dekho": "देखो", "dekha": "देखा", "samjh": "समझ", "samjho": "समझो", "samjha": "समझा",
        "sun": "सुन", "suno": "सुनो", "bol": "बोल", "bolo": "बोलो", "bata": "बता", "batao": "बताओ", "bataun": "बताऊँ",
        "soch": "सोच", "socho": "सोचो", "jaan": "जान", "jaano": "जानो", "maan": "मान", "maano": "मानो",
        "chahiye": "चाहिए", "chaiye": "चाहिए", "jaise": "जैसे", "taaki": "ताकि", "taki": "ताकि", "toh": "तो", "to": "तो",
        "jab": "जब", "tab": "तब", "agar": "अगर", "isliye": "इसलिए", "matlab": "मतलब",
        "yahan": "यहाँ", "wahan": "वहाँ", "idhar": "इधर", "udhar": "उधर", "andar": "अंदर", "bahar": "बाहर",
        "upar": "ऊपर", "neeche": "नीचे", "aage": "आगे", "peeche": "पीछे", "samne": "सामने",
        "isse": "इससे", "uske": "उसके", "iske": "इसके", "baad": "बाद", "itna": "इतना", "itni": "इतनी", "itne": "इतने",
        "sirf": "सिर्फ", "bas": "बस", "zyada": "ज़्यादा", "jyada": "ज़्यादा", "zyadatar": "ज़्यादातर", "kam": "कम",
        "ek": "एक", "do": "दो", "teen": "तीन", "chaar": "चार", "paanch": "पाँच", "das": "दस", "sau": "सौ", "hazaar": "हज़ार",
        "har": "हर", "sab": "सब", "kuch": "कुछ", "koi": "कोई", "kisi": "किसी",
        "banao": "बनाओ", "banata": "बनाता", "banati": "बनाती", "bana": "बना", "banaya": "बनाया",
        "kar": "कर", "dikha": "दिखा", "dikhao": "दिखाओ", "dikhata": "दिखाता",
        "likh": "लिख", "likho": "लिखो", "likha": "लिखा", "likhta": "लिखता",
        "milta": "मिलता", "milti": "मिलती", "mila": "मिला", "aata": "आता", "aati": "आती", "aaya": "आया",
        "jaata": "जाता", "jaati": "जाती", "jaate": "जाते", "chalta": "चलता", "chalti": "चलती", "chalte": "चलते", "chala": "चला",
        "vrna": "वरना", "warna": "वरना", "lekin": "लेकिन", "magar": "मगर", "bahut": "बहुत", "bohot": "बहुत",
        "bhai": "भाई", "yaar": "यार", "dost": "दोस्त", "log": "लोग", "logon": "लोगों", "duniya": "दुनिया",
        "ruko": "रुको", "ruk": "रुक", "jao": "जाओ", "aao": "आओ", "lao": "लाओ", "rakho": "रखो", "chhodo": "छोड़ो", "pakdo": "पकड़ो",
        "khul": "खुल", "band": "बंद", "chalu": "चालू", "shuru": "शुरू", "khatam": "खत्म",
        "pata": "पता", "kaam": "काम", "paisa": "पैसा", "paise": "पैसे", "ghante": "घंटे", "ghanton": "घंटों",
        "sach": "सच", "jhooth": "झूठ", "asli": "असली", "nakli": "नकली", "sahi": "सही", "galat": "गलत", "galti": "ग़लती",
        "accha": "अच्छा", "achha": "अच्छा", "bura": "बुरा", "mast": "मस्त", "zabardast": "ज़बरदस्त", "khatarnak": "खतरनाक",
        "aasan": "आसान", "mushkil": "मुश्किल", "tez": "तेज़", "jaldi": "जल्दी", "bada": "बड़ा", "badi": "बड़ी", "bade": "बड़े",
        "chota": "छोटा", "choti": "छोटी", "naya": "नया", "nayi": "नयी", "naye": "नये", "purana": "पुराना",
        "fayda": "फायदा", "nuksan": "नुकसान", "tareeka": "तरीका", "tarika": "तरीका", "bharosa": "भरोसा", "pakka": "पक्का",
        "haath": "हाथ", "dimag": "दिमाग", "phas": "फँस", "phasta": "फँसता", "lagta": "लगता", "lagti": "लगती", "laga": "लगा",
        "chahte": "चाहते", "chahta": "चाहता", "sakte": "सकते", "sakta": "सकता", "sakti": "सकती", "padta": "पड़ता", "padega": "पड़ेगा",
    }
    def _dev_sub(m: re.Match[str]) -> str:
        w = m.group(0)
        return _ROMAN_TO_DEV.get(w.lower(), w)
    t = re.sub(r"\b[a-zA-Z]+\b", _dev_sub, t)
    # Add subtle human cadence pauses after punchy hook words if no punctuation follows
    t = re.sub(r"^(रुको|सुनो|देखो|सोचो|भाई|सच बताऊँ)\s+", r"\1... ", t)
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


def _master_human_voice(audio_path: Path) -> None:
    """Apply natural podcast-mic warmth, de-ess synthetic TTS sibilance, and gentle -15 LUFS mastering."""
    if not audio_path.exists() or audio_path.stat().st_size < 1000:
        return
    ffmpeg = shutil.which("ffmpeg") or "ffmpeg"
    tmp_p = audio_path.with_suffix(".master.mp3")
    af = (
        "highpass=f=80,"
        "equalizer=f=150:width_type=o:width=1.2:g=2.0,"
        "equalizer=f=2800:width_type=o:width=1.4:g=1.5,"
        "equalizer=f=6500:width_type=o:width=1.0:g=-2.0,"
        "acompressor=threshold=-16dB:ratio=2.0:attack=12:release=120:makeup=1.5,"
        "loudnorm=I=-15:TP=-1.5:LRA=8"
    )
    try:
        pr = subprocess.run(
            [ffmpeg, "-y", "-i", str(audio_path), "-af", af, "-c:a", "libmp3lame", "-b:a", "192k", str(tmp_p)],
            capture_output=True, text=True, timeout=15, check=False,
        )
        if pr.returncode == 0 and tmp_p.exists() and tmp_p.stat().st_size > 1000:
            tmp_p.replace(audio_path)
        elif tmp_p.exists():
            tmp_p.unlink(missing_ok=True)
    except Exception:
        if tmp_p.exists():
            tmp_p.unlink(missing_ok=True)


def _generate_elevenlabs_with_timestamps(tts_text: str, out_mp3: Path, voice_id: str = "2qk7Tgw15D6YNXpGkjo5") -> tuple[float, list[dict[str, Any]]]:
    """Generate expressive human ElevenLabs v4 audio (Neil - Confident) + exact word-level timestamps."""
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
                    "model_id": "eleven_v4",
                    "voice_settings": {"stability": 0.35, "similarity_boost": 0.85, "style": 0.45, "use_speaker_boost": True, "speed": 1.00},
                },
            )
            if resp.is_success:
                data = resp.json()
                raw_audio = base64.b64decode(data.get("audio_base64") or "")
                if len(raw_audio) > 1000:
                    out_mp3.parent.mkdir(parents=True, exist_ok=True)
                    out_mp3.write_bytes(raw_audio)
                    _master_human_voice(out_mp3)
                    log_api_call("elevenlabs", "tts_with_timestamps", model="eleven_v4", cost_usd=0.0, status="ok", details=f"chars={len(tts_text)}")
                    words = _words_from_elevenlabs_alignment(data.get("alignment") or {})
                    ffprobe = shutil.which("ffprobe") or "ffprobe"
                    pr = subprocess.run([ffprobe, "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(out_mp3)], capture_output=True, text=True, timeout=10)
                    dur = float(pr.stdout.strip()) if (pr.returncode == 0 and pr.stdout.strip()) else (words[-1]["end"] if words else 4.0)
                    return max(1.2, dur), words
    except Exception as exc:
        log_api_call("elevenlabs", "tts_with_timestamps", model="eleven_v4", cost_usd=0.0, status="error", details=str(exc))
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


def _align_display_words(raw_txt: str, tts_words: list[dict[str, Any]], total_dur: float) -> list[dict[str, Any]]:
    """Map TTS spoken timestamps back onto original written words (e.g. 'S Q L' -> 'SQL')."""
    raw_tokens = [t for t in raw_txt.split() if t.strip()]
    if not raw_tokens:
        return tts_words
    if not tts_words:
        weights = [max(2, len(t)) + 1.5 for t in raw_tokens]
        tot = sum(weights)
        cur = 0.0
        out: list[dict[str, Any]] = []
        for tk, wt in zip(raw_tokens, weights):
            wd = total_dur * (wt / tot)
            out.append({"text": tk, "start": round(cur, 3), "end": round(cur + wd, 3)})
            cur += wd
        return out

    # Expand each raw token via _normalize_tts_hinglish to know how many TTS words it produced
    mapped: list[dict[str, Any]] = []
    t_idx = 0
    for r_tok in raw_tokens:
        spoken_count = max(1, len(_normalize_tts_hinglish(r_tok).split()))
        if t_idx >= len(tts_words):
            prev_end = mapped[-1]["end"] if mapped else 0.0
            mapped.append({"text": r_tok, "start": prev_end, "end": min(total_dur, prev_end + 0.25)})
            continue
        end_idx = min(len(tts_words) - 1, t_idx + spoken_count - 1)
        mapped.append({
            "text": r_tok,
            "start": tts_words[t_idx]["start"],
            "end": tts_words[end_idx]["end"],
        })
        t_idx = end_idx + 1
    return mapped


async def _synth_beats_audio(scenes: list[dict[str, Any]], audio_dir: Path, voice: str = "en-IN-PrabhatNeural", rate: str = "+4%") -> dict[str, Any]:
    import edge_tts

    ffmpeg = shutil.which("ffmpeg") or "ffmpeg"
    ffprobe = shutil.which("ffprobe") or "ffprobe"
    _make_sfx(audio_dir, ffmpeg)

    results: list[dict[str, Any]] = []
    cursor = 0.25
    for idx, sc in enumerate(scenes):
        raw_txt = (sc.get("spoken") or sc.get("narration") or sc.get("on_screen_text") or "AI Automation").strip()
        tts_source = (sc.get("spoken_tts") or raw_txt).strip()
        tts_txt = _normalize_tts_hinglish(tts_source, use_devanagari=True)
        edge_txt = _normalize_tts_hinglish(raw_txt, use_devanagari=False)
        bid = f"beat{idx}"
        out_mp3 = audio_dir / f"{bid}.mp3"
        tts_words: list[dict[str, Any]] = []
        dur = 0.0

        # 1. Prefer ElevenLabs multilingual_v2 WITH EXACT TIMESTAMPS
        if ELEVENLABS_API_KEY and tts_txt:
            dur, tts_words = _generate_elevenlabs_with_timestamps(tts_txt, out_mp3)

        # 2. Fallback to Indian Neural edge-tts at natural +4% cadence
        if dur <= 0.0:
            try:
                comm = edge_tts.Communicate(edge_txt, voice, rate=rate)
                with out_mp3.open("wb") as f:
                    async for chunk in comm.stream():
                        if chunk["type"] == "audio":
                            f.write(chunk["data"])
                        elif chunk["type"] == "WordBoundary":
                            st = chunk["offset"] / 10_000_000.0
                            du = chunk["duration"] / 10_000_000.0
                            tts_words.append({"text": chunk["text"], "start": round(st, 3), "end": round(st + du, 3)})
                log_api_call("edge_tts", "hyperframes_vo", model=voice, cost_usd=0.0, status="ok")
            except Exception:
                pass

        if dur <= 0.0:
            dur = 4.0
            if out_mp3.exists() and out_mp3.stat().st_size > 500:
                pr = subprocess.run([ffprobe, "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(out_mp3)], capture_output=True, text=True, timeout=10)
                if pr.returncode == 0 and pr.stdout.strip():
                    dur = max(1.5, float(pr.stdout.strip()))

        words = _align_display_words(raw_txt, tts_words, dur)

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


def _select_scene_ui_component(idx: int, sc: dict[str, Any], is_last: bool, prev_comp: str) -> str:
    """Intelligent Creative Director: map sentence narration & hints to a distinct realistic UI component."""
    if is_last:
        return "cta_card"
    blob = " ".join(
        str(sc.get(k) or "") for k in ("spoken", "narration", "on_screen_text", "visual_concept", "layout_type")
    ).lower()

    if sc.get("code_lines"):
        cand = "code_editor"
    elif sc.get("before_text") or any(k in blob for k in ("before", "manual", "mistake", "vs", "slips", "vulnerable")):
        cand = "split_compare"
    elif any(k in blob for k in ("mobile", "phone", "app screen", "notification", "whatsapp", "alert")):
        cand = "mobile_ui"
    elif any(k in blob for k in ("percent", "%", "$", "rupee", "revenue", "growth", "metric", "dashboard", "roi", "save", "drop")):
        cand = "saas_dashboard"
    elif any(k in blob for k in ("code", "python", "sql", "script", "terminal", "langgraph", "bug", "patch", "function")):
        cand = "code_editor"
    elif any(k in blob for k in ("website", "browser", "next.js", "nextjs", "page", "url", "landing", "web app")):
        cand = "browser_mockup"
    elif any(k in blob for k in ("ai ", "agent", "llm", "prompt", "claude", "chatgpt", "model", "neural")):
        cand = "ai_chat"
    else:
        cand = "process_diagram"

    if cand == prev_comp:
        rotation = ("saas_dashboard", "ai_chat", "browser_mockup", "code_editor", "process_diagram", "mobile_ui", "split_compare")
        for alt in rotation:
            if alt != prev_comp:
                return alt
    return cand


def _build_scene_card_html(
    idx: int,
    sc: dict[str, Any],
    ui_comp: str,
    is_dark: bool,
    sem: dict[str, Any] | None = None,
    custom_inner: str | None = None,
) -> str:
    """Automatic UI Design Engine: render realistic HTML/CSS/SVG UI components (100% faceless)."""
    from src.agents.asset_manager import get_svg_icon
    from src.agents.semantic_visual_engine import build_semantic_visual_html

    dark_cls = " dark" if is_dark else ""
    badge = html.escape((sc.get("card_badge") or sc.get("stage") or f"STEP {idx + 1}").upper()[:22])
    headline = html.escape((sc.get("on_screen_text") or sc.get("card_title") or "LIVE SYSTEM")[:46])
    metric = html.escape((sc.get("card_metric") or "100% Automated")[:28])
    narration = html.escape((sc.get("spoken") or sc.get("narration") or headline)[:95])
    icon_svg = get_svg_icon(f"{badge} {headline} {narration}")

    handles = (
        '<span class="handle h-tl"></span><span class="handle h-tc"></span><span class="handle h-tr"></span>'
        '<span class="handle h-ml"></span><span class="handle h-mr"></span>'
        '<span class="handle h-bl"></span><span class="handle h-bc"></span><span class="handle h-br"></span>'
    )

    sem_html = build_semantic_visual_html(idx, sem, sc, icon_svg, is_dark=is_dark) if (sem and not custom_inner) else None
    if custom_inner:
        inner = custom_inner
    elif sem_html is not None:
        inner = sem_html
    elif ui_comp == "code_editor":
        lines = sc.get("code_lines") or [
            "def run_pipeline(topic: str):",
            "    plan = ai_director.analyze(topic)",
            "    ui = engine.build_live_ui(plan)",
            "    return renderer.export_hd(ui)",
        ]
        lines_html = "".join(
            f'<div id="tl-{idx}-{li}" class="term-line"><span class="ln">{li + 1}</span> {html.escape(str(ln)[:48])}</div>'
            for li, ln in enumerate(lines[:4])
        )
        inner = f"""
        <div class="mac-header">
          <span class="mac-dot" style="background:#ef4444;"></span>
          <span class="mac-dot" style="background:#f59e0b;"></span>
          <span class="mac-dot" style="background:#10b981;"></span>
          <div class="ide-tabs">
            <span class="ide-tab active">pipeline.py</span>
            <span class="ide-tab">ui_engine.tsx</span>
          </div>
        </div>
        <div class="ui-title-row"><span class="ui-icon">{icon_svg}</span><span>{headline}</span></div>
        <div class="term-box">{lines_html}</div>
        <div id="term-out-{idx}" class="term-out">
          <span style="color:#34d399;font-weight:900;">❯</span> <span>python pipeline.py</span>
          <span style="color:#38bdf8;margin-left:10px;">✓ {metric}</span>
        </div>"""

    elif ui_comp == "form_ui":
        nar_l = (sc.get("spoken") or sc.get("narration") or "").lower()
        is_slow = any(k in nar_l for k in ("spinner", "loading", "slow", "timeout", "drop", "close", "haar", "blocking", "mistake", "wait"))
        btn_txt = "⏳ Loading 12s..." if is_slow else "✓ Submitted (38ms)"
        btn_cls = "form-btn-slow" if is_slow else "form-btn-fast"
        alert_txt = "⚠ 504 Timeout • Client Closed Tab" if is_slow else "✓ Lead Dispatched to CRM & Slack"
        alert_cls = "form-alert-bad" if is_slow else "form-alert-good"
        inner = f"""
        <div class="mac-header">
          <span class="mac-dot" style="background:#ef4444;"></span>
          <span class="mac-dot" style="background:#f59e0b;"></span>
          <span class="mac-dot" style="background:#10b981;"></span>
          <div class="url-bar">🔒 https://app.codewithpiyush.ai/contact</div>
        </div>
        <div class="ui-title-row"><span class="ui-icon">{icon_svg}</span><span>{headline}</span></div>
        <div class="form-card">
          <div id="fm-f1-{idx}" class="form-field"><span class="form-lbl">WORK EMAIL</span><span class="form-val">rahul@enterprise.io</span></div>
          <div id="fm-f2-{idx}" class="form-field"><span class="form-lbl">PROJECT SCOPE</span><span class="form-val">Enterprise AI Automation</span></div>
          <div class="form-actions">
            <div id="fm-btn-{idx}" class="mini-btn {btn_cls}" style="margin-top:0;">
              {"<span id='fm-spin-" + str(idx) + "' class='form-spinner'></span>" if is_slow else ""}{btn_txt}
            </div>
            <div id="fm-al-{idx}" class="form-alert {alert_cls}">{alert_txt}</div>
          </div>
        </div>"""

    elif ui_comp == "browser_mockup":
        slug = re.sub(r"[^a-z0-9]+", "-", headline.lower()).strip("-")[:22] or "live-app"
        inner = f"""
        <div class="mac-header">
          <span class="mac-dot" style="background:#ef4444;"></span>
          <span class="mac-dot" style="background:#f59e0b;"></span>
          <span class="mac-dot" style="background:#10b981;"></span>
          <div class="url-bar">🔒 https://app.codewithpiyush.ai/{slug}</div>
        </div>
        <div id="br-hero-{idx}" class="browser-app">
          <div class="br-nav">
            <span style="font-weight:900;color:var(--blue);">{headline[:22]}</span>
            <div style="display:flex;gap:8px;">
              <span class="br-pill">Overview</span>
              <span class="br-pill active">Live Demo</span>
            </div>
          </div>
          <div class="br-split">
            <div class="br-sidebar">
              <div class="br-side-item active">● Workflow</div>
              <div class="br-side-item">○ API Logs</div>
              <div class="br-side-item">○ Analytics</div>
            </div>
            <div class="br-main">
              <div style="font-size:17px;font-weight:800;color:#38bdf8;margin-bottom:6px;">LIVE PROJECT PREVIEW</div>
              <div style="font-size:22px;font-weight:800;line-height:1.3;margin-bottom:14px;">{narration[:76]}</div>
              <div style="display:flex;align-items:center;gap:12px;">
                <div id="br-btn-{idx}" class="mini-btn" style="margin-top:0;">⚡ Run Action</div>
                <div id="br-resp-{idx}" class="br-resp">✓ 200 OK • {metric[:18]}</div>
              </div>
            </div>
          </div>
        </div>"""

    elif ui_comp == "mobile_ui":
        inner = f"""
        <div class="ui-title-row"><span class="ui-icon">{icon_svg}</span><span>{headline}</span></div>
        <div class="phone-frame">
          <div class="phone-status"><span>9:41</span><div class="phone-notch" style="margin:0;"></div><span>5G 100%</span></div>
          <div id="mob-toast-{idx}" class="mob-toast">
            <span style="color:#10b981;font-weight:900;">● LIVE PUSH ALERT</span><br/>
            <span>{metric}</span>
          </div>
          <div class="mob-card">
            <div style="font-size:16px;color:#94a3b8;font-weight:800;margin-bottom:6px;">ACTIVE WORKFLOW</div>
            <div style="font-size:21px;font-weight:700;margin-bottom:12px;">{narration[:70]}</div>
            <div style="height:10px;background:#1e293b;border-radius:999px;overflow:hidden;">
              <div id="mob-prog-{idx}" style="height:100%;width:86%;background:linear-gradient(90deg,#0ea5e9,#10b981);border-radius:999px;"></div>
            </div>
          </div>
        </div>"""

    elif ui_comp == "ai_chat":
        inner = f"""
        <div class="ui-title-row"><span class="ui-icon">{icon_svg}</span><span>{headline}</span></div>
        <div id="chat-u-{idx}" class="chat-bubble chat-user">Prompt: Build &amp; automate {headline.lower()[:34]}</div>
        <div id="chat-think-{idx}" class="chat-think"><span class="pulse-dot"></span><span>AI Agent generating architecture...</span></div>
        <div id="chat-a-{idx}" class="chat-bubble chat-ai">
          <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:6px;">
            <strong style="color:#38bdf8;">⚡ AI Workspace</strong>
            <span style="font-size:15px;font-weight:800;color:#10b981;">{metric}</span>
          </div>
          <div>{narration[:84]}</div>
        </div>"""

    elif ui_comp == "split_compare":
        b_txt = html.escape((sc.get("before_text") or "Conventional Approach")[:32])
        a_txt = html.escape((sc.get("after_text") or metric or "Precision Mechanism")[:32])
        inner = f"""
        <div class="ui-title-row"><span class="ui-icon">{icon_svg}</span><span>{headline}</span></div>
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
        <div class="status-pill" style="margin-top:24px;">{html.escape((sc.get("card_metric") or "Verified Result")[:28]) if (sc.get("card_metric") or "") != (sc.get("after_text") or "") else "Verified Improvement"}</div>"""

    elif ui_comp == "cta_card":
        cta_sub = html.escape((sc.get("cta_subtext") or "Follow @codewithpiyush.ai & save this Reel")[:54])
        inner = f"""
        <div style="font-size:48px;font-weight:900;line-height:1.14;margin-bottom:30px;">{headline}</div>
        <div id="cta-pill" class="cta-pill">{metric}</div>
        <div style="margin-top:28px;font-size:25px;color:#64748b;font-weight:700;">{cta_sub}</div>"""

    elif ui_comp == "saas_dashboard":
        inner = f"""
        <div class="ui-title-row"><span class="ui-icon">{icon_svg}</span><span>{headline}</span></div>
        <div class="kpi-row">
          <div id="kpi-{idx}-1" class="kpi-card"><div class="kpi-lbl">STATUS</div><div class="kpi-val kpi-live">LIVE</div></div>
          <div id="kpi-{idx}-2" class="kpi-card"><div class="kpi-lbl">IMPACT</div><div class="kpi-val" style="color:var(--blue);">{metric[:14]}</div></div>
          <div id="kpi-{idx}-3" class="kpi-card"><div class="kpi-lbl">LATENCY</div><div class="kpi-val">18ms</div></div>
        </div>
        <div class="bar-chart">
          <div id="bar-{idx}-1" class="bar" style="height:34%;"></div>
          <div id="bar-{idx}-2" class="bar" style="height:52%;"></div>
          <div id="bar-{idx}-3" class="bar" style="height:72%;"></div>
          <div id="bar-{idx}-4" class="bar active" style="height:96%;"></div>
        </div>"""

    else:  # process_diagram
        inner = f"""
        <div class="ui-title-row"><span class="ui-icon">{icon_svg}</span><span>{headline}</span></div>
        <div class="node-row">
          <div id="nd-{idx}-1" class="node-chip">1. INPUT</div>
          <svg width="70" height="24"><line id="ln-{idx}-1" x1="0" y1="12" x2="70" y2="12" stroke="#007BFF" stroke-width="4" stroke-dasharray="10 8"/></svg>
          <div id="nd-{idx}-2" class="node-chip node-active">2. AI AGENT</div>
          <svg width="70" height="24"><line id="ln-{idx}-2" x1="0" y1="12" x2="70" y2="12" stroke="#007BFF" stroke-width="4" stroke-dasharray="10 8"/></svg>
          <div id="nd-{idx}-3" class="node-chip">3. VERIFIED</div>
        </div>
        <div class="check-list">
          <div id="ck-{idx}-1" class="check-item">Real-Time Execution</div>
          <div id="ck-{idx}-2" class="check-item">Zero Manual Steps</div>
          <div id="ck-{idx}-3" class="check-item">{metric}</div>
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
    """Generate a self-contained 1080x1920 faceless HyperFrames composition with contextual UI, SFX & BGM."""
    from src.agents.semantic_visual_director import build_semantic_director_plan
    from src.agents.semantic_visual_engine import (
        build_bottom_scene_html,
        build_semantic_tweens,
        review_semantic_visuals,
    )
    from src.agents.sound_designer import ensure_sound_library, plan_scene_sfx

    beats = vo_data["beats"]
    total_dur = vo_data["totalDuration"]
    scenes = script.get("scenes") or []
    director_plan = build_semantic_director_plan(scenes, beats, use_llm=True)
    proj_audio_dir = out_html.parent / "assets" / "audio"
    proj_audio_dir.mkdir(parents=True, exist_ok=True)
    sfx_catalog = ensure_sound_library()

    beat_cards_html: list[str] = []
    bottom_scenes_html: list[str] = []
    audio_tags: list[str] = []
    audio_timeline: list[dict[str, Any]] = []
    bg_tweens: list[str] = []
    beat_tweens: list[str] = []
    micro_tweens: list[str] = []
    cap_divs: list[str] = []
    cap_arr: list[str] = []
    storyboard: list[dict[str, Any]] = []

    # Add ducked ambient background music track if synthesized
    if "tech_ambient_35s" in sfx_catalog:
        bgm_src, bgm_dur = sfx_catalog["tech_ambient_35s"]
        bgm_dest = proj_audio_dir / bgm_src.name
        if not bgm_dest.exists():
            shutil.copyfile(bgm_src, bgm_dest)
        # Tile cleanly so music covers 30s-120s videos without overrun
        t_bgm = 0.0
        b_i = 0
        while t_bgm < total_dur - 0.5:
            seg_d = min(bgm_dur, total_dur - t_bgm)
            audio_tags.append(f'<audio id="bgm-{b_i}" class="clip" src="assets/audio/{bgm_src.name}" data-start="{t_bgm:.2f}" data-duration="{seg_d:.2f}"></audio>')
            audio_timeline.append({
                "timestamp": round(t_bgm, 2),
                "event_type": "background_music_ducked",
                "sfx": bgm_src.stem,
                "sfx_category": "ambient_bgm",
                "duration": round(seg_d, 2),
                "volume": 0.055,
                "fade_in": 1.2,
                "fade_out": 2.0,
                "voiceover_priority": True,
            })
            t_bgm += bgm_dur
            b_i += 1

    cap_id = 0
    for idx, b in enumerate(beats):
        sc = scenes[idx] if idx < len(scenes) else {}
        start = b["absStart"]
        end = beats[idx + 1]["absStart"] if idx + 1 < len(beats) else total_dur
        dur = max(1.0, end - start)
        is_dark = (idx % 2 == 1)
        is_last = (idx == len(beats) - 1)
        sem = director_plan[idx]
        sem["narration"] = sem.get("narration_text", "")
        ui_comp = sem["visual_asset_type"]
        sem["ui_component"] = ui_comp
        cam_move = sem.get("camera_movement") or "zoom_in"

        custom_inner: str | None = None
        if not is_last:
            try:
                from src.agents.custom_scene_composer import compose_custom_scene_objects, find_custom_object_for_scene

                user_asset = find_custom_object_for_scene(idx, sem["narration"], sc)
                if user_asset is not None:
                    cust_dir = out_html.parent / "assets" / "custom"
                    cust_dir.mkdir(parents=True, exist_ok=True)
                    dest_asset = cust_dir / user_asset.name
                    if not dest_asset.exists():
                        shutil.copyfile(user_asset, dest_asset)
                    hl = html.escape((sc.get("on_screen_text") or sc.get("card_title") or sem.get("main_subject") or "SYSTEM")[:42])
                    met = html.escape((sc.get("card_metric") or "Live Visual")[:28])
                    custom_inner = (
                        f'<div class="ui-title-row"><span>{hl}</span></div>'
                        f'<div id="cso-uimg-{idx}" class="cso-custom-img-wrap">'
                        f'<img class="cso-custom-img" src="assets/custom/{html.escape(user_asset.name)}" alt="{hl}" />'
                        f'</div>'
                        f'<div class="status-pill" style="margin-top:14px;"><span class="pulse-dot"></span>{met}</div>'
                    )
                    micro_tweens.append(f'tl.fromTo("#cso-uimg-{idx}", {{ opacity: 0, scale: 0.92, y: 14 }}, {{ opacity: 1, scale: 1, y: 0, duration: 0.36, ease: "back.out(1.4)" }}, {start + 0.22:.3f});')
            except Exception:
                custom_inner = None

        if custom_inner is None and not is_last and ui_comp not in (
            "code_editor",
            "form_ui",
            "mri_scanner_3d",
            "magnetic_field_3d",
            "database_3d",
            "mechanical_gears_3d",
            "heart_pump_3d",
        ):
            try:
                from src.agents.custom_scene_composer import compose_custom_scene_objects

                composed = compose_custom_scene_objects(idx, sc, sem, b.get("words") or [], start, end, is_dark=is_dark)
                if composed:
                    custom_inner, custom_tweens = composed
                    micro_tweens.extend(custom_tweens)
            except Exception:
                custom_inner = None

        beat_cards_html.append(_build_scene_card_html(idx, sc, ui_comp, is_dark, sem=sem, custom_inner=custom_inner))
        if not script.get("talking_boy"):
            bottom_scenes_html.append(build_bottom_scene_html(idx, sem, is_dark=is_dark))
            if idx == 0:
                micro_tweens.append(f'tl.set("#bot-scene-0", {{ opacity: 1 }}, 0);')
            else:
                micro_tweens.append(f'tl.fromTo("#bot-scene-{idx}", {{ opacity: 0, y: 20 }}, {{ opacity: 1, y: 0, duration: 0.28 }}, {start:.2f});')
            for ti in range(4):
                micro_tweens.append(f'tl.to("#bot-ic-{idx}-{ti}", {{ y: -8, duration: 1.1, yoyo: true, repeat: 1, ease: "sine.inOut" }}, {start + 0.25 + ti * 0.14:.2f});')
            if not is_last:
                micro_tweens.append(f'tl.to("#bot-scene-{idx}", {{ opacity: 0, duration: 0.16 }}, {end - 0.16:.2f});')
        if not vo_data.get("singleAudioFile") or idx == 0:
            vo_start = 0.0 if vo_data.get("singleAudioFile") else start
            vo_dur = (total_dur - 0.1) if vo_data.get("singleAudioFile") else b["duration"]
            audio_tags.append(f'<audio id="vo-{idx}" class="clip" src="{b["file"]}" data-start="{vo_start:.3f}" data-duration="{vo_dur:.3f}"></audio>')

        sfx_events = plan_scene_sfx(ui_comp, start, dur, sync_cues=sem.get("sync_cues"))
        for s_i, sev in enumerate(sfx_events):
            sname = sev["sfx"]
            if sname in sfx_catalog:
                s_src, s_dur = sfx_catalog[sname]
                s_dest = proj_audio_dir / s_src.name
                if not s_dest.exists():
                    shutil.copyfile(s_src, s_dest)
                audio_tags.append(
                    f'<audio id="sfx-{idx}-{s_i}" class="clip" src="assets/audio/{s_src.name}" data-start="{sev["at"]:.3f}" data-duration="{min(s_dur, dur - 0.1):.3f}"></audio>'
                )
                audio_timeline.append({**sev, "scene_id": idx + 1})

        storyboard.append({
            "scene_id": idx + 1,
            "narration": sem["narration"],
            "start": start,
            "end": end,
            "main_subject": sem.get("main_subject"),
            "visual_asset_type": ui_comp,
            "required_3d_object": sem.get("required_3d_object"),
            "object_action": sem.get("object_action"),
            "animation_start": sem.get("animation_start"),
            "animation_end": sem.get("animation_end"),
            "background_atmosphere": sem.get("background_atmosphere"),
            "transition": sem.get("transition"),
            "concept_type": sem["concept_type"],
            "objects": sem["objects"],
            "actions": sem["actions"],
            "sync_cues": sem["sync_cues"],
            "ui_component": ui_comp,
            "camera_movement": cam_move,
            "sfx_events": sfx_events,
        })

        if idx > 0:
            bg_tweens.append(f'tl.to("#bg-navy", {{ opacity: {1 if is_dark else 0}, duration: 0.25 }}, {start:.2f});')

        beat_tweens.append(f'{{ sel: "#beat-{idx} .beat-inner", cam: "{cam_move}", start: {start:.2f}, end: {end:.2f}, holdStart: {"true" if idx == 0 else "false"}, holdEnd: {"true" if is_last else "false"} }}')

        cues = sem["sync_cues"]
        t1, t2, t3 = cues["primary_at"], cues["action_at"], cues["outcome_at"]
        sem_tweens = [] if custom_inner else build_semantic_tweens(idx, sem, start, end)
        if custom_inner:
            pass
        elif sem_tweens:
            micro_tweens.extend(sem_tweens)
        elif ui_comp == "saas_dashboard":
            for ki in range(1, 4):
                micro_tweens.append(f'tl.fromTo("#kpi-{idx}-{ki}", {{ opacity: 0, y: 14 }}, {{ opacity: 1, y: 0, duration: 0.28 }}, {t1 + (ki - 1) * 0.16:.2f});')
            for bi in range(1, 5):
                micro_tweens.append(f'tl.fromTo("#bar-{idx}-{bi}", {{ scaleY: 0.15 }}, {{ scaleY: 1, duration: 0.45, ease: "power2.out" }}, {t1 + 0.25 + (bi - 1) * 0.24:.2f});')
        elif ui_comp == "code_editor":
            for li in range(4):
                micro_tweens.append(f'tl.fromTo("#tl-{idx}-{li}", {{ opacity: 0, x: -16 }}, {{ opacity: 1, x: 0, duration: 0.26 }}, {t1 + li * 0.45:.2f});')
            micro_tweens.append(f'tl.fromTo("#term-out-{idx}", {{ opacity: 0, y: 12 }}, {{ opacity: 1, y: 0, duration: 0.30 }}, {t3:.2f});')
        elif ui_comp == "form_ui":
            micro_tweens.append(f'tl.fromTo("#fm-f1-{idx}", {{ opacity: 0, y: 12 }}, {{ opacity: 1, y: 0, duration: 0.25 }}, {t1:.2f});')
            micro_tweens.append(f'tl.fromTo("#fm-f2-{idx}", {{ opacity: 0, y: 12 }}, {{ opacity: 1, y: 0, duration: 0.25 }}, {t1 + 0.22:.2f});')
            micro_tweens.append(f'tl.to("#fm-btn-{idx}", {{ scale: 0.94, duration: 0.12, yoyo: true, repeat: 1 }}, {t2:.2f});')
            micro_tweens.append(f'if (document.querySelector("#fm-spin-{idx}")) tl.to("#fm-spin-{idx}", {{ rotation: 720, duration: 2.0, ease: "none" }}, {t2 + 0.1:.2f});')
            micro_tweens.append(f'tl.fromTo("#fm-al-{idx}", {{ opacity: 0, y: 10 }}, {{ opacity: 1, y: 0, duration: 0.30 }}, {t3:.2f});')
        elif ui_comp == "browser_mockup":
            micro_tweens.append(f'tl.fromTo("#br-hero-{idx}", {{ opacity: 0, y: 18 }}, {{ opacity: 1, y: 0, duration: 0.35 }}, {t1:.2f});')
            micro_tweens.append(f'tl.to("#br-btn-{idx}", {{ scale: 0.93, duration: 0.12, yoyo: true, repeat: 1 }}, {t2:.2f});')
            micro_tweens.append(f'tl.fromTo("#br-resp-{idx}", {{ opacity: 0, scale: 0.9 }}, {{ opacity: 1, scale: 1, duration: 0.28, ease: "back.out(1.5)" }}, {t3:.2f});')
        elif ui_comp == "mobile_ui":
            micro_tweens.append(f'tl.fromTo("#mob-toast-{idx}", {{ opacity: 0, y: -22 }}, {{ opacity: 1, y: 0, duration: 0.35, ease: "back.out(1.6)" }}, {t2:.2f});')
            micro_tweens.append(f'tl.fromTo("#mob-prog-{idx}", {{ scaleX: 0.15 }}, {{ scaleX: 1, duration: 0.75, ease: "power2.out", transformOrigin: "left center" }}, {t1:.2f});')
        elif ui_comp == "ai_chat":
            micro_tweens.append(f'tl.fromTo("#chat-u-{idx}", {{ opacity: 0, x: 20 }}, {{ opacity: 1, x: 0, duration: 0.28 }}, {t1:.2f});')
            micro_tweens.append(f'tl.fromTo("#chat-think-{idx}", {{ opacity: 0 }}, {{ opacity: 1, duration: 0.22 }}, {t1 + 0.35:.2f});')
            micro_tweens.append(f'tl.fromTo("#chat-a-{idx}", {{ opacity: 0, y: 16 }}, {{ opacity: 1, y: 0, duration: 0.35 }}, {t2:.2f});')
        elif ui_comp == "split_compare":
            micro_tweens.append(f'tl.fromTo("#cmp-b-{idx}", {{ opacity: 0, x: -24 }}, {{ opacity: 1, x: 0, duration: 0.30 }}, {t1:.2f});')
            micro_tweens.append(f'tl.fromTo("#cmp-a-{idx}", {{ opacity: 0, x: 24 }}, {{ opacity: 1, x: 0, duration: 0.35, ease: "back.out(1.4)" }}, {t3:.2f});')
        elif ui_comp == "cta_card":
            micro_tweens.append(f'tl.set("#cursor", {{ opacity: 1, x: 760, y: 950 }}, {t1:.2f});')
            micro_tweens.append(f'tl.to("#cursor", {{ x: 540, y: 760, duration: 0.65, ease: "power2.inOut" }}, {t1 + 0.05:.2f});')
            micro_tweens.append(f'tl.to("#cta-pill", {{ scale: 0.94, duration: 0.1 }}, {t2:.2f});')
            micro_tweens.append(f'tl.to("#cta-pill", {{ scale: 1.06, duration: 0.25, ease: "back.out(1.8)" }}, {t2 + 0.10:.2f});')
            micro_tweens.append(f'tl.to("#cursor", {{ opacity: 0, duration: 0.25 }}, {t3:.2f});')
        else:
            micro_tweens.append(f'tl.to("#ln-{idx}-1", {{ strokeDashoffset: -36, duration: 1.4, ease: "none" }}, {t1:.2f});')
            micro_tweens.append(f'tl.to("#ln-{idx}-2", {{ strokeDashoffset: -36, duration: 1.4, ease: "none" }}, {t2:.2f});')
            for ci in range(1, 4):
                micro_tweens.append(f'tl.fromTo("#ck-{idx}-{ci}", {{ opacity: 0, x: -20 }}, {{ opacity: 1, x: 0, duration: 0.26 }}, {t1 + ci * 0.45:.2f});')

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

    boy_html = ""
    if script.get("talking_boy"):
        from src.agents.talking_character import build_talking_boy_html, build_talking_boy_tweens

        boy_html = build_talking_boy_html()
        micro_tweens.extend(build_talking_boy_tweens(beats, total_dur))

    (out_html.parent / "storyboard.json").write_text(json.dumps(storyboard, indent=2, ensure_ascii=False), encoding="utf-8")
    (out_html.parent / "audio_event_timeline.json").write_text(json.dumps(audio_timeline, indent=2, ensure_ascii=False), encoding="utf-8")
    (out_html.parent / "scene_visual_mapping_report.json").write_text(json.dumps(director_plan, indent=2, ensure_ascii=False), encoding="utf-8")
    visual_audit = review_semantic_visuals(storyboard, beats)
    (out_html.parent / "visual_audit.json").write_text(json.dumps(visual_audit, indent=2, ensure_ascii=False), encoding="utf-8")

    html_doc = f"""<!doctype html>
<html lang="en">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width=1080, height=1920" />
    <script src="https://cdn.jsdelivr.net/npm/gsap@3.15.0/dist/gsap.min.js"></script>
    <script src="https://cdn.jsdelivr.net/npm/three@0.160.0/build/three.min.js"></script>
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
      .stage-beat {{ position: absolute; left: 90px; width: 900px; top: 190px; height: 930px; z-index: 10; }}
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
      .status-pill {{ display: inline-flex; align-items: center; gap: 10px; background: rgba(16,185,129,0.18); color: #065f46; font-size: 24px; font-weight: 800; padding: 10px 20px; border-radius: 999px; }}
      .figma-box.dark .status-pill {{ color: #34d399; }}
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
      .ui-title-row {{ display: flex; align-items: center; gap: 14px; font-size: 34px; font-weight: 900; margin-bottom: 20px; }}
      .ui-icon {{ display: inline-flex; align-items: center; justify-content: center; width: 48px; height: 48px; border-radius: 12px; background: rgba(0,123,255,0.14); color: var(--blue); flex-shrink: 0; }}
      .ui-icon svg {{ width: 28px; height: 28px; }}
      .ln {{ color: #475569; margin-right: 12px; user-select: none; }}
      .url-bar {{ margin-left: 12px; flex: 1; background: rgba(148,163,184,0.18); border-radius: 8px; padding: 8px 14px; font-family: var(--font-mono); font-size: 18px; color: #334155; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }}
      .figma-box.dark .url-bar {{ color: #cbd5e1; }}
      .browser-hero {{ background: rgba(15,23,42,0.06); border: 2px solid rgba(148,163,184,0.28); border-radius: 14px; padding: 26px; }}
      .figma-box.dark .browser-hero {{ background: rgba(255,255,255,0.04); }}
      .ide-tabs {{ display: flex; gap: 8px; margin-left: 10px; }}
      .ide-tab {{ font-family: var(--font-mono); font-size: 16px; font-weight: 700; padding: 5px 12px; border-radius: 6px; background: rgba(148,163,184,0.14); color: #94a3b8; }}
      .ide-tab.active {{ background: rgba(0,123,255,0.2); color: #38bdf8; border: 1px solid rgba(56,189,248,0.45); }}
      .term-out {{ background: #020617; border: 1px solid #1e293b; border-radius: 10px; padding: 12px 16px; font-family: var(--font-mono); font-size: 18px; color: #e2e8f0; }}
      .browser-app {{ border: 2px solid rgba(148,163,184,0.28); border-radius: 14px; overflow: hidden; background: rgba(15,23,42,0.04); }}
      .figma-box.dark .browser-app {{ background: rgba(255,255,255,0.04); }}
      .br-nav {{ display: flex; justify-content: space-between; align-items: center; padding: 12px 16px; border-bottom: 1px solid rgba(148,163,184,0.22); font-size: 18px; }}
      .br-pill {{ padding: 4px 10px; border-radius: 6px; font-size: 16px; font-weight: 700; color: #334155; }}
      .figma-box.dark .br-pill {{ color: #cbd5e1; }}
      .br-pill.active {{ background: rgba(0,123,255,0.16); color: var(--blue); }}
      .br-split {{ display: grid; grid-template-columns: 150px 1fr; min-height: 190px; }}
      .br-sidebar {{ border-right: 1px solid rgba(148,163,184,0.22); padding: 14px 12px; display: flex; flex-direction: column; gap: 10px; font-size: 17px; font-weight: 700; color: #334155; }}
      .figma-box.dark .br-sidebar {{ color: #cbd5e1; }}
      .br-side-item.active {{ color: var(--blue); }}
      .br-main {{ padding: 18px; }}
      .br-resp {{ font-family: var(--font-mono); font-size: 17px; font-weight: 800; color: #047857; background: rgba(16,185,129,0.14); padding: 8px 12px; border-radius: 8px; }}
      .figma-box.dark .br-resp {{ color: #34d399; }}
      .kpi-row {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 12px; margin-bottom: 22px; }}
      .kpi-card {{ background: rgba(15,23,42,0.05); border: 1.5px solid rgba(148,163,184,0.28); border-radius: 12px; padding: 14px 12px; }}
      .figma-box.dark .kpi-card {{ background: rgba(255,255,255,0.05); }}
      .kpi-lbl {{ font-size: 16px; font-weight: 800; color: #334155; margin-bottom: 4px; }}
      .figma-box.dark .kpi-lbl {{ color: #cbd5e1; }}
      .kpi-val {{ font-size: 26px; font-weight: 900; }}
      .kpi-live {{ color: #047857; }}
      .figma-box.dark .kpi-live {{ color: #34d399; }}
      .form-card {{ background: rgba(15,23,42,0.05); border: 2px solid rgba(148,163,184,0.28); border-radius: 14px; padding: 18px; display: flex; flex-direction: column; gap: 12px; }}
      .figma-box.dark .form-card {{ background: rgba(255,255,255,0.04); }}
      .form-field {{ background: rgba(255,255,255,0.85); border: 1.5px solid #cbd5e1; border-radius: 10px; padding: 12px 14px; display: flex; justify-content: space-between; align-items: center; }}
      .figma-box.dark .form-field {{ background: rgba(15,23,42,0.85); border-color: #334155; }}
      .form-lbl {{ font-size: 16px; font-weight: 800; color: #334155; }}
      .figma-box.dark .form-lbl {{ color: #cbd5e1; }}
      .form-val {{ font-family: var(--font-mono); font-size: 19px; font-weight: 700; color: #0f172a; }}
      .figma-box.dark .form-val {{ color: #f8fafc; }}
      .form-actions {{ display: flex; align-items: center; justify-content: space-between; gap: 12px; margin-top: 4px; flex-wrap: wrap; }}
      .form-btn-slow {{ background: #dc2626 !important; display: inline-flex; align-items: center; gap: 10px; }}
      .form-btn-fast {{ background: #047857 !important; }}
      .form-spinner {{ width: 18px; height: 18px; border: 3px solid rgba(255,255,255,0.35); border-top-color: #ffffff; border-radius: 50%; display: inline-block; }}
      .form-alert {{ font-size: 17px; font-weight: 800; padding: 8px 12px; border-radius: 8px; }}
      .form-alert-bad {{ color: #b91c1c; background: rgba(239,68,68,0.14); }}
      .figma-box.dark .form-alert-bad {{ color: #fca5a5; }}
      .form-alert-good {{ color: #047857; background: rgba(16,185,129,0.14); }}
      .figma-box.dark .form-alert-good {{ color: #34d399; }}
      .cso-stage {{ display: flex; flex-direction: column; gap: 14px; }}
      .cso-badges {{ display: flex; flex-wrap: wrap; gap: 10px; }}
      .cso-pill {{ display: inline-block; font-size: 17px; font-weight: 800; padding: 6px 14px; border-radius: 999px; background: rgba(15,23,42,0.08); color: #0f172a; border: 1.5px solid #cbd5e1; }}
      .figma-box.dark .cso-pill {{ background: rgba(255,255,255,0.08); color: #f8fafc; border-color: #334155; }}
      .cso-pill-acc {{ background: #1d4ed8; color: #ffffff; border-color: #1d4ed8; }}
      .cso-counter {{ display: flex; justify-content: space-between; align-items: center; background: #0f172a; color: #f8fafc; border-radius: 14px; padding: 16px 20px; border: 2px solid #334155; }}
      .cso-c-lbl {{ font-size: 16px; font-weight: 800; color: #94a3b8; }}
      .cso-c-sub {{ font-size: 18px; font-weight: 700; color: #38bdf8; margin-top: 2px; }}
      .cso-c-val {{ font-family: var(--font-mono); font-size: 46px; font-weight: 900; color: #f8fafc; }}
      .cso-counter.cso-tone-bad .cso-c-val {{ color: #f87171; }}
      .cso-counter.cso-tone-good .cso-c-val {{ color: #34d399; }}
      .cso-irow {{ display: flex; flex-wrap: wrap; gap: 10px; }}
      .cso-ichip {{ flex: 1; min-width: 120px; display: flex; align-items: center; gap: 8px; background: rgba(15,23,42,0.06); border: 1.5px solid #cbd5e1; border-radius: 12px; padding: 12px 14px; font-size: 18px; font-weight: 800; color: #0f172a; }}
      .figma-box.dark .cso-ichip {{ background: rgba(255,255,255,0.06); border-color: #334155; color: #f8fafc; }}
      .cso-isvg {{ display: inline-flex; width: 24px; height: 24px; color: var(--blue); flex-shrink: 0; }}
      .cso-isvg svg {{ width: 24px; height: 24px; }}
      .cso-input-wrap {{ background: rgba(255,255,255,0.9); border: 1.5px solid #cbd5e1; border-radius: 12px; padding: 12px 16px; }}
      .figma-box.dark .cso-input-wrap {{ background: rgba(15,23,42,0.85); border-color: #334155; }}
      .cso-in-lbl {{ font-size: 15px; font-weight: 800; color: #334155; margin-bottom: 4px; }}
      .figma-box.dark .cso-in-lbl {{ color: #cbd5e1; }}
      .cso-in-box {{ font-family: var(--font-mono); font-size: 22px; font-weight: 800; color: #0f172a; }}
      .figma-box.dark .cso-in-box {{ color: #f8fafc; }}
      .cso-caret {{ color: #007bff; font-weight: 900; margin-left: 2px; }}
      .cso-flow {{ display: flex; align-items: center; justify-content: center; gap: 10px; flex-wrap: wrap; }}
      .cso-fchip {{ background: rgba(0,123,255,0.12); border: 1.5px solid rgba(0,123,255,0.45); color: #0f172a; font-size: 18px; font-weight: 800; padding: 10px 16px; border-radius: 10px; }}
      .figma-box.dark .cso-fchip {{ color: #f8fafc; }}
      .cso-arr {{ font-size: 22px; font-weight: 900; color: var(--blue); }}
      .cso-alert {{ display: flex; justify-content: space-between; align-items: center; padding: 14px 18px; border-radius: 12px; font-size: 19px; font-weight: 800; background: rgba(15,23,42,0.06); border: 1.5px solid #cbd5e1; color: #0f172a; }}
      .figma-box.dark .cso-alert {{ background: rgba(255,255,255,0.06); border-color: #334155; color: #f8fafc; }}
      .cso-alert.cso-tone-bad {{ background: rgba(239,68,68,0.14); border-color: #ef4444; color: #b91c1c; }}
      .figma-box.dark .cso-alert.cso-tone-bad {{ color: #fca5a5; }}
      .cso-alert.cso-tone-good {{ background: rgba(16,185,129,0.14); border-color: #10b981; color: #047857; }}
      .figma-box.dark .cso-alert.cso-tone-good {{ color: #34d399; }}
      .cso-prop-row {{ display: flex; justify-content: space-around; align-items: center; gap: 10px; padding: 10px 4px; }}
      .cso-prop-item {{ width: 74px; height: 74px; border-radius: 16px; display: flex; align-items: center; justify-content: center; background: rgba(0,123,255,0.10); border: 2px solid rgba(0,123,255,0.35); color: #0f172a; }}
      .figma-box.dark .cso-prop-item {{ background: rgba(56,189,248,0.12); border-color: rgba(56,189,248,0.45); color: #f8fafc; }}
      .cso-prop-item.cso-tone-bad {{ color: #dc2626; border-color: #ef4444; background: rgba(239,68,68,0.12); }}
      .cso-prop-item.cso-tone-good {{ color: #047857; border-color: #10b981; background: rgba(16,185,129,0.12); }}
      .figma-box.dark .cso-prop-item.cso-tone-good {{ color: #34d399; }}
      .cso-phone {{ margin: 0 auto; width: 390px; background: #0b1220; color: #f8fafc; border: 4px solid #334155; border-radius: 34px; padding: 16px 20px 22px; box-shadow: 0 18px 36px rgba(0,0,0,0.32); }}
      .cso-ph-top {{ display: flex; justify-content: space-between; align-items: center; font-size: 14px; font-weight: 800; color: #94a3b8; margin-bottom: 12px; }}
      .cso-ph-notch {{ width: 100px; height: 12px; background: #1e293b; border-radius: 999px; }}
      .cso-ph-app {{ font-size: 16px; font-weight: 800; color: #38bdf8; margin-bottom: 4px; }}
      .cso-ph-title {{ font-size: 24px; font-weight: 900; color: #ffffff; margin-bottom: 12px; }}
      .cso-ph-input {{ background: #1e293b; border: 1.5px solid #475569; border-radius: 10px; padding: 10px 14px; margin-bottom: 14px; }}
      .cso-ph-lbl {{ display: block; font-size: 13px; font-weight: 800; color: #94a3b8; margin-bottom: 2px; }}
      .cso-ph-val {{ font-family: var(--font-mono); font-size: 21px; font-weight: 800; color: #ffffff; }}
      .cso-ph-btn {{ background: #1d4ed8; color: #ffffff; text-align: center; font-size: 20px; font-weight: 900; padding: 12px; border-radius: 12px; }}
      .cso-timer {{ display: flex; align-items: center; gap: 16px; background: rgba(15,23,42,0.06); border: 2px solid #cbd5e1; border-radius: 14px; padding: 14px 18px; color: #0f172a; }}
      .figma-box.dark .cso-timer {{ background: rgba(255,255,255,0.06); border-color: #334155; color: #f8fafc; }}
      .cso-timer.cso-tone-bad {{ border-color: #ef4444; background: rgba(239,68,68,0.12); color: #b91c1c; }}
      .figma-box.dark .cso-timer.cso-tone-bad {{ color: #fca5a5; }}
      .cso-tm-ico {{ display: inline-flex; flex-shrink: 0; }}
      .cso-tm-lbl {{ font-size: 15px; font-weight: 800; opacity: 0.85; }}
      .cso-tm-val {{ font-family: var(--font-mono); font-size: 36px; font-weight: 900; }}
      .cso-custom-img-wrap {{ display: flex; justify-content: center; align-items: center; background: rgba(15,23,42,0.05); border: 2px solid rgba(148,163,184,0.28); border-radius: 16px; padding: 14px; max-height: 330px; overflow: hidden; }}
      .figma-box.dark .cso-custom-img-wrap {{ background: rgba(255,255,255,0.05); }}
      .cso-custom-img {{ max-width: 100%; max-height: 295px; object-fit: contain; border-radius: 10px; }}
      .phone-status {{ display: flex; justify-content: space-between; align-items: center; font-size: 14px; font-weight: 700; color: #94a3b8; margin-bottom: 16px; }}
      .chat-think {{ display: inline-flex; align-items: center; gap: 8px; font-size: 17px; font-weight: 700; color: #38bdf8; margin: 4px 0 12px; }}
      .mini-btn {{ display: inline-block; margin-top: 18px; background: var(--blue); color: #ffffff; font-size: 22px; font-weight: 800; padding: 12px 24px; border-radius: 10px; }}
      .phone-frame {{ margin: 0 auto; width: 380px; background: #0b1220; color: #f8fafc; border: 4px solid #334155; border-radius: 36px; padding: 20px 22px 28px; box-shadow: 0 18px 38px rgba(0,0,0,0.3); }}
      .phone-notch {{ width: 120px; height: 14px; background: #1e293b; border-radius: 999px; margin: 0 auto 20px; }}
      .mob-toast {{ background: rgba(16,185,129,0.16); border: 1.5px solid #10b981; border-radius: 14px; padding: 14px 16px; font-size: 20px; margin-bottom: 16px; }}
      .mob-card {{ background: rgba(255,255,255,0.06); border-radius: 14px; padding: 18px; font-size: 22px; line-height: 1.4; }}
      .chat-bubble {{ padding: 18px 22px; border-radius: 16px; font-size: 24px; line-height: 1.4; margin-bottom: 14px; }}
      .chat-user {{ background: rgba(0,123,255,0.16); border: 1.5px solid rgba(0,123,255,0.4); font-weight: 700; }}
      .chat-ai {{ background: rgba(148,163,184,0.12); border: 1.5px solid rgba(148,163,184,0.28); }}
      .sem-stage {{ display: flex; align-items: center; justify-content: space-between; gap: 12px; margin: 16px 0 8px; }}
      .sem-node {{ flex: 1; background: rgba(15,23,42,0.05); border: 2.5px solid rgba(0,123,255,0.45); border-radius: 16px; padding: 20px 14px; text-align: center; }}
      .figma-box.dark .sem-node {{ background: rgba(255,255,255,0.05); }}
      .sem-tag {{ font-size: 15px; font-weight: 900; letter-spacing: 0.08em; color: var(--blue); margin-bottom: 6px; }}
      .sem-title {{ font-size: 26px; font-weight: 900; line-height: 1.15; margin-bottom: 6px; }}
      .sem-sub {{ font-size: 17px; font-weight: 700; color: #64748b; }}
      .sem-bridge {{ flex-shrink: 0; display: flex; align-items: center; justify-content: center; }}
      .three-wrap {{ position: relative; width: 100%; height: 360px; border-radius: 16px; overflow: hidden; background: linear-gradient(135deg, #0b1628 0%, #102a4c 100%); border: 2px solid rgba(0,123,255,0.45); }}
      .three-canvas {{ width: 100%; height: 100%; display: block; }}
      .three-hud {{ position: absolute; top: 14px; left: 16px; right: 16px; display: flex; justify-content: space-between; pointer-events: none; }}
      .three-badge {{ background: rgba(15,23,42,0.82); color: #93c5fd; border: 1px solid rgba(0,123,255,0.45); font-family: var(--font-mono); font-size: 16px; font-weight: 800; padding: 6px 12px; border-radius: 8px; }}
      .sim-stage {{ display: grid; grid-template-columns: 1fr 110px 1fr; gap: 16px; align-items: center; margin: 14px 0 6px; }}
      .sim-panel {{ background: rgba(15,23,42,0.06); border: 2px solid rgba(0,123,255,0.35); border-radius: 14px; padding: 14px; text-align: center; }}
      .figma-box.dark .sim-panel {{ background: rgba(255,255,255,0.04); }}
      .sim-grid {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 8px; margin-top: 10px; }}
      .sim-cell {{ height: 38px; border-radius: 6px; background: rgba(148,163,184,0.22); border: 1px solid rgba(148,163,184,0.35); }}
      .sim-meter-col {{ display: flex; flex-direction: column; align-items: center; gap: 8px; }}
      .sim-meter-track {{ width: 32px; height: 185px; border-radius: 12px; background: rgba(148,163,184,0.18); border: 2px solid #007bff; position: relative; overflow: hidden; display: flex; align-items: flex-end; }}
      .sim-meter-fill {{ width: 100%; height: 12%; background: linear-gradient(to top, #007bff, #10b981); border-radius: 8px; }}
      .sim-thresh {{ font-size: 13px; font-weight: 900; color: #10b981; letter-spacing: 0.06em; }}
      .sim-preview {{ position: relative; height: 176px; margin-top: 10px; border-radius: 10px; background: linear-gradient(180deg, #091326 0%, #1e3a5f 78%, #0f172a 100%); overflow: hidden; }}
      .sim-star {{ position: absolute; color: #ffffff; font-size: 20px; text-shadow: 0 0 10px #60a5fa; }}
      .sim-star.s1 {{ top: 24px; left: 32px; }} .sim-star.s2 {{ top: 54px; right: 42px; font-size: 16px; }} .sim-star.s3 {{ top: 34px; left: 55%; font-size: 24px; }}
      .sim-horizon {{ position: absolute; bottom: 0; left: 0; right: 0; height: 34px; background: #0b1220; border-top: 2px solid #38bdf8; }}
      .tech-logo-chip {{ display: inline-flex; align-items: center; justify-content: center; width: 52px; height: 52px; border-radius: 12px; background: rgba(0,123,255,0.10); border: 1.5px solid rgba(0,123,255,0.28); flex-shrink: 0; padding: 6px; }}
      .asm-browser {{ background: rgba(15,23,42,0.05); border: 2px solid rgba(0,123,255,0.35); border-radius: 14px; padding: 16px; }}
      .figma-box.dark .asm-browser {{ background: rgba(255,255,255,0.04); }}
      .asm-comp {{ background: rgba(0,123,255,0.14); border: 2px solid #007bff; border-radius: 10px; padding: 14px 16px; font-family: var(--font-mono); font-size: 20px; font-weight: 800; }}
      .asm-header {{ margin-bottom: 12px; background: rgba(16,185,129,0.16); border-color: #10b981; }}
      .asm-grid {{ display: flex; gap: 12px; }}
      .asm-side {{ width: 38%; display: flex; flex-direction: column; justify-content: center; }}
      .asm-card {{ flex: 1; }}
      .git-repo {{ background: rgba(15,23,42,0.05); border: 2px solid rgba(0,123,255,0.35); border-radius: 14px; padding: 16px; }}
      .figma-box.dark .git-repo {{ background: rgba(255,255,255,0.04); }}
      .git-head {{ display: flex; justify-content: space-between; align-items: center; font-family: var(--font-mono); font-size: 18px; font-weight: 800; margin-bottom: 10px; }}
      .git-badge {{ background: rgba(16,185,129,0.18); color: #10b981; padding: 4px 10px; border-radius: 8px; font-size: 15px; }}
      #cursor {{ position: absolute; z-index: 30; opacity: 0; pointer-events: none; }}
      #talking-boy-pip {{ position: absolute; right: 74px; top: 1465px; width: 220px; height: 240px; z-index: 28; filter: drop-shadow(0 16px 28px rgba(15,23,42,0.32)); }}
      .bot-scene {{ position: absolute; left: 70px; right: 70px; top: 1455px; height: 260px; display: flex; align-items: center; justify-content: space-between; gap: 14px; z-index: 12; opacity: 0; }}
      .bot-illus {{ flex: 1; display: flex; align-items: center; justify-content: center; }}
      .bot-tiles-left, .bot-tiles-right {{ display: flex; flex-direction: column; gap: 14px; }}
      .bot-tile {{ width: 74px; height: 74px; border-radius: 18px; background: #ffffff; border: 2px solid rgba(0,123,255,0.28); box-shadow: 0 10px 24px rgba(15,23,42,0.12); display: flex; align-items: center; justify-content: center; padding: 12px; }}
      .bot-tile svg {{ width: 38px; height: 38px; }}
      .top-bar-wrap {{ position: absolute; top: 58px; left: 90px; right: 90px; display: flex; align-items: center; gap: 16px; z-index: 26; }}
      .top-prog-track {{ flex: 1; height: 6px; border-radius: 999px; background: rgba(148,163,184,0.28); overflow: hidden; }}
      .top-prog-fill {{ width: 100%; height: 100%; background: linear-gradient(90deg, #007bff, #10b981); transform-origin: left center; transform: scaleX(0); }}
      .top-brand-pill {{ font-family: var(--font-mono); font-size: 16px; font-weight: 800; color: #0f172a; background: rgba(255,255,255,0.88); border: 1.5px solid rgba(0,123,255,0.35); padding: 6px 14px; border-radius: 999px; }}
      .chk-list {{ display: flex; flex-direction: column; gap: 12px; margin-top: 8px; }}
      .chk-row {{ display: flex; justify-content: space-between; align-items: center; padding: 14px 18px; border-radius: 12px; background: rgba(0,123,255,0.08); border: 1.5px solid rgba(0,123,255,0.28); font-size: 23px; font-weight: 800; }}
      .chk-badge {{ background: #065f46; color: #ffffff; font-size: 15px; font-weight: 900; padding: 5px 12px; border-radius: 999px; }}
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
      <div class="top-bar-wrap">
        <div class="top-prog-track"><div id="top-prog-fill" class="top-prog-fill"></div></div>
        <div class="top-brand-pill">@codewithpiyush.ai</div>
      </div>

      {"".join(beat_cards_html)}
      {"".join(bottom_scenes_html)}

      <div id="cursor">
        <svg width="48" height="48" viewBox="0 0 24 24" fill="#0f172a" stroke="#ffffff" stroke-width="1.5">
          <path d="M5 3l14 9-6 2-3 6z"/>
        </svg>
      </div>

      <div id="captions-layer">
        {"".join(cap_divs)}
      </div>
      {boy_html}

      {"".join(audio_tags)}
    </div>

    <script>
      window.__timelines = window.__timelines || {{}};
      const tl = gsap.timeline({{ paused: true }});
      tl.to("#top-prog-fill", {{ scaleX: 1, duration: {total_dur:.2f}, ease: "none" }}, 0);
      {chr(10).join(bg_tweens)}
      const beats = [{", ".join(beat_tweens)}];
      beats.forEach((b) => {{
        const dur = Math.max(1.0, b.end - b.start);
        if (!b.holdStart) {{
          const enterVars = b.cam === "pan_right" ? {{ opacity: 0, x: -46, scale: 0.98 }}
            : b.cam === "pan_left" ? {{ opacity: 0, x: 46, scale: 0.98 }}
            : b.cam === "zoom_out" ? {{ opacity: 0, scale: 1.07 }}
            : {{ opacity: 0, y: 36, scale: 0.94 }};
          tl.fromTo(b.sel, enterVars, {{ opacity: 1, x: 0, y: 0, scale: 1, duration: 0.28, ease: "power3.out" }}, b.start);
        }}
        if (b.cam === "zoom_in") {{
          tl.to(b.sel, {{ scale: 1.03, duration: dur - 0.3, ease: "none" }}, b.start + 0.2);
        }} else if (b.cam === "zoom_out") {{
          tl.to(b.sel, {{ scale: 0.97, duration: dur - 0.3, ease: "none" }}, b.start + 0.2);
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
      const _threePool = {{}};
      window.__render3D = function(idx, p) {{
        const cv = document.getElementById("three-cv-" + idx);
        if (!cv) return;
        const kind = cv.dataset.kind || "cube";
        const degEl = document.getElementById("three-deg-" + idx);
        const actEl = document.getElementById("three-act-" + idx);
        if (degEl) degEl.textContent = Math.round(p * 100) + "%";
        if (window.THREE) {{
          try {{
            if (!_threePool[idx]) {{
              const r = new THREE.WebGLRenderer({{ canvas: cv, antialias: true, alpha: true, preserveDrawingBuffer: true }});
              r.setSize(cv.width, cv.height, false);
              const sc = new THREE.Scene();
              const cam = new THREE.PerspectiveCamera(44, cv.width / cv.height, 0.1, 100);
              cam.position.set(0, 1.3, 4.9);
              cam.lookAt(0, 0, 0);
              sc.add(new THREE.AmbientLight(0xffffff, 0.75));
              const dl = new THREE.DirectionalLight(0x93c5fd, 1.4);
              dl.position.set(3, 5, 4);
              sc.add(dl);
              const grp = new THREE.Group();
              const state = {{ r, sc, cam, grp, kind, items: [] }};

              if (kind === "mri_scanner_3d") {{
                const bore = new THREE.Mesh(
                  new THREE.TorusGeometry(1.15, 0.36, 18, 48),
                  new THREE.MeshStandardMaterial({{ color: 0xe2e8f0, metalness: 0.35, roughness: 0.3 }})
                );
                const ring = new THREE.Mesh(
                  new THREE.TorusGeometry(0.84, 0.045, 12, 48),
                  new THREE.MeshBasicMaterial({{ color: 0x38bdf8 }})
                );
                const bed = new THREE.Mesh(
                  new THREE.BoxGeometry(0.9, 0.14, 2.4),
                  new THREE.MeshStandardMaterial({{ color: 0x007bff, metalness: 0.2, roughness: 0.4 }})
                );
                const patient = new THREE.Mesh(
                  new THREE.CapsuleGeometry(0.22, 1.15, 8, 16),
                  new THREE.MeshStandardMaterial({{ color: 0x10b981, roughness: 0.5 }})
                );
                patient.rotation.x = Math.PI / 2;
                patient.position.y = 0.22;
                const bedGrp = new THREE.Group();
                bedGrp.add(bed); bedGrp.add(patient);
                bedGrp.position.set(0, -0.35, 2.0);
                grp.rotation.y = 0.42;
                grp.add(bore); grp.add(ring); grp.add(bedGrp);
                state.bedGrp = bedGrp; state.scanRing = ring;
              }} else if (kind === "magnetic_field_3d") {{
                for (let k = 0; k < 3; k++) {{
                  const fl = new THREE.Mesh(
                    new THREE.TorusGeometry(1.35 + k * 0.38, 0.025, 10, 56),
                    new THREE.MeshBasicMaterial({{ color: 0x38bdf8, transparent: true, opacity: 0.65 }})
                  );
                  fl.rotation.x = Math.PI / 2;
                  fl.rotation.y = (k - 1) * 0.35;
                  grp.add(fl);
                }}
                const needleMat = new THREE.MeshStandardMaterial({{ color: 0x10b981, metalness: 0.3, roughness: 0.3 }});
                for (let i = 0; i < 14; i++) {{
                  const ang = (i / 14) * Math.PI * 2;
                  const rad = 0.75 + (i % 2) * 0.65;
                  const arrow = new THREE.Mesh(new THREE.ConeGeometry(0.11, 0.42, 10), needleMat);
                  arrow.position.set(Math.cos(ang) * rad, ((i % 3) - 1) * 0.48, Math.sin(ang) * rad);
                  const initRotX = ((i * 1.7) % 2.4) - 1.2;
                  const initRotZ = ((i * 2.3) % 2.6) - 1.3;
                  grp.add(arrow);
                  state.items.push({{ mesh: arrow, initRotX, initRotZ }});
                }}
              }} else if (kind === "database_3d") {{
                const dbGrp = new THREE.Group();
                const discMat = new THREE.MeshStandardMaterial({{ color: 0x007bff, metalness: 0.4, roughness: 0.3 }});
                for (let d = 0; d < 3; d++) {{
                  const disc = new THREE.Mesh(new THREE.CylinderGeometry(0.92, 0.92, 0.30, 32), discMat);
                  disc.position.y = (d - 1) * 0.42;
                  dbGrp.add(disc);
                }}
                dbGrp.position.x = 0.95;
                const pktIn = new THREE.Mesh(new THREE.BoxGeometry(0.32, 0.32, 0.32), new THREE.MeshBasicMaterial({{ color: 0x38bdf8 }}));
                const pktOut = new THREE.Mesh(new THREE.BoxGeometry(0.32, 0.32, 0.32), new THREE.MeshBasicMaterial({{ color: 0x10b981 }}));
                grp.add(dbGrp); grp.add(pktIn); grp.add(pktOut);
                state.dbGrp = dbGrp; state.pktIn = pktIn; state.pktOut = pktOut;
              }} else if (kind === "mechanical_gears_3d") {{
                const g1 = new THREE.Mesh(new THREE.TorusGeometry(0.85, 0.22, 8, 12), new THREE.MeshStandardMaterial({{ color: 0x38bdf8, metalness: 0.5, roughness: 0.3 }}));
                const g2 = new THREE.Mesh(new THREE.TorusGeometry(0.65, 0.18, 8, 10), new THREE.MeshStandardMaterial({{ color: 0x10b981, metalness: 0.5, roughness: 0.3 }}));
                g1.position.x = -0.82; g2.position.x = 0.82;
                grp.add(g1); grp.add(g2);
                state.g1 = g1; state.g2 = g2;
              }} else if (kind === "heart_pump_3d") {{
                const h = new THREE.Mesh(new THREE.IcosahedronGeometry(0.95, 2), new THREE.MeshStandardMaterial({{ color: 0xef4444, roughness: 0.35 }}));
                grp.add(h);
                state.heart = h;
              }} else {{
                grp.add(new THREE.Mesh(new THREE.BoxGeometry(1.35, 1.35, 1.35), new THREE.MeshNormalMaterial()));
                grp.add(new THREE.Mesh(new THREE.BoxGeometry(1.75, 1.75, 1.75), new THREE.MeshBasicMaterial({{ color: 0x38bdf8, wireframe: true }})));
              }}
              sc.add(grp);
              _threePool[idx] = state;
            }}
            const st = _threePool[idx];
            if (st.kind === "mri_scanner_3d") {{
              const slideP = Math.min(1, p / 0.45);
              st.bedGrp.position.z = 2.0 - slideP * 2.0;
              st.scanRing.position.z = Math.sin(p * Math.PI * 4) * 0.55;
              st.grp.rotation.y = 0.38 + Math.sin(p * Math.PI) * 0.18;
              if (actEl) actEl.textContent = p < 0.45 ? "Bed Sliding Into Bore" : "RF Scan Sweeping Body";
            }} else if (st.kind === "magnetic_field_3d") {{
              const align = Math.min(1, p * 1.25);
              st.items.forEach((it) => {{
                it.mesh.rotation.x = it.initRotX * (1 - align);
                it.mesh.rotation.z = it.initRotZ * (1 - align);
              }});
              st.grp.rotation.y = p * 0.8;
              if (actEl) actEl.textContent = align < 0.85 ? "Aligning Particles With Field" : "Particles Aligned";
            }} else if (st.kind === "database_3d") {{
              if (p < 0.55) {{
                const t = p / 0.55;
                st.pktIn.visible = true; st.pktOut.visible = false;
                st.pktIn.position.set(-2.0 + t * 2.8, 0.35 * Math.sin(t * Math.PI), 0);
                st.dbGrp.scale.setScalar(1 + (t > 0.7 ? 0.08 : 0));
                if (actEl) actEl.textContent = "Storing Data In Database";
              }} else {{
                const t = (p - 0.55) / 0.45;
                st.pktIn.visible = false; st.pktOut.visible = true;
                st.pktOut.position.set(0.8 - t * 2.8, -0.35 * Math.sin(t * Math.PI), 0);
                st.dbGrp.scale.setScalar(1.0);
                if (actEl) actEl.textContent = "Retrieving Stored Record";
              }}
            }} else if (st.kind === "mechanical_gears_3d") {{
              st.g1.rotation.z = p * Math.PI * 2;
              st.g2.rotation.z = -p * Math.PI * 2.4;
            }} else if (st.kind === "heart_pump_3d") {{
              const beat = 1 + Math.abs(Math.sin(p * Math.PI * 4)) * 0.18;
              st.heart.scale.setScalar(beat);
              st.grp.rotation.y = p * 1.2;
            }} else {{
              st.grp.rotation.y = p * Math.PI * 2;
              st.grp.rotation.x = Math.sin(p * Math.PI * 2) * 0.45;
            }}
            st.r.render(st.sc, st.cam);
            return;
          }} catch (e) {{}}
        }}
        const ctx = cv.getContext("2d");
        if (!ctx) return;
        ctx.clearRect(0, 0, cv.width, cv.height);
        const cx = cv.width / 2, cy = cv.height / 2, ang = p * Math.PI * 2;
        ctx.strokeStyle = "#38bdf8"; ctx.lineWidth = 3;
        ctx.beginPath(); ctx.ellipse(cx, cy, 130, 52, ang * 0.5, 0, Math.PI * 2); ctx.stroke();
        ctx.beginPath(); ctx.ellipse(cx, cy, 130, 52, -ang * 0.5, 0, Math.PI * 2); ctx.stroke();
        ctx.fillStyle = "#007bff"; ctx.beginPath(); ctx.arc(cx, cy, 38, 0, Math.PI * 2); ctx.fill();
        ctx.fillStyle = "#10b981"; ctx.beginPath(); ctx.arc(cx + Math.cos(ang) * 115, cy + Math.sin(ang) * 45, 12, 0, Math.PI * 2); ctx.fill();
      }};
      if (window.__render3D) {{ document.querySelectorAll(".three-canvas").forEach((el) => {{ const i = el.id.replace("three-cv-", ""); window.__render3D(Number(i), 0.12); }}); }}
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

    nar_path = reel_data.get("narration_path") or script.get("narration_path")
    if nar_path and Path(str(nar_path)).exists():
        from src.agents.audio_aligner import align_raw_audio_to_scenes

        vo_data, scenes = align_raw_audio_to_scenes(str(nar_path), scenes, audio_dir)
        script = {**script, "scenes": scenes}
    else:
        vo_data = asyncio.run(_synth_beats_audio(scenes, audio_dir))

    (proj_dir / "script_snapshot.json").write_text(json.dumps(script, indent=2, ensure_ascii=False), encoding="utf-8")
    build_hyperframes_html(script, vo_data, proj_dir / "index.html")

    chk = _run_hf(["check", "--json"], cwd=proj_dir, timeout=90)
    if chk.returncode != 0:
        print(f"[HyperFrames] check failed (rc={chk.returncode}): {chk.stdout[:300]} {chk.stderr[:300]}", flush=True)
        return None

    out_mp4 = out_mp4.resolve()
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    out_mp4.unlink(missing_ok=True)
    ren = _run_hf(["render", "--quality", quality, "-o", str(out_mp4)], cwd=proj_dir, timeout=240)
    if ren.returncode != 0:
        print(f"[HyperFrames] render failed (rc={ren.returncode}): {ren.stdout[:300]} {ren.stderr[:300]}", flush=True)
    if ren.returncode == 0 and out_mp4.exists() and out_mp4.stat().st_size > 10_000:
        ffmpeg = shutil.which("ffmpeg")
        if ffmpeg:
            mastered = out_mp4.with_suffix(".master.mp4")
            m_proc = subprocess.run(
                [ffmpeg, "-y", "-i", str(out_mp4), "-c:v", "copy",
                 "-af", "acompressor=threshold=-16dB:ratio=3:attack=5:release=50,loudnorm=I=-14:TP=-1.5:LRA=7",
                 "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", str(mastered)],
                capture_output=True, text=True, timeout=45,
            )
            if m_proc.returncode == 0 and mastered.exists() and mastered.stat().st_size > 10_000:
                mastered.replace(out_mp4)
        return out_mp4
    return None


def regenerate_scene_in_project(
    proj_dir: Path,
    scene_index: int,
    out_mp4: Path,
    visual_mode: str | None = None,
    on_screen_text: str | None = None,
    quality: str = "draft",
) -> Path | None:
    """Regenerate a single scene's visual component/text in-place without re-synthesizing other scenes."""
    snap_file = proj_dir / "script_snapshot.json"
    vo_file = proj_dir / "assets" / "audio" / "vo_timings.json"
    if not snap_file.exists() or not vo_file.exists():
        return None
    script = json.loads(snap_file.read_text(encoding="utf-8"))
    vo_data = json.loads(vo_file.read_text(encoding="utf-8"))
    scenes = script.get("scenes") or []
    if not (0 <= scene_index < len(scenes)):
        return None
    if visual_mode:
        scenes[scene_index]["visual_mode"] = visual_mode
    if on_screen_text:
        scenes[scene_index]["on_screen_text"] = on_screen_text
    snap_file.write_text(json.dumps(script, indent=2, ensure_ascii=False), encoding="utf-8")
    build_hyperframes_html(script, vo_data, proj_dir / "index.html")
    chk = _run_hf(["check", "--json"], cwd=proj_dir, timeout=90)
    if chk.returncode != 0:
        return None
    out_mp4 = out_mp4.resolve()
    out_mp4.unlink(missing_ok=True)
    ren = _run_hf(["render", "--quality", quality, "-o", str(out_mp4)], cwd=proj_dir, timeout=240)
    return out_mp4 if (ren.returncode == 0 and out_mp4.exists()) else None
