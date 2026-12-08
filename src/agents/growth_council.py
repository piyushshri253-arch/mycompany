"""Autonomous 9-Agent Growth Council: Observes, Debates, Decides, Executes & Self-Improves."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
from typing import Any

from src.config import KNOWLEDGE_DIR, OUTPUT_DIR
from src.knowledge_loader import format_knowledge_context, load_knowledge_base
from src.llm import call_llm_json, is_demo_mode

COUNCIL_LOG_FILE = OUTPUT_DIR / "council_history.json"
EXPERIMENTS_FILE = OUTPUT_DIR / "experiments.json"
AUTH_POLICY_FILE = OUTPUT_DIR / "auth_policy.json"
REPORTS_DIR = OUTPUT_DIR / "reports"


def _ist_now() -> datetime:
    return datetime.now(timezone(timedelta(hours=5, minutes=30)))


def load_auth_policy() -> dict[str, Any]:
    """Load owner's configured authorization policy for autonomous actions."""
    default_policy = {
        "auto_generate_content": True,
        "auto_update_strategy": True,
        "auto_run_experiments": True,
        "auto_publish_reels": True,
        "auto_reply_comments": True,
        "auto_reply_dms": True,
        "auto_modify_profile": False,
    }
    if AUTH_POLICY_FILE.exists():
        try:
            saved = json.loads(AUTH_POLICY_FILE.read_text(encoding="utf-8"))
            default_policy.update(saved)
        except Exception:
            pass
    return default_policy


def save_auth_policy(policy: dict[str, Any]) -> dict[str, Any]:
    """Persist owner's authorization policy updates."""
    merged = load_auth_policy()
    merged.update({k: bool(v) for k, v in policy.items() if k in merged})
    AUTH_POLICY_FILE.parent.mkdir(parents=True, exist_ok=True)
    AUTH_POLICY_FILE.write_text(json.dumps(merged, indent=2), encoding="utf-8")
    return merged


def _load_json_list(path: Path) -> list[dict[str, Any]]:
    if path.exists():
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            return data if isinstance(data, list) else []
        except Exception:
            pass
    return []


def _save_json_list(path: Path, items: list[dict[str, Any]], max_items: int = 30) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(items[-max_items:], indent=2, ensure_ascii=False), encoding="utf-8")


def load_latest_council_directives() -> dict[str, Any]:
    """Return the latest Growth Director directives for Researcher & Script Writer."""
    history = _load_json_list(COUNCIL_LOG_FILE)
    if not history:
        return {}
    latest = history[-1]
    return latest.get("director_decision") or {}


def _evaluate_past_experiments(ig_audit: dict[str, Any]) -> list[dict[str, Any]]:
    """Compare active experiments against current live IG engagement and record outcomes."""
    experiments = _load_json_list(EXPERIMENTS_FILE)
    if not experiments:
        return []
    cur_followers = int(ig_audit.get("followers", 0))
    cur_likes = int(ig_audit.get("total_likes", 0))
    cur_comments = int(ig_audit.get("total_comments", 0))
    for exp in experiments:
        if exp.get("status") == "active":
            base = exp.get("baseline", {})
            df = cur_followers - int(base.get("followers", 0))
            dl = cur_likes - int(base.get("total_likes", 0))
            dc = cur_comments - int(base.get("total_comments", 0))
            exp["latest_delta"] = {"followers": df, "likes": dl, "comments": dc}
            if dl > 0 or dc > 0 or df > 0:
                exp["evaluation"] = f"Positive lift (+{df} followers, +{dl} likes, +{dc} comments)"
            else:
                exp["evaluation"] = "Flat engagement so far — Quality Auditor flags need for stronger hook/visual proof."
    _save_json_list(EXPERIMENTS_FILE, experiments)
    return experiments


def detect_council_trigger(ig_audit: dict[str, Any]) -> str | None:
    """Autonomously decide if a 9-Agent Council discussion should convene now."""
    history = _load_json_list(COUNCIL_LOG_FILE)
    today = _ist_now().strftime("%Y-%m-%d")
    if not history:
        return "initial_autonomous_audit"

    last = history[-1]
    last_date = (last.get("timestamp_ist") or "")[:10]
    last_audit = last.get("account_snapshot") or {}

    if int(ig_audit.get("burst_pairs", 0)) > 0 and last.get("trigger") != "burst_spam_alert":
        return "burst_spam_alert"
    if int(ig_audit.get("total_likes", 0)) < int(last_audit.get("total_likes", 0)):
        return "performance_drop_detected"
    if last_date != today:
        return "daily_autonomous_review"
    return None


def run_autonomous_council(trigger_reason: str = "manual_or_scheduled") -> dict[str, Any]:
    """Run the full 9-Agent collaborative debate, challenge weak ideas, decide strategy & log experiment."""
    from src.agents.researcher import diagnose_ig_growth, fetch_live_signals

    now_ist = _ist_now()
    ig_audit = diagnose_ig_growth()
    signals = fetch_live_signals()
    past_exps = _evaluate_past_experiments(ig_audit)
    kb = load_knowledge_base()
    ctx = format_knowledge_context(kb, ["agency-profile", "brand-voice", "master-strategy", "cinematic-director", "offers"])

    snapshot = {
        "username": ig_audit.get("username", "codewithpiyush.ai"),
        "followers": ig_audit.get("followers", 0),
        "following": ig_audit.get("following", 0),
        "media_count": ig_audit.get("media_count", 0),
        "total_likes": ig_audit.get("total_likes", 0),
        "total_comments": ig_audit.get("total_comments", 0),
        "burst_pairs": ig_audit.get("burst_pairs", 0),
        "insights_available": ig_audit.get("insights_available", False),
    }

    if is_demo_mode():
        council_out = {
            "agent_debate": [
                {"agent": "1. Analytics Agent", "observation": f"Followers={snapshot['followers']}, Likes={snapshot['total_likes']}, Insights API blocked.", "evidence": "Live IG Graph API"},
                {"agent": "2. Content & 5. Competitor Agent", "observation": "Top viral coding reels show working 3D/SaaS demos in first 3s.", "evidence": "Reference Reels"},
                {"agent": "3. Audience Psychology Agent", "observation": "Devs follow for copyable stack/fixes; founders DM for visible business outcomes.", "evidence": "Audience model"},
                {"agent": "4. Client Acquisition Agent", "observation": "Bio & pinned proof must drive Comment 'WEB'/'CODE' -> DM funnel.", "evidence": "Funnel audit"},
                {"agent": "6. Strategy Agent", "proposed_experiment": "Alternate 30s working software demos with 1 clear CTA over 7 days."},
                {"agent": "7. Quality Auditor", "challenge": "Rejected generic CRUD topics and unverified revenue claims."},
            ],
            "rejected_ideas": ["Generic calculator/todo tutorials", "Unverified '3x sales' claims", "Back-to-back burst posting"],
            "accepted_strategies": ["Strict 4h+ post spacing", "30s real Input->Output demos", "1 primary CTA per Reel"],
            "new_experiment": {
                "id": f"exp_{now_ist.strftime('%Y%m%d_%H%M')}",
                "problem": "Low saves & profile visits",
                "hypothesis": "Showing live working software Input->Output in 11-23s raises saves & DMs",
                "proposed_change": "Enforce 30s 6-beat demo structure with 1 rotating CTA",
                "success_metric": "Likes + Comments + DMs over 7 days",
                "duration_days": 7,
                "status": "active",
                "baseline": snapshot,
            },
            "director_decision": {
                "priority_topics": ["AI PDF/Invoice Automation", "Next.js 3D Interactive Storefront", "Zero-Cost WhatsApp Engine"],
                "hook_directive": "Start on working UI transformation in 0-3s",
                "cta_directive": "Rotate 1 natural CTA (Follow / Comment WEB / DM BUILD)",
                "next_best_actions": ["Maintain 4h+ cooldown", "Engage 15-20 niche creators daily", "Review experiment in 7 days"],
            },
        }
    else:
        sig_lines = "\n".join(f"- [{s.source}] {s.title}" for s in signals[:8])
        exp_lines = json.dumps(past_exps[-3:], ensure_ascii=False)
        prompt = f"""{ctx}

TRIGGER: {trigger_reason} | DATE: {now_ist.strftime('%Y-%m-%d %H:%M IST')}
LIVE ACCOUNT SNAPSHOT (VERIFIED): {json.dumps(snapshot)}
AUDIT REASONS: {ig_audit.get('reasons', [])}
PREVIOUS EXPERIMENTS & RESULTS: {exp_lines}
LIVE MARKET & VIRAL SIGNALS:
{sig_lines}

Simulate the 9-Agent Collaborative Growth Council debate:
1. Analytics Agent -> 2. Content Agent -> 3. Audience Psychology Agent -> 4. Client Acquisition Agent -> 5. Competitor Agent -> 6. Strategy Agent (proposes 1 concrete experiment) -> 7. Quality Auditor (challenges assumptions & rejects weak ideas) -> 8. Growth Director (final decision).

RULES:
- NEVER invent views/reach if `insights_available` is false; explicitly note unavailable metrics.
- Reject generic CRUD tutorials, fake stats, and spammy tactics.
- Optimize the full funnel: CONTENT -> REACH -> AUDIENCE -> TRUST -> PROFILE VISITS -> ENQUIRIES -> CLIENTS.

Return JSON with keys:
- "agent_debate": list of 6-8 objects {{"agent": str, "observation": str, "evidence": str}}
- "rejected_ideas": list of 2-4 strings (with why rejected)
- "accepted_strategies": list of 3-5 concrete action strings
- "new_experiment": {{"id": "exp_{now_ist.strftime('%Y%m%d')}", "problem": str, "hypothesis": str, "proposed_change": str, "success_metric": str, "duration_days": 7}}
- "director_decision": {{"priority_topics": [3 strings], "hook_directive": str, "cta_directive": str, "next_best_actions": [3 strings]}}"""
        council_out = call_llm_json(prompt, system_role="You are the Autonomous 9-Agent Instagram Growth Council.")

    record = {
        "timestamp_ist": now_ist.strftime("%Y-%m-%d %H:%M IST"),
        "trigger": trigger_reason,
        "account_snapshot": snapshot,
        "auth_policy": load_auth_policy(),
        **council_out,
    }
    history = _load_json_list(COUNCIL_LOG_FILE)
    history.append(record)
    _save_json_list(COUNCIL_LOG_FILE, history)

    new_exp = council_out.get("new_experiment")
    if isinstance(new_exp, dict) and new_exp.get("hypothesis"):
        new_exp.setdefault("status", "active")
        new_exp.setdefault("baseline", snapshot)
        new_exp.setdefault("created_ist", now_ist.strftime("%Y-%m-%d %H:%M IST"))
        exps = _load_json_list(EXPERIMENTS_FILE)
        exps.append(new_exp)
        _save_json_list(EXPERIMENTS_FILE, exps)

    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    report_md = REPORTS_DIR / f"council_{now_ist.strftime('%Y-%m-%d')}.md"
    report_md.write_text(
        f"# Autonomous Growth Council Report ({now_ist.strftime('%Y-%m-%d %H:%M IST')})\n"
        f"- **Trigger:** `{trigger_reason}`\n"
        f"- **Snapshot:** Followers `{snapshot['followers']}`, Following `{snapshot['following']}`, Posts `{snapshot['media_count']}`, Likes `{snapshot['total_likes']}`, Comments `{snapshot['total_comments']}`\n\n"
        f"## Accepted Strategies\n" + "\n".join(f"- {s}" for s in council_out.get("accepted_strategies", [])) + "\n\n"
        f"## Rejected Ideas (Quality Auditor)\n" + "\n".join(f"- {r}" for r in council_out.get("rejected_ideas", [])) + "\n\n"
        f"## Director Decision\n```json\n{json.dumps(council_out.get('director_decision', {}), indent=2, ensure_ascii=False)}\n```\n",
        encoding="utf-8",
    )
    return record


def maybe_run_autonomous_council() -> dict[str, Any] | None:
    """Check if the Growth Council should convene autonomously and run it if needed."""
    from src.agents.researcher import diagnose_ig_growth

    ig_audit = diagnose_ig_growth()
    trigger = detect_council_trigger(ig_audit)
    if not trigger:
        return None
    return run_autonomous_council(trigger_reason=trigger)
