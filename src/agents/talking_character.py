"""Word-by-Word Lip-Sync Animated Boy Character for HyperFrames (100% Free & Deterministic)."""

from __future__ import annotations

import re
from typing import Any


def build_talking_boy_html() -> str:
    """Return a clean SVG animated tech boy with 4 viseme mouth shapes and blinking eyes."""
    return """
      <div id="talking-boy-pip">
        <svg viewBox="0 0 220 240" width="220" height="240" xmlns="http://www.w3.org/2000/svg">
          <defs>
            <linearGradient id="hoodieGrad" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stop-color="#1e3a5f"/>
              <stop offset="100%" stop-color="#0f172a"/>
            </linearGradient>
          </defs>
          <!-- Soft circular studio badge -->
          <circle cx="110" cy="122" r="102" fill="#0b1628" stroke="#007bff" stroke-width="5"/>
          <!-- Hoodie / Shoulders -->
          <path d="M36 212 C42 164, 72 152, 110 152 C148 152, 178 164, 184 212 Z" fill="url(#hoodieGrad)"/>
          <path d="M84 156 L110 178 L136 156" fill="none" stroke="#38bdf8" stroke-width="4" stroke-linecap="round"/>
          <!-- Neck -->
          <rect x="95" y="132" width="30" height="26" rx="10" fill="#f1c29b"/>
          <!-- Animated Head Group -->
          <g id="boy-head" style="transform-origin: 110px 100px;">
            <!-- Ears -->
            <circle cx="56" cy="96" r="11" fill="#eab38c"/>
            <circle cx="164" cy="96" r="11" fill="#eab38c"/>
            <!-- Face -->
            <rect x="60" y="44" width="100" height="98" rx="44" fill="#f5caa6"/>
            <!-- Hair -->
            <path d="M56 82 C54 42, 82 26, 112 26 C144 26, 166 44, 164 82 C154 64, 136 58, 110 58 C84 58, 66 64, 56 82 Z" fill="#0f172a"/>
            <!-- Eyebrows -->
            <path d="M76 76 Q87 71 97 75" fill="none" stroke="#0f172a" stroke-width="4" stroke-linecap="round"/>
            <path d="M123 75 Q133 71 144 76" fill="none" stroke="#0f172a" stroke-width="4" stroke-linecap="round"/>
            <!-- Eyes -->
            <ellipse id="boy-eye-l" cx="87" cy="91" rx="7" ry="8" fill="#0f172a" style="transform-origin: 87px 91px;"/>
            <ellipse id="boy-eye-r" cx="133" cy="91" rx="7" ry="8" fill="#0f172a" style="transform-origin: 133px 91px;"/>
            <circle cx="89" cy="88" r="2.2" fill="#ffffff"/>
            <circle cx="135" cy="88" r="2.2" fill="#ffffff"/>
            <!-- Glasses -->
            <rect x="70" y="79" width="34" height="24" rx="7" fill="none" stroke="#38bdf8" stroke-width="3"/>
            <rect x="116" y="79" width="34" height="24" rx="7" fill="none" stroke="#38bdf8" stroke-width="3"/>
            <line x1="104" y1="90" x2="116" y2="90" stroke="#38bdf8" stroke-width="3"/>
            <!-- 4 Viseme Mouth Shapes -->
            <path id="boy-m-closed" d="M94 120 Q110 124 126 120" fill="none" stroke="#7c2d12" stroke-width="4" stroke-linecap="round"/>
            <ellipse id="boy-m-a" cx="110" cy="121" rx="13" ry="9" fill="#7c2d12" opacity="0"/>
            <ellipse id="boy-m-o" cx="110" cy="121" rx="8" ry="10" fill="#7c2d12" opacity="0"/>
            <rect id="boy-m-e" x="95" y="116" width="30" height="9" rx="4.5" fill="#7c2d12" opacity="0"/>
          </g>
        </svg>
      </div>"""


def _viseme_for_chunk(chunk: str) -> str:
    low = re.sub(r"[^a-z]", "", (chunk or "").lower())
    if any(v in low for v in ("o", "u", "w")):
        return "#boy-m-o"
    if any(v in low for v in ("e", "i", "y")):
        return "#boy-m-e"
    return "#boy-m-a"


def build_talking_boy_tweens(beats: list[dict[str, Any]], total_dur: float) -> list[str]:
    """Generate word-by-word & syllable-level GSAP lip-sync tweens synchronized to vo_timings."""
    tweens: list[str] = []
    all_mouths = ("#boy-m-closed", "#boy-m-a", "#boy-m-o", "#boy-m-e")

    def _show_mouth(sel: str, t: float) -> None:
        for m in all_mouths:
            tweens.append(f'tl.set("{m}", {{ opacity: {1 if m == sel else 0} }}, {t:.3f});')

    _show_mouth("#boy-m-closed", 0.0)

    for b in beats:
        for w in b.get("words") or []:
            ws = float(w.get("absStart", 0.0))
            we = float(w.get("absEnd", ws + 0.18))
            txt = (w.get("text") or "").strip()
            dur = max(0.08, we - ws)
            # Split longer words into 2-3 syllable mouth pulses for natural word-by-word speech
            clean = re.sub(r"[^a-zA-Z]", "", txt)
            steps = 3 if len(clean) >= 7 and dur >= 0.28 else (2 if len(clean) >= 4 and dur >= 0.18 else 1)
            step_d = dur / steps
            for si in range(steps):
                part = clean[si * len(clean) // steps : (si + 1) * len(clean) // steps] or txt
                vis = _viseme_for_chunk(part)
                _show_mouth(vis, ws + si * step_d)
            _show_mouth("#boy-m-closed", we)

        # Subtle head nod at start of each spoken beat
        bs = float(b.get("absStart", 0.0))
        tweens.append(f'tl.to("#boy-head", {{ rotation: 3.5, duration: 0.25, yoyo: true, repeat: 1, ease: "sine.inOut" }}, {bs:.3f});')

    # Natural eye blinks every 3.4 seconds
    tb = 1.8
    while tb < total_dur - 0.5:
        tweens.append(f'tl.to("#boy-eye-l, #boy-eye-r", {{ scaleY: 0.1, duration: 0.07, yoyo: true, repeat: 1 }}, {tb:.2f});')
        tb += 3.4
    return tweens
