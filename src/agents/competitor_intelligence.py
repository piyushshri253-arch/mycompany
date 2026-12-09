"""Competitor Intelligence & Viral Content Pattern Analysis System."""

from __future__ import annotations

from datetime import datetime, timezone
import json
import re
import shutil
import subprocess
from typing import Any

from src.agents.deep_research_engine import get_performance_feedback, load_content_history
from src.config import KNOWLEDGE_DIR, OUTPUT_DIR
from src.cost_logger import log_api_call
from src.llm import call_llm_json, is_demo_mode

COMPETITORS_DB_FILE = OUTPUT_DIR / "competitors_db.json"
COMPETITOR_CONTENT_FILE = OUTPUT_DIR / "competitor_content_db.json"
COMPETITOR_INSIGHTS_FILE = OUTPUT_DIR / "competitor_insights_db.json"


def _seed_initial_competitors() -> list[dict[str, Any]]:
    """Seed registry from knowledge/competitors.txt & discovered_creators.json if DB doesn't exist yet."""
    items: list[dict[str, Any]] = []
    seen: set[str] = set()
    comp_txt = KNOWLEDGE_DIR / "competitors.txt"
    if comp_txt.exists():
        for line in comp_txt.read_text(encoding="utf-8").splitlines():
            h = line.strip().lstrip("@").lower()
            if h and not h.startswith("#") and h not in seen:
                seen.add(h)
                items.append({
                    "id": f"ig_{h}",
                    "platform": "instagram",
                    "handle": h,
                    "url": f"https://www.instagram.com/{h}/",
                    "label": f"@{h}",
                    "added_at": datetime.now(timezone.utc).isoformat(),
                })
    return items[:12]


def load_tracked_competitors() -> list[dict[str, Any]]:
    if not COMPETITORS_DB_FILE.exists():
        seeded = _seed_initial_competitors()
        COMPETITORS_DB_FILE.parent.mkdir(parents=True, exist_ok=True)
        COMPETITORS_DB_FILE.write_text(json.dumps(seeded, indent=2), encoding="utf-8")
        return seeded
    try:
        return json.loads(COMPETITORS_DB_FILE.read_text(encoding="utf-8"))
    except Exception:
        return []


def add_tracked_competitor(platform: str, handle_or_url: str, label: str = "") -> dict[str, Any]:
    """Add an Instagram creator, YouTube channel, or content page to the tracked DB."""
    plat = platform.strip().lower()
    if plat not in ("instagram", "youtube", "page"):
        plat = "youtube" if "youtube.com" in handle_or_url or "youtu.be" in handle_or_url else "instagram"

    raw = handle_or_url.strip()
    clean = raw.rstrip("/").split("/")[-1].lstrip("@")
    cid = f"{plat}_{re.sub(r'[^a-z0-9_]+', '_', clean.lower())}"
    if raw.startswith("http"):
        url = raw
    elif plat == "youtube":
        url = f"https://www.youtube.com/@{clean}/videos"
    else:
        url = f"https://www.instagram.com/{clean}/"

    items = load_tracked_competitors()
    items = [x for x in items if x.get("id") != cid]
    entry = {
        "id": cid,
        "platform": plat,
        "handle": clean,
        "url": url,
        "label": label.strip() or (f"@{clean}" if plat in ("instagram", "youtube") else clean),
        "added_at": datetime.now(timezone.utc).isoformat(),
    }
    items.append(entry)
    COMPETITORS_DB_FILE.write_text(json.dumps(items, indent=2, ensure_ascii=False), encoding="utf-8")
    return entry


def remove_tracked_competitor(comp_id: str) -> bool:
    items = load_tracked_competitors()
    new_items = [x for x in items if x.get("id") != comp_id]
    if len(new_items) == len(items):
        return False
    COMPETITORS_DB_FILE.write_text(json.dumps(new_items, indent=2, ensure_ascii=False), encoding="utf-8")
    return True


def _fetch_youtube_channel_videos(url: str, label: str, limit: int = 5) -> list[dict[str, Any]]:
    """Fetch publicly available recent videos for a YouTube channel via yt-dlp without inventing stats."""
    ytdlp = shutil.which("yt-dlp")
    if not ytdlp:
        return []
    target = url if "/videos" in url or "/shorts" in url else f"{url.rstrip('/')}/videos"
    out: list[dict[str, Any]] = []
    try:
        proc = subprocess.run(
            [ytdlp, "--dump-json", "--skip-download", "--no-warnings", "--playlist-end", str(limit), target],
            capture_output=True, text=True, timeout=25,
        )
        if proc.returncode == 0 and proc.stdout.strip():
            log_api_call("yt_dlp", "competitor_channel", cost_usd=0.0, status="ok", details=label)
            for line in proc.stdout.strip().splitlines():
                try:
                    v = json.loads(line)
                    out.append({
                        "creator": label,
                        "platform": "youtube",
                        "title": v.get("title", ""),
                        "url": v.get("webpage_url") or v.get("original_url") or "",
                        "published_date": v.get("upload_date", ""),
                        "duration_sec": v.get("duration"),
                        "format": "YouTube Short" if (v.get("duration") or 999) <= 65 else "YouTube Video",
                        "views": v.get("view_count"),
                        "likes": v.get("like_count"),
                        "comments": v.get("comment_count"),
                        "metrics_available": v.get("view_count") is not None,
                    })
                except Exception:
                    continue
    except Exception:
        pass
    return out


def collect_competitor_content(force_refresh: bool = False) -> list[dict[str, Any]]:
    """Collect publicly available competitor content (never fabricating unavailable IG metrics)."""
    if not force_refresh and COMPETITOR_CONTENT_FILE.exists():
        try:
            age_h = (datetime.now(timezone.utc).timestamp() - COMPETITOR_CONTENT_FILE.stat().st_mtime) / 3600.0
            if age_h < 4.0:
                return json.loads(COMPETITOR_CONTENT_FILE.read_text(encoding="utf-8"))
        except Exception:
            pass

    competitors = load_tracked_competitors()
    collected: list[dict[str, Any]] = []

    # 1. YouTube tracked channels (public metadata via yt-dlp)
    for comp in competitors:
        if comp.get("platform") == "youtube":
            collected.extend(_fetch_youtube_channel_videos(comp["url"], comp["label"], limit=4))

    # 2. Cached public IG viral winners (if present from authorized/public runs)
    ig_cache = OUTPUT_DIR / "top_viral_ig.json"
    if ig_cache.exists():
        try:
            for item in json.loads(ig_cache.read_text(encoding="utf-8"))[:6]:
                collected.append({
                    "creator": item.get("creator") or item.get("username") or "IG Creator",
                    "platform": "instagram",
                    "title": (item.get("caption") or "").splitlines()[0][:100],
                    "url": item.get("url", ""),
                    "published_date": item.get("timestamp", ""),
                    "duration_sec": None,
                    "format": "Instagram Reel",
                    "views": item.get("views"),
                    "likes": item.get("likes"),
                    "comments": item.get("comments"),
                    "metrics_available": item.get("views") is not None or item.get("likes") is not None,
                })
        except Exception:
            pass

    # 3. Tracked IG creators without unrestricted API analytics -> explicitly mark metrics unavailable
    tracked_ig_names = {c.get("label", "").lower() for c in competitors if c.get("platform") == "instagram"}
    present_ig = {str(x.get("creator", "")).lower() for x in collected if x.get("platform") == "instagram"}
    for comp in competitors:
        if comp.get("platform") == "instagram" and comp.get("label", "").lower() not in present_ig and comp.get("label", "").lower() in tracked_ig_names:
            collected.append({
                "creator": comp["label"],
                "platform": "instagram",
                "title": f"Tracked IG profile ({comp['label']}) — Instagram API restricts third-party Reel analytics",
                "url": comp["url"],
                "published_date": None,
                "duration_sec": None,
                "format": "Instagram Reel",
                "views": None,
                "likes": None,
                "comments": None,
                "metrics_available": False,
            })

    COMPETITOR_CONTENT_FILE.parent.mkdir(parents=True, exist_ok=True)
    COMPETITOR_CONTENT_FILE.write_text(json.dumps(collected, indent=2, ensure_ascii=False), encoding="utf-8")
    return collected


def run_competitor_intelligence(force_refresh: bool = False) -> dict[str, Any]:
    """Run full Competitor Intelligence: pattern detection, gaps, 5 opportunities, & my-content comparison."""
    competitors = load_tracked_competitors()
    content_items = collect_competitor_content(force_refresh=force_refresh)
    my_history = load_content_history()
    my_perf = get_performance_feedback()

    if is_demo_mode():
        report = {
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "tracked_count": len(competitors),
            "content_count": len(content_items),
            "viral_patterns": {
                "hook_types": ["Counter-intuitive mistake", "Live failure demo", "Cost/time breakdown"],
                "story_structures": ["Problem -> Architecture -> Result"],
                "emotional_triggers": ["Curiosity", "Fear of wasted effort"],
            },
            "landscape": {
                "repeated_topics": ["Generic AI prompts", "Basic ChatGPT wrappers"],
                "new_topics": ["Autonomous agent pipelines", "Local LLM workflows"],
                "content_gaps": ["Real production error handling", "Zero-cost self-hosted automation"],
            },
            "opportunities": [
                {"topic": "Zero-Cost PDF-to-SQL Pipeline with Validation", "unique_angle": "Show real schema failure & fix instead of toy demo", "why_it_wins": "Solves real SME bottleneck"},
            ],
            "comparison": {
                "topic_overlap": "Low — differentiate via deep factual engineering",
                "hook_similarity": "Unique",
                "repeated_patterns_to_avoid": [],
                "recommendations": ["Include verifiable source links and 1-3 min deep breakdowns."],
            },
        }
        COMPETITOR_INSIGHTS_FILE.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
        return report

    comp_blob = json.dumps(content_items[:15], indent=2, ensure_ascii=False)
    my_blob = json.dumps(my_history[-12:], indent=2, ensure_ascii=False)
    perf_blob = json.dumps(my_perf, ensure_ascii=False)

    prompt = f"""You are the Competitor Intelligence & Viral Content Pattern Analyst.

PUBLICLY COLLECTED COMPETITOR CONTENT (note: null means unavailable — NEVER fabricate metrics):
{comp_blob}

MY OWN CONTENT HISTORY:
{my_blob}

MY OWN IG PERFORMANCE FEEDBACK:
{perf_blob}

Perform ALL 4 analyses honestly using ONLY available evidence:
1. Viral Content Pattern Detection: hook types, story structures, opening interest, curiosity retention, pacing, emotional triggers, visual techniques, conclusions.
2. Competitor Content Intelligence: repeated topics, newly explored topics, frequent formats, content gaps, under-covered opportunities.
3. Original Content Opportunity Generator: 5 promising original topics (distinct from MY OWN CONTENT HISTORY) with a unique angle that beats competitors without copying them.
4. Competitor vs My Content Comparison: topic overlap, hook similarity, story structure similarity, repeated patterns to stop, performance comparison, and learning insights.

Return JSON with keys:
- "viral_patterns": {{"hook_types": [str], "story_structures": [str], "curiosity_techniques": [str], "emotional_triggers": [str], "conclusions": [str]}}
- "landscape": {{"repeated_topics": [str], "new_topics": [str], "frequent_formats": [str], "content_gaps": [str]}}
- "opportunities": list of 5 objects {{"topic": str, "unique_angle": str, "gap_addressed": str, "why_it_wins": str}}
- "comparison": {{"topic_overlap": str, "hook_similarity": str, "structure_similarity": str, "repeated_patterns_to_avoid": [str], "performance_vs_competitors": str, "learning_insights": [str]}}"""

    try:
        analyzed = call_llm_json(prompt, system_role="You are the Senior Competitor Intelligence Strategist.")
    except Exception as exc:
        analyzed = {
            "viral_patterns": {},
            "landscape": {"content_gaps": [f"Analysis fallback: {exc}"]},
            "opportunities": [],
            "comparison": {"learning_insights": []},
        }

    report = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "tracked_count": len(competitors),
        "content_count": len(content_items),
        "competitors": competitors,
        "recent_content": content_items[:15],
        "my_performance": my_perf,
        **analyzed,
    }
    COMPETITOR_INSIGHTS_FILE.parent.mkdir(parents=True, exist_ok=True)
    COMPETITOR_INSIGHTS_FILE.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    return report


def load_latest_competitor_insights() -> dict[str, Any]:
    if COMPETITOR_INSIGHTS_FILE.exists():
        try:
            return json.loads(COMPETITOR_INSIGHTS_FILE.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {"competitors": load_tracked_competitors(), "recent_content": [], "opportunities": [], "comparison": {}}
