"""Agent 1: Live Signal & Trend Researcher (Hacker News + Reddit Tech/AI)."""

from __future__ import annotations

from dataclasses import dataclass, asdict
from typing import Any
import httpx

from src.knowledge_loader import format_knowledge_context, load_knowledge_base
from src.llm import call_llm, call_llm_json, is_demo_mode

AI_KEYWORDS = (
    "ai", "llm", "agent", "agents", "gpt", "claude", "gemini", "model",
    "open-source", "python", "code", "coding", "dev", "mcp", "rag",
    "local", "llama", "deepseek", "qwen", "automation", "workflow",
)


@dataclass
class TrendSignal:
    """A live trending Tech/AI topic fetched from public feeds."""
    source: str
    title: str
    url: str
    score: int
    comments: int

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _fetch_hacker_news(limit: int = 25) -> list[TrendSignal]:
    """Fetch top Hacker News stories via Algolia API and filter for Tech/AI relevance."""
    signals: list[TrendSignal] = []
    try:
        with httpx.Client(timeout=8.0) as client:
            resp = client.get(
                f"https://hn.algolia.com/api/v1/search?tags=front_page&hitsPerPage={limit}"
            )
            resp.raise_for_status()
            for item in resp.json().get("hits", []):
                title = item.get("title") or ""
                if not title:
                    continue
                if any(kw in title.lower() for kw in AI_KEYWORDS):
                    oid = item.get("objectID", "")
                    signals.append(
                        TrendSignal(
                            source="HackerNews",
                            title=title,
                            url=item.get("url") or f"https://news.ycombinator.com/item?id={oid}",
                            score=int(item.get("points") or 0),
                            comments=int(item.get("num_comments") or 0),
                        )
                    )
    except Exception:
        pass
    return signals


def _fetch_reddit(subreddit: str, limit: int = 10) -> list[TrendSignal]:
    """Fetch hot posts from a Tech/AI subreddit via public JSON."""
    signals: list[TrendSignal] = []
    headers = {"User-Agent": "SocialMediaAgentForce/1.0"}
    try:
        with httpx.Client(timeout=8.0, headers=headers) as client:
            resp = client.get(f"https://www.reddit.com/r/{subreddit}/hot.json?limit={limit}")
            resp.raise_for_status()
            posts = resp.json().get("data", {}).get("children", [])
            for post in posts:
                data = post.get("data", {})
                if data.get("stickied"):
                    continue
                signals.append(
                    TrendSignal(
                        source=f"r/{subreddit}",
                        title=data.get("title", ""),
                        url=f"https://www.reddit.com{data.get('permalink', '')}",
                        score=int(data.get("score", 0)),
                        comments=int(data.get("num_comments", 0)),
                    )
                )
    except Exception:
        pass
    return signals


def _fetch_devto(limit: int = 8) -> list[TrendSignal]:
    """Fetch top trending Web Dev / AI articles from Dev.to public API."""
    signals: list[TrendSignal] = []
    try:
        with httpx.Client(timeout=8.0) as client:
            resp = client.get(f"https://dev.to/api/articles?top=1&per_page={limit}")
            resp.raise_for_status()
            for item in resp.json():
                signals.append(
                    TrendSignal(
                        source="Dev.to",
                        title=item.get("title", ""),
                        url=item.get("url", ""),
                        score=int(item.get("public_reactions_count", 0)),
                        comments=int(item.get("comments_count", 0)),
                    )
                )
    except Exception:
        pass
    return signals


def fetch_live_signals() -> list[TrendSignal]:
    """Collect and rank live Tech/AI/WebDev signals across HN, Reddit, and Dev.to."""
    all_signals: list[TrendSignal] = []
    all_signals.extend(_fetch_hacker_news(limit=25))
    all_signals.extend(_fetch_devto(limit=8))
    for sub in ("LocalLLaMA", "artificial", "SaaS"):
        all_signals.extend(_fetch_reddit(sub, limit=6))

    if not all_signals:
        all_signals.append(
            TrendSignal(
                source="FallbackSignal",
                title="Open-source multi-agent workflows for developer automation",
                url="https://news.ycombinator.com/",
                score=100,
                comments=25,
            )
        )

    all_signals.sort(key=lambda s: s.score + s.comments * 2, reverse=True)
    return all_signals[:10]


def run_researcher(
    signals: list[TrendSignal],
    knowledge: dict[str, str],
    topic_override: str | None = None,
) -> dict[str, Any]:
    """Select the best trending topic for an Instagram Reel."""
    if topic_override:
        return {
            "selected_topic": topic_override,
            "source": "User Topic",
            "source_url": "",
            "why_viral": "User-requested custom topic tailored for Tech/AI audience.",
            "key_facts": [topic_override],
        }

    top_signal = signals[0]
    if is_demo_mode():
        return {
            "selected_topic": top_signal.title,
            "source": top_signal.source,
            "source_url": top_signal.url,
            "why_viral": f"High engagement on {top_signal.source} ({top_signal.score} upvotes, {top_signal.comments} comments).",
            "key_facts": [
                f"Trending on {top_signal.source}: {top_signal.title}",
                f"Engagement: {top_signal.score} score / {top_signal.comments} comments",
            ],
        }

    ctx = format_knowledge_context(knowledge, ["audience", "brand-voice"])
    signal_lines = "\n".join(
        f"- [{s.source}] {s.title} (score={s.score}, comments={s.comments}, url={s.url})"
        for s in signals[:8]
    )
    prompt = f"""{ctx}

LIVE TECH/AI SIGNALS:
{signal_lines}

Pick the SINGLE best topic for a 35-second Hinglish Instagram Reel for Indian developers & AI builders.
Return JSON with keys:
- "selected_topic": string
- "source": string
- "source_url": string
- "why_viral": string (1-2 sentences)
- "key_facts": list of 3 short verified facts from the signal title/context"""
    return call_llm_json(prompt, system_role="You are the Trend Researcher Agent.")


def run_deep_research(query: str = "Web App Development & AI Automation for Businesses") -> str:
    """Deep Researcher Agent: synthesizes live HN, Reddit, Dev.to + audience & rival insights."""
    signals = fetch_live_signals()
    if is_demo_mode():
        top = "\n".join(f"- [{s.source}] {s.title}" for s in signals[:5])
        return (
            f"Deep Research Report ({query}):\n\n"
            f"1. Live Market Signals:\n{top}\n\n"
            "2. Client Pain Points: Businesses still waste hours on Excel & manual WhatsApp tracking.\n"
            "3. Best Reel Angles: Show 30s Before/After Custom Web App dashboards + Comment 'WEB' CTA."
        )

    knowledge = load_knowledge_base()
    ctx = format_knowledge_context(knowledge, ["agency-profile", "audience", "rivals", "offers"])
    signal_lines = "\n".join(f"- [{s.source}] {s.title} (score={s.score})" for s in signals[:10])
    prompt = f"""{ctx}

LIVE MULTI-SOURCE SIGNALS (HackerNews, Reddit, Dev.to):
{signal_lines}

DEEP RESEARCH QUERY: "{query}"

Prepare a crisp, actionable Deep Research Report in Hinglish covering:
1. **Top 3 Viral Content Ideas** (combining live trends + Web App client demand)
2. **Competitor Gap** (what other agencies miss that Piyush can win on)
3. **Target Business Niches to Pitch This Week** (e.g. Clinics, Real Estate, D2C)
4. **Recommended Hook & CTA**"""
    return call_llm(prompt, system_role="You are the Deep Researcher Agent.")
