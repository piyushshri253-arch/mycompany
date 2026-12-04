"""Agent 1: Live Signal & Trend Researcher (Hacker News + Reddit Tech/AI)."""

from __future__ import annotations

from dataclasses import dataclass, asdict
import json
from typing import Any
import urllib.parse
import xml.etree.ElementTree as ET
import httpx

from src.config import APPROVED_DIR, IG_ACCESS_TOKEN, IG_USER_ID, KNOWLEDGE_DIR, PENDING_DIR
from src.knowledge_loader import format_knowledge_context, load_knowledge_base
from src.llm import call_llm, call_llm_json, is_demo_mode

NICHE_ANGLES = [
    "AI WhatsApp Auto-Reply & Lead Qualification Web App for D2C/Local Brands",
    "Custom Clinic / Dental Appointment & Patient Reminder SaaS Portal",
    "Real Estate Site-Visit & Auto-Followup CRM Web App",
    "24/7 AI Voice Receptionist + Booking Dashboard for Service Businesses",
    "Automated GST Invoicing & Payment Tracking Web App (Zero Manual Billing)",
    "Custom E-Commerce Storefront with 0% Platform Commission vs High-Fee Apps",
    "Coaching & EdTech Student Portal with Automated Homework & Fee Reminders",
    "Founder Live Revenue, Ad-Spend & Lead Attribution SaaS Dashboard",
]


def _get_recent_reel_titles(limit: int = 8) -> list[str]:
    """Return recent reel titles so Researcher NEVER repeats the same topic in a loop."""
    titles: list[str] = []
    files = sorted(list(PENDING_DIR.glob("reel_*.json")) + list(APPROVED_DIR.glob("reel_*.json")))
    for p in files[-limit:]:
        try:
            d = json.loads(p.read_text(encoding="utf-8"))
            t = d.get("script", {}).get("title") or d.get("research", {}).get("selected_topic")
            if t:
                titles.append(t)
        except Exception:
            pass
    return titles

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

    # 2. India-localized Google News RSS for viral Instagram Reels & SaaS/AI competitor content
    for rss_query in (f"instagram reels {query}", "site:instagram.com/reel web app business automation", "instagram reels saas founder india"):
        try:
            q_enc = urllib.parse.quote(rss_query)
            rss_url = f"https://news.google.com/rss/search?q={q_enc}&hl=en-IN&gl=IN&ceid=IN:en"
            with httpx.Client(timeout=8.0, follow_redirects=True) as client:
                resp = client.get(rss_url)
                if resp.is_success:
                    root = ET.fromstring(resp.text)
                    for item in root.findall(".//item")[:4]:
                        title = (item.findtext("title") or "").strip()
                        link = (item.findtext("link") or "").strip()
                        if title:
                            ig_signals.append(
                                TrendSignal(
                                    source="IG Competitor / Trends",
                                    title=title[:140],
                                    url=link,
                                    score=1200,
                                    comments=90,
                                )
                            )
        except Exception:
            pass

    return ig_signals


def fetch_live_signals() -> list[TrendSignal]:
    """Collect and rank live Instagram competitor reels + Tech/AI/WebDev signals in parallel (~3s)."""
    from concurrent.futures import ThreadPoolExecutor

    with ThreadPoolExecutor(max_workers=6) as pool:
        f_ig = pool.submit(fetch_instagram_viral_reels)
        f_hn = pool.submit(_fetch_hacker_news, 20)
        f_dev = pool.submit(_fetch_devto, 8)
        f_r1 = pool.submit(_fetch_reddit, "SaaS", 5)
        ig_signals = f_ig.result(timeout=10)
        other_signals = []
        for fut in (f_hn, f_dev, f_r1):
            try:
                other_signals.extend(fut.result(timeout=8))
            except Exception:
                pass

    all_signals = ig_signals + other_signals
    if not all_signals:
        all_signals.append(
            TrendSignal(
                source="FallbackSignal",
                title="Custom Web App vs Excel for growing Indian businesses",
                url="https://www.instagram.com/",
                score=100,
                comments=25,
            )
        )

    # Prioritize Instagram competitor signals first, then sort by engagement score
    all_signals.sort(
        key=lambda s: (1 if s.source.startswith("IG") else 0, s.score + s.comments * 2),
        reverse=True,
    )
    return all_signals[:12]


def run_researcher(
    signals: list[TrendSignal],
    knowledge: dict[str, str],
    topic_override: str | None = None,
    deep_report: str | None = None,
) -> dict[str, Any]:
    """Select the best trending topic from IG competitors & live signals for an Instagram Reel."""
    if topic_override:
        return {
            "selected_topic": topic_override,
            "source": "User Topic",
            "source_url": "",
            "why_viral": "User-requested custom topic tailored for Web App & AI Automation audience.",
            "competitor_insight": "Top agency reels show concrete Before/After dashboards with strong Hindi/Hinglish hooks.",
            "broll_keywords": [
                "business owner working laptop office",
                "modern web dashboard analytics screen",
                "startup team meeting office",
                "entrepreneur smartphone notification",
            ],
            "key_facts": [topic_override],
        }

    top_signal = signals[0]
    if is_demo_mode():
        return {
            "selected_topic": top_signal.title,
            "source": top_signal.source,
            "source_url": top_signal.url,
            "why_viral": f"High engagement on {top_signal.source} ({top_signal.score} upvotes, {top_signal.comments} comments).",
            "competitor_insight": f"Adapted from competitor signal on {top_signal.source}.",
            "broll_keywords": [
                "business owner working laptop office",
                "modern web dashboard analytics screen",
                "startup team meeting office",
                "entrepreneur smartphone notification",
            ],
            "key_facts": [
                f"Trending on {top_signal.source}: {top_signal.title}",
                f"Engagement: {top_signal.score} score / {top_signal.comments} comments",
            ],
        }

    ctx = format_knowledge_context(knowledge, ["audience", "brand-voice", "rivals", "offers"])
    signal_lines = "\n".join(
        f"- [{s.source}] {s.title} (score={s.score}, comments={s.comments}, url={s.url})"
        for s in signals[:10]
    )
    recent_titles = _get_recent_reel_titles()
    suggested_niche = NICHE_ANGLES[len(recent_titles) % len(NICHE_ANGLES)]
    deep_block = f"\nDEEP RESEARCH REPORT (MUST USE THIS FOR TOPIC, HOOK & PAIN POINTS):\n{deep_report[:1800]}\n" if deep_report else ""
    prompt = f"""{ctx}

LIVE INSTAGRAM COMPETITOR & AI SIGNALS:
{signal_lines}
{deep_block}
ALREADY MADE REELS (STRICTLY DO NOT REPEAT THESE TOPICS OR 'EXCEL VS WEB APP' AGAIN):
{recent_titles}

FRESH NICHE / AI ANGLE FOR THIS RUN:
"{suggested_niche}"

IMPORTANT RULE: Piyush (@piyushshri253) builds **Custom Web Apps, AI Agents, and SaaS Automation**.
Pick a **100% FRESH, SPECIFIC** viral Reel/Graphic topic blending the live AI/Instagram trends above with the Fresh Niche ("{suggested_niche}").
Do NOT write another generic "Excel vs Web App" script! Make it specific to today's AI trend + niche.

Return JSON with keys:
- "selected_topic": string (business-outcome focused viral Reel topic)
- "source": string
- "source_url": string
- "why_viral": string (1-2 sentences)
- "competitor_insight": string (what IG competitors do on this topic and how Piyush beats them)
- "broll_keywords": list of 4 short 3-4 word visual B-roll search queries matching each part of the topic (e.g. ["stressed founder laptop", "dark saas analytics screen", "team collaboration office", "happy client phone"])
- "key_facts": list of 3 short practical facts"""
    return call_llm_json(prompt, system_role="You are the Viral Instagram Competitor & Trend Researcher Agent.")


def run_deep_research(
    query: str = "Web App Development & AI Automation for Businesses",
    signals: list[TrendSignal] | None = None,
) -> str:
    """Deep Researcher Agent: synthesizes Instagram competitor reels + HN, Reddit, Dev.to."""
    signals = signals if signals is not None else fetch_live_signals()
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

    ref_file = KNOWLEDGE_DIR / "reference_reels.json"
    ref_lines = ""
    if ref_file.exists():
        refs = json.loads(ref_file.read_text(encoding="utf-8"))
        ref_lines = "\n".join(
            f"- {r['creator']} ({r['url']}): {r['style']} | Hook: \"{r['hook']}\" | Why viral: {r['why_viral']}"
            for r in refs
        )

    prompt = f"""{ctx}

VERIFIED VIRAL INSTAGRAM REFERENCE REELS:
{ref_lines}

LIVE MULTI-SOURCE SIGNALS (IG/Web Trends, HackerNews, Reddit, Dev.to):
{signal_lines}

DEEP RESEARCH QUERY: "{query}"

Prepare a crisp, actionable Deep Research Report in Hinglish covering:
1. **Top 3 Viral Content Ideas** (cite matching Reference Reel URLs from above as visual/format inspiration!)
2. **Competitor Gap** (what other agencies miss that Piyush can win on)
3. **Target Business Niches to Pitch This Week** (e.g. Clinics, Real Estate, D2C)
4. **Recommended Hook, Style & CTA**"""
    return call_llm(prompt, system_role="You are the Deep Researcher Agent.")
