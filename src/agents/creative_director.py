"""Dynamic Creative Director: generates a unique editing blueprint per Reel across 6 genres."""

from __future__ import annotations

import json
from typing import Any

from src.config import OUTPUT_DIR

RECENT_BLUEPRINTS_FILE = OUTPUT_DIR / "recent_blueprints.json"

GENRE_BLUEPRINTS: dict[str, dict[str, Any]] = {
    "cinematic_documentary": {
        "genre": "cinematic_documentary",
        "label": "Cinematic Documentary",
        "bg_primary": (10, 14, 20),
        "bg_secondary": (22, 32, 46),
        "accent": (245, 158, 11),
        "accent_alt": (56, 189, 248),
        "text_color": (248, 250, 252),
        "subtitle_highlight": (251, 191, 36),
        "grade": "contrast=1.10,saturation=0.88,vignette=0.35",
        "music_mood": "docu_drone",
        "voice_effect": "deep_authority",
        "subtitle_mode": "bottom_cinematic",
        "compositions": ["full_bleed_broll_kinetic", "split_before_after_wipe", "minimal_cinematic_lower_third"],
        "camera_motions": ["push_in", "parallax_drift", "pull_back"],
        "transitions": ["fadeblack", "dissolve", "smoothleft"],
        "sfx_cues": ["bass_hit", "whoosh", "bass_hit"],
    },
    "thriller": {
        "genre": "thriller",
        "label": "High-Contrast Thriller",
        "bg_primary": (12, 8, 12),
        "bg_secondary": (32, 10, 18),
        "accent": (239, 68, 68),
        "accent_alt": (249, 115, 22),
        "text_color": (255, 245, 245),
        "subtitle_highlight": (248, 113, 113),
        "grade": "contrast=1.22,saturation=0.78,vignette=0.48",
        "music_mood": "thriller_pulse",
        "voice_effect": "deep_authority",
        "subtitle_mode": "center_kinetic",
        "compositions": ["full_bleed_broll_kinetic", "animated_terminal_typing", "split_before_after_wipe"],
        "camera_motions": ["whip_zoom", "pan_left", "push_in"],
        "transitions": ["fadeblack", "slideleft", "radial"],
        "sfx_cues": ["bass_hit", "whoosh", "bass_hit"],
    },
    "emotional_storytelling": {
        "genre": "emotional_storytelling",
        "label": "Emotional Storytelling",
        "bg_primary": (18, 15, 14),
        "bg_secondary": (38, 28, 22),
        "accent": (251, 146, 60),
        "accent_alt": (253, 224, 71),
        "text_color": (255, 251, 235),
        "subtitle_highlight": (253, 186, 116),
        "grade": "contrast=1.06,saturation=1.08,warm=1.10,vignette=0.25",
        "music_mood": "warm_pad",
        "voice_effect": "energetic_creator",
        "subtitle_mode": "bottom_cinematic",
        "compositions": ["full_bleed_broll_kinetic", "minimal_cinematic_lower_third", "split_before_after_wipe"],
        "camera_motions": ["parallax_drift", "push_in", "pull_back"],
        "transitions": ["dissolve", "smoothup", "fadeblack"],
        "sfx_cues": ["pop", "whoosh", "pop"],
    },
    "technology_explainer": {
        "genre": "technology_explainer",
        "label": "Technology Explainer",
        "bg_primary": (8, 14, 26),
        "bg_secondary": (15, 28, 52),
        "accent": (34, 211, 238),
        "accent_alt": (52, 211, 153),
        "text_color": (241, 245, 249),
        "subtitle_highlight": (34, 211, 238),
        "grade": "contrast=1.12,saturation=1.14,vignette=0.22",
        "music_mood": "tech_synth",
        "voice_effect": "fast_explainer",
        "subtitle_mode": "bottom_cinematic",
        "compositions": ["split_before_after_wipe", "animated_terminal_typing", "data_flow_particles"],
        "camera_motions": ["push_in", "pan_right", "parallax_drift"],
        "transitions": ["slideleft", "wipeup", "smoothleft"],
        "sfx_cues": ["whoosh", "type_tick", "pop"],
    },
    "futuristic_storytelling": {
        "genre": "futuristic_storytelling",
        "label": "Futuristic Storytelling",
        "bg_primary": (7, 10, 24),
        "bg_secondary": (28, 14, 54),
        "accent": (168, 85, 247),
        "accent_alt": (34, 211, 238),
        "text_color": (248, 250, 252),
        "subtitle_highlight": (192, 132, 252),
        "grade": "contrast=1.16,saturation=1.18,vignette=0.30",
        "music_mood": "futuristic_ambient",
        "voice_effect": "energetic_creator",
        "subtitle_mode": "upper_lower_split",
        "compositions": ["hud_telemetry_overlay", "data_flow_particles", "animated_terminal_typing"],
        "camera_motions": ["push_in", "parallax_drift", "whip_zoom"],
        "transitions": ["circleopen", "smoothleft", "radial"],
        "sfx_cues": ["bass_hit", "whoosh", "pop"],
    },
    "fast_paced_educational": {
        "genre": "fast_paced_educational",
        "label": "Fast-Paced Educational",
        "bg_primary": (12, 16, 22),
        "bg_secondary": (20, 42, 36),
        "accent": (16, 185, 129),
        "accent_alt": (250, 204, 21),
        "text_color": (255, 255, 255),
        "subtitle_highlight": (52, 211, 153),
        "grade": "contrast=1.14,saturation=1.18,vignette=0.18",
        "music_mood": "energetic_beat",
        "voice_effect": "fast_explainer",
        "subtitle_mode": "center_kinetic",
        "compositions": ["full_bleed_broll_kinetic", "data_flow_particles", "split_before_after_wipe"],
        "camera_motions": ["whip_zoom", "pan_right", "push_in"],
        "transitions": ["slideleft", "wiperight", "smoothup"],
        "sfx_cues": ["pop", "whoosh", "pop"],
    },
}


def _load_recent_genres() -> list[str]:
    if not RECENT_BLUEPRINTS_FILE.exists():
        return []
    try:
        return [str(x) for x in json.loads(RECENT_BLUEPRINTS_FILE.read_text(encoding="utf-8"))][-4:]
    except Exception:
        return []


def _record_genre(genre: str) -> None:
    try:
        recent = _load_recent_genres()
        recent.append(genre)
        RECENT_BLUEPRINTS_FILE.parent.mkdir(parents=True, exist_ok=True)
        RECENT_BLUEPRINTS_FILE.write_text(json.dumps(recent[-12:], indent=2), encoding="utf-8")
    except Exception:
        pass


def build_editing_blueprint(script: dict[str, Any], seed: int = 0) -> dict[str, Any]:
    """Generate a unique per-Reel editing blueprint avoiding recent genre repetition."""
    explicit = str(script.get("editing_genre") or script.get("creative_genre") or "").strip().lower()
    title_blob = f"{script.get('title', '')} {script.get('story_format', '')} {script.get('hook', '')}".lower()

    recent = _load_recent_genres()
    all_genres = list(GENRE_BLUEPRINTS.keys())

    if explicit in GENRE_BLUEPRINTS:
        chosen_genre = explicit
    else:
        # Topic-aware preference, filtered against recent genres so consecutive Reels never look identical
        preferred_order = list(all_genres)
        if any(k in title_blob for k in ("pdf", "database", "api", "python", "code", "sql", "pipeline")):
            preferred_order = ["technology_explainer", "fast_paced_educational", "futuristic_storytelling", "cinematic_documentary", "thriller", "emotional_storytelling"]
        elif any(k in title_blob for k in ("hack", "security", "leak", "error", "crash", "warning", "stop")):
            preferred_order = ["thriller", "cinematic_documentary", "technology_explainer", "fast_paced_educational", "futuristic_storytelling", "emotional_storytelling"]
        elif any(k in title_blob for k in ("future", "ai", "agent", "autonomous", "2026", "neural")):
            preferred_order = ["futuristic_storytelling", "technology_explainer", "cinematic_documentary", "fast_paced_educational", "thriller", "emotional_storytelling"]
        elif any(k in title_blob for k in ("founder", "journey", "business", "client", "struggle", "save")):
            preferred_order = ["emotional_storytelling", "cinematic_documentary", "fast_paced_educational", "technology_explainer", "futuristic_storytelling", "thriller"]

        fresh = [g for g in preferred_order if g not in recent[-2:]]
        pool = fresh or preferred_order
        chosen_genre = pool[seed % len(pool)]

    _record_genre(chosen_genre)
    base = dict(GENRE_BLUEPRINTS[chosen_genre])

    scenes = script.get("scenes") or []
    n_scenes = max(1, len(scenes))
    scene_plans: list[dict[str, Any]] = []
    comps = base["compositions"]
    cams = base["camera_motions"]
    trans = base["transitions"]
    sfxs = base["sfx_cues"]

    for i in range(n_scenes):
        sc = scenes[i] if i < len(scenes) else {}
        layout_hint = str(sc.get("layout_type") or "").lower()
        comp = comps[(i + seed) % len(comps)]
        if layout_hint == "terminal_code" or sc.get("code_lines"):
            comp = "animated_terminal_typing"
        elif layout_hint == "before_after" and (sc.get("before_text") or sc.get("after_text")):
            comp = "split_before_after_wipe"

        # Guarantee adjacent scenes never share identical composition
        if scene_plans and scene_plans[-1]["composition"] == comp:
            for alt in comps:
                if alt != comp:
                    comp = alt
                    break

        scene_plans.append({
            "scene_idx": i,
            "composition": comp,
            "camera_motion": cams[(i + seed) % len(cams)],
            "transition": trans[i % len(trans)],
            "sfx_cue": sfxs[i % len(sfxs)],
            "text_position": base["subtitle_mode"],
        })

    base["scene_plans"] = scene_plans
    return base
