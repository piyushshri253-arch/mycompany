"""Script-First, Voice-Synchronized Semantic Visual Engine for HyperFrames."""

from __future__ import annotations

import html
import re
from typing import Any


def _clean_word(token: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", (token or "").lower())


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
            if kw in cw or cw == kw:
                t = float(w.get("absStart", fallback_t))
                return round(max(abs_start + 0.08, min(abs_end - 0.25, t)), 3)
    return round(max(abs_start + 0.08, min(abs_end - 0.25, fallback_t)), 3)


def _extract_entities_and_actions(text: str) -> tuple[list[str], list[str], str]:
    """Extract key objects, actions, and concept type directly from an approved narration sentence."""
    low = (text or "").lower()
    entity_map = (
        (("database", "postgres", "sql", "storage", "db", "warehouse"), "Database"),
        (("application", "app", "client", "user", "browser"), "Application"),
        (("frontend", "react", "next.js", "nextjs", "ui"), "Frontend"),
        (("api", "endpoint", "gateway", "webhook", "rest", "graphql"), "API"),
        (("backend", "server", "microservice", "node", "python"), "Backend"),
        (("historical data", "dataset", "records", "training data", "data"), "Historical Data"),
        (("machine learning", "ml", "ai model", "neural", "model", "ai agent", "agent"), "ML / AI Model"),
        (("pattern", "patterns", "anomaly", "signal"), "Patterns"),
        (("prediction", "insight", "output", "result", "decision"), "Prediction"),
        (("pull request", "pr ", "diff", "code", "script", "patch"), "Code / PR"),
        (("dashboard", "analytics", "metrics", "chart"), "Dashboard"),
        (("alert", "notification", "mobile", "phone"), "Mobile Alert"),
        (("cache", "redis", "memory"), "Cache"),
        (("queue", "worker", "pipeline", "workflow"), "Pipeline"),
    )
    objects: list[str] = []
    for kws, label in entity_map:
        if any(k in low for k in kws) and label not in objects:
            objects.append(label)

    action_map = (
        (("store", "stores", "save", "saves", "write", "writes", "ingest"), "stores"),
        (("retrieve", "retrieves", "fetch", "fetches", "read", "reads", "query"), "retrieves"),
        (("communicate", "communicates", "connect", "connects", "exchange", "send", "sends"), "exchanges"),
        (("request", "requests", "call", "calls"), "requests"),
        (("return", "returns", "respond", "responds", "response"), "returns"),
        (("identify", "identifies", "detect", "detects", "learn", "learns", "predict"), "identifies"),
        (("process", "processes", "transform", "transforms", "analyze", "analyzes"), "processes"),
        (("patch", "patches", "fix", "fixes", "secure", "secures"), "patches"),
        (("update", "updates", "sync", "syncs"), "updates"),
        (("compare", "vs", "before", "after", "replace"), "compares"),
    )
    actions: list[str] = []
    for kws, verb in action_map:
        if any(k in low for k in kws) and verb not in actions:
            actions.append(verb)

    if any(k in low for k in ("before", "after", "vs", "instead of", "difference", "slips", "manual")):
        ctype = "comparison"
    elif any(k in low for k in ("because", "so that", "therefore", "leads to", "drop", "save hours")):
        ctype = "cause_effect"
    elif any(k in low for k in ("communicates", "through an api", "between", "exchange", "request", "response")):
        ctype = "object_interaction"
    elif any(k in low for k in ("process", "pipeline", "step", "workflow", "identify", "transform")):
        ctype = "process"
    else:
        ctype = "object_explanation"

    return objects or ["System", "Output"], actions or ["processes"], ctype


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
    low = narration.lower()
    blob = " ".join(
        str(sc.get(k) or "") for k in ("spoken", "narration", "on_screen_text", "visual_concept", "layout_type")
    ).lower()
    dur = max(1.2, abs_end - abs_start)
    objects, actions, ctype = _extract_entities_and_actions(narration)

    if is_last:
        ui_comp = "cta_card"
    elif sc.get("code_lines"):
        ui_comp = "code_editor"
    elif any(k in low for k in ("database", "postgres", "sql", "warehouse")) and any(
        k in low for k in ("store", "stores", "retrieve", "retrieves", "query", "application", "read", "save")
    ):
        ui_comp = "database_flow"
    elif (
        any(k in low for k in ("frontend", "client", "browser"))
        and any(k in low for k in ("backend", "server", "api"))
    ) or ("api" in low and any(k in low for k in ("communicat", "request", "response", "connect"))):
        ui_comp = "api_exchange"
    elif any(k in low for k in ("machine learning", "ml ", "historical data", "training data", "patterns", "prediction")):
        ui_comp = "ml_pipeline"
    elif sc.get("before_text") or any(k in blob for k in ("before", "manual", "mistake", "vs", "slips", "vulnerable")):
        ui_comp = "split_compare"
    elif any(k in blob for k in ("mobile", "phone", "app screen", "notification", "whatsapp", "alert")):
        ui_comp = "mobile_ui"
    elif any(k in blob for k in ("percent", "%", "$", "rupee", "revenue", "growth", "metric", "dashboard", "roi", "save", "drop")):
        ui_comp = "saas_dashboard"
    elif any(k in blob for k in ("code", "python", "sql", "script", "terminal", "langgraph", "bug", "patch", "function")):
        ui_comp = "code_editor"
    elif any(k in blob for k in ("website", "browser", "next.js", "nextjs", "page", "url", "landing", "web app")):
        ui_comp = "browser_mockup"
    elif any(k in blob for k in ("ai ", "agent", "llm", "prompt", "claude", "chatgpt", "model", "neural")):
        ui_comp = "ai_chat"
    else:
        ui_comp = "system_flow"

    if not is_last and ui_comp == prev_comp and ui_comp not in ("database_flow", "api_exchange", "ml_pipeline", "code_editor"):
        for alt in ("system_flow", "saas_dashboard", "ai_chat", "browser_mockup", "mobile_ui", "split_compare"):
            if alt != prev_comp:
                ui_comp = alt
                break

    # Compute exact voiceover-synchronized cue timestamps for object appearances & interactions
    t1 = _find_cue_time(words, ("database", "frontend", "historical", "data", "before", "every", "user", "client"), abs_start + 0.22, abs_start, abs_end)
    t2 = _find_cue_time(words, ("store", "stores", "api", "model", "identify", "through", "process", "patch", "agent", "after"), abs_start + dur * 0.36, abs_start, abs_end)
    t3 = _find_cue_time(words, ("retrieve", "retrieves", "backend", "server", "response", "return", "pattern", "patterns", "prediction", "alert", "result"), abs_start + dur * 0.64, abs_start, abs_end)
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


def build_semantic_visual_html(
    idx: int,
    sem: dict[str, Any],
    sc: dict[str, Any],
    icon_svg: str,
) -> str | None:
    """Render animated object-interaction HTML/SVG inside the Morena Figma-Box design."""
    ui_comp = sem["ui_component"]
    if ui_comp not in ("database_flow", "api_exchange", "ml_pipeline", "system_flow"):
        return None

    headline = html.escape((sc.get("on_screen_text") or sc.get("card_title") or "SYSTEM ARCHITECTURE")[:46])
    metric = html.escape((sc.get("card_metric") or "Live Execution")[:28])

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
        return f"""
        <div class="ui-title-row"><span class="ui-icon">{icon_svg}</span><span>{headline}</span></div>
        <div class="sem-stage">
          <div id="sem-n1-{idx}" class="sem-node">
            <div class="sem-tag">FRONTEND</div>
            <div class="sem-title">Browser UI</div>
            <div class="sem-sub">User Action</div>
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
            <div class="sem-title">Server Logic</div>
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

    # system_flow: dynamically labeled from the sentence's actual objects & action verb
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
        if "database" in nar and ("store" in nar or "retrieve" in nar) and comp != "database_flow":
            reasons.append("Database store/retrieve narration should use database_flow")
        if ("frontend" in nar and "backend" in nar and "api" in nar) and comp != "api_exchange":
            reasons.append("Frontend-API-Backend narration should use api_exchange")
        if ("machine learning" in nar or ("historical data" in nar and "pattern" in nar)) and comp != "ml_pipeline":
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
