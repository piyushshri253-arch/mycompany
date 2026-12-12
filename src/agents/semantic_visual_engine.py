"""Script-First, Voice-Synchronized Semantic Visual Engine for HyperFrames."""

from __future__ import annotations

import html
import re
from typing import Any


def _clean_word(token: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", (token or "").lower())


def _has_word(text: str, *keywords: str) -> bool:
    """Match whole words/phrases using boundaries so 'reacting' never false-matches 'react'."""
    low = (text or "").lower()
    for kw in keywords:
        pat = r"\b" + re.escape(kw.lower()) + r"\b"
        if re.search(pat, low):
            return True
    return False


def _find_cue_time(
    words: list[dict[str, Any]],
    keywords: tuple[str, ...],
    fallback_t: float,
    abs_start: float,
    abs_end: float,
) -> float:
    """Locate the exact voiceover timestamp when any target keyword is spoken."""
    for w in words or []:
        cw = _clean_word(w.get("text", ""))
        if not cw:
            continue
        for kw in keywords:
            if cw == kw or (len(kw) >= 4 and cw.startswith(kw)):
                t = float(w.get("absStart", fallback_t))
                return round(max(abs_start + 0.08, min(abs_end - 0.25, t)), 3)
    return round(max(abs_start + 0.08, min(abs_end - 0.25, fallback_t)), 3)


def _extract_entities_and_actions(text: str) -> tuple[list[str], list[str], str]:
    """Extract key objects, actions, and concept type using word-boundary matching."""
    entity_map = (
        (("database", "postgres", "sql", "warehouse", "db"), "Database"),
        (("application", "applications", "app", "client", "user", "users"), "Application"),
        (("frontend", "react", "next.js", "nextjs", "browser"), "Frontend"),
        (("api", "apis", "endpoint", "gateway", "webhook", "rest", "graphql"), "API"),
        (("backend", "server", "microservice", "node", "python"), "Backend"),
        (("historical data", "dataset", "records", "training data", "data"), "Historical Data"),
        (("machine learning", "ml", "ai model", "neural", "model", "ai agent", "agent"), "ML / AI Model"),
        (("pattern", "patterns", "anomaly", "signal", "signals"), "Patterns"),
        (("prediction", "insight", "output", "result"), "Prediction"),
        (("camera", "sensor", "lens", "shutter", "photons", "light", "eye"), "Sensor / Optics"),
        (("magnet", "magnetic", "proton", "protons", "atom", "atoms", "mri", "radio"), "Physics / Particle"),
        (("blood", "iron", "hemoglobin", "cell", "cells", "body", "brain"), "Anatomy / Biology"),
        (("pull request", "pr", "diff", "code", "script", "patch"), "Code / PR"),
        (("dashboard", "analytics", "metrics", "chart"), "Dashboard"),
        (("alert", "notification", "mobile", "phone"), "Mobile Alert"),
        (("cache", "redis", "memory"), "Cache"),
    )
    objects: list[str] = []
    for kws, label in entity_map:
        if _has_word(text, *kws) and label not in objects:
            objects.append(label)

    action_map = (
        (("store", "stores", "save", "saves", "write", "writes", "ingest"), "stores"),
        (("retrieve", "retrieves", "fetch", "fetches", "read", "reads", "query"), "retrieves"),
        (("communicate", "communicates", "connect", "connects", "exchange", "send", "sends"), "exchanges"),
        (("request", "requests", "call", "calls"), "requests"),
        (("return", "returns", "respond", "responds", "response"), "returns"),
        (("identify", "identifies", "detect", "detects", "learn", "learns", "predict"), "identifies"),
        (("process", "processes", "transform", "transforms", "analyze", "analyzes"), "processes"),
        (("capture", "captures", "absorb", "absorbs", "collect", "collects", "accumulate"), "captures"),
        (("align", "aligns", "spin", "spins", "emit", "emits", "pulse", "pulses"), "resonates"),
        (("patch", "patches", "fix", "fixes", "secure", "secures"), "patches"),
        (("compare", "vs", "before", "after", "replace"), "compares"),
    )
    actions: list[str] = []
    for kws, verb in action_map:
        if _has_word(text, *kws) and verb not in actions:
            actions.append(verb)

    if _has_word(text, "before", "after", "vs", "instead", "difference", "slips", "manual"):
        ctype = "comparison"
    elif _has_word(text, "because", "therefore", "drop", "save"):
        ctype = "cause_effect"
    elif _has_word(text, "communicates", "exchange", "request", "response"):
        ctype = "object_interaction"
    elif _has_word(text, "process", "pipeline", "step", "workflow", "identify", "transform", "capture"):
        ctype = "process"
    else:
        ctype = "object_explanation"

    return objects or ["Mechanism", "Result"], actions or ["processes"], ctype


def analyze_sentence_semantics(
    idx: int,
    sc: dict[str, Any],
    words: list[dict[str, Any]],
    abs_start: float,
    abs_end: float,
    is_last: bool,
    prev_comp: str,
) -> dict[str, Any]:
    """Build a sentence-level semantic visual plan bound to actual voiceover timestamps."""
    narration = (sc.get("spoken") or sc.get("narration") or sc.get("on_screen_text") or "").strip()
    blob = " ".join(
        str(sc.get(k) or "") for k in ("spoken", "narration", "on_screen_text", "visual_concept", "layout_type")
    )
    dur = max(1.2, abs_end - abs_start)
    objects, actions, ctype = _extract_entities_and_actions(narration)
    forced = (sc.get("visual_mode") or "").strip()

    if forced:
        ui_comp = forced
    elif is_last:
        ui_comp = "cta_card"
    elif sc.get("code_lines"):
        ui_comp = "code_editor"
    elif _has_word(narration, "form", "forms", "signup", "login", "checkout", "submit", "spinner", "input"):
        ui_comp = "form_ui"
    elif _has_word(narration, "database", "postgres", "sql", "warehouse") and _has_word(
        narration, "store", "stores", "retrieve", "retrieves", "query", "application", "applications", "read", "save"
    ):
        ui_comp = "database_flow"
    elif (
        _has_word(narration, "frontend", "client", "browser")
        and _has_word(narration, "backend", "server", "api")
    ) or (_has_word(narration, "api") and _has_word(narration, "communicates", "request", "response", "connect")):
        ui_comp = "api_exchange"
    elif _has_word(narration, "machine learning", "ml", "historical data", "training data", "patterns", "prediction"):
        ui_comp = "ml_pipeline"
    elif _has_word(narration, "3d", "orbit", "sphere", "cube", "magnetic", "magnet", "proton", "protons", "atom", "atoms", "neural", "mesh"):
        ui_comp = "threejs_3d"
    elif _has_word(narration, "camera", "sensor", "shutter", "photon", "photons", "light", "exposure", "signal", "signals", "pulse", "pulses", "eye"):
        ui_comp = "mechanism_sim"
    elif sc.get("before_text") or _has_word(blob, "before", "manual", "mistake", "vs", "slips", "vulnerable"):
        ui_comp = "split_compare"
    elif _has_word(blob, "mobile", "phone", "notification", "whatsapp", "alert"):
        ui_comp = "mobile_ui"
    elif _has_word(blob, "percent", "revenue", "growth", "metric", "dashboard", "roi", "drop") or "%" in blob or "$" in blob:
        ui_comp = "saas_dashboard"
    elif _has_word(blob, "code", "python", "sql", "script", "terminal", "langgraph", "bug", "patch", "function"):
        ui_comp = "code_editor"
    elif _has_word(blob, "website", "browser", "next.js", "nextjs", "page", "url", "landing"):
        ui_comp = "browser_mockup"
    elif _has_word(blob, "ai", "agent", "llm", "prompt", "claude", "chatgpt"):
        ui_comp = "ai_chat"
    else:
        ui_comp = "system_flow"

    if not forced and not is_last and ui_comp == prev_comp and ui_comp not in ("database_flow", "api_exchange", "ml_pipeline", "threejs_3d", "mechanism_sim", "code_editor", "form_ui"):
        for alt in ("browser_mockup", "saas_dashboard", "ai_chat", "mobile_ui", "system_flow", "split_compare"):
            if alt != prev_comp:
                ui_comp = alt
                break

    t1 = _find_cue_time(words, ("database", "frontend", "historical", "data", "camera", "eye", "magnet", "proton", "before", "every", "user", "client"), abs_start + 0.22, abs_start, abs_end)
    t2 = _find_cue_time(words, ("store", "stores", "api", "model", "identify", "sensor", "shutter", "light", "magnetic", "pulse", "process", "patch", "agent", "after"), abs_start + dur * 0.36, abs_start, abs_end)
    t3 = _find_cue_time(words, ("retrieve", "retrieves", "backend", "server", "response", "return", "pattern", "patterns", "prediction", "image", "signal", "alert", "result"), abs_start + dur * 0.64, abs_start, abs_end)
    if t2 <= t1:
        t2 = round(min(abs_end - 0.35, t1 + max(0.35, dur * 0.25)), 3)
    if t3 <= t2:
        t3 = round(min(abs_end - 0.20, t2 + max(0.35, dur * 0.25)), 3)

    return {
        "scene_id": idx + 1,
        "narration": narration,
        "concept_type": ctype,
        "objects": objects,
        "actions": actions,
        "ui_component": ui_comp,
        "sync_cues": {"primary_at": t1, "action_at": t2, "outcome_at": t3},
    }


def _resolve_title_icon(sem: dict[str, Any], icon_svg: str, is_dark: bool = False) -> tuple[str, str]:
    """Use the official technology logo SVG when a named tech/brand is in the narration."""
    from src.agents.logo_resolver import get_official_logo_svg

    for tech in sem.get("official_logos") or []:
        logo = get_official_logo_svg(tech, is_dark=is_dark)
        if logo.get("found") and logo.get("svg"):
            return f'<span class="tech-logo-chip">{logo["svg"]}</span>', tech
    return f'<span class="ui-icon">{icon_svg}</span>', ""


def build_semantic_visual_html(
    idx: int,
    sem: dict[str, Any],
    sc: dict[str, Any],
    icon_svg: str,
    is_dark: bool = False,
) -> str | None:
    """Render animated object-interaction, Three.js 3D, official tech logos, or mechanism simulation."""
    ui_comp = sem["ui_component"]
    action_3d_kinds = (
        "threejs_3d",
        "mri_scanner_3d",
        "magnetic_field_3d",
        "database_3d",
        "mechanical_gears_3d",
        "heart_pump_3d",
        "api_network_3d",
    )
    if ui_comp not in (
        *action_3d_kinds,
        "component_assembly_ui",
        "github_repo_flow",
        "design_system_ui",
        "social_showcase_ui",
        "checklist_ui",
        "database_flow",
        "api_exchange",
        "ml_pipeline",
        "mechanism_sim",
        "system_flow",
    ):
        return None

    headline = html.escape((sc.get("on_screen_text") or sc.get("card_title") or sem.get("main_subject") or "SYSTEM ARCHITECTURE")[:46])
    metric = html.escape((sc.get("card_metric") or sem.get("object_action") or "Live Execution").replace("_", " ").title()[:28])
    nar_low = (sem.get("narration") or "").lower()
    lead_icon, tech_name = _resolve_title_icon(sem, icon_svg, is_dark=is_dark)

    if ui_comp == "checklist_ui":
        raw_items = sc.get("checklist_items") or [
            part.strip(" .,;:")[:32].title()
            for part in re.split(r",|\band\b", sem.get("narration") or "")
            if len(part.strip()) >= 4
        ][:4]
        while len(raw_items) < 3:
            raw_items.append(["Trigger Input", "Automated Processing", "Verified Output"][len(raw_items)])
        rows_html = "".join(
            f'<div id="chk-r-{idx}-{ri}" class="chk-row"><span>{html.escape(str(item))}</span><span id="chk-b-{idx}-{ri}" class="chk-badge">✓ LIVE</span></div>'
            for ri, item in enumerate(raw_items[:4])
        )
        return f"""
        <div class="ui-title-row">{lead_icon}<span>{headline}</span></div>
        <div class="chk-list">{rows_html}</div>
        <div class="status-pill" style="margin-top:20px;"><span class="pulse-dot"></span>{metric}</div>"""

    if ui_comp == "design_system_ui":
        t_lbl = html.escape(tech_name or "UI Design")
        return f"""
        <div class="ui-title-row">{lead_icon}<span>{headline}</span></div>
        <div class="asm-browser">
          <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:14px;">
            <span style="font-family:var(--font-mono);font-size:18px;font-weight:800;">🎨 {t_lbl} • Tokens &amp; UI</span>
            <div style="display:flex;gap:8px;">
              <span style="width:24px;height:24px;border-radius:6px;background:#007bff;display:inline-block;"></span>
              <span style="width:24px;height:24px;border-radius:6px;background:#10b981;display:inline-block;"></span>
              <span style="width:24px;height:24px;border-radius:6px;background:#0f2942;border:1px solid #38bdf8;display:inline-block;"></span>
            </div>
          </div>
          <div id="asm-c-{idx}-1" class="asm-comp asm-header">Hero Layout • 9:16 Safe Zone Grid</div>
          <div class="asm-grid">
            <div id="asm-c-{idx}-2" class="asm-comp asm-side">Typography<br/><span style="font-size:15px;opacity:0.8;">Inter 900</span></div>
            <div id="asm-c-{idx}-3" class="asm-comp asm-card">Interactive Card &amp; Glassmorphism</div>
          </div>
        </div>
        <div class="status-pill" style="margin-top:20px;"><span class="pulse-dot"></span>{metric}</div>"""

    if ui_comp == "checklist_ui":
        for ri in range(4):
            rt = round(t1 + ri * max(0.30, (t3 - t1) / 3.0), 3)
            tweens.append(f'tl.fromTo("#chk-r-{idx}-{ri}", {{ opacity: 0.45, x: -18 }}, {{ opacity: 1, x: 0, duration: 0.28 }}, {rt:.3f});')
            tweens.append(f'tl.fromTo("#chk-b-{idx}-{ri}", {{ scale: 0.5, opacity: 0 }}, {{ scale: 1, opacity: 1, duration: 0.24, ease: "back.out(1.7)" }}, {rt + 0.12:.3f});')
        return tweens

    if ui_comp == "social_showcase_ui":
        from src.agents.logo_resolver import get_official_logo_svg

        badges = []
        for t in (sem.get("official_logos") or ["Instagram", "YouTube"])[:3]:
            lg = get_official_logo_svg(t, is_dark=is_dark)
            if lg.get("found"):
                badges.append(f'<div class="sem-node" style="padding:14px;"><div style="margin-bottom:6px;">{lg["svg"]}</div><div class="sem-title" style="font-size:20px;">{html.escape(t)}</div><div class="sem-sub">Live Auto-Sync</div></div>')
        cards_html = "".join(badges) or f'<div class="sem-node"><div class="sem-title">@codewithpiyush.ai</div><div class="sem-sub">Auto Growth</div></div>'
        return f"""
        <div class="ui-title-row">{lead_icon}<span>{headline}</span></div>
        <div class="sem-stage" id="soc-row-{idx}">{cards_html}</div>
        <div class="status-pill" style="margin-top:24px;"><span class="pulse-dot"></span>{metric}</div>"""

    if ui_comp == "component_assembly_ui":
        t_lbl = html.escape(tech_name or "React UI")
        return f"""
        <div class="ui-title-row">{lead_icon}<span>{headline}</span></div>
        <div class="asm-browser">
          <div class="mac-header" style="margin-bottom:14px;">
            <span class="mac-dot" style="background:#ef4444;"></span>
            <span class="mac-dot" style="background:#f59e0b;"></span>
            <span class="mac-dot" style="background:#10b981;"></span>
            <div class="url-bar">{t_lbl} • Component Tree</div>
          </div>
          <div id="asm-c-{idx}-1" class="asm-comp asm-header">&lt;Navbar brand="{t_lbl}" /&gt;</div>
          <div class="asm-grid">
            <div id="asm-c-{idx}-2" class="asm-comp asm-side">&lt;Sidebar /&gt;<br/><span style="font-size:15px;opacity:0.75;">Nav • State</span></div>
            <div style="display:flex;flex-direction:column;gap:12px;flex:1;">
              <div id="asm-c-{idx}-3" class="asm-comp asm-card">&lt;FeatureCard /&gt;</div>
              <div id="asm-c-{idx}-4" class="asm-comp asm-card">&lt;LivePreview /&gt;</div>
            </div>
          </div>
        </div>
        <div class="status-pill" style="margin-top:20px;"><span class="pulse-dot"></span>{metric}</div>"""

    if ui_comp == "github_repo_flow":
        t_lbl = html.escape(tech_name or "GitHub")
        return f"""
        <div class="ui-title-row">{lead_icon}<span>{headline}</span></div>
        <div class="git-repo">
          <div class="git-head"><span>📦 {t_lbl} / production-app</span><span class="git-badge">main + feat/ai</span></div>
          <svg width="720" height="170" viewBox="0 0 720 170" style="width:100%;height:auto;">
            <line x1="50" y1="52" x2="670" y2="52" stroke="#007BFF" stroke-width="5"/>
            <path d="M180 52 C220 52, 230 122, 270 122 L460 122 C500 122, 510 52, 550 52" fill="none" stroke="#10b981" stroke-width="5"/>
            <circle id="git-c-{idx}-1" cx="120" cy="52" r="14" fill="#007BFF"/>
            <circle id="git-c-{idx}-2" cx="365" cy="122" r="14" fill="#10b981"/>
            <circle id="git-c-{idx}-3" cx="595" cy="52" r="16" fill="#10b981" stroke="#ffffff" stroke-width="3"/>
            <text x="120" y="28" text-anchor="middle" fill="#64748b" font-size="16" font-weight="800">init commit</text>
            <text x="365" y="156" text-anchor="middle" fill="#10b981" font-size="16" font-weight="800">feature branch</text>
            <text x="595" y="28" text-anchor="middle" fill="#10b981" font-size="16" font-weight="800">merged PR ✓</text>
          </svg>
        </div>
        <div class="status-pill" style="margin-top:20px;"><span class="pulse-dot"></span>{metric}</div>"""

    if ui_comp in action_3d_kinds:
        subj_lbl = html.escape((tech_name or sem.get("main_subject") or (sem.get("objects") or ["3D Object"])[0]).upper()[:24])
        scene_kind = ui_comp
        if ui_comp == "threejs_3d":
            scene_kind = "magnetic_field_3d" if any(k in nar_low for k in ("proton", "atom", "magnet", "mri")) else ("api_network_3d" if any(k in nar_low for k in ("neural", "ai", "model", "network")) else "cube")
        return f"""
        <div class="ui-title-row">{lead_icon}<span>{headline}</span></div>
        <div class="three-wrap">
          <canvas id="three-cv-{idx}" class="three-canvas" data-kind="{scene_kind}" width="760" height="360"></canvas>
          <div class="three-hud">
            <span class="three-badge">3D • {subj_lbl}</span>
            <span id="three-deg-{idx}" class="three-badge">0%</span>
          </div>
        </div>
        <div class="status-pill" style="margin-top:20px;"><span class="pulse-dot"></span><span id="three-act-{idx}">{metric}</span></div>"""

    if ui_comp == "mechanism_sim":
        is_cam = any(k in nar_low for k in ("camera", "shutter", "sensor", "photon", "light", "eye"))
        left_lbl = "SENSOR GRID" if is_cam else "SIGNAL INPUT"
        mid_lbl = "LIGHT / EXPOSURE" if is_cam else "ENERGY / PULSE"
        right_lbl = "CAPTURED IMAGE" if is_cam else "OUTPUT STATE"
        cells = "".join(f'<div id="sim-c-{idx}-{ci}" class="sim-cell"></div>' for ci in range(16))
        return f"""
        <div class="ui-title-row"><span class="ui-icon">{icon_svg}</span><span>{headline}</span></div>
        <div class="sim-stage">
          <div class="sim-panel">
            <div class="sem-tag">{left_lbl}</div>
            <div class="sim-grid">{cells}</div>
          </div>
          <div class="sim-meter-col">
            <div class="sem-tag">{mid_lbl}</div>
            <div class="sim-meter-track">
              <div id="sim-fill-{idx}" class="sim-meter-fill"></div>
            </div>
            <div class="sim-thresh">THRESHOLD</div>
          </div>
          <div class="sim-panel">
            <div class="sem-tag">{right_lbl}</div>
            <div id="sim-out-{idx}" class="sim-preview">
              <div class="sim-star s1">✦</div>
              <div class="sim-star s2">✦</div>
              <div class="sim-star s3">✦</div>
              <div class="sim-horizon"></div>
            </div>
          </div>
        </div>
        <div class="status-pill" style="margin-top:20px;"><span class="pulse-dot"></span>{metric}</div>"""

    if ui_comp == "database_flow":
        return f"""
        <div class="ui-title-row"><span class="ui-icon">{icon_svg}</span><span>{headline}</span></div>
        <div class="sem-stage">
          <div id="sem-n1-{idx}" class="sem-node sem-node-app">
            <div class="sem-tag">APPLICATION</div>
            <div class="sem-title">Client / App</div>
            <div id="sem-app-state-{idx}" class="sem-sub">Waiting...</div>
          </div>
          <div class="sem-bridge">
            <svg width="240" height="120" viewBox="0 0 240 120">
              <line x1="12" y1="36" x2="228" y2="36" stroke="#007BFF" stroke-width="4" stroke-dasharray="10 7"/>
              <text x="120" y="22" text-anchor="middle" fill="#64748b" font-size="15" font-weight="800">STORE →</text>
              <circle id="sem-pkt1-{idx}" cx="20" cy="36" r="10" fill="#007BFF"/>
              <line x1="228" y1="88" x2="12" y2="88" stroke="#10b981" stroke-width="4" stroke-dasharray="10 7"/>
              <text x="120" y="114" text-anchor="middle" fill="#10b981" font-size="15" font-weight="800">← RETRIEVE</text>
              <circle id="sem-pkt2-{idx}" cx="220" cy="88" r="10" fill="#10b981" opacity="0"/>
            </svg>
          </div>
          <div id="sem-n2-{idx}" class="sem-node sem-node-db">
            <div class="sem-tag">DATABASE</div>
            <svg width="58" height="44" viewBox="0 0 58 44" style="margin:6px auto;display:block;">
              <ellipse cx="29" cy="10" rx="22" ry="7" fill="none" stroke="#007BFF" stroke-width="3"/>
              <path d="M7 10v22c0 4 10 7 22 7s22-3 22-7V10" fill="none" stroke="#007BFF" stroke-width="3"/>
              <path d="M7 21c0 4 10 7 22 7s22-3 22-7" fill="none" stroke="#007BFF" stroke-width="2.5"/>
            </svg>
            <div id="sem-db-rows-{idx}" class="sem-sub">Records Stored</div>
          </div>
        </div>
        <div class="status-pill" style="margin-top:24px;"><span class="pulse-dot"></span>{metric}</div>"""

    if ui_comp == "api_exchange":
        srv_lbl = html.escape(tech_name or "Server Logic")
        return f"""
        <div class="ui-title-row">{lead_icon}<span>{headline}</span></div>
        <div class="sem-stage">
          <div id="sem-n1-{idx}" class="sem-node">
            <div class="sem-tag">FRONTEND</div>
            <div class="sem-title">Client UI</div>
            <div class="sem-sub">User Request</div>
          </div>
          <div class="sem-bridge">
            <svg width="250" height="130" viewBox="0 0 250 130">
              <rect x="88" y="42" width="74" height="44" rx="10" fill="#007BFF"/>
              <text x="125" y="69" text-anchor="middle" fill="#ffffff" font-size="16" font-weight="900">API</text>
              <line x1="8" y1="30" x2="242" y2="30" stroke="#007BFF" stroke-width="3.5" stroke-dasharray="8 6"/>
              <text x="125" y="18" text-anchor="middle" fill="#007BFF" font-size="14" font-weight="800">REQUEST →</text>
              <circle id="sem-pkt1-{idx}" cx="16" cy="30" r="9" fill="#007BFF"/>
              <line x1="242" y1="104" x2="8" y2="104" stroke="#10b981" stroke-width="3.5" stroke-dasharray="8 6"/>
              <text x="125" y="124" text-anchor="middle" fill="#10b981" font-size="14" font-weight="800">← RESPONSE (200 OK)</text>
              <circle id="sem-pkt2-{idx}" cx="234" cy="104" r="9" fill="#10b981" opacity="0"/>
            </svg>
          </div>
          <div id="sem-n2-{idx}" class="sem-node">
            <div class="sem-tag">BACKEND</div>
            <div class="sem-title">{srv_lbl}</div>
            <div id="sem-db-rows-{idx}" class="sem-sub">Processing...</div>
          </div>
        </div>
        <div class="status-pill" style="margin-top:24px;"><span class="pulse-dot"></span>{metric}</div>"""

    if ui_comp == "ml_pipeline":
        return f"""
        <div class="ui-title-row"><span class="ui-icon">{icon_svg}</span><span>{headline}</span></div>
        <div class="sem-stage">
          <div id="sem-n1-{idx}" class="sem-node">
            <div class="sem-tag">HISTORICAL DATA</div>
            <div class="sem-title">Past Records</div>
            <div class="sem-sub">Rows &amp; Signals</div>
          </div>
          <div class="sem-bridge">
            <svg width="230" height="120" viewBox="0 0 230 120">
              <line x1="10" y1="60" x2="220" y2="60" stroke="#007BFF" stroke-width="4" stroke-dasharray="9 6"/>
              <circle id="sem-pkt1-{idx}" cx="16" cy="60" r="10" fill="#007BFF"/>
              <rect id="sem-ml-core-{idx}" x="72" y="28" width="86" height="64" rx="14" fill="#0f2942" stroke="#007BFF" stroke-width="3"/>
              <text x="115" y="57" text-anchor="middle" fill="#ffffff" font-size="14" font-weight="900">ML MODEL</text>
              <text x="115" y="76" text-anchor="middle" fill="#60a5fa" font-size="12" font-weight="800">PATTERNS</text>
              <circle id="sem-pkt2-{idx}" cx="158" cy="60" r="10" fill="#10b981" opacity="0"/>
            </svg>
          </div>
          <div id="sem-n2-{idx}" class="sem-node">
            <div class="sem-tag">INSIGHT</div>
            <div class="sem-title">Prediction</div>
            <div id="sem-db-rows-{idx}" class="sem-sub">Pattern Matched</div>
          </div>
        </div>
        <div class="status-pill" style="margin-top:24px;"><span class="pulse-dot"></span>{metric}</div>"""

    objs = sem["objects"]
    acts = sem["actions"]
    src_lbl = html.escape((objs[0] if len(objs) >= 1 else "Source")[:18])
    mid_lbl = html.escape((acts[0].upper() if acts else "PROCESS")[:14])
    dst_lbl = html.escape((objs[1] if len(objs) >= 2 else "Outcome")[:18])
    return f"""
    <div class="ui-title-row"><span class="ui-icon">{icon_svg}</span><span>{headline}</span></div>
    <div class="node-row">
      <div id="sem-n1-{idx}" class="node-chip">1. {src_lbl}</div>
      <svg width="70" height="24"><line id="ln-{idx}-1" x1="0" y1="12" x2="70" y2="12" stroke="#007BFF" stroke-width="4" stroke-dasharray="10 8"/></svg>
      <div id="nd-{idx}-2" class="node-chip node-active">{mid_lbl}</div>
      <svg width="70" height="24"><line id="ln-{idx}-2" x1="0" y1="12" x2="70" y2="12" stroke="#10b981" stroke-width="4" stroke-dasharray="10 8"/></svg>
      <div id="sem-n2-{idx}" class="node-chip">2. {dst_lbl}</div>
    </div>
    <div class="status-pill" style="margin-top:16px;"><span class="pulse-dot"></span>{metric}</div>"""


def build_semantic_tweens(idx: int, sem: dict[str, Any], start: float, end: float) -> list[str]:
    """Generate GSAP animations locked to the exact voiceover cue timestamps."""
    cues = sem["sync_cues"]
    t1 = cues["primary_at"]
    t2 = cues["action_at"]
    t3 = cues["outcome_at"]
    ui_comp = sem["ui_component"]
    tweens: list[str] = []

    if ui_comp in ("component_assembly_ui", "design_system_ui"):
        cnt = 5 if ui_comp == "component_assembly_ui" else 4
        for ci in range(1, cnt):
            ct = round(t1 + (ci - 1) * max(0.32, (t3 - t1) / 3.2), 3)
            tweens.append(f'tl.fromTo("#asm-c-{idx}-{ci}", {{ opacity: 0, y: 26, scale: 0.90 }}, {{ opacity: 1, y: 0, scale: 1, duration: 0.34, ease: "back.out(1.6)" }}, {ct:.3f});')
        return tweens

    if ui_comp == "checklist_ui":
        for ri in range(4):
            rt = round(t1 + ri * max(0.30, (t3 - t1) / 3.0), 3)
            tweens.append(f'tl.fromTo("#chk-r-{idx}-{ri}", {{ opacity: 0.45, x: -18 }}, {{ opacity: 1, x: 0, duration: 0.28 }}, {rt:.3f});')
            tweens.append(f'tl.fromTo("#chk-b-{idx}-{ri}", {{ scale: 0.5, opacity: 0 }}, {{ scale: 1, opacity: 1, duration: 0.24, ease: "back.out(1.7)" }}, {rt + 0.12:.3f});')
        return tweens

    if ui_comp == "social_showcase_ui":
        tweens.append(f'tl.fromTo("#soc-row-{idx} .sem-node", {{ opacity: 0, y: 24, scale: 0.92 }}, {{ opacity: 1, y: 0, scale: 1, stagger: 0.25, duration: 0.36, ease: "back.out(1.5)" }}, {t1:.3f});')
        return tweens

    if ui_comp == "github_repo_flow":
        tweens.append(f'tl.fromTo("#git-c-{idx}-1", {{ scale: 0.2, opacity: 0 }}, {{ scale: 1, opacity: 1, transformOrigin: "center", duration: 0.3 }}, {t1:.3f});')
        tweens.append(f'tl.fromTo("#git-c-{idx}-2", {{ scale: 0.2, opacity: 0 }}, {{ scale: 1, opacity: 1, transformOrigin: "center", duration: 0.35, ease: "back.out(1.7)" }}, {t2:.3f});')
        tweens.append(f'tl.fromTo("#git-c-{idx}-3", {{ scale: 0.2, opacity: 0 }}, {{ scale: 1.12, opacity: 1, transformOrigin: "center", duration: 0.35, ease: "back.out(1.8)" }}, {t3:.3f});')
        return tweens

    if ui_comp in ("threejs_3d", "mri_scanner_3d", "magnetic_field_3d", "database_3d", "mechanical_gears_3d", "heart_pump_3d", "api_network_3d"):
        a_start = float(sem.get("animation_start", start))
        a_end = float(sem.get("animation_end", end))
        dur = max(0.8, a_end - a_start)
        tweens.append(f'tl.to({{ p: 0 }}, {{ p: 1, duration: {dur:.2f}, ease: "none", onUpdate: function() {{ if (window.__render3D) window.__render3D({idx}, this.targets()[0].p); }} }}, {a_start:.3f});')
        return tweens

    if ui_comp == "mechanism_sim":
        for ci in range(16):
            ct = round(t1 + (ci / 16.0) * max(0.8, t3 - t1), 3)
            tweens.append(f'tl.to("#sim-c-{idx}-{ci}", {{ backgroundColor: "#007bff", scale: 1.08, duration: 0.16 }}, {ct:.3f});')
        tweens.append(f'tl.fromTo("#sim-fill-{idx}", {{ height: "12%" }}, {{ height: "88%", duration: {max(0.6, t3 - t1):.2f}, ease: "power2.out" }}, {t1:.3f});')
        tweens.append(f'tl.fromTo("#sim-out-{idx}", {{ opacity: 0.25, filter: "brightness(0.4)" }}, {{ opacity: 1, filter: "brightness(1.15)", duration: 0.45 }}, {t3:.3f});')
        return tweens

    if ui_comp in ("database_flow", "api_exchange", "ml_pipeline"):
        tweens.append(f'tl.fromTo("#sem-n1-{idx}", {{ scale: 0.94, opacity: 0.5 }}, {{ scale: 1.03, opacity: 1, duration: 0.28, ease: "back.out(1.5)" }}, {t1:.3f});')
        tweens.append(f'tl.to("#sem-n1-{idx}", {{ scale: 1, duration: 0.22 }}, {t1 + 0.35:.3f});')
        if ui_comp == "ml_pipeline":
            tweens.append(f'tl.fromTo("#sem-pkt1-{idx}", {{ attr: {{ cx: 16 }} }}, {{ attr: {{ cx: 110 }}, duration: {max(0.35, t2 - t1):.2f}, ease: "power2.inOut" }}, {t1:.3f});')
            tweens.append(f'tl.to("#sem-ml-core-{idx}", {{ scale: 1.08, transformOrigin: "center center", duration: 0.22, yoyo: true, repeat: 1 }}, {t2:.3f});')
            tweens.append(f'tl.set("#sem-pkt2-{idx}", {{ opacity: 1 }}, {t3:.3f});')
            tweens.append(f'tl.fromTo("#sem-pkt2-{idx}", {{ attr: {{ cx: 158 }} }}, {{ attr: {{ cx: 220 }}, duration: 0.45, ease: "power2.out" }}, {t3:.3f});')
        else:
            tweens.append(f'tl.fromTo("#sem-pkt1-{idx}", {{ attr: {{ cx: 18 }} }}, {{ attr: {{ cx: 222 }}, duration: {max(0.4, t3 - t2):.2f}, ease: "power2.inOut" }}, {t2:.3f});')
            tweens.append(f'tl.fromTo("#sem-n2-{idx}", {{ scale: 0.96 }}, {{ scale: 1.04, duration: 0.25, yoyo: true, repeat: 1 }}, {t2 + 0.25:.3f});')
            tweens.append(f'tl.set("#sem-pkt2-{idx}", {{ opacity: 1 }}, {t3:.3f});')
            tweens.append(f'tl.fromTo("#sem-pkt2-{idx}", {{ attr: {{ cx: 222 }} }}, {{ attr: {{ cx: 18 }}, duration: 0.55, ease: "power2.inOut" }}, {t3:.3f});')
        return tweens

    if ui_comp == "system_flow":
        tweens.append(f'tl.fromTo("#sem-n1-{idx}", {{ opacity: 0.4, scale: 0.94 }}, {{ opacity: 1, scale: 1, duration: 0.28 }}, {t1:.3f});')
        tweens.append(f'tl.to("#ln-{idx}-1", {{ strokeDashoffset: -36, duration: 1.1, ease: "none" }}, {t2:.3f});')
        tweens.append(f'tl.to("#ln-{idx}-2", {{ strokeDashoffset: -36, duration: 1.1, ease: "none" }}, {t3:.3f});')
        tweens.append(f'tl.fromTo("#sem-n2-{idx}", {{ opacity: 0.4, scale: 0.94 }}, {{ opacity: 1, scale: 1.04, duration: 0.30 }}, {t3:.3f});')
        return tweens

    return tweens


def review_semantic_visuals(storyboard: list[dict[str, Any]], beats: list[dict[str, Any]]) -> dict[str, Any]:
    """Automatic Visual Quality Review: verify every scene's visual matches its narration & timing."""
    checks: list[dict[str, Any]] = []
    flagged: list[int] = []
    for idx, item in enumerate(storyboard):
        nar = (item.get("narration") or "").lower()
        comp = item.get("ui_component", "")
        cues = item.get("sync_cues") or {}
        b_start = float(item.get("start", 0.0))
        b_end = float(item.get("end", 0.0))

        reasons: list[str] = []
        if _has_word(nar, "database") and _has_word(nar, "store", "stores", "retrieve", "retrieves") and comp != "database_flow":
            reasons.append("Database store/retrieve narration should use database_flow")
        if _has_word(nar, "frontend") and _has_word(nar, "backend") and _has_word(nar, "api") and comp != "api_exchange":
            reasons.append("Frontend-API-Backend narration should use api_exchange")
        if (_has_word(nar, "machine learning") or (_has_word(nar, "historical data") and _has_word(nar, "pattern", "patterns"))) and comp != "ml_pipeline":
            reasons.append("ML pattern recognition narration should use ml_pipeline")
        if not item.get("objects"):
            reasons.append("No semantic objects extracted from narration")
        for cname, cval in cues.items():
            if not (b_start <= float(cval) <= b_end):
                reasons.append(f"Cue {cname}={cval} outside beat [{b_start}, {b_end}]")

        ok = len(reasons) == 0
        if not ok:
            flagged.append(idx + 1)
        checks.append({
            "scene_id": idx + 1,
            "ui_component": comp,
            "objects": item.get("objects", []),
            "actions": item.get("actions", []),
            "passed": ok,
            "issues": reasons,
        })

    return {
        "passed": len(flagged) == 0,
        "total_scenes": len(storyboard),
        "flagged_scenes": flagged,
        "checks": checks,
    }


def build_bottom_scene_html(idx: int, sem: dict[str, Any], is_dark: bool = False) -> str:
    """Render a full-width bottom SVG environment + floating official icon tiles matched to the beat."""
    from src.agents.asset_manager import get_svg_icon
    from src.agents.logo_resolver import get_official_logo_svg

    nar = (sem.get("narration") or "").lower()
    domain = (sem.get("technical_domain") or "").lower()
    logos = sem.get("official_logos") or []

    tiles: list[str] = []
    for name in logos[:4]:
        lg = get_official_logo_svg(name, is_dark=is_dark)
        if lg.get("found") and lg.get("svg"):
            tiles.append(f'<div id="bot-ic-{idx}-{len(tiles)}" class="bot-tile">{lg["svg"]}</div>')
    fallback_topics = [sem.get("main_subject") or "system", "code", "analytics", "automation"]
    while len(tiles) < 4:
        ic = get_svg_icon(fallback_topics[len(tiles) % len(fallback_topics)])
        tiles.append(f'<div id="bot-ic-{idx}-{len(tiles)}" class="bot-tile">{ic}</div>')

    if any(k in nar for k in ("clinic", "hospital", "mri", "patient", "doctor", "medical")) or domain == "medical":
        scene_svg = """
        <svg viewBox="0 0 640 180" width="640" height="180" style="width:100%;height:auto;">
          <rect x="170" y="34" width="300" height="136" rx="10" fill="rgba(0,123,255,0.10)" stroke="#007bff" stroke-width="3"/>
          <rect x="235" y="14" width="170" height="30" rx="6" fill="#0f2942"/>
          <text x="320" y="34" text-anchor="middle" fill="#ffffff" font-size="15" font-weight="900">CLINIC / LAB</text>
          <rect x="285" y="108" width="70" height="62" rx="4" fill="rgba(16,185,129,0.22)" stroke="#10b981" stroke-width="2.5"/>
          <rect x="195" y="64" width="44" height="32" rx="4" fill="rgba(56,189,248,0.25)"/>
          <rect x="401" y="64" width="44" height="32" rx="4" fill="rgba(56,189,248,0.25)"/>
          <line x1="60" y1="170" x2="580" y2="170" stroke="#64748b" stroke-width="3"/>
        </svg>"""
    elif any(k in nar for k in ("server", "cloud", "database", "api", "backend", "github", "python", "node")) or domain in ("backend", "database", "cloud_devops"):
        scene_svg = """
        <svg viewBox="0 0 640 180" width="640" height="180" style="width:100%;height:auto;">
          <rect x="140" y="38" width="110" height="130" rx="10" fill="rgba(0,123,255,0.12)" stroke="#007bff" stroke-width="3"/>
          <rect x="265" y="22" width="110" height="146" rx="10" fill="rgba(16,185,129,0.12)" stroke="#10b981" stroke-width="3"/>
          <rect x="390" y="38" width="110" height="130" rx="10" fill="rgba(0,123,255,0.12)" stroke="#007bff" stroke-width="3"/>
          <line x1="160" y1="70" x2="230" y2="70" stroke="#38bdf8" stroke-width="4"/><line x1="160" y1="98" x2="230" y2="98" stroke="#38bdf8" stroke-width="4"/>
          <line x1="285" y1="58" x2="355" y2="58" stroke="#10b981" stroke-width="4"/><line x1="285" y1="86" x2="355" y2="86" stroke="#10b981" stroke-width="4"/>
          <line x1="410" y1="70" x2="480" y2="70" stroke="#38bdf8" stroke-width="4"/><line x1="410" y1="98" x2="480" y2="98" stroke="#38bdf8" stroke-width="4"/>
          <line x1="60" y1="168" x2="580" y2="168" stroke="#64748b" stroke-width="3"/>
        </svg>"""
    else:
        scene_svg = """
        <svg viewBox="0 0 640 180" width="640" height="180" style="width:100%;height:auto;">
          <rect x="150" y="102" width="340" height="66" rx="8" fill="rgba(0,123,255,0.10)" stroke="#007bff" stroke-width="3"/>
          <rect x="230" y="32" width="180" height="68" rx="8" fill="rgba(15,23,42,0.14)" stroke="#38bdf8" stroke-width="3"/>
          <line x1="255" y1="54" x2="385" y2="54" stroke="#007bff" stroke-width="4"/>
          <line x1="255" y1="74" x2="350" y2="74" stroke="#10b981" stroke-width="4"/>
          <line x1="60" y1="168" x2="580" y2="168" stroke="#64748b" stroke-width="3"/>
        </svg>"""

    return f"""
      <div id="bot-scene-{idx}" class="bot-scene">
        <div class="bot-tiles-left">{tiles[0]}{tiles[1]}</div>
        <div class="bot-illus">{scene_svg}</div>
        <div class="bot-tiles-right">{tiles[2]}{tiles[3]}</div>
      </div>"""
