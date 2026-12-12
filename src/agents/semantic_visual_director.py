"""Semantic Visual Director: builds a meaning-first, voice-synchronized 3D & SFX scene plan."""

from __future__ import annotations

import json
from typing import Any

from src.agents.logo_resolver import extract_named_technologies
from src.agents.semantic_visual_engine import _extract_entities_and_actions, _find_cue_time, _has_word
from src.llm import call_llm_json, is_demo_mode


def _deterministic_3d_action_plan(narration: str, sc: dict[str, Any], is_last: bool) -> dict[str, Any]:
    """Infer domain, subject, 3D/UI visual type, and physical action from sentence meaning."""
    low = (narration or "").lower()
    if is_last:
        return {
            "technical_domain": "cta",
            "main_subject": "Audience Call to Action",
            "visual_asset_type": "cta_card",
            "required_3d_object": "interactive_cta_cursor",
            "object_action": "cursor_clicks_cta",
            "camera_movement": "whip_up",
            "background_atmosphere": "clean_cream_focus",
            "transition": "fade",
        }
    if _has_word(low, "github", "git", "repository", "repo", "branch", "branches", "commit", "commits"):
        return {
            "technical_domain": "cloud_devops",
            "main_subject": "GitHub Repository & Branching",
            "visual_asset_type": "github_repo_flow",
            "required_3d_object": "repository_branch_graph",
            "object_action": "files_commit_and_branches_merge",
            "camera_movement": "pan_right",
            "background_atmosphere": "devops_blueprint",
            "transition": "slide_left",
        }
    if _has_word(low, "steps", "checklist", "features", "automates", "handles", "pipeline", "workflow") and _has_word(low, "appointments", "payments", "follow-ups", "tasks", "orders", "leads", "reports", "invoices"):
        return {
            "technical_domain": "workflow",
            "main_subject": "Automated Workflow Checklist",
            "visual_asset_type": "checklist_ui",
            "required_3d_object": "animated_checklist_rows",
            "object_action": "checklist_items_verify_sequentially",
            "camera_movement": "zoom_in",
            "background_atmosphere": "clean_workflow_grid",
            "transition": "slide_left",
        }
    if _has_word(low, "figma", "ui design", "ux design", "design system", "landing page", "portfolio", "css", "tailwind", "framer", "webflow", "canva", "typography", "layout"):
        return {
            "technical_domain": "design_ui",
            "main_subject": "Interactive UI Design & Code",
            "visual_asset_type": "design_system_ui",
            "required_3d_object": "live_design_canvas",
            "object_action": "design_tokens_and_ui_render_live",
            "camera_movement": "zoom_in",
            "background_atmosphere": "design_studio_grid",
            "transition": "dissolve",
        }
    if _has_word(low, "instagram", "youtube", "tiktok", "linkedin", "whatsapp", "telegram", "discord", "reddit", "pinterest", "social media", "reels", "shorts", "followers", "dm", "dms"):
        return {
            "technical_domain": "social_media",
            "main_subject": "Social Platform & Engagement",
            "visual_asset_type": "social_showcase_ui",
            "required_3d_object": "social_engagement_card",
            "object_action": "social_metrics_and_alerts_animate",
            "camera_movement": "pan_left",
            "background_atmosphere": "creator_growth_grid",
            "transition": "slide_left",
        }
    if _has_word(low, "react", "react.js", "vue", "angular", "components", "reusable ui", "ui component"):
        return {
            "technical_domain": "frontend",
            "main_subject": "Reusable UI Component Assembly",
            "visual_asset_type": "component_assembly_ui",
            "required_3d_object": "browser_ui_components",
            "object_action": "components_assemble_into_interface",
            "camera_movement": "zoom_in",
            "background_atmosphere": "frontend_workspace",
            "transition": "dissolve",
        }
    if (_has_word(low, "magnetic", "magnet", "field") and _has_word(low, "align", "aligns", "particle", "particles", "proton", "protons", "compass")):
        return {
            "technical_domain": "science",
            "main_subject": "Magnetic Field & Aligning Particles",
            "visual_asset_type": "magnetic_field_3d",
            "required_3d_object": "magnetic_field_lines_with_dipole_particles",
            "object_action": "particles_align_with_field",
            "camera_movement": "pan_right",
            "background_atmosphere": "scientific_field_glow",
            "transition": "dissolve",
        }
    if _has_word(low, "mri", "scanner") and _has_word(low, "scan", "scans", "bed", "body", "patient", "machine"):
        return {
            "technical_domain": "medical",
            "main_subject": "MRI Scanner & Patient Bed",
            "visual_asset_type": "mri_scanner_3d",
            "required_3d_object": "mri_bore_with_sliding_bed_and_scan_plane",
            "object_action": "bed_slides_into_scanner_and_laser_sweeps",
            "camera_movement": "zoom_in",
            "background_atmosphere": "clinical_navy_tech",
            "transition": "slide_left",
        }
    if _has_word(low, "database", "storage", "postgresql", "postgres", "mysql", "mongodb", "redis", "supabase", "sql", "warehouse") and _has_word(low, "store", "stores", "retrieve", "retrieves", "enter", "enters", "record", "records", "information"):
        return {
            "technical_domain": "database",
            "main_subject": "3D Database Storage & Retrieval",
            "visual_asset_type": "database_3d",
            "required_3d_object": "database_cylinder_with_data_packets",
            "object_action": "data_enters_and_retrieves",
            "camera_movement": "zoom_out",
            "background_atmosphere": "data_architecture_grid",
            "transition": "slide_left",
        }
    if _has_word(low, "node.js", "nodejs", "express", "fastapi", "django", "api", "apis", "server", "backend", "endpoint") and _has_word(low, "request", "requests", "response", "handles", "communicates", "exchange", "connect"):
        return {
            "technical_domain": "backend",
            "main_subject": "API Request & Response Server",
            "visual_asset_type": "api_exchange",
            "required_3d_object": "server_api_bridge",
            "object_action": "request_enters_server_and_response_returns",
            "camera_movement": "pan_right",
            "background_atmosphere": "backend_architecture",
            "transition": "slide_left",
        }
    if ("%" in low or "$" in low or _has_word(low, "percent", "revenue", "growth", "metric", "dashboard", "roi", "booking rate")) and _has_word(low, "result", "badh", "drop", "growth", "rate", "dashboard", "analytics"):
        return {
            "technical_domain": "analytics",
            "main_subject": "Real-Time Growth & Latency Dashboard",
            "visual_asset_type": "saas_dashboard",
            "required_3d_object": "analytics_kpi_dashboard",
            "object_action": "kpi_metrics_and_bars_animate",
            "camera_movement": "zoom_in",
            "background_atmosphere": "clean_analytics_grid",
            "transition": "slide_left",
        }
    if _has_word(low, "form", "forms", "signup", "login", "checkout", "submit", "spinner", "input"):
        return {
            "technical_domain": "frontend",
            "main_subject": "Interactive Web Form & Submission",
            "visual_asset_type": "form_ui",
            "required_3d_object": "contact_form_with_submit_spinner",
            "object_action": "form_fills_and_submits",
            "camera_movement": "zoom_in",
            "background_atmosphere": "clean_frontend_ui",
            "transition": "slide_left",
        }
    if _has_word(low, "gear", "gears", "engine", "motor", "mechanical", "turbine"):
        return {
            "main_subject": "Interlocking Mechanical Gears",
            "visual_asset_type": "mechanical_gears_3d",
            "required_3d_object": "meshed_rotating_gears",
            "object_action": "gears_rotate_in_mesh",
            "camera_movement": "pan_left",
            "background_atmosphere": "industrial_blueprint",
            "transition": "wipe",
        }
    if _has_word(low, "heart", "pump", "pumps", "blood", "artery", "cardiac"):
        return {
            "main_subject": "Pumping Heart & Blood Flow",
            "visual_asset_type": "heart_pump_3d",
            "required_3d_object": "animated_3d_heart_with_flow_particles",
            "object_action": "heart_contracts_and_pulses",
            "camera_movement": "zoom_in",
            "background_atmosphere": "biomedical_pulse",
            "transition": "dissolve",
        }
    if (_has_word(low, "frontend", "client", "device", "devices") and _has_word(low, "backend", "server", "api", "network", "connect")):
        return {
            "main_subject": "Network Request & Response",
            "visual_asset_type": "api_network_3d",
            "required_3d_object": "connected_3d_nodes_with_packets",
            "object_action": "packets_travel_between_nodes",
            "camera_movement": "pan_right",
            "background_atmosphere": "network_topology",
            "transition": "slide_left",
        }
    if sc.get("code_lines"):
        return {
            "main_subject": "Code Execution",
            "visual_asset_type": "code_editor",
            "required_3d_object": "syntax_terminal",
            "object_action": "lines_type_sequentially",
            "camera_movement": "pan_right",
            "background_atmosphere": "dark_ide",
            "transition": "slide_left",
        }
    if _has_word(low, "camera", "sensor", "shutter", "photon", "photons", "light", "exposure"):
        return {
            "main_subject": "Optical Sensor Accumulation",
            "visual_asset_type": "mechanism_sim",
            "required_3d_object": "photon_sensor_grid",
            "object_action": "photons_accumulate_on_sensor",
            "camera_movement": "zoom_in",
            "background_atmosphere": "optics_lab",
            "transition": "dissolve",
        }
    if _has_word(low, "worker", "queue", "celery", "webhook", "websocket", "dispatch", "classify", "enrich", "pipeline", "agent", "workflow"):
        return {
            "technical_domain": "architecture",
            "main_subject": "Automated Pipeline & Event Flow",
            "visual_asset_type": "system_flow",
            "required_3d_object": "connected_pipeline_nodes",
            "object_action": "events_flow_through_pipeline",
            "camera_movement": "pan_right",
            "background_atmosphere": "morena_blueprint",
            "transition": "slide_left",
        }
    return {
        "main_subject": "3D System Mechanism",
        "visual_asset_type": "threejs_3d",
        "required_3d_object": "orbital_3d_core",
        "object_action": "core_transforms_and_orbits",
        "camera_movement": "zoom_in",
        "background_atmosphere": "morena_blueprint",
        "transition": "dissolve",
    }


def build_semantic_director_plan(
    scenes: list[dict[str, Any]],
    beats: list[dict[str, Any]],
    use_llm: bool = True,
) -> list[dict[str, Any]]:
    """Create a structured Semantic Visual Director plan for every scene before rendering."""
    llm_overrides: dict[int, dict[str, Any]] = {}
    if use_llm and not is_demo_mode() and scenes:
        allowed = (
            "form_ui, browser_mockup, code_editor, saas_dashboard, ai_chat, mobile_ui, "
            "split_compare, api_exchange, database_flow, ml_pipeline, system_flow, "
            "mri_scanner_3d, magnetic_field_3d, database_3d, mechanical_gears_3d, "
            "heart_pump_3d, mechanism_sim, cta_card"
        )
        scene_lines = "\n".join(
            f"{i + 1}. {(sc.get('spoken') or sc.get('narration') or '').strip()}"
            for i, sc in enumerate(scenes)
        )
        prompt = (
            "You are a Semantic Visual Director. For each narration sentence, understand its real-world meaning "
            "(NOT just single keywords) and choose the best visual_asset_type from: "
            f"[{allowed}]. Return JSON array of objects with keys: scene_id (1-based), main_subject, "
            "visual_asset_type, required_3d_object, object_action.\n\nNARRATION:\n" + scene_lines
        )
        try:
            res = call_llm_json(prompt, system_role="Output strict JSON array only.")
            items = res if isinstance(res, list) else (res.get("scenes") if isinstance(res, dict) else [])
            for it in items or []:
                if isinstance(it, dict) and it.get("scene_id"):
                    llm_overrides[int(it["scene_id"])] = it
        except Exception:
            pass

    plan: list[dict[str, Any]] = []
    for idx, b in enumerate(beats):
        sc = scenes[idx] if idx < len(scenes) else {}
        nar = (sc.get("spoken") or sc.get("narration") or sc.get("on_screen_text") or "").strip()
        abs_s = float(b["absStart"])
        abs_e = float(b["absEnd"])
        dur = max(1.2, abs_e - abs_s)
        words = b.get("words") or []
        is_last = idx == len(beats) - 1

        det = _deterministic_3d_action_plan(nar, sc, is_last)
        ov = llm_overrides.get(idx + 1) or {}
        # Deterministic high-precision 3D matchers win when explicitly matched; otherwise accept valid LLM choice
        vtype = det["visual_asset_type"]
        if vtype in ("threejs_3d",) and ov.get("visual_asset_type") in (
            "mri_scanner_3d", "magnetic_field_3d", "database_3d", "mechanical_gears_3d",
            "heart_pump_3d", "mechanism_sim", "ml_pipeline", "form_ui", "browser_mockup",
            "code_editor", "split_compare", "saas_dashboard", "mobile_ui", "ai_chat",
        ) and not is_last:
            vtype = ov["visual_asset_type"]
            det["main_subject"] = ov.get("main_subject") or det["main_subject"]
            det["required_3d_object"] = ov.get("required_3d_object") or det["required_3d_object"]
            det["object_action"] = ov.get("object_action") or det["object_action"]

        if sc.get("visual_mode"):
            vtype = str(sc["visual_mode"]).strip()

        objs, acts, ctype = _extract_entities_and_actions(nar)
        t1 = _find_cue_time(words, ("database", "magnetic", "mri", "scanner", "bed", "heart", "gear", "frontend", "camera", "proton", "particle"), abs_s + 0.18, abs_s, abs_e)
        t2 = _find_cue_time(words, ("store", "stores", "align", "aligns", "scan", "scans", "glides", "moves", "pump", "rotate", "through", "sweeps"), abs_s + dur * 0.34, abs_s, abs_e)
        t3 = _find_cue_time(words, ("retrieve", "retrieves", "field", "body", "response", "instant", "instantly", "pattern", "image", "record"), abs_s + dur * 0.68, abs_s, abs_e)
        if t2 <= t1:
            t2 = round(min(abs_e - 0.35, t1 + max(0.35, dur * 0.25)), 3)
        if t3 <= t2:
            t3 = round(min(abs_e - 0.20, t2 + max(0.35, dur * 0.25)), 3)

        tech_logos = extract_named_technologies(nar)
        if ov.get("identified_entities") and isinstance(ov["identified_entities"], list):
            for ent in ov["identified_entities"]:
                if isinstance(ent, str) and ent not in tech_logos and len(tech_logos) < 3:
                    tech_logos.append(ent)

        plan.append({
            "scene_id": idx + 1,
            "narration_text": nar,
            "audio_start": round(abs_s, 3),
            "audio_end": round(abs_e, 3),
            "technical_domain": ov.get("technical_domain") or det.get("technical_domain") or ctype,
            "identified_entities": tech_logos or objs,
            "official_logos": tech_logos,
            "main_subject": det["main_subject"],
            "visual_asset_type": vtype,
            "required_3d_object": det["required_3d_object"],
            "object_action": det["object_action"],
            "animation_start": t1,
            "animation_end": round(max(t3 + 0.35, abs_e - 0.12), 3),
            "camera_movement": det["camera_movement"],
            "background_atmosphere": det["background_atmosphere"],
            "transition": det["transition"],
            "objects": objs,
            "actions": acts,
            "concept_type": ctype,
            "sync_cues": {"primary_at": t1, "action_at": t2, "outcome_at": t3},
        })
    return plan
