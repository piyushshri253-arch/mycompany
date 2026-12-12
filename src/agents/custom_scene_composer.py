"""Dynamic Custom Scene Composer: generates word-synced, script-specific visual objects in Morena's style."""

from __future__ import annotations

import html
import re
from typing import Any

from src.agents.asset_manager import get_svg_icon
from src.llm import call_llm_json, is_demo_mode


def _find_word_time(words: list[dict[str, Any]], trigger: str, fallback: float, start: float, end: float) -> float:
    """Find the exact absStart timestamp when a trigger word is spoken."""
    trig = re.sub(r"[^a-z0-9]", "", (trigger or "").lower())
    if not trig or not words:
        return round(fallback, 3)
    for w in words:
        tok = re.sub(r"[^a-z0-9]", "", str(w.get("text") or "").lower())
        if tok and (tok == trig or trig in tok or tok in trig and len(tok) >= 3):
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
    """Ask LLM to compose script-specific interactive objects synchronized to spoken words."""
    if is_demo_mode():
        return None

    narration = (sc.get("spoken") or sc.get("narration") or "").strip()
    if len(narration) < 18:
        return None

    dur = max(1.5, end - start)
    word_list = [str(w.get("text") or "") for w in words[:40] if w.get("text")]
    headline = (sc.get("on_screen_text") or sc.get("card_title") or sem.get("main_subject") or "SYSTEM").strip()[:42]

    prompt = f"""You are a Motion Graphics Director for Morena (@codewithpiyush.ai).
Given this narration sentence and its spoken words, design 3 to 4 domain-specific visual objects that LITERALLY illustrate what is being said (e.g., if it mentions a clinic queue -> counter "09", patient icons, "Waiting 2:00:00" alert; if it mentions booking -> typing input "Rahul", "Get Token" button; if it mentions an API/order/payment -> order card, status badge, etc.).
DO NOT use generic placeholder text. Use real concrete values matching the narration.

NARRATION: {narration}
HEADLINE: {headline}
SPOKEN WORDS: {', '.join(word_list)}

Return a strict JSON object:
{{
  "top_badges": ["Badge 1 (max 22 chars)", "Badge 2 (max 24 chars)"],
  "objects": [
    {{
      "kind": "counter_box" | "icon_row" | "typing_input" | "flow_steps" | "alert_banner",
      "label": "SHORT UPPERCASE LABEL (max 22 chars)",
      "value": "Concrete value (e.g. '09', 'Rahul Sharma', '2:00:00', '200 OK')",
      "sub": "Optional short subtext (max 30 chars)",
      "tone": "neutral" | "good" | "bad" | "accent",
      "items": ["item1", "item2", "item3"],
      "trigger_word": "exact word from SPOKEN WORDS when this object should animate in"
    }}
  ]
}}"""

    try:
        spec = call_llm_json(prompt, system_role="Output strict JSON only. Concrete domain objects only.")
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
            tweens.append(f'tl.fromTo("#cso-bg-{idx}-{bi}", {{ opacity: 0, y: -10 }}, {{ opacity: 1, y: 0, duration: 0.22 }}, {start + 0.12 + bi * 0.14:.3f});')

    n_objs = len(objs)
    for oi, obj in enumerate(objs):
        if not isinstance(obj, dict):
            continue
        kind = str(obj.get("kind") or "alert_banner")
        lbl = html.escape(str(obj.get("label") or "STATUS")[:26])
        val = html.escape(str(obj.get("value") or "")[:34])
        sub = html.escape(str(obj.get("sub") or "")[:36])
        tone = str(obj.get("tone") or "neutral")
        tone_cls = f"cso-tone-{tone}" if tone in ("good", "bad", "accent") else ""
        default_t = start + 0.25 + (dur * 0.68 * oi / max(1, n_objs))
        t_at = _find_word_time(words, str(obj.get("trigger_word") or ""), default_t, start, end)
        el_id = f"cso-{idx}-{oi}"

        if kind == "counter_box":
            body_parts.append(f"""
            <div id="{el_id}" class="cso-counter {tone_cls}">
              <div><div class="cso-c-lbl">{lbl}</div><div class="cso-c-sub">{sub or "LIVE"}</div></div>
              <div class="cso-c-val">{val or "01"}</div>
            </div>""")
        elif kind == "icon_row":
            items = [str(x)[:18] for x in (obj.get("items") or ["Step 1", "Step 2", "Step 3"])[:4]]
            chips = "".join(
                f'<div class="cso-ichip"><span class="cso-isvg">{get_svg_icon(it)}</span><span>{html.escape(it)}</span></div>'
                for it in items
            )
            body_parts.append(f'<div id="{el_id}" class="cso-irow">{chips}</div>')
        elif kind == "typing_input":
            body_parts.append(f"""
            <div id="{el_id}" class="cso-input-wrap">
              <div class="cso-in-lbl">{lbl}</div>
              <div class="cso-in-box"><span class="cso-in-val">{val or "User Input"}</span><span class="cso-caret">|</span></div>
            </div>""")
        elif kind == "flow_steps":
            items = [str(x)[:16] for x in (obj.get("items") or ["Input", "Process", "Done"])[:3]]
            steps_html = '<span class="cso-arr">→</span>'.join(
                f'<span class="cso-fchip">{html.escape(it)}</span>' for it in items
            )
            body_parts.append(f'<div id="{el_id}" class="cso-flow">{steps_html}</div>')
        else:
            body_parts.append(f"""
            <div id="{el_id}" class="cso-alert {tone_cls}">
              <span class="cso-al-lbl">{lbl}</span>
              <span class="cso-al-val">{val or sub}</span>
            </div>""")

        tweens.append(f'tl.fromTo("#{el_id}", {{ opacity: 0, y: 18, scale: 0.94 }}, {{ opacity: 1, y: 0, scale: 1, duration: 0.30, ease: "back.out(1.4)" }}, {t_at:.3f});')

    lead_icon = get_svg_icon(f"{headline} {narration}")
    full_html = f"""
    <div class="ui-title-row"><span class="ui-icon">{lead_icon}</span><span>{html.escape(headline)}</span></div>
    <div class="cso-stage">{"".join(body_parts)}</div>"""
    return full_html, tweens
