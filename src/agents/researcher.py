"""Agent 1: Live Signal & Trend Researcher (Hacker News + Reddit Tech/AI)."""

from __future__ import annotations

from dataclasses import dataclass, asdict
import json
from typing import Any
import urllib.parse
import xml.etree.ElementTree as ET
import httpx

from src.config import APIFY_TOKEN, APPROVED_DIR, IG_ACCESS_TOKEN, IG_USER_ID, KNOWLEDGE_DIR, OUTPUT_DIR, PENDING_DIR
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


def _fetch_own_ig_performance() -> list[TrendSignal]:
    """Fetch @piyushshri253's own top-performing posts/reels to see what drives views & followers."""
    own: list[TrendSignal] = []
    if not (IG_ACCESS_TOKEN and IG_USER_ID):
        return own
    try:
        with httpx.Client(timeout=8.0) as client:
            r = client.get(
                f"https://graph.facebook.com/v21.0/{IG_USER_ID}/media",
                params={"fields": "caption,like_count,comments_count,media_type,permalink", "limit": 8, "access_token": IG_ACCESS_TOKEN},
            )
            if r.is_success:
                for m in r.json().get("data", []):
                    cap = (m.get("caption") or "").replace("\n", " ").strip()
                    likes = int(m.get("like_count") or 0)
                    comms = int(m.get("comments_count") or 0)
                    if cap:
                        own.append(
                            TrendSignal(
                                source=f"Your IG ({m.get('media_type', 'REEL')})",
                                title=f"{cap[:110]} (Likes:{likes}, Comments:{comms})",
                                url=m.get("permalink", "https://www.instagram.com/piyushshri253/"),
                                score=950 + likes * 20,
                                comments=comms,
                            )
                        )
    except Exception:
        pass
    return own


def _fetch_github_trending_ai() -> list[TrendSignal]:
    """Fetch breakout open-source AI & Web App tools from GitHub."""
    gh: list[TrendSignal] = []
    try:
        with httpx.Client(timeout=6.0, headers={"User-Agent": "SocialMediaAgentForce/1.0"}) as client:
            r = client.get(
                "https://api.github.com/search/repositories?q=ai+agent+webapp+OR+saas+automation&sort=stars&order=desc&per_page=5"
            )
            if r.is_success:
                for repo in r.json().get("items", []):
                    gh.append(
                        TrendSignal(
                            source="GitHub Viral AI",
                            title=f"{repo.get('full_name')}: {(repo.get('description') or '')[:90]}",
                            url=repo.get("html_url", ""),
                            score=min(900, int(repo.get("stargazers_count", 0) // 10)),
                            comments=int(repo.get("forks_count", 0)),
                        )
                    )
    except Exception:
        pass
    return gh


IG_DISCOVERY_QUERIES = [
    "instagram reels ai agents automation workflow",
    "instagram reels saas founder web app startup",
    "instagram reels claude ai cursor coding developer",
    "instagram reels ui ux web design portfolio",
    "instagram reels n8n make automation business",
    "instagram reels ai tools productivity india 2026",
    "trending instagram reels songs audio india 2026",
    "instagram reels freelance web developer client",
    "instagram reels voice ai chatbot whatsapp business",
    "instagram reels nextjs react dashboard saas mvp",
    "site:instagram.com/reel ai automation",
    "site:instagram.com/reel web app saas",
]


def _fetch_apify_instagram_reels() -> list[TrendSignal]:
    """Scrape real top-viewed Instagram Reels, views, likes & trending songs across IG via Apify."""
    if not APIFY_TOKEN:
        return []
    import random as _rand

    hashtags = ["aiagents", "webapp", "saas", "aiautomation", "techreels", "coding", "startupindia", "nocode"]
    tag = _rand.choice(hashtags)
    results: list[TrendSignal] = []
    try:
        with httpx.Client(timeout=35.0) as client:
            resp = client.post(
                f"https://api.apify.com/v2/acts/apify~instagram-hashtag-scraper/run-sync-get-dataset-items?token={APIFY_TOKEN}&timeout=30",
                json={"hashtags": [tag], "resultsType": "reels", "resultsLimit": 6},
            )
            if resp.is_success:
                for item in resp.json():
                    views = int(item.get("videoPlayCount") or item.get("videoViewCount") or 0)
                    likes = int(item.get("likesCount") or 0)
                    comms = int(item.get("commentsCount") or 0)
                    cap = (item.get("caption") or "").replace("\n", " ").strip()
                    music = item.get("musicInfo") or {}
                    song = music.get("song_name") or music.get("artist_name") or ""
                    owner = item.get("ownerUsername") or "creator"
                    if cap:
                        results.append(
                            TrendSignal(
                                source=f"IG Viral #{tag} (@{owner})",
                                title=f"[Views:{views:,} | Song:{song or 'Original'}] {cap[:105]}",
                                url=item.get("url") or f"https://www.instagram.com/{owner}/",
                                score=1500 + (views // 100) + likes,
                                comments=comms,
                            )
                        )
    except Exception:
        pass
    return results


def fetch_instagram_viral_reels(query: str = "web app saas ai automation") -> list[TrendSignal]:
    """Dynamically discover viral IG Reels, rotating creators, trending audio & web signals across Instagram."""
    import random as _rand

    ig_signals: list[TrendSignal] = []
    ig_signals.extend(_fetch_apify_instagram_reels())
    ig_signals.extend(_fetch_own_ig_performance())

    # 1. Rotate across configured competitors + auto-discovered creators (never stuck on 2-3 fixed IDs!)
    comp_file = KNOWLEDGE_DIR / "competitors.txt"
    disc_file = OUTPUT_DIR / "discovered_creators.json"
    handles: list[str] = []
    if comp_file.exists():
        handles.extend(
            line.strip().lstrip("@")
            for line in comp_file.read_text(encoding="utf-8").splitlines()
            if line.strip() and not line.strip().startswith("#")
        )
    if disc_file.exists():
        try:
            handles.extend(json.loads(disc_file.read_text(encoding="utf-8")))
        except Exception:
            pass
    handles = list(dict.fromkeys(h for h in handles if h))
    _rand.shuffle(handles)

    if IG_ACCESS_TOKEN and IG_USER_ID and handles:
        with httpx.Client(timeout=8.0) as client:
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
                                    score=1050 + int(m.get("like_count", 0)),
                                    comments=int(m.get("comments_count", 0)),
                                )
                            )
                except Exception:
                    continue

    # 2. Rotate 3 fresh IG discovery queries every run so trends never repeat
    chosen_queries = _rand.sample(IG_DISCOVERY_QUERIES, min(3, len(IG_DISCOVERY_QUERIES)))
    if query and f"instagram reels {query}" not in chosen_queries:
        chosen_queries.insert(0, f"instagram reels {query}")

    for rss_query in chosen_queries[:4]:
        try:
            q_enc = urllib.parse.quote(rss_query)
            rss_url = f"https://news.google.com/rss/search?q={q_enc}&hl=en-IN&gl=IN&ceid=IN:en"
            with httpx.Client(timeout=6.0, follow_redirects=True) as client:
                resp = client.get(rss_url)
                if resp.is_success:
                    root = ET.fromstring(resp.text)
                    tag = "IG Trending Audio" if "songs audio" in rss_query else "IG Competitor / Trends"
                    for item in root.findall(".//item")[:3]:
                        title = (item.findtext("title") or "").strip()
                        link = (item.findtext("link") or "").strip()
                        if title:
                            ig_signals.append(
                                TrendSignal(
                                    source=tag,
                                    title=title[:140],
                                    url=link,
                                    score=1100 if tag == "IG Trending Audio" else 1200,
                                    comments=80,
                                )
                            )
        except Exception:
            pass

    return ig_signals


def fetch_live_signals() -> list[TrendSignal]:
    """Collect & rank IG performance, IG competitors, Trending Audio, GitHub AI, HN, Dev.to in parallel."""
    from concurrent.futures import ThreadPoolExecutor

    with ThreadPoolExecutor(max_workers=6) as pool:
        f_ig = pool.submit(fetch_instagram_viral_reels)
        f_gh = pool.submit(_fetch_github_trending_ai)
        f_hn = pool.submit(_fetch_hacker_news, 20)
        f_dev = pool.submit(_fetch_devto, 8)
        f_r1 = pool.submit(_fetch_reddit, "SaaS", 5)
        ig_signals = f_ig.result(timeout=12)
        other_signals = []
        for fut in (f_gh, f_hn, f_dev, f_r1):
            try:
                other_signals.extend(fut.result(timeout=8))
            except Exception:
                pass

    # Prioritize external IG competitors, trending audio & GitHub/Tech signals (exclude own old posts so topics stay fresh)
    all_signals = [s for s in (ig_signals + other_signals) if not s.source.startswith("Your IG")]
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
    avoid_topics: list[str] | None = None,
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
    recent_titles = _get_recent_reel_titles(limit=12) + list(avoid_topics or [])
    from src.config import STATE_FILE
    idx_seed = 0
    if STATE_FILE.exists():
        try:
            idx_seed = int(json.loads(STATE_FILE.read_text(encoding="utf-8")).get("next_id", 1))
        except Exception:
            pass
    suggested_niche = NICHE_ANGLES[(idx_seed + len(avoid_topics or [])) % len(NICHE_ANGLES)]
    ref_file = KNOWLEDGE_DIR / "reference_reels.json"
    ref_pattern = ""
    if ref_file.exists():
        try:
            refs = json.loads(ref_file.read_text(encoding="utf-8"))
            if refs:
                chosen_ref = refs[idx_seed % len(refs)]
                ref_pattern = f"MODEL THIS EXACT VIRAL IG PATTERN: Creator {chosen_ref['creator']} | Style: {chosen_ref['style']} | Winning Hook Pattern: \"{chosen_ref['hook']}\" | Why Viral: {chosen_ref['why_viral']}"
        except Exception:
            pass

    deep_block = f"\nDEEP RESEARCH REPORT:\n{deep_report[:1400]}\n" if deep_report else ""
    prompt = f"""{ctx}

{ref_pattern}

LIVE INSTAGRAM COMPETITOR, GITHUB AI & TECH SIGNALS:
{signal_lines}
{deep_block}
ALREADY MADE REELS (DO NOT REPEAT):
{recent_titles}

STRICT RULES:
1. Model your Reel topic directly on the **VIRAL IG PATTERN** above ({ref_pattern[:120]}) + a REAL live signal from LIVE SIGNALS (especially GitHub Viral AI / IG Trends / HN).
2. **BANNED CLICHÉ WORDS:** Do NOT write topics about "Excel", "Google Forms", or "WhatsApp chaos" — Piyush wants REAL Instagram AI/Web-App viral reels like @thevibefounder.bharat, @vanshh_ai, @nodzconnected.ai, @theblur.io!
3. Give 4 concrete visual `broll_keywords` so the video editor pulls matching footage for every scene.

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

Prepare a crisp, actionable Cross-Platform Deep Research Report in Hinglish covering:
1. **@piyushshri253 Profile & Follower-Growth Pattern** (from Your IG signals above — what worked & what to replicate)
2. **Top 3 Viral Content Ideas** (combining IG Competitors + GitHub Viral AI + Reference Reels, zero repeat!)
3. **Trending Instagram Song / Audio Vibe Recommendation** (exact beat/mood from IG Trending Audio signals for Reels background energy)
4. **Target Business Niches & Recommended Hook + CTA**"""
    return call_llm(prompt, system_role="You are the Deep Researcher Agent.")
