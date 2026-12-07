"""Agent 11: Reference Reel Style Cloner (yt-dlp + FFmpeg + Gemini Transcription & Style DNA)."""

from __future__ import annotations

import json
from pathlib import Path
import subprocess
from typing import Any

from src.config import KNOWLEDGE_DIR, OUTPUT_DIR
from src.llm import call_llm_json, is_demo_mode

STYLE_FILE = KNOWLEDGE_DIR / "editing_style.json"
REF_DIR = OUTPUT_DIR / "styles"
REF_DIR.mkdir(parents=True, exist_ok=True)


def load_editing_style() -> dict[str, Any]:
    """Load saved creator editing style DNA, or return default."""
    if STYLE_FILE.exists():
        try:
            return json.loads(STYLE_FILE.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {
        "style_name": "Piyush Agency Rapid-Cut",
        "cut_seconds": 1.6,
        "caption_color": "&H0015CCFA",
        "words_per_caption": 3,
        "zoom_motion": True,
        "notes": "Fast cuts, bold yellow kinetic captions, dark blurred studio backdrop.",
    }


def download_reference_reel(url: str) -> Path:
    """Download a reference Instagram Reel or YouTube Short using yt-dlp."""
    out_tpl = str(REF_DIR / "ref_%(id)s.%(ext)s")
    proc = subprocess.run(
        ["yt-dlp", "-f", "mp4/best", "-o", out_tpl, "--no-playlist", url],
        capture_output=True, text=True,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"yt-dlp download failed: {proc.stderr[:300]}")
    files = sorted(REF_DIR.glob("ref_*.mp4"), key=lambda p: p.stat().st_mtime, reverse=True)
    if not files:
        raise RuntimeError("Downloaded MP4 not found.")
    return files[0]


def clone_creator_style(url_or_description: str) -> dict[str, Any]:
    """Download (if URL) + analyze creator editing style & save to knowledge/editing_style.json."""
    video_path: Path | None = None
    meta_info = url_or_description

    if url_or_description.startswith("http"):
        try:
            video_path = download_reference_reel(url_or_description)
            meta_info = f"Downloaded video: {video_path.name} from {url_or_description}"
        except Exception as exc:
            meta_info = f"Reference URL: {url_or_description} (download note: {exc})"

    if is_demo_mode():
        style = {
            "style_name": "Cloned Creator Style",
            "source": url_or_description,
            "cut_seconds": 1.4,
            "caption_color": "&H0015CCFA",
            "words_per_caption": 3,
            "zoom_motion": True,
            "notes": f"Cloned fast-cut style from {meta_info}",
        }
        STYLE_FILE.write_text(json.dumps(style, indent=2), encoding="utf-8")
        return style

    prompt = f"""Analyze this creator reference for automated video editing:
{meta_info}

Generate a reusable Editing Style DNA config for FFmpeg + Motion Graphics + Voice.
Return JSON with keys:
- "style_name": string
- "visual_theme": one of ["deep_dive_3d", "night_file_3d", "inside_out_blueprint", "stick_story", "paper_atlas"]
- "graphics_style": string (3D cards, overlays, caption styling)
- "editing_pace": string (e.g. "1.4s rapid cuts")
- "voice_effect": one of ["energetic_creator", "deep_authority", "fast_explainer"]
- "video_effect": one of ["dynamic_pan_zoom", "punch_zoom_shake", "smooth_blueprint_glide"]
- "sfx_style": one of ["pop_whoosh_every_cut", "whoosh_heavy", "minimal_pop"]
- "cut_seconds": number (e.g. 1.2 to 2.5)
- "caption_color": string (ASS BGR hex like "&H0015CCFA" for yellow or "&H00FFFFFF" for white)
- "words_per_caption": integer (2 to 4)
- "zoom_motion": boolean
- "notes": string (summary of pacing, transitions, and captions)"""
    style = call_llm_json(prompt, system_role="You are the AI Video Style Cloner Agent.")
    style["source"] = url_or_description
    if video_path:
        style["downloaded_file"] = str(video_path)
    STYLE_FILE.write_text(json.dumps(style, indent=2, ensure_ascii=False), encoding="utf-8")
    return style


def get_viral_production_blueprint(
    seed: int = 0,
    research: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Auto-clone the highest-liked/most-viral IG post/reel found in live research, or pick from seed library."""
    themes = ["pycode_ide", "hud_roadmap", "cream_flow_3d", "deep_dive_3d", "inside_out_blueprint", "night_file_3d", "stick_story", "paper_atlas"]
    voices = ["energetic_creator", "deep_authority", "fast_explainer"]
    vfx_list = ["dynamic_pan_zoom", "punch_zoom_shake", "smooth_blueprint_glide"]
    sfx_list = ["pop_whoosh_every_cut", "whoosh_heavy", "minimal_pop"]

    # 1. Prioritize real highest-liked live Instagram winners saved by researcher.py
    top_viral_file = OUTPUT_DIR / "top_viral_ig.json"
    if top_viral_file.exists():
        try:
            winners = json.loads(top_viral_file.read_text(encoding="utf-8"))
            if winners:
                w = winners[seed % min(3, len(winners))]
                cap_low = (w.get("caption") or "").lower()
                if any(k in cap_low for k in ("python", "c++", "code", "loop", "function", "bug", "api")):
                    chosen_theme, chosen_voice, chosen_vfx = "pycode_ide", "deep_authority", "smooth_blueprint_glide"
                elif any(k in cap_low for k in ("roadmap", "step-by-step", "beginner", "level", "git", "javascript")):
                    chosen_theme, chosen_voice, chosen_vfx = "hud_roadmap", "energetic_creator", "dynamic_pan_zoom"
                else:
                    chosen_theme, chosen_voice, chosen_vfx = "cream_flow_3d", "fast_explainer", "punch_zoom_shake"
                return {
                    "creator": f"{w.get('creator', '@viral')} ({w.get('likes', 0):,} likes)",
                    "style": f"Cloned Top-Liked IG Winner ({w.get('media_type', 'REEL')})",
                    "hook_pattern": (w.get("caption") or "")[:110],
                    "why_viral": f"Top-performing live IG post with {w.get('likes', 0):,} likes & {w.get('comments', 0)} comments.",
                    "visual_theme": chosen_theme,
                    "graphics_style": f"Modeled after {w.get('creator')} top-liked Motion-Graphics style ({chosen_theme})",
                    "editing_pace": "1.2s-1.8s fast micro-beat transitions",
                    "voice_effect": chosen_voice,
                    "video_effect": chosen_vfx,
                    "sfx_style": "pop_whoosh_every_cut",
                }
        except Exception:
            pass

    # 2. If live research discovered a fresh external trend/creator, model dynamically from it
    src = (research or {}).get("source", "")
    if research and (src.startswith("IG ") or seed % 2 == 1):
        return {
            "creator": src or "Live Viral Trend",
            "style": f"Live Trend Adaptation ({src or 'Cross-Platform'})",
            "hook_pattern": research.get("selected_topic", "")[:90],
            "why_viral": research.get("why_viral", "Derived dynamically from live viral signals."),
            "visual_theme": themes[seed % len(themes)],
            "graphics_style": "3D floating perspective cards + live B-roll + bold kinetic captions",
            "editing_pace": "1.5s-2.2s dynamic cuts synced with voiceover",
            "voice_effect": voices[seed % len(voices)],
            "video_effect": vfx_list[seed % len(vfx_list)],
            "sfx_style": sfx_list[seed % len(sfx_list)],
        }

    ref_file = KNOWLEDGE_DIR / "reference_reels.json"
    if ref_file.exists():
        try:
            refs = json.loads(ref_file.read_text(encoding="utf-8"))
            if refs:
                chosen = refs[seed % len(refs)]
                return {
                    "creator": chosen.get("creator", "@theblur.io"),
                    "style": chosen.get("style", "Rapid-Cut 3D Showcase"),
                    "hook_pattern": chosen.get("hook", ""),
                    "why_viral": chosen.get("why_viral", ""),
                    "visual_theme": chosen.get("visual_theme", "deep_dive_3d"),
                    "graphics_style": chosen.get("graphics_style", "3D cards + bold kinetic captions"),
                    "editing_pace": chosen.get("editing_pace", "1.6s rapid cuts"),
                    "voice_effect": chosen.get("voice_effect", "energetic_creator"),
                    "video_effect": chosen.get("video_effect", "dynamic_pan_zoom"),
                    "sfx_style": chosen.get("sfx_style", "pop_whoosh_every_cut"),
                }
        except Exception:
            pass
    return {
        "creator": "@theblur.io",
        "style": "Rapid-Cut 3D Showcase",
        "hook_pattern": "Stop doing this manually -> Comment WEB",
        "why_viral": "Fast visual proof + crisp 3D overlays",
        "visual_theme": "deep_dive_3d",
        "graphics_style": "3D floating UI cards + kinetic captions",
        "editing_pace": "1.6s rapid cuts",
        "voice_effect": "energetic_creator",
        "video_effect": "dynamic_pan_zoom",
        "sfx_style": "pop_whoosh_every_cut",
    }
