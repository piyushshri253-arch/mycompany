"""Agent 1: Live Signal & Trend Researcher (Hacker News + Reddit Tech/AI)."""

from __future__ import annotations

from dataclasses import dataclass, asdict
from typing import Any
import urllib.parse
import xml.etree.ElementTree as ET
import httpx

from src.config import IG_ACCESS_TOKEN, IG_USER_ID, KNOWLEDGE_DIR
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


def fetch_instagram_viral_reels(query: str = "web app saas ai automation") -> list[TrendSignal]:
    """Scan competitor IG accounts (business_discovery) & public IG viral reels."""
    ig_signals: list[TrendSignal] = []

    # 1. Try Instagram Graph API business_discovery for configured competitors
    comp_file = KNOWLEDGE_DIR / "competitors.txt"
    handles: list[str] = []
    if comp_file.exists():
        handles = [
            line.strip().lstrip("@")
            for line in comp_file.read_text(encoding="utf-8").splitlines()
            if line.strip() and not line.strip().startswith("#")
        ]

    if IG_ACCESS_TOKEN and IG_USER_ID and handles:
        with httpx.Client(timeout=10.0) as client:
            for handle in handles[:5]:
                try:
                    resp = client.get(
                        f"https://graph.facebook.com/v21.0/{IG_USER_ID}",
                        params={
                            "fields": f"business_discovery.username({handle}){{username,followers_count,media.limit(3){{caption,like_count,comments_count,permalink,media_type}}}}",
                            "access_token": IG_ACCESS_TOKEN,
                        },
                    )
                    if not resp.is_success:
                        continue
                    bd = resp.json().get("business_discovery", {})
                    for m in bd.get("media", {}).get("data", []):
                        cap = (m.get("caption") or "").replace("\n", " ").strip()
                        if cap:
                            ig_signals.append(
                                TrendSignal(
                                    source=f"IG @{handle}",
                                    title=cap[:140],
                                    url=m.get("permalink", f"https://www.instagram.com/{handle}/"),
                                    score=int(m.get("like_count", 0)),
                                    comments=int(m.get("comments_count", 0)),
                                )
                            )
                except Exception:
                    continue

    # 2. India-localized Google News RSS for viral Instagram Reels & SaaS/AI trends
    try:
        q_enc = urllib.parse.quote(f"instagram reels {query}")
        rss_url = f"https://news.google.com/rss/search?q={q_enc}&hl=en-IN&gl=IN&ceid=IN:en"
        with httpx.Client(timeout=8.0, follow_redirects=True) as client:
            resp = client.get(rss_url)
            if resp.is_success:
                root = ET.fromstring(resp.text)
                for item in root.findall(".//item")[:6]:
                    title = (item.findtext("title") or "").strip()
                    link = (item.findtext("link") or "").strip()
                    if title:
                        ig_signals.append(
                            TrendSignal(
                                source="IG/Web Trends (IN)",
                                title=title[:140],
                                url=link,
                                score=400,
                                comments=40,
                            )
                        )
    except Exception:
        pass

    return ig_signals


def fetch_live_signals() -> list[TrendSignal]:
    """Collect and rank live Tech/AI/WebDev + Instagram signals."""
    all_signals: list[TrendSignal] = []
    all_signals.extend(fetch_instagram_viral_reels())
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

    ctx = format_knowledge_context(knowledge, ["audience", "brand-voice", "rivals", "offers"])
    signal_lines = "\n".join(
        f"- [{s.source}] {s.title} (score={s.score}, comments={s.comments}, url={s.url})"
        for s in signals[:8]
    )
    prompt = f"""{ctx}

LIVE TECH/AI SIGNALS:
{signal_lines}

IMPORTANT RULE: Piyush (@piyushshri253) wants **CLIENTS for Custom Web Apps, SaaS MVPs, and Business Automation**.
Do NOT pick dry low-level coding news (like compilers or type checkers). Instead, pick or adapt the best signal into a **high-converting viral Instagram Reel topic** that Indian business owners, clinic/gym/real-estate founders, or startup founders will watch and comment `WEB` on (e.g., "AI Agent CRM vs Excel", "Before/After Custom Client Portal", "How a Custom Web App Saves 3 Hours Daily").

Return JSON with keys:
- "selected_topic": string (business-outcome focused viral Reel topic)
- "source": string
- "source_url": string
- "why_viral": string (1-2 sentences)
- "key_facts": list of 3 short practical facts"""
    return call_llm_json(prompt, system_role="You are the Viral Instagram Agency Researcher Agent.")


def run_deep_research(query: str = "Web App Development & AI Automation for Businesses") -> str:
    """Deep Researcher Agent: synthesizes Instagram competitor reels + HN, Reddit, Dev.to."""
    ig_signals = fetch_instagram_viral_reels(query)
    signals = ig_signals + [s for s in fetch_live_signals() if not s.source.startswith("IG")]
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
