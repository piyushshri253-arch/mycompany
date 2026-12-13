"""Dynamic Custom Scene Composer: generates word-synced visual SVG objects & phone mockups in Morena's style."""

from __future__ import annotations

import html
import re
from pathlib import Path
from typing import Any

from src.agents.asset_manager import get_svg_icon
from src.config import BASE_DIR
from src.llm import call_llm_json, is_demo_mode

CUSTOM_OBJECTS_DIR = BASE_DIR / "assets" / "custom_objects"
_ASSET_EXTS = {".png", ".jpg", ".jpeg", ".webp", ".svg"}


def find_custom_object_for_scene(idx: int, narration: str, sc: dict[str, Any]) -> Path | None:
    """Strictly match a user-supplied asset from assets/custom_objects/ ONLY if scene-numbered or exact keyword matches."""
    if not CUSTOM_OBJECTS_DIR.exists():
        return None
    files = [p for p in CUSTOM_OBJECTS_DIR.iterdir() if p.is_file() and p.suffix.lower() in _ASSET_EXTS]
    if not files:
        return None

    # 1. Exact scene override (scene_1.png, scene1.png, etc.)
    for p in files:
        stem = p.stem.lower()
        if stem in (f"scene_{idx + 1}", f"scene{idx + 1}"):
            return p

    # 2. Strict scored keyword match against narration words (ignore generic suffixes)
    _GENERIC = {"magic", "orb", "deal", "hub", "bird", "gear", "gears", "cross", "grid", "bell", "stack", "chip", "bolt", "link", "docs"}
    nar_tokens = set(re.findall(r"[a-z0-9]{4,}", (narration or "").lower()))
    best_p: Path | None = None
    best_score = 0
    for p in files:
        stem_tokens = [t for t in re.split(r"[^a-z0-9]+", p.stem.lower()) if len(t) >= 4 and not t.startswith("scene") and t not in _GENERIC]
        score = sum(1 for tok in stem_tokens if tok in nar_tokens)
        if score > best_score:
            best_score = score
            best_p = p
    return best_p if best_score > 0 else None

_PROP_SVGS: dict[str, str] = {
    "chair": '<svg viewBox="0 0 64 64" width="64" height="64"><path d="M16 14h32v20H16z" fill="none" stroke="currentColor" stroke-width="4" rx="6"/><path d="M10 26h8v16h28V26h8v22H10z" fill="currentColor" opacity="0.22"/><path d="M10 26h8v16h28V26h8v22H10zM16 48v8M48 48v8" fill="none" stroke="currentColor" stroke-width="4" stroke-linecap="round"/></svg>',
    "person": '<svg viewBox="0 0 64 64" width="58" height="58"><circle cx="32" cy="20" r="11" fill="currentColor"/><path d="M12 54c0-11 9-18 20-18s20 7 20 18" fill="currentColor"/></svg>',
    "clock": '<svg viewBox="0 0 64 64" width="56" height="56"><circle cx="32" cy="32" r="24" fill="none" stroke="currentColor" stroke-width="4.5"/><path d="M32 18v15l10 6" fill="none" stroke="currentColor" stroke-width="4.5" stroke-linecap="round"/></svg>',
    "server": '<svg viewBox="0 0 64 64" width="60" height="60"><rect x="10" y="10" width="44" height="18" rx="4" fill="none" stroke="currentColor" stroke-width="4"/><rect x="10" y="36" width="44" height="18" rx="4" fill="none" stroke="currentColor" stroke-width="4"/><circle cx="20" cy="19" r="3" fill="#10b981"/><circle cx="20" cy="45" r="3" fill="#38bdf8"/></svg>',
    "cart": '<svg viewBox="0 0 64 64" width="58" height="58"><path d="M8 12h8l8 28h24l6-18H20" fill="none" stroke="currentColor" stroke-width="4" stroke-linecap="round" stroke-linejoin="round"/><circle cx="26" cy="50" r="4" fill="currentColor"/><circle cx="46" cy="50" r="4" fill="currentColor"/></svg>',
    "money": '<svg viewBox="0 0 64 64" width="58" height="58"><rect x="8" y="16" width="48" height="32" rx="6" fill="none" stroke="currentColor" stroke-width="4"/><circle cx="32" cy="32" r="8" fill="currentColor" opacity="0.28"/><circle cx="32" cy="32" r="8" fill="none" stroke="currentColor" stroke-width="3.5"/></svg>',
    "laptop": '<svg viewBox="0 0 64 64" width="60" height="60"><rect x="12" y="14" width="40" height="26" rx="3" fill="none" stroke="currentColor" stroke-width="4"/><path d="M6 46h52" stroke="currentColor" stroke-width="5" stroke-linecap="round"/></svg>',
}


def _find_word_time(words: list[dict[str, Any]], trigger: str, fallback: float, start: float, end: float) -> float:
    """Find the exact absStart timestamp when a trigger word is spoken."""
    trig = re.sub(r"[^a-z0-9]", "", (trigger or "").lower())
    if not trig or not words:
        return round(fallback, 3)
    for w in words:
        tok = re.sub(r"[^a-z0-9]", "", str(w.get("text") or "").lower())
        if tok and (tok == trig or trig in tok or (tok in trig and len(tok) >= 3)):
            t = float(w.get("absStart") or w.get("start") or fallback)
            return round(max(start + 0.08, min(end - 0.35, t)), 3)
    return round(fallback, 3)


def compose_custom_scene_objects(
    idx: int,
    sc: dict[str, Any],
    sem: dict[str, Any],
    words: list[dict[str, Any]],
    start: float,
    end: float,
    is_dark: bool = False,
) -> tuple[str, list[str]] | None:
    """Compose word-synced visual SVG objects, LED boards, or realistic phone mockups."""
    if is_demo_mode():
        return None

    narration = (sc.get("spoken") or sc.get("narration") or "").strip()
    if len(narration) < 18:
        return None

    dur = max(1.5, end - start)
    word_list = [str(w.get("text") or "") for w in words[:40] if w.get("text")]
    headline = (sc.get("on_screen_text") or sc.get("card_title") or sem.get("main_subject") or "SYSTEM").strip()[:42]

    prompt = f"""You are a Visual Motion Director for Morena (@codewithpiyush.ai).
Given this narration, choose 2 to 4 VISUAL OBJECTS (not plain text cards!) that literally show the story:
- Available object kinds:
  1. "led_board": Digital counter board (e.g. label="NOW SERVING", value="09", sub="MANUAL QUEUE", tone="bad"|"good")
  2. "prop_row": Visual illustration row using prop="person"|"chair"|"server"|"cart"|"money"|"laptop"|"clock", count=3..5, label="5 PATIENTS WAITING"
  3. "phone_typing": Realistic smartphone mockup with app_name, action_title, input_label, input_value, button_text
  4. "timer_alert": Big visual clock + time/status (e.g. label="WAITING TIME", value="2:00:00", tone="bad"|"good")
  5. "flow_steps": 3 connected visual nodes (items=["Step 1", "Step 2", "Step 3"])

NARRATION: {narration}
HEADLINE: {headline}
SPOKEN WORDS: {', '.join(word_list)}

Return strict JSON:
{{
  "top_badges": ["Badge 1", "Badge 2"],
  "objects": [
    {{
      "kind": "led_board" | "prop_row" | "phone_typing" | "timer_alert" | "flow_steps",
      "prop": "person" | "chair" | "server" | "cart" | "money" | "laptop" | "clock",
      "count": 4,
      "label": "SHORT LABEL",
      "value": "09 or 2:00:00 or Rahul",
      "sub": "short subtext",
      "app_name": "App Name (for phone_typing)",
      "action_title": "Book Token (for phone_typing)",
      "button_text": "Get Token (for phone_typing)",
      "tone": "neutral" | "good" | "bad",
      "items": ["a", "b", "c"],
      "trigger_word": "word from SPOKEN WORDS"
    }}
  ]
}}"""

    try:
        spec = call_llm_json(prompt, system_role="Output strict JSON only. Use visual props & phone mockups.")
    except Exception:
        return None

    if not isinstance(spec, dict) or not isinstance(spec.get("objects"), list) or not spec["objects"]:
        return None

    objs = spec["objects"][:4]
    badges = [str(b)[:24] for b in (spec.get("top_badges") or [])[:2] if b]
    badges_html = "".join(
        f'<span id="cso-bg-{idx}-{bi}" class="cso-pill {"cso-pill-acc" if bi == 1 else ""}">{html.escape(b)}</span>'
        for bi, b in enumerate(badges)
    )

    body_parts: list[str] = []
    tweens: list[str] = []
    if badges_html:
        body_parts.append(f'<div class="cso-badges">{badges_html}</div>')
        for bi in range(len(badges)):
            tweens.append(f'tl.fromTo("#cso-bg-{idx}-{bi}", {{ opacity: 0, y: -10 }}, {{ opacity: 1, y: 0, duration: 0.22 }}, {start + 0.10 + bi * 0.14:.3f});')

    n_objs = len(objs)
    for oi, obj in enumerate(objs):
        if not isinstance(obj, dict):
            continue
        kind = str(obj.get("kind") or "timer_alert")
        lbl = html.escape(str(obj.get("label") or "STATUS")[:24])
        val = html.escape(str(obj.get("value") or "")[:28])
        sub = html.escape(str(obj.get("sub") or "")[:32])
        tone = str(obj.get("tone") or "neutral")
        tone_cls = f"cso-tone-{tone}" if tone in ("good", "bad") else ""
        default_t = start + 0.22 + (dur * 0.65 * oi / max(1, n_objs))
        t_at = _find_word_time(words, str(obj.get("trigger_word") or ""), default_t, start, end)
        el_id = f"cso-{idx}-{oi}"

        if kind == "led_board":
            body_parts.append(f"""
            <div id="{el_id}" class="cso-counter {tone_cls}">
              <div><div class="cso-c-lbl">{lbl}</div><div class="cso-c-sub">{sub or "LIVE"}</div></div>
              <div class="cso-c-val">{val or "09"}</div>
            </div>""")
            tweens.append(f'tl.fromTo("#{el_id}", {{ opacity: 0, y: 18, scale: 0.94 }}, {{ opacity: 1, y: 0, scale: 1, duration: 0.30, ease: "back.out(1.4)" }}, {t_at:.3f});')

        elif kind == "prop_row":
            prop_key = str(obj.get("prop") or "person").lower()
            svg = _PROP_SVGS.get(prop_key, _PROP_SVGS["person"])
            cnt = max(3, min(5, int(obj.get("count") or 4)))
            props_html = "".join(
                f'<div id="{el_id}-p{pi}" class="cso-prop-item {tone_cls}">{svg}</div>'
                for pi in range(cnt)
            )
            body_parts.append(f'<div id="{el_id}" class="cso-prop-row">{props_html}</div>')
            tweens.append(f'tl.fromTo("#{el_id}", {{ opacity: 0 }}, {{ opacity: 1, duration: 0.15 }}, {t_at:.3f});')
            for pi in range(cnt):
                tweens.append(f'tl.fromTo("#{el_id}-p{pi}", {{ opacity: 0, y: 18, scale: 0.7 }}, {{ opacity: 1, y: 0, scale: 1, duration: 0.22, ease: "back.out(1.8)" }}, {t_at + pi * 0.12:.3f});')

        elif kind == "phone_typing":
            app_name = html.escape(str(obj.get("app_name") or "App")[:24])
            act_title = html.escape(str(obj.get("action_title") or "Quick Booking")[:28])
            btn_txt = html.escape(str(obj.get("button_text") or "Confirm")[:20])
            body_parts.append(f"""
            <div id="{el_id}" class="cso-phone">
              <div class="cso-ph-top"><span>9:41</span><span class="cso-ph-notch"></span><span>5G</span></div>
              <div class="cso-ph-app">{app_name}</div>
              <div class="cso-ph-title">{act_title}</div>
              <div class="cso-ph-input"><span class="cso-ph-lbl">{lbl}</span><span class="cso-ph-val">{val or "Rahul"}<span class="cso-caret">|</span></span></div>
              <div id="{el_id}-btn" class="cso-ph-btn">{btn_txt}</div>
            </div>""")
            tweens.append(f'tl.fromTo("#{el_id}", {{ opacity: 0, y: 24, scale: 0.94 }}, {{ opacity: 1, y: 0, scale: 1, duration: 0.35, ease: "back.out(1.4)" }}, {t_at:.3f});')
            tweens.append(f'tl.to("#{el_id}-btn", {{ scale: 0.94, duration: 0.12, yoyo: true, repeat: 1 }}, {min(end - 0.3, t_at + 0.9):.3f});')

        elif kind == "timer_alert":
            clk = _PROP_SVGS["clock"]
            body_parts.append(f"""
            <div id="{el_id}" class="cso-timer {tone_cls}">
              <span class="cso-tm-ico">{clk}</span>
              <div style="flex:1;"><div class="cso-tm-lbl">{lbl}</div><div class="cso-tm-val">{val or "2:00:00"}</div></div>
            </div>""")
            tweens.append(f'tl.fromTo("#{el_id}", {{ opacity: 0, x: -16, scale: 0.95 }}, {{ opacity: 1, x: 0, scale: 1, duration: 0.30, ease: "back.out(1.5)" }}, {t_at:.3f});')

        else:
            items = [str(x)[:16] for x in (obj.get("items") or ["Input", "Process", "Done"])[:3]]
            steps_html = '<span class="cso-arr">→</span>'.join(
                f'<span class="cso-fchip">{html.escape(it)}</span>' for it in items
            )
            body_parts.append(f'<div id="{el_id}" class="cso-flow">{steps_html}</div>')
            tweens.append(f'tl.fromTo("#{el_id}", {{ opacity: 0, y: 14 }}, {{ opacity: 1, y: 0, duration: 0.28 }}, {t_at:.3f});')

    lead_icon = get_svg_icon(f"{headline} {narration}")
    full_html = f"""
    <div class="ui-title-row"><span class="ui-icon">{lead_icon}</span><span>{html.escape(headline)}</span></div>
    <div class="cso-stage">{"".join(body_parts)}</div>"""
    return full_html, tweens
