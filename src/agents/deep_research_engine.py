"""Phases 1, 2, 3, 7, 10: Multi-Platform Trend Discovery, 5-Video Analyzer, Deep Factual Research, Repetition DB & IG Feedback."""

from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
from typing import Any
import urllib.parse
import xml.etree.ElementTree as ET

import httpx

from src.config import OUTPUT_DIR
from src.cost_logger import log_api_call
from src.llm import call_llm_json, is_demo_mode

RESEARCH_CACHE_DIR = OUTPUT_DIR / "research_cache"
CONTENT_HISTORY_DB = OUTPUT_DIR / "content_history_db.json"
RESEARCH_LOG_FILE = OUTPUT_DIR / "research_log.jsonl"


def _log_research(event: str, topic: str, details: str = "") -> None:
    try:
        RESEARCH_LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
        row = {
            "ts": datetime.now(timezone.utc).isoformat(),
            "event": event,
            "topic": topic[:120],
            "details": details[:220],
        }
        with RESEARCH_LOG_FILE.open("a", encoding="utf-8") as f:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    except Exception:
        pass


def _cache_get(key: str, max_age_hours: int = 6) -> Any | None:
    RESEARCH_CACHE_DIR.mkdir(parents=True, exist_ok=True)
    h = hashlib.sha256(key.encode("utf-8")).hexdigest()[:16]
    p = RESEARCH_CACHE_DIR / f"{h}.json"
    if not p.exists():
        return None
    try:
        age = (datetime.now(timezone.utc).timestamp() - p.stat().st_mtime) / 3600.0
        if age <= max_age_hours:
            return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        pass
    return None


def _cache_set(key: str, data: Any) -> None:
    try:
        RESEARCH_CACHE_DIR.mkdir(parents=True, exist_ok=True)
        h = hashlib.sha256(key.encode("utf-8")).hexdigest()[:16]
        (RESEARCH_CACHE_DIR / f"{h}.json").write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    except Exception:
        pass


# ---------------------------------------------------------------------------
# PHASE 7: Content History & Repetition Control DB
# ---------------------------------------------------------------------------
def load_content_history() -> list[dict[str, Any]]:
    if not CONTENT_HISTORY_DB.exists():
        return []
    try:
        return json.loads(CONTENT_HISTORY_DB.read_text(encoding="utf-8"))
    except Exception:
        return []


def record_content_history(entry: dict[str, Any]) -> None:
    history = load_content_history()
    history.append({
        "ts": datetime.now(timezone.utc).isoformat(),
        "topic": entry.get("topic", ""),
        "hook": entry.get("hook", ""),
        "opening_structure": entry.get("opening_structure", ""),
        "storytelling_pattern": entry.get("storytelling_pattern", ""),
        "angle": entry.get("angle", ""),
        "conclusion": entry.get("conclusion", ""),
        "source_urls": entry.get("source_urls", [])[:8],
    })
    CONTENT_HISTORY_DB.parent.mkdir(parents=True, exist_ok=True)
    CONTENT_HISTORY_DB.write_text(json.dumps(history[-60:], indent=2, ensure_ascii=False), encoding="utf-8")


def check_repetition(topic: str, hook: str = "", pattern: str = "") -> dict[str, Any]:
    """Programmatically detect repeated topics, hooks, or storytelling patterns."""
    history = load_content_history()
    t_words = set(re.findall(r"[a-z0-9]{3,}", (topic or "").lower()))
    h_words = set(re.findall(r"[a-z0-9]{3,}", (hook or "").lower()))
    reasons: list[str] = []

    for prev in history[-25:]:
        pt = set(re.findall(r"[a-z0-9]{3,}", (prev.get("topic") or "").lower()))
        ph = set(re.findall(r"[a-z0-9]{3,}", (prev.get("hook") or "").lower()))
        if t_words and pt and len(t_words & pt) / max(1, len(t_words | pt)) >= 0.55:
            reasons.append(f"Topic too similar to previous: '{prev.get('topic')}'")
        if h_words and ph and len(h_words & ph) / max(1, len(h_words | ph)) >= 0.55:
            reasons.append(f"Hook too similar to previous: '{prev.get('hook')}'")

    recent_patterns = [p.get("storytelling_pattern", "") for p in history[-3:] if p.get("storytelling_pattern")]
    if pattern and pattern in recent_patterns:
        reasons.append(f"Storytelling pattern '{pattern}' used in last 3 Reels.")

    return {"is_repetitive": bool(reasons), "reasons": reasons[:4], "recent_patterns": recent_patterns}


# ---------------------------------------------------------------------------
# PHASE 1: Multi-Platform Trend & News Discovery
# ---------------------------------------------------------------------------
def _fetch_google_news_rss(query: str, limit: int = 6) -> list[dict[str, str]]:
    cache_key = f"gnews:{query}:{limit}"
    cached = _cache_get(cache_key, max_age_hours=4)
    if cached is not None:
        return cached
    url = f"https://news.google.com/rss/search?q={urllib.parse.quote(query)}&hl=en-IN&gl=IN&ceid=IN:en"
    items: list[dict[str, str]] = []
    try:
        with httpx.Client(timeout=12.0, follow_redirects=True) as client:
            resp = client.get(url)
            if resp.is_success:
                log_api_call("google_news_rss", "search", cost_usd=0.0, status="ok", details=query)
                root = ET.fromstring(resp.text)
                for item in root.findall(".//item")[:limit]:
                    items.append({
                        "source": "Google News",
                        "title": (item.findtext("title") or "").strip(),
                        "url": (item.findtext("link") or "").strip(),
                        "published_at": (item.findtext("pubDate") or "").strip(),
                    })
    except Exception as exc:
        _log_research("gnews_error", query, str(exc))
    _cache_set(cache_key, items)
    return items


def _fetch_reddit_discussions(query: str, limit: int = 5) -> list[dict[str, Any]]:
    cache_key = f"reddit:{query}:{limit}"
    cached = _cache_get(cache_key, max_age_hours=4)
    if cached is not None:
        return cached
    url = f"https://www.reddit.com/search.json?q={urllib.parse.quote(query)}&sort=top&t=week&limit={limit}"
    items: list[dict[str, Any]] = []
    try:
        with httpx.Client(timeout=12.0, headers={"User-Agent": "ResearchAgent/1.0"}) as client:
            resp = client.get(url)
            if resp.is_success:
                log_api_call("reddit_public", "search", cost_usd=0.0, status="ok", details=query)
                for child in (resp.json().get("data") or {}).get("children", []):
                    d = child.get("data") or {}
                    items.append({
                        "source": f"Reddit r/{d.get('subreddit', 'tech')}",
                        "title": d.get("title", ""),
                        "url": f"https://www.reddit.com{d.get('permalink', '')}",
                        "score": d.get("score", 0),
                        "comments": d.get("num_comments", 0),
                        "published_at": datetime.fromtimestamp(d.get("created_utc", 0), tz=timezone.utc).strftime("%Y-%m-%d") if d.get("created_utc") else "",
                        "snippet": (d.get("selftext") or "")[:300],
                    })
    except Exception as exc:
        _log_research("reddit_error", query, str(exc))
    if not items:
        log_api_call("reddit_public", "search", cost_usd=0.0, status="blocked_or_empty", details=query)
    _cache_set(cache_key, items)
    return items


def _fetch_devto_articles(query: str, limit: int = 4) -> list[dict[str, Any]]:
    cache_key = f"devto:{query}:{limit}"
    cached = _cache_get(cache_key, max_age_hours=6)
    if cached is not None:
        return cached
    items: list[dict[str, Any]] = []
    kw = re.sub(r"[^a-z0-9]+", "", (query.split()[0] if query else "python").lower()) or "ai"
    try:
        with httpx.Client(timeout=10.0) as client:
            resp = client.get(f"https://dev.to/api/articles?tag={kw}&per_page={limit}")
            if resp.is_success:
                log_api_call("devto_api", "articles", cost_usd=0.0, status="ok", details=kw)
                for a in resp.json()[:limit]:
                    items.append({
                        "source": "Dev.to",
                        "title": a.get("title", ""),
                        "url": a.get("url", ""),
                        "score": a.get("positive_reactions_count", 0),
                        "comments": a.get("comments_count", 0),
                        "published_at": (a.get("published_at") or "")[:10],
                    })
    except Exception as exc:
        _log_research("devto_error", query, str(exc))
    _cache_set(cache_key, items)
    return items


def _fetch_hn_discussions(query: str, limit: int = 5) -> list[dict[str, Any]]:
    cache_key = f"hn:{query}:{limit}"
    cached = _cache_get(cache_key, max_age_hours=4)
    if cached is not None:
        return cached
    url = f"https://hn.algolia.com/api/v1/search?query={urllib.parse.quote(query)}&tags=story&hitsPerPage={limit}"
    items: list[dict[str, Any]] = []
    try:
        with httpx.Client(timeout=10.0) as client:
            resp = client.get(url)
            if resp.is_success:
                log_api_call("hackernews_algolia", "search", cost_usd=0.0, status="ok", details=query)
                for h in resp.json().get("hits", []):
                    items.append({
                        "source": "Hacker News",
                        "title": h.get("title", ""),
                        "url": h.get("url") or f"https://news.ycombinator.com/item?id={h.get('objectID')}",
                        "score": h.get("points", 0),
                        "comments": h.get("num_comments", 0),
                        "published_at": (h.get("created_at") or "")[:10],
                    })
    except Exception as exc:
        _log_research("hn_error", query, str(exc))
    _cache_set(cache_key, items)
    return items


# ---------------------------------------------------------------------------
# PHASE 2: Viral Video Research & Analysis Agent (5+ Reference Videos)
# ---------------------------------------------------------------------------
def analyze_topic_reference_videos(topic: str, limit: int = 5) -> dict[str, Any]:
    """Fetch public metadata for 5+ relevant YouTube/IG reference videos via yt-dlp without inventing stats."""
    cache_key = f"yt_refs:{topic}:{limit}"
    cached = _cache_get(cache_key, max_age_hours=12)
    if cached is not None:
        return cached

    ytdlp = shutil.which("yt-dlp")
    videos: list[dict[str, Any]] = []
    if ytdlp:
        try:
            proc = subprocess.run(
                [ytdlp, "--dump-json", "--skip-download", "--no-warnings", f"ytsearch{max(5, limit)}:{topic}"],
                capture_output=True, text=True, timeout=28,
            )
            if proc.returncode == 0 and proc.stdout.strip():
                log_api_call("yt_dlp", "metadata_search", cost_usd=0.0, status="ok", details=topic)
                for line in proc.stdout.strip().splitlines():
                    try:
                        v = json.loads(line)
                        videos.append({
                            "title": v.get("title", ""),
                            "url": v.get("webpage_url") or v.get("original_url") or "",
                            "creator": v.get("uploader") or v.get("channel") or "",
                            "channel_followers": v.get("channel_follower_count"),  # None if unavailable
                            "published_date": v.get("upload_date", ""),
                            "duration_sec": v.get("duration"),
                            "views": v.get("view_count"),
                            "likes": v.get("like_count"),
                            "comments": v.get("comment_count"),
                            "description_snippet": (v.get("description") or "")[:240],
                        })
                    except Exception:
                        continue
        except Exception as exc:
            _log_research("ytdlp_meta_error", topic, str(exc))

    # Also include any matching cached public IG viral reels
    ig_cache = OUTPUT_DIR / "top_viral_ig.json"
    if ig_cache.exists():
        try:
            for item in json.loads(ig_cache.read_text(encoding="utf-8"))[:3]:
                videos.append({
                    "title": (item.get("caption") or "")[:90],
                    "url": item.get("url", ""),
                    "creator": item.get("username", "Instagram Creator"),
                    "channel_followers": None,
                    "published_date": item.get("timestamp", ""),
                    "duration_sec": None,
                    "views": item.get("views"),
                    "likes": item.get("likes"),
                    "comments": item.get("comments"),
                    "description_snippet": (item.get("caption") or "")[:200],
                })
        except Exception:
            pass

    analysis: dict[str, Any] = {
        "topic": topic,
        "reference_count": len(videos),
        "videos": videos[:8],
        "patterns": {
            "common_hooks": [],
            "narrative_progression": [],
            "emotional_triggers": [],
            "retention_questions": [],
            "missing_gaps_to_beat": [],
        },
    }

    if videos and not is_demo_mode():
        try:
            v_summary = json.dumps(videos[:6], indent=2, ensure_ascii=False)
            prompt = f"""Analyze these {len(videos[:6])} real reference videos on "{topic}".
STRICT RULES:
- NEVER invent missing views/likes/followers (if null, treat as unavailable).
- NEVER copy any creator's script or distinctive phrasing.
- Compare performance vs duration/channel_followers where available.

VIDEOS:
{v_summary}

Return JSON with keys:
- "common_hooks": list of 3 general hook patterns used
- "narrative_progression": list of 3 structural patterns (how they move from hook -> proof -> payoff)
- "emotional_triggers": list of 3 triggers (curiosity, urgency, relief, surprise, etc.)
- "retention_questions": list of 3 open-loop question styles
- "missing_gaps_to_beat": list of 3 things these videos missed that our original 1-3 min Reel should cover"""
            analysis["patterns"] = call_llm_json(prompt, system_role="You are the Viral Video Research & Analysis Agent.")
        except Exception:
            pass

    _cache_set(cache_key, analysis)
    return analysis


# ---------------------------------------------------------------------------
# PHASE 3: Deep Factual Research Agent (Multi-Source + Verification Status)
# ---------------------------------------------------------------------------
def conduct_deep_factual_research(topic: str) -> dict[str, Any]:
    """Gather independent public sources and separate confirmed facts from interpretations & unverified claims."""
    cache_key = f"deep_fact:{topic}"
    cached = _cache_get(cache_key, max_age_hours=6)
    if cached is not None:
        return cached

    # Build a focused 3-4 keyword query if topic is a long title so News/HN/Dev.to return relevant hits
    stop_w = {"the", "and", "for", "with", "into", "from", "how", "why", "that", "this", "your", "any", "most", "using"}
    kw_tokens = [w for w in re.findall(r"[a-zA-Z0-9.+_-]{2,}", topic) if w.lower() not in stop_w]
    short_q = " ".join(kw_tokens[:4]) if len(kw_tokens) > 4 else topic

    news = _fetch_google_news_rss(short_q, limit=5)
    reddit = _fetch_reddit_discussions(short_q, limit=4)
    hn = _fetch_hn_discussions(short_q, limit=4)
    devto = _fetch_devto_articles(short_q, limit=3)
    all_sources = news + reddit + hn + devto
    _log_research("deep_factual_research", topic, f"query={short_q} sources={len(all_sources)}")

    dossier: dict[str, Any] = {
        "topic": topic,
        "researched_at": datetime.now(timezone.utc).isoformat(),
        "sources": all_sources,
        "confirmed_facts": [],
        "expert_interpretations": [],
        "predictions": [],
        "unverified_claims": [],
        "missing_information": [],
        "trend_vs_evergreen": "trend" if news else "evergreen",
        "research_confidence": 40 if not all_sources else 75,
        "sufficient_for_reel": len(all_sources) >= 2,
    }

    if is_demo_mode():
        dossier["confirmed_facts"] = [
            {"claim": f"Public discussions and news items found for '{topic}' across {len(all_sources)} sources.", "source_url": s.get("url", ""), "date": s.get("published_at", ""), "status": "confirmed"}
            for s in all_sources[:3]
        ]
        _cache_set(cache_key, dossier)
        return dossier

    src_blob = json.dumps(all_sources[:12], indent=2, ensure_ascii=False)
    prompt = f"""You are the Deep Factual Research Agent.
TOPIC: "{topic}"

COLLECTED PUBLIC SOURCES:
{src_blob}

STRICT VERIFICATION RULES:
1. ONLY cite facts that appear in the sources above or well-established documented technical behavior.
2. NEVER invent statistics, percentages, studies, or quotes.
3. For every confirmed fact, attach its exact `source_url` and `date` from the sources above.
4. Separate confirmed facts, expert interpretations, predictions, and unverified claims.
5. Rate `research_confidence` honestly (0-100). Set `sufficient_for_reel` to false if evidence is too thin.

Return JSON with keys:
- "trend_vs_evergreen": "trend" or "evergreen" or "hybrid"
- "why_people_care": string
- "questions_people_ask": list of 3 real questions
- "missing_information": list of 2-3 gaps in existing coverage
- "confirmed_facts": list of objects {{"claim": str, "source_url": str, "date": str, "evidence": str, "status": "confirmed"}}
- "expert_interpretations": list of strings
- "predictions": list of strings
- "unverified_claims": list of strings (claims to exclude or qualify)
- "research_confidence": integer 0-100
- "sufficient_for_reel": boolean"""
    try:
        parsed = call_llm_json(prompt, system_role="You are the Deep Factual Research & Fact-Checking Agent.")
        dossier.update(parsed)
    except Exception as exc:
        _log_research("deep_fact_llm_err", topic, str(exc))

    _cache_set(cache_key, dossier)
    return dossier


# ---------------------------------------------------------------------------
# PHASE 10: Real Performance Feedback Loop (Authorized IG Metrics)
# ---------------------------------------------------------------------------
def get_performance_feedback() -> dict[str, Any]:
    """Pull authorized Instagram metrics from published reels to guide hooks, topics & retention."""
    from src.config import APPROVED_DIR, IG_ACCESS_TOKEN, IG_USER_ID, PENDING_DIR
    from src.integrations.instagram_api import _get_graph_base, is_instagram_configured

    summary: dict[str, Any] = {
        "ig_connected": is_instagram_configured(),
        "top_hooks": [],
        "top_topics": [],
        "avg_engagement": 0.0,
        "notes": [],
    }
    if not is_instagram_configured():
        summary["notes"].append("Instagram API not configured; using local reel history only.")
        return summary

    try:
        base = _get_graph_base(IG_ACCESS_TOKEN)
        with httpx.Client(timeout=12.0) as client:
            resp = client.get(
                f"{base}/{IG_USER_ID}/media",
                params={
                    "fields": "id,caption,like_count,comments_count,media_type,timestamp",
                    "limit": 15,
                    "access_token": IG_ACCESS_TOKEN,
                },
            )
            media = (resp.json().get("data") or []) if resp.is_success else []
        if media:
            scored = sorted(
                media,
                key=lambda m: (int(m.get("like_count") or 0) + 3 * int(m.get("comments_count") or 0)),
                reverse=True,
            )
            summary["top_hooks"] = [(m.get("caption") or "").splitlines()[0][:80] for m in scored[:3]]
            summary["recent_media_count"] = len(media)
            total_eng = sum(int(m.get("like_count") or 0) + int(m.get("comments_count") or 0) for m in media)
            summary["avg_engagement"] = round(total_eng / max(1, len(media)), 2)
            summary["notes"].append(f"Analyzed {len(media)} published IG posts/reels for hook & engagement feedback.")
    except Exception as exc:
        summary["notes"].append(f"IG metrics fetch limited: {exc}")

    # Cross-check local approved/published files for story formats
    for folder in (APPROVED_DIR, PENDING_DIR):
        for p in sorted(folder.glob("reel_*.json"))[-10:]:
            try:
                d = json.loads(p.read_text(encoding="utf-8"))
                if d.get("published_ig_id"):
                    summary["top_topics"].append(d.get("script", {}).get("title", ""))
            except Exception:
                pass
    summary["top_topics"] = [t for t in summary["top_topics"] if t][:5]
    return summary
