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
    "Why Build SaaS in 2027: ₹50K/mo India vs $1,500/mo International Recurring Profit",
    "Free AI & API Stack (Gemini Free + Groq + Supabase + Vercel = ₹0 Server Cost SaaS)",
    "Stop Paying ₹25,000/mo for Paid APIs & Tools — Build Your Own Free AI Automation",
    "AI Automation Benefits: 24/7 WhatsApp Lead + Booking + Billing Without Hiring Staff",
    "How Indian Freelancers Convert 1 Local App into a $1,000/mo Global Micro-SaaS",
    "Gym & Fitness Studio WhatsApp Renewal + UPI Link Automation (Stop ₹40,000/mo Drop-offs)",
    "Cloud Kitchen / Restaurant 0% Commission WhatsApp QR Ordering vs 30% App Cut",
    "Medical Store Stock Expiry Alert + Udhaar Khata WhatsApp Reminder SaaS",
    "2027 UPI Transaction Alert Policy + Auto GST Bill & Fraud-Proof Shopkeeper SaaS",
    "Slot-Lock Booking SaaS (Redis + WhatsApp) for Turfs, Salons & Clinics (₹60,000/mo)",
    "AI WhatsApp Auto-Reply & Lead Qualification Web App for D2C & Global Brands",
    "Custom Clinic / Dental Appointment & No-Show Killer Reminder SaaS ($500/mo US/UK)",
    "Coaching & EdTech Student Portal with Automated Homework & Fee Reminders",
    "Automated GST Invoicing & Payment Tracking Web App (Zero Manual Accounting)",
    "Real Estate Site-Visit & Auto-Followup CRM SaaS (Zero Missed Leads)",
    "AI Resume, Invoice & Client Onboarding Automation Portal Built in 1 Weekend",
]


def _get_recent_reel_titles(limit: int = 8) -> list[str]:
    """Return recent reel titles from local disk + live Instagram captions so Render restarts NEVER repeat topics."""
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
    if IG_USER_ID and IG_ACCESS_TOKEN:
        try:
            from src.integrations.instagram_api import _get_graph_base

            base = _get_graph_base(IG_ACCESS_TOKEN)
            r = httpx.get(
                f"{base}/{IG_USER_ID}/media",
                params={"fields": "caption", "limit": 10, "access_token": IG_ACCESS_TOKEN},
                timeout=6.0,
            )
            if r.is_success:
                for m in r.json().get("data", []):
                    cap = (m.get("caption") or "").strip().splitlines()[0][:80]
                    if cap:
                        titles.append(cap)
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
        base = "https://graph.instagram.com/v21.0" if IG_ACCESS_TOKEN.startswith("IG") else "https://graph.facebook.com/v21.0"
        with httpx.Client(timeout=8.0) as client:
            r = client.get(
                f"{base}/{IG_USER_ID}/media",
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


def diagnose_ig_growth() -> dict[str, Any]:
    """Audit @piyushshri253's real Instagram profile & post history to explain low views/followers."""
    if not (IG_ACCESS_TOKEN and IG_USER_ID):
        return {
            "ok": False,
            "summary": "Instagram Graph API credentials missing — cannot audit @piyushshri253.",
            "reasons": [],
            "fixes": [],
        }

    from datetime import datetime as _dt

    base = "https://graph.instagram.com/v21.0" if IG_ACCESS_TOKEN.startswith("IG") else "https://graph.facebook.com/v21.0"
    reasons: list[str] = []
    fixes: list[str] = []
    profile: dict[str, Any] = {}
    media_items: list[dict[str, Any]] = []
    insights_available = False

    try:
        with httpx.Client(timeout=10.0) as client:
            pr = client.get(
                f"{base}/{IG_USER_ID}",
                params={
                    "fields": "username,name,followers_count,follows_count,media_count,biography,website",
                    "access_token": IG_ACCESS_TOKEN,
                },
            )
            if pr.is_success:
                profile = pr.json()

            mr = client.get(
                f"{base}/{IG_USER_ID}/media",
                params={
                    "fields": "id,caption,like_count,comments_count,media_type,media_product_type,timestamp,permalink",
                    "limit": 15,
                    "access_token": IG_ACCESS_TOKEN,
                },
            )
            if mr.is_success:
                media_items = mr.json().get("data", [])

            # Probe insights permission on latest post (optional)
            if media_items:
                ir = client.get(
                    f"{base}/{media_items[0]['id']}/insights",
                    params={"metric": "reach,saved,shares", "access_token": IG_ACCESS_TOKEN},
                )
                insights_available = ir.is_success
    except Exception as exc:
        return {"ok": False, "summary": f"Audit error: {exc}", "reasons": [], "fixes": []}

    username = profile.get("username", "piyushshri253")
    disp_name = (profile.get("name") or "").strip()
    followers = int(profile.get("followers_count") or 0)
    following = int(profile.get("follows_count") or 0)
    media_count = int(profile.get("media_count") or len(media_items))

    # 1. Profile Trust & Identity Check
    if disp_name.lower() in ("", "tester", "test", "user", "admin"):
        reasons.append(f"Profile Display Name is '{disp_name or 'empty'}' — looks like a test/bot account, so visitors don't trust or follow.")
        fixes.append("Change Instagram Display Name from 'tester' to 'Piyush | AI & Web Apps' and add a clear portfolio/WhatsApp link.")

    if following == 0:
        reasons.append(f"Following count is 0 (Followers: {followers}) — zero outbound engagement signals make IG treat the account as cold/automated.")
        fixes.append("Follow & genuinely comment on 15-20 target creators/founders daily in AI, SaaS & Indian startup niches.")

    # 2. Burst-Posting / Spam Trigger Check (posts within < 60 mins)
    timestamps: list[_dt] = []
    for m in media_items:
        ts_raw = m.get("timestamp")
        if ts_raw:
            try:
                timestamps.append(_dt.fromisoformat(ts_raw.replace("Z", "+00:00")))
            except Exception:
                pass
    timestamps.sort()
    burst_pairs = 0
    min_gap_sec: int | None = None
    for i in range(1, len(timestamps)):
        gap = int((timestamps[i] - timestamps[i - 1]).total_seconds())
        if min_gap_sec is None or gap < min_gap_sec:
            min_gap_sec = gap
        if gap < 3600:
            burst_pairs += 1
    if burst_pairs >= 2:
        gap_note = f"{min_gap_sec}s" if min_gap_sec is not None and min_gap_sec < 120 else f"{(min_gap_sec or 0) // 60}m"
        reasons.append(
            f"Burst-posting detected: {burst_pairs} back-to-back posts within <1 hour (tightest gap: {gap_note}). "
            "Instagram's spam filter throttles Explore/Reels reach when multiple posts drop in minutes."
        )
        fixes.append("Strictly space posts 5-8 hours apart (max 2 posts/day: e.g. 12:30 PM & 8:00 PM IST).")

    # 3. Topic & Hook Repetition Check
    cliche_hits = 0
    total_likes = 0
    total_comments = 0
    reels_count = 0
    for m in media_items:
        cap = (m.get("caption") or "").lower()
        if any(k in cap for k in ("excel", "whatsapp", "static website", "generic template", "cousin")):
            cliche_hits += 1
        total_likes += int(m.get("like_count") or 0)
        total_comments += int(m.get("comments_count") or 0)
        if (m.get("media_product_type") or m.get("media_type")) == "REELS":
            reels_count += 1

    if media_items and cliche_hits >= max(3, len(media_items) // 2):
        reasons.append(
            f"Low topic diversity: {cliche_hits}/{len(media_items)} posts repeat the exact same 'Excel / WhatsApp / Static website' pitch. "
            "Viewers & IG's topic classifier see repetitive content and skip within 1-2 seconds."
        )
        fixes.append("Rotate diverse hooks: AI agent demos, SaaS tear-downs, live automation builds, founder case studies & trending tech news.")

    # 4. Engagement & Insights Status
    avg_likes = round(total_likes / len(media_items), 2) if media_items else 0.0
    if media_items and total_comments == 0:
        reasons.append(f"Zero comments across all {len(media_items)} recent posts (total likes: {total_likes}, avg: {avg_likes}/post) — no save/share/comment triggers.")
        fixes.append("End every Reel with a specific save/comment trigger (e.g. checklist/prompt/template keyword) + pinned controversy/question comment.")

    summary_lines = [
        f"@{username} Live Audit -> Name: '{disp_name}' | Followers: {followers} | Following: {following} | Posts: {media_count} (Reels: {reels_count}/{len(media_items)})",
        f"Engagement -> Total Likes: {total_likes} | Total Comments: {total_comments} | Per-Post Reach/Views Insights API: {'Available' if insights_available else 'Blocked (token lacks instagram_manage_insights permission)'}",
    ]
    if reasons:
        summary_lines.append("Root Causes for Low Views & Followers:\n" + "\n".join(f"- {r}" for r in reasons))
    if fixes:
        summary_lines.append("Required Fixes:\n" + "\n".join(f"- {f}" for f in fixes))

    return {
        "ok": True,
        "username": username,
        "display_name": disp_name,
        "followers": followers,
        "following": following,
        "media_count": media_count,
        "total_likes": total_likes,
        "total_comments": total_comments,
        "burst_pairs": burst_pairs,
        "cliche_hits": cliche_hits,
        "insights_available": insights_available,
        "reasons": reasons,
        "fixes": fixes,
        "summary": "\n".join(summary_lines),
    }


def _summarize_github_repo(client: httpx.Client, username: str, repo: dict[str, Any]) -> str:
    """Extract real features, stack, or live URL from a repo's README/files so Reels show actual project details."""
    name = repo.get("name") or ""
    desc = (repo.get("description") or "").strip()
    homepage = (repo.get("homepage") or "").strip()
    parts: list[str] = []
    if desc:
        parts.append(desc)
    try:
        r_readme = client.get(
            f"https://api.github.com/repos/{username}/{name}/readme",
            headers={"Accept": "application/vnd.github.raw+json"},
            timeout=3.5,
        )
        if r_readme.is_success and r_readme.text:
            clean_lines = [
                ln.strip("#*`>- ").strip()
                for ln in r_readme.text.splitlines()
                if ln.strip() and not ln.strip().startswith(("![", "[![", "<img", "```"))
            ]
            snippet = " ".join(clean_lines[:3])[:140].strip()
            if snippet and snippet.lower() not in desc.lower():
                parts.append(snippet)
    except Exception:
        pass
    if not parts:
        try:
            r_tree = client.get(f"https://api.github.com/repos/{username}/{name}/contents", timeout=3.5)
            if r_tree.is_success and isinstance(r_tree.json(), list):
                files = [f.get("name", "") for f in r_tree.json()[:8] if isinstance(f, dict) and f.get("name")]
                if files:
                    parts.append(f"Files: {', '.join(files[:5])}")
        except Exception:
            pass
    if homepage:
        parts.append(f"Live: {homepage}")
    return " | ".join(parts)[:200] or "Full-Stack Project Architecture & Features"


def _fetch_own_github_projects(username: str = "piyushshri253-arch") -> list[TrendSignal]:
    """Fetch Piyush's own public GitHub projects so Reels/YouTube showcase real builds + teach how to build them."""
    own: list[TrendSignal] = []
    try:
        with httpx.Client(timeout=6.0, headers={"User-Agent": "SocialMediaAgentForce/1.0"}) as client:
            r = client.get(f"https://api.github.com/users/{username}/repos?sort=updated&per_page=10")
            if r.is_success:
                for idx, repo in enumerate(r.json()):
                    name = repo.get("name") or ""
                    lang = repo.get("language") or "Web/AI"
                    if not name:
                        continue
                    # Deep-inspect top 5 most recently updated repos to keep latency low
                    if idx < 5:
                        summary = _summarize_github_repo(client, username, repo)
                    else:
                        summary = (repo.get("description") or "").strip() or "Full-Stack Project Architecture & Features"
                    own.append(
                        TrendSignal(
                            source=f"My GitHub Build ({lang})",
                            title=f"How I Built '{name}' ({lang}) — {summary}",
                            url=repo.get("html_url", f"https://github.com/{username}/{name}"),
                            score=980,
                            comments=int(repo.get("forks_count", 0)) + 15,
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
    "instagram reels python react javascript tutorial coding",
    "instagram reels how to build ai agent project step by step",
    "instagram reels nodejs nextjs roadmap web development",
    "instagram reels new ai tools market update developer 2026",
    "instagram reels chatgpt claude prompt hack interview coding",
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
    "instagram reels build in public indie hacker revenue",
    "instagram reels tech news viral breakdown",
    "site:instagram.com/reel python javascript react",
    "site:instagram.com/reel ai automation",
    "site:instagram.com/reel ai tools coding",
]


def _save_discovered_creators(new_handles: list[str]) -> None:
    """Persist newly discovered Instagram creator handles to output/discovered_creators.json."""
    clean = [h.strip().lstrip("@").lower() for h in new_handles if h and h.strip()]
    if not clean:
        return
    disc_file = OUTPUT_DIR / "discovered_creators.json"
    try:
        existing = json.loads(disc_file.read_text(encoding="utf-8")) if disc_file.exists() else []
    except Exception:
        existing = []
    merged = list(dict.fromkeys([*existing, *clean]))[-50:]
    disc_file.write_text(json.dumps(merged, indent=2), encoding="utf-8")


def _fetch_apify_instagram_reels() -> list[TrendSignal]:
    """Scrape real top-viewed Instagram Reels, views, likes & trending songs across broad IG hashtags via Apify."""
    if not APIFY_TOKEN:
        return []
    import random as _rand

    hashtags = [
        "python", "reactjs", "javascript", "nodejs", "nextjs", "codingtutorial",
        "learnprogramming", "webdeveloper", "aiagents", "webapp", "saas",
        "aiautomation", "techreels", "coding", "startupindia", "nocode",
        "buildinpublic", "aitools", "webdesign", "softwareengineer",
        "chatgpt", "claudeai", "productivity",
    ]
    tag = _rand.choice(hashtags)
    results: list[TrendSignal] = []
    found_owners: list[str] = []
    apify_winners: list[dict[str, Any]] = []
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
                    if owner != "creator":
                        found_owners.append(owner)
                    if cap:
                        sig_score = 1500 + (views // 100) + likes + comms * 3
                        apify_winners.append({
                            "creator": f"@{owner}",
                            "views": views,
                            "likes": likes,
                            "comments": comms,
                            "song": song or "Original",
                            "media_type": "REELS",
                            "url": item.get("url") or f"https://www.instagram.com/{owner}/",
                            "display_url": item.get("displayUrl") or "",
                            "caption": cap[:240],
                            "score": sig_score,
                        })
                        results.append(
                            TrendSignal(
                                source=f"IG Viral #{tag} (@{owner})",
                                title=f"[Views:{views:,} | Song:{song or 'Original'}] {cap[:105]}",
                                url=item.get("url") or f"https://www.instagram.com/{owner}/",
                                score=sig_score,
                                comments=comms,
                            )
                        )
    except Exception:
        pass
    if found_owners:
        _save_discovered_creators(found_owners)
    if apify_winners:
        apify_winners.sort(key=lambda x: x["score"], reverse=True)
        try:
            (OUTPUT_DIR / "top_viral_ig.json").write_text(
                json.dumps(apify_winners[:6], indent=2, ensure_ascii=False),
                encoding="utf-8",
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

    top_ig_winners: list[dict[str, Any]] = []
    if IG_ACCESS_TOKEN and IG_USER_ID and handles:
        base = "https://graph.instagram.com/v21.0" if IG_ACCESS_TOKEN.startswith("IG") else "https://graph.facebook.com/v21.0"
        with httpx.Client(timeout=5.0) as client:
            for handle in handles[:6]:
                try:
                    resp = client.get(
                        f"{base}/{IG_USER_ID}",
                        params={
                            "fields": f"business_discovery.username({handle}){{username,followers_count,media.limit(5){{caption,like_count,comments_count,permalink,media_type}}}}",
                            "access_token": IG_ACCESS_TOKEN,
                        },
                    )
                    if not resp.is_success:
                        continue
                    bd = resp.json().get("business_discovery", {})
                    for m in bd.get("media", {}).get("data", []):
                        cap = (m.get("caption") or "").replace("\n", " ").strip()
                        likes = int(m.get("like_count") or 0)
                        comms = int(m.get("comments_count") or 0)
                        if cap:
                            sig_score = 1050 + likes + comms * 3
                            top_ig_winners.append({
                                "creator": f"@{handle}",
                                "likes": likes,
                                "comments": comms,
                                "media_type": m.get("media_type", "VIDEO"),
                                "url": m.get("permalink", f"https://www.instagram.com/{handle}/"),
                                "caption": cap[:240],
                                "score": sig_score,
                            })
                            ig_signals.append(
                                TrendSignal(
                                    source=f"IG @{handle} ({likes} likes)",
                                    title=cap[:140],
                                    url=m.get("permalink", f"https://www.instagram.com/{handle}/"),
                                    score=sig_score,
                                    comments=comms,
                                )
                            )
                except Exception:
                    continue

    # Save the top highest-liked live IG posts/reels so style_cloner & script_writer clone the real winners
    if top_ig_winners:
        top_ig_winners.sort(key=lambda x: x["score"], reverse=True)
        try:
            (OUTPUT_DIR / "top_viral_ig.json").write_text(
                json.dumps(top_ig_winners[:6], indent=2, ensure_ascii=False),
                encoding="utf-8",
            )
        except Exception:
            pass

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


def _fetch_google_trends_rss(geos: tuple[str, ...] = ("IN", "US"), limit: int = 12) -> list[TrendSignal]:
    """Fetch live Google Trends daily/realtime RSS feeds (100% free, no API key)."""
    signals: list[TrendSignal] = []
    niche_kws = (
        "ai", "tech", "cyber", "hack", "bank", "app", "google", "openai", "claude",
        "software", "startup", "job", "salary", "cloud", "server", "python", "data",
        "scam", "fraud", "agent", "gemini", "meta", "microsoft", "apple", "nvidia",
    )
    ns = {"ht": "https://trends.google.com/trending/rss"}
    try:
        with httpx.Client(timeout=8.0, headers={"User-Agent": "Mozilla/5.0"}) as client:
            for geo in geos:
                resp = client.get(f"https://trends.google.com/trending/rss?geo={geo}")
                if not resp.is_success:
                    continue
                root = ET.fromstring(resp.text)
                for item in root.findall(".//item")[:limit]:
                    title = (item.findtext("title") or "").strip()
                    traffic_raw = (item.findtext("ht:approx_traffic", namespaces=ns) or "10K+").strip()
                    link = (item.findtext("link") or "https://trends.google.com/").strip()
                    if not title:
                        continue
                    tl = title.lower()
                    is_niche = any(k in tl for k in niche_kws)
                    num = int("".join(c for c in traffic_raw if c.isdigit()) or "1000")
                    score = min(1500, max(120, num // 100)) + (450 if is_niche else 0)
                    signals.append(
                        TrendSignal(
                            source=f"GoogleTrends {geo} ({traffic_raw})",
                            title=title,
                            url=link,
                            score=score,
                            comments=50 if is_niche else 10,
                        )
                    )
    except Exception:
        pass
    return signals


def _fetch_google_search_questions() -> list[TrendSignal]:
    """Fetch real Google Autocomplete / People-Also-Ask style queries for our B2B AI niche."""
    seeds = [
        "forward deployed engineer",
        "agentic ai project",
        "how are companies using ai agents",
        "free cloud server",
        "claude code plugins",
    ]
    signals: list[TrendSignal] = []
    try:
        with httpx.Client(timeout=6.0, headers={"User-Agent": "Mozilla/5.0"}) as client:
            for seed in seeds:
                r = client.get(
                    "https://suggestqueries.google.com/complete/search",
                    params={"client": "firefox", "q": seed},
                )
                if not r.is_success:
                    continue
                data = r.json()
                suggestions = data[1] if isinstance(data, list) and len(data) > 1 else []
                for q in suggestions[:2]:
                    q_str = str(q).strip()
                    if q_str:
                        signals.append(
                            TrendSignal(
                                source="Google Search (People Ask)",
                                title=q_str,
                                url=f"https://www.google.com/search?q={urllib.parse.quote_plus(q_str)}",
                                score=720,
                                comments=40,
                            )
                        )
    except Exception:
        pass
    return signals


def fetch_live_signals() -> list[TrendSignal]:
    """Collect & rank IG, Google Trends (IN/US), Google Search Questions, GitHub AI, HN, Dev.to in parallel."""
    from concurrent.futures import ThreadPoolExecutor

    pool = ThreadPoolExecutor(max_workers=8)
    try:
        f_ig = pool.submit(fetch_instagram_viral_reels)
        f_gt = pool.submit(_fetch_google_trends_rss)
        f_gq = pool.submit(_fetch_google_search_questions)
        f_mygh = pool.submit(_fetch_own_github_projects)
        f_gh = pool.submit(_fetch_github_trending_ai)
        f_hn = pool.submit(_fetch_hacker_news, 20)
        f_dev = pool.submit(_fetch_devto, 8)
        f_r1 = pool.submit(_fetch_reddit, "SaaS", 5)
        try:
            ig_signals = f_ig.result(timeout=32 if APIFY_TOKEN else 14)
        except Exception:
            ig_signals = []
        other_signals = []
        for fut in (f_gt, f_gq, f_mygh, f_gh, f_hn, f_dev, f_r1):
            try:
                other_signals.extend(fut.result(timeout=7))
            except Exception:
                pass
    finally:
        # Never block waiting on slow external sockets after timeout
        pool.shutdown(wait=False, cancel_futures=True)

    # Prioritize external IG competitors, trending audio & GitHub/Tech signals (exclude own old posts & off-topic spam)
    spam_words = ("secret code", "mobile reset", "dating", "distracting you", "apa itu", "kenapa ", "relationship", "girlfriend", "boyfriend", "meme")
    all_signals = [
        s for s in (ig_signals + other_signals)
        if not s.source.startswith("Your IG")
        and not any(sw in (s.title or "").lower() for sw in spam_words)
    ]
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


def _download_viral_reference_screenshot(seed: int = 0) -> tuple[str, str]:
    """Download top viral IG Reel's screenshot (display_url) so Video Assembler sees the real visual pattern."""
    top_file = OUTPUT_DIR / "top_viral_ig.json"
    if not top_file.exists():
        return "", ""
    try:
        items = json.loads(top_file.read_text(encoding="utf-8"))
        with_img = [it for it in items if (it.get("display_url") or "").startswith("http")]
        if not with_img:
            return "", ""
        chosen = with_img[seed % len(with_img)]
        ref_dir = OUTPUT_DIR / "viral_refs"
        ref_dir.mkdir(parents=True, exist_ok=True)
        out_jpg = ref_dir / f"ref_{seed % len(with_img)}.jpg"
        r = httpx.get(chosen["display_url"], timeout=8.0, follow_redirects=True)
        if r.is_success and len(r.content) > 5000:
            out_jpg.write_bytes(r.content)
            return str(out_jpg), chosen.get("creator", "")
    except Exception:
        pass
    return "", ""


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

    ctx = format_knowledge_context(knowledge, ["audience", "brand-voice", "master-strategy", "rivals", "offers"])
    signal_lines = "\n".join(
        f"- [{s.source}] {s.title} (score={s.score}, comments={s.comments}, url={s.url})"
        for s in signals[:10]
    )
    recent_titles = _get_recent_reel_titles(limit=12) + list(avoid_topics or [])
    from src.config import STATE_FILE
    from src.agents.algo_strategist import load_latest_plan

    idx_seed = 0
    if STATE_FILE.exists():
        try:
            idx_seed = int(json.loads(STATE_FILE.read_text(encoding="utf-8")).get("next_id", 1))
        except Exception:
            pass
    plan = load_latest_plan() or {}
    winning_focus = plan.get("winning_focus") or []
    winning_note = f"\nAUDIENCE-PROVEN WINNING ANGLES ON @piyushshri253: {winning_focus}\n" if winning_focus else ""
    try:
        from src.agents.growth_council import load_latest_council_directives

        c_dir = load_latest_council_directives()
        if c_dir:
            winning_note += f"\nAUTONOMOUS GROWTH COUNCIL DIRECTIVES: Priority={c_dir.get('priority_topics', [])} | Hook={c_dir.get('hook_directive', '')} | CTA={c_dir.get('cta_directive', '')}\n"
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
    focus_mode = (
        "VIRAL IG PROJECT CLONE -> OWN BUILD (FOR CLIENTS): Pick the hottest trending AI/Web/Automation project from Instagram Viral / GitHub Viral AI signals above and adapt it as Piyush's OWN custom build & service ('See what I built & how it works -> DM BUILD'). Only use 'My GitHub Build' if it fits naturally."
        if idx_seed % 2 == 0
        else "VIRAL IG DEV TEACHING (FOR FOLLOWERS): Search the LIVE INSTAGRAM signals above for what's going viral in Python, JavaScript, React, Next.js, AI tools, Cloud, Servers, or Databases — clone that viral angle and teach developers something genuinely useful they'll Save & Follow."
    )
    prompt = f"""{ctx}

{ref_pattern}{winning_note}
CURRENT CONTENT PILLAR TARGET: {focus_mode}

LIVE INSTAGRAM COMPETITOR, GITHUB AI & TECH SIGNALS:
{signal_lines}
{deep_block}
ALREADY MADE REELS (DO NOT REPEAT):
{recent_titles}

STRICT RULES:
1. SEARCH & CLONE WHAT'S VIRAL ON INSTAGRAM: Base the topic on real trending Instagram/AI/GitHub signals above (Python, JavaScript, React, Next.js, AI usage, Cloud, Servers, Databases) — never force boring/irrelevant topics.
2. Follow CURRENT CONTENT PILLAR TARGET above: alternate between teaching real developer skills (Followers) and adapting viral AI/Web builds as Piyush's own showcase (Clients), never repeating ALREADY MADE REELS.
3. **BANNED CLICHÉ WORDS:** Do NOT write topics about "Excel", "Google Forms", or "WhatsApp chaos".
4. Give 4 concrete visual `broll_keywords` so the video editor pulls matching footage for every scene.

Return JSON with keys:
- "selected_topic": string (specific technical or GitHub project Reel topic)
- "source": string
- "source_url": string
- "why_viral": string (1-2 sentences)
- "competitor_insight": string (what IG competitors do on this topic and how Piyush beats them)
- "broll_keywords": list of 4 short 3-4 word visual B-roll search queries matching each part of the topic (e.g. ["stressed founder laptop", "dark saas analytics screen", "team collaboration office", "happy client phone"])
- "key_facts": list of 3 short practical facts"""
    res = call_llm_json(prompt, system_role="You are the Viral Instagram Competitor & Trend Researcher Agent.")
    ref_img, ref_creator = _download_viral_reference_screenshot(idx_seed)
    if ref_img:
        res["reference_image_path"] = ref_img
        res["reference_creator"] = ref_creator
    return res


def run_deep_research(
    query: str = "Web App Development & AI Automation for Businesses",
    signals: list[TrendSignal] | None = None,
) -> str:
    """Deep Researcher Agent: synthesizes Instagram competitor reels + HN, Reddit, Dev.to + @piyushshri253 growth audit."""
    signals = signals if signals is not None else fetch_live_signals()
    ig_audit = diagnose_ig_growth()
    audit_block = ig_audit.get("summary") or "Account audit unavailable."

    if is_demo_mode():
        top = "\n".join(f"- [{s.source}] {s.title}" for s in signals[:5])
        return (
            f"Deep Research Report ({query}):\n\n"
            f"1. @piyushshri253 Growth & Low-Views Audit:\n{audit_block}\n\n"
            f"2. Live Market Signals:\n{top}\n\n"
            "3. Best Reel Angles: Show 30s Before/After AI & Web App workflows + Comment 'WEB' CTA."
        )

    knowledge = load_knowledge_base()
    ctx = format_knowledge_context(knowledge, ["agency-profile", "master-strategy", "audience", "rivals", "offers"])
    signal_lines = "\n".join(f"- [{s.source}] {s.title} (score={s.score})" for s in signals[:10])

    ref_file = KNOWLEDGE_DIR / "reference_reels.json"
    ref_lines = ""
    if ref_file.exists():
        refs = json.loads(ref_file.read_text(encoding="utf-8"))
        ref_lines = "\n".join(
            f"- {r['creator']} ({r['url']}): {r['style']} | Hook: \"{r['hook']}\" | Why viral: {r['why_viral']}"
            for r in refs
        )

    from datetime import datetime, timedelta, timezone
    ist_date = datetime.now(timezone(timedelta(hours=5, minutes=30))).strftime("%Y-%m-%d %H:%M IST")
    prompt = f"""{ctx}

RESEARCH DATE: {ist_date}
DEVELOPER STACK: Full Stack Developer — Python, JavaScript, TypeScript, React, Next.js, Node.js, PostgreSQL, REST/GraphQL APIs, AI Integrations, Automation & Web Development.
OBJECTIVE: Attract genuine Indian & international clients + grow developer authority via Instagram Reels & YouTube Shorts.

REAL @piyushshri253 / @codewithpiyush.ai LIVE ACCOUNT AUDIT (VERIFIED DATA):
{audit_block}

VERIFIED VIRAL INSTAGRAM REFERENCE REELS:
{ref_lines}

LIVE MULTI-SOURCE SIGNALS (Instagram Viral, GitHub AI, HackerNews, Reddit, Dev.to):
{signal_lines}

DEEP RESEARCH QUERY: "{query}"

STRICT RESEARCH RULES:
- Separate VERIFIED FACTS (exact numbers/URLs from LIVE DATA above) from your own ANALYSIS. NEVER invent views, likes, comments, or revenue figures.
- BANNED CLICHÉS: Do NOT recommend calculator, weather app, to-do list, or generic CRUD. Prioritize real commercial software (Python automation, AI apps, SaaS, CRM/ERP, E-commerce, LMS, Business Dashboards, API integrations, Workflow automation).
- Think like a business-focused software developer, NOT just a coding tutorial creator: tell WHAT TO BUILD, WHY TO BUILD IT, HOW TO SHOW IT IN A 30-60s REEL, WHO WOULD BUY IT, and HOW IT GENERATES CLIENT ENQUIRIES.

Produce a structured **Weekly Client-Acquisition & Viral Research Report** with these exact sections:
1. **Verified Account Audit & Platform Limitations** (cite exact live IG numbers + disclose any inaccessible platforms/metrics).
2. **Top 5 Original + Market-Demand Commercial Projects** (include both market-researched business software AND independently invented original real-world tools with an impressive visual input->output moment; for each: Problem solved, Target buyer, Stack, Key features, 30s Reel visual demo).
3. **Top 10 Viral Reel Concepts (Scored /100)** using rubric: Visual Impact (20) + General Audience Appeal (20) + Client Acquisition (30) + Real-World Usefulness (20) + Feasibility (10). Include Title, 0-3s Visual Hook, Stack, Visual/Animation/Screen-Rec cue, Client CTA, and Score breakdown.
4. **Top 5 Trending Coding Formats & Competitor Observations** (with direct Source URLs from LIVE SIGNALS / REFERENCE REELS above).
5. **Recommended Posting Order + 1 Complete Production-Ready Reel Script** (0-35s scene-by-scene spoken Hinglish voiceover, on-screen text, visual/animation cues, caption, and client CTA)."""
    return call_llm(prompt, system_role="You are an expert Social Media Research Analyst, Software Industry Researcher, Instagram Content Strategist, and Freelance Client Acquisition Specialist.")
