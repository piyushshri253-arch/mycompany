"""Instagram Graph API integration for Reel publishing & Comment/DM replies."""

from __future__ import annotations

from datetime import datetime
import json
import os
from pathlib import Path
import time
from typing import Any
import httpx

from src.config import (
    CLOUDINARY_CLOUD_NAME,
    CLOUDINARY_UPLOAD_PRESET,
    IG_ACCESS_TOKEN,
    IG_USER_ID,
    OUTPUT_DIR,
    R2_ACCESS_KEY_ID,
    R2_ACCOUNT_ID,
    R2_BUCKET,
    R2_PUBLIC_BASE_URL,
    R2_SECRET_ACCESS_KEY,
)

SALES_LOG_FILE = OUTPUT_DIR / "sales_log.json"


def _log_sales_event(channel: str, user: str, incoming: str, reply: str, status: str) -> None:
    """Persist Meera's live Instagram comment & DM replies for CRM & Meeting Room visibility."""
    try:
        items = json.loads(SALES_LOG_FILE.read_text(encoding="utf-8")) if SALES_LOG_FILE.exists() else []
    except Exception:
        items = []
    items.append({
        "time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "channel": channel,
        "user": user,
        "incoming": incoming,
        "reply": reply,
        "status": status,
    })
    SALES_LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
    SALES_LOG_FILE.write_text(json.dumps(items[-50:], indent=2), encoding="utf-8")

GRAPH_FB_BASE = "https://graph.facebook.com/v21.0"
GRAPH_IG_BASE = "https://graph.instagram.com/v21.0"


def _get_graph_base(token: str) -> str:
    """Use graph.instagram.com for IGAA tokens and graph.facebook.com for EAA tokens."""
    return GRAPH_IG_BASE if token.startswith("IG") else GRAPH_FB_BASE


def is_r2_configured() -> bool:
    """Return True if Cloudflare R2 credentials and public URL are configured."""
    return bool(R2_ACCOUNT_ID and R2_BUCKET and R2_ACCESS_KEY_ID and R2_SECRET_ACCESS_KEY and R2_PUBLIC_BASE_URL)


def is_cloudinary_configured() -> bool:
    """Return True if Cloudinary cloud name and unsigned upload preset are set."""
    return bool(CLOUDINARY_CLOUD_NAME and CLOUDINARY_UPLOAD_PRESET)


def upload_to_cloudinary(local_file: Any) -> str:
    """Upload a local .mp4/.png file to Cloudinary (free, no card) and return HTTPS URL."""
    if not is_cloudinary_configured():
        raise RuntimeError("Cloudinary configured nahi hai (.env mein CLOUDINARY_* daalein).")
    from pathlib import Path

    path = Path(local_file)
    resource_type = "video" if path.suffix.lower() == ".mp4" else "image"
    url = f"https://api.cloudinary.com/v1_1/{CLOUDINARY_CLOUD_NAME}/{resource_type}/upload"
    with path.open("rb") as f, httpx.Client(timeout=60.0) as client:
        resp = client.post(
            url,
            data={"upload_preset": CLOUDINARY_UPLOAD_PRESET},
            files={"file": (path.name, f)},
        )
        resp.raise_for_status()
        return resp.json()["secure_url"]


def upload_media_public(local_file: Any) -> str:
    """Upload media using whichever public host is configured (Cloudinary or R2)."""
    if is_cloudinary_configured():
        return upload_to_cloudinary(local_file)
    if is_r2_configured():
        return upload_to_r2(local_file)
    raise RuntimeError("Koi public media host configured nahi hai (Cloudinary ya R2).")


def upload_to_r2(local_file: Any, object_name: str | None = None) -> str:
    """Upload a local .mp4/.png file to Cloudflare R2 and return its public HTTPS URL."""
    if not is_r2_configured():
        raise RuntimeError("Cloudflare R2 configured nahi hai (.env mein R2_* values daalein).")
    import boto3
    from pathlib import Path

    path = Path(local_file)
    key = object_name or path.name
    s3 = boto3.client(
        "s3",
        endpoint_url=f"https://{R2_ACCOUNT_ID}.r2.cloudflarestorage.com",
        aws_access_key_id=R2_ACCESS_KEY_ID,
        aws_secret_access_key=R2_SECRET_ACCESS_KEY,
        region_name="auto",
    )
    content_type = "video/mp4" if path.suffix.lower() == ".mp4" else "image/png"
    s3.upload_file(str(path), R2_BUCKET, key, ExtraArgs={"ContentType": content_type})
    return f"{R2_PUBLIC_BASE_URL}/{key}"


def is_instagram_configured() -> bool:
    """Return True if Meta IG_USER_ID and IG_ACCESS_TOKEN are set."""
    return bool(IG_USER_ID and IG_ACCESS_TOKEN)


def discover_instagram_accounts(access_token: str | None = None) -> list[dict[str, Any]]:
    """Inspect a Meta/Instagram token to verify the connected Instagram account."""
    token = (access_token or IG_ACCESS_TOKEN).strip()
    if not token:
        raise RuntimeError("IG_ACCESS_TOKEN .env mein set nahi hai.")

    with httpx.Client(timeout=15.0) as client:
        if token.startswith("IG"):
            resp = client.get(
                f"{GRAPH_IG_BASE}/me",
                params={"fields": "id,user_id,username,account_type", "access_token": token},
            )
            resp.raise_for_status()
            me = resp.json()
            return [{
                "name": "Instagram Direct",
                "instagram_business_account": {
                    "id": str(me.get("user_id") or me.get("id") or IG_USER_ID),
                    "username": me.get("username", "piyushshri253"),
                },
            }]

        resp = client.get(
            f"{GRAPH_FB_BASE}/me/accounts",
            params={
                "fields": "id,name,instagram_business_account{id,username,name}",
                "access_token": token,
            },
        )
        resp.raise_for_status()
        pages = resp.json().get("data", [])
        if pages:
            return pages

        if IG_USER_ID:
            ig_resp = client.get(
                f"{GRAPH_FB_BASE}/{IG_USER_ID}",
                params={"fields": "id,username,name,followers_count,media_count", "access_token": token},
            )
            if ig_resp.is_success:
                ig_data = ig_resp.json()
                return [{
                    "name": "Unified Login (Direct IG)",
                    "instagram_business_account": ig_data,
                }]
        return []


def publish_reel(video_public_url: str, caption: str, cover_url: str = "", force: bool = False) -> dict[str, Any]:
    """Publish a Reel via Instagram Graph API (with 5-hour anti-burst cooldown unless force=True)."""
    if not is_instagram_configured():
        raise RuntimeError(
            "Instagram Graph API configured nahi hai. .env mein IG_USER_ID aur IG_ACCESS_TOKEN daalein."
        )

    base = _get_graph_base(IG_ACCESS_TOKEN)
    if not force and os.getenv("IG_SKIP_COOLDOWN", "").strip() != "1":
        try:
            from datetime import datetime, timezone

            with httpx.Client(timeout=12.0) as c_chk:
                mr = c_chk.get(
                    f"{base}/{IG_USER_ID}/media",
                    params={"fields": "id,media_product_type,timestamp", "limit": 5, "access_token": IG_ACCESS_TOKEN},
                )
                if mr.is_success:
                    for item in mr.json().get("data", []):
                        if item.get("media_product_type") == "REELS" and item.get("timestamp"):
                            ts = datetime.fromisoformat(item["timestamp"].replace("+0000", "+00:00"))
                            hrs = (datetime.now(timezone.utc) - ts).total_seconds() / 3600.0
                            if hrs < 8.0:
                                raise RuntimeError(
                                    f"Cooldown active: last Reel published {hrs:.2f}h ago (< 8.0h gap). Skipping to protect reach."
                                )
                            break
        except RuntimeError:
            raise
        except Exception:
            pass
    payload: dict[str, str] = {
        "media_type": "REELS",
        "video_url": video_public_url,
        "caption": caption,
        "access_token": IG_ACCESS_TOKEN,
    }
    if cover_url:
        payload["cover_url"] = cover_url
    with httpx.Client(timeout=30.0) as client:
        create_resp = client.post(
            f"{base}/{IG_USER_ID}/media",
            data=payload,
        )
        create_resp.raise_for_status()
        creation_id = create_resp.json()["id"]

        for _ in range(28):
            try:
                status_resp = client.get(
                    f"{base}/{creation_id}",
                    params={"fields": "status_code", "access_token": IG_ACCESS_TOKEN},
                )
                if status_resp.is_success and status_resp.json().get("status_code") == "FINISHED":
                    break
            except httpx.HTTPError:
                pass
            time.sleep(2.5)

        pub_resp = client.post(
            f"{base}/{IG_USER_ID}/media_publish",
            data={"creation_id": creation_id, "access_token": IG_ACCESS_TOKEN},
        )
        pub_resp.raise_for_status()
        return pub_resp.json()


def publish_carousel(image_public_urls: list[str], caption: str) -> dict[str, Any]:
    """Publish a multi-slide Instagram Carousel (2-10 images) via Graph API."""
    if not is_instagram_configured():
        raise RuntimeError("Instagram Graph API configured nahi hai.")
    if len(image_public_urls) < 2:
        return publish_photo(image_public_urls[0], caption)
    base = _get_graph_base(IG_ACCESS_TOKEN)
    with httpx.Client(timeout=35.0) as client:
        child_ids: list[str] = []
        for url in image_public_urls[:10]:
            cr = client.post(
                f"{base}/{IG_USER_ID}/media",
                data={"image_url": url, "is_carousel_item": "true", "access_token": IG_ACCESS_TOKEN},
            )
            cr.raise_for_status()
            child_ids.append(cr.json()["id"])

        parent = client.post(
            f"{base}/{IG_USER_ID}/media",
            data={
                "media_type": "CAROUSEL",
                "children": ",".join(child_ids),
                "caption": caption,
                "access_token": IG_ACCESS_TOKEN,
            },
        )
        parent.raise_for_status()
        creation_id = parent.json()["id"]
        pub = client.post(
            f"{base}/{IG_USER_ID}/media_publish",
            data={"creation_id": creation_id, "access_token": IG_ACCESS_TOKEN},
        )
        pub.raise_for_status()
        return pub.json()


def publish_photo(image_public_url: str, caption: str) -> dict[str, Any]:
    """Publish a single Graphic/Photo post via Instagram Graph API."""
    if not is_instagram_configured():
        raise RuntimeError("Instagram Graph API configured nahi hai.")
    base = _get_graph_base(IG_ACCESS_TOKEN)
    with httpx.Client(timeout=30.0) as client:
        create_resp = client.post(
            f"{base}/{IG_USER_ID}/media",
            data={
                "image_url": image_public_url,
                "caption": caption,
                "access_token": IG_ACCESS_TOKEN,
            },
        )
        create_resp.raise_for_status()
        creation_id = create_resp.json()["id"]

        pub_resp = client.post(
            f"{base}/{IG_USER_ID}/media_publish",
            data={"creation_id": creation_id, "access_token": IG_ACCESS_TOKEN},
        )
        pub_resp.raise_for_status()
        return pub_resp.json()


def publish_carousel(image_public_urls: list[str], caption: str) -> dict[str, Any]:
    """Publish a multi-slide Instagram Carousel (2-10 images) via Graph API."""
    if not is_instagram_configured():
        raise RuntimeError("Instagram Graph API configured nahi hai.")
    if len(image_public_urls) < 2:
        return publish_photo(image_public_urls[0], caption)
    base = _get_graph_base(IG_ACCESS_TOKEN)
    with httpx.Client(timeout=35.0) as client:
        child_ids: list[str] = []
        for url in image_public_urls[:10]:
            cr = client.post(
                f"{base}/{IG_USER_ID}/media",
                data={"image_url": url, "is_carousel_item": "true", "access_token": IG_ACCESS_TOKEN},
            )
            cr.raise_for_status()
            child_ids.append(cr.json()["id"])

        parent = client.post(
            f"{base}/{IG_USER_ID}/media",
            data={
                "media_type": "CAROUSEL",
                "children": ",".join(child_ids),
                "caption": caption,
                "access_token": IG_ACCESS_TOKEN,
            },
        )
        parent.raise_for_status()
        creation_id = parent.json()["id"]
        pub = client.post(
            f"{base}/{IG_USER_ID}/media_publish",
            data={"creation_id": creation_id, "access_token": IG_ACCESS_TOKEN},
        )
        pub.raise_for_status()
        return pub.json()


def reply_to_comment(comment_id: str, message: str) -> dict[str, Any]:
    """Reply to an Instagram comment via Graph API."""
    if not is_instagram_configured():
        raise RuntimeError("Instagram Graph API configured nahi hai.")
    base = _get_graph_base(IG_ACCESS_TOKEN)
    with httpx.Client(timeout=15.0) as client:
        resp = client.post(
            f"{base}/{comment_id}/replies",
            data={"message": message, "access_token": IG_ACCESS_TOKEN},
        )
        resp.raise_for_status()
        return resp.json()


def send_dm_for_comment(comment_id: str, message: str) -> dict[str, Any]:
    """Send a private DM to a user who commented on a post (requires instagram_manage_messages)."""
    if not is_instagram_configured():
        raise RuntimeError("Instagram Graph API configured nahi hai.")
    base = _get_graph_base(IG_ACCESS_TOKEN)
    with httpx.Client(timeout=15.0) as client:
        resp = client.post(
            f"{base}/{IG_USER_ID}/messages",
            json={"recipient": {"comment_id": comment_id}, "message": {"text": message}},
            params={"access_token": IG_ACCESS_TOKEN},
        )
        resp.raise_for_status()
        return resp.json()


def auto_reply_to_leads(dry_run: bool = False) -> list[dict[str, str]]:
    """Scan @piyushshri253 comments: post short 1-line public reply + send full sales pitch in private DM."""
    if not is_instagram_configured():
        raise RuntimeError("Instagram Graph API configured nahi hai.")

    from src.agents.lead_responder import generate_lead_reply, generate_short_comment_ack

    base = _get_graph_base(IG_ACCESS_TOKEN)
    results: list[dict[str, str]] = []
    with httpx.Client(timeout=20.0) as client:
        self_handles = {"piyushshri253", "codewithpiyush.ai"}
        try:
            me_resp = client.get(f"{base}/{IG_USER_ID}", params={"fields": "id,username", "access_token": IG_ACCESS_TOKEN})
            if me_resp.is_success:
                me_un = (me_resp.json().get("username") or "").strip().lower()
                if me_un:
                    self_handles.add(me_un)
        except Exception:
            pass

        media_resp = client.get(
            f"{base}/{IG_USER_ID}/media",
            params={"fields": "id,caption", "limit": 30, "access_token": IG_ACCESS_TOKEN},
        )
        media_resp.raise_for_status()
        for post in media_resp.json().get("data", []):
            c_resp = client.get(
                f"{base}/{post['id']}/comments",
                params={"fields": "id,text,username,from{id,username},replies{id,username}", "access_token": IG_ACCESS_TOKEN},
            )
            if not c_resp.is_success:
                continue
            for comment in c_resp.json().get("data", []):
                comment_from = comment.get("from") or {}
                comment_from_id = str(comment_from.get("id") or "")
                username = (comment.get("username") or comment_from.get("username") or "user").strip()
                if comment_from_id == str(IG_USER_ID) or username.lower() in self_handles:
                    continue
                replies = comment.get("replies", {}).get("data") or []
                if any((r.get("username") or "").strip().lower() in self_handles for r in replies):
                    continue
                text = (comment.get("text") or "").strip()
                if not text:
                    continue
                public_ack = generate_short_comment_ack(text, username=username)
                dm_pitch = generate_lead_reply(text, channel="dm")
                dm_status = "preview"
                if not dry_run:
                    reply_to_comment(comment["id"], public_ack)
                    try:
                        send_dm_for_comment(comment["id"], dm_pitch)
                        dm_status = "dm_sent"
                    except Exception as exc:
                        dm_status = f"dm_err: {exc}"
                    _log_sales_event("comment+dm", username, text, f"{public_ack} | DM: {dm_pitch}", dm_status)
                results.append({
                    "comment_id": comment["id"],
                    "username": username,
                    "comment": text,
                    "reply": f"[Public] {public_ack}\n[Private DM ({dm_status})] {dm_pitch}",
                    "status": "preview" if dry_run else "replied",
                })
    return results


def auto_reply_dms(dry_run: bool = False) -> list[dict[str, str]]:
    """Read @piyushshri253 DM inbox conversations and auto-reply to client messages."""
    if not is_instagram_configured():
        return []

    from src.agents.lead_responder import generate_lead_reply

    base = _get_graph_base(IG_ACCESS_TOKEN)
    results: list[dict[str, str]] = []
    try:
        with httpx.Client(timeout=20.0) as client:
            conv_resp = client.get(
                f"{base}/{IG_USER_ID}/conversations",
                params={"fields": "id,messages.limit(6){id,message,from,created_time}", "access_token": IG_ACCESS_TOKEN},
            )
            if not conv_resp.is_success:
                return results
            for conv in conv_resp.json().get("data", []):
                msgs = conv.get("messages", {}).get("data", [])
                if not msgs:
                    continue
                latest = msgs[0]
                sender = latest.get("from", {})
                sender_id = str(sender.get("id", ""))
                if not sender_id or sender_id == str(IG_USER_ID):
                    continue
                text = (latest.get("message") or "").strip()
                if not text:
                    continue
                # Build chronological conversation history so LLM reads full context
                history_lines: list[str] = []
                for m in reversed(msgs):
                    m_txt = (m.get("message") or "").strip()
                    if not m_txt:
                        continue
                    m_from = str(m.get("from", {}).get("id", ""))
                    who = "Piyush" if m_from == str(IG_USER_ID) else (m.get("from", {}).get("username") or "Client")
                    history_lines.append(f"{who}: {m_txt}")
                reply_text = generate_lead_reply(
                    text,
                    channel="dm",
                    conversation_history=history_lines,
                    sender_name=sender.get("username") or "",
                )
                if not dry_run:
                    client.post(
                        f"{base}/{IG_USER_ID}/messages",
                        json={"recipient": {"id": sender_id}, "message": {"text": reply_text}},
                        params={"access_token": IG_ACCESS_TOKEN},
                    )
                    _log_sales_event("dm_inbox", sender.get("username") or sender_id, text, reply_text, "dm_replied")
                results.append({
                    "sender": sender.get("username") or sender_id,
                    "message": text,
                    "reply": reply_text,
                    "status": "preview" if dry_run else "dm_replied",
                })
    except Exception:
        pass
    return results


def discover_high_engagement_prospects() -> list[dict[str, Any]]:
    """Find niche IG accounts & high-engagement Reels, extract public emails, and generate Pro English outreach."""
    from pathlib import Path as _P
    import re as _re
    from src.agents.lead_responder import generate_pro_english_outreach
    from src.config import KNOWLEDGE_DIR

    handles: list[str] = []
    for fname in ("prospects.txt", "competitors.txt"):
        fp = KNOWLEDGE_DIR / fname
        if fp.exists():
            for line in fp.read_text(encoding="utf-8").splitlines():
                h = line.strip().lstrip("@")
                if h and not h.startswith("#") and h not in handles:
                    handles.append(h)

    prospects: list[dict[str, Any]] = []
    if is_instagram_configured() and handles:
        base = _get_graph_base(IG_ACCESS_TOKEN)
        with httpx.Client(timeout=12.0) as client:
            for handle in handles[:6]:
                try:
                    resp = client.get(
                        f"{base}/{IG_USER_ID}",
                        params={
                            "fields": f"business_discovery.username({handle}){{username,followers_count,biography,website,media.limit(5){{caption,like_count,comments_count,media_type,permalink}}}}",
                            "access_token": IG_ACCESS_TOKEN,
                        },
                    )
                    if not resp.is_success:
                        continue
                    bd = resp.json().get("business_discovery", {})
                    bio = bd.get("biography") or ""
                    emails = _re.findall(r"[\w.+-]+@[\w-]+\.[\w.-]+", bio)
                    media = bd.get("media", {}).get("data", [])
                    media.sort(key=lambda m: int(m.get("like_count") or 0) + int(m.get("comments_count") or 0) * 3, reverse=True)
                    top_m = media[0] if media else {}
                    cap = (top_m.get("caption") or "").replace("\n", " ").strip()
                    pitch = generate_pro_english_outreach(handle, bio=bio, reel_caption=cap)
                    prospects.append({
                        "username": handle,
                        "followers": bd.get("followers_count", 0),
                        "website": bd.get("website") or "",
                        "email": emails[0] if emails else "",
                        "top_reel_url": top_m.get("permalink") or f"https://www.instagram.com/{handle}/",
                        "likes": int(top_m.get("like_count") or 0),
                        "comments": int(top_m.get("comments_count") or 0),
                        "caption_preview": cap[:120],
                        **pitch,
                    })
                except Exception:
                    continue

    # Fallback niche prospect templates if business_discovery returned 0 (e.g. private/creator accounts)
    if not prospects:
        for niche_name, sample_cap in (
            ("Dental & Aesthetic Clinics", "Managing 40+ daily patient bookings and WhatsApp reminders manually"),
            ("Real Estate Developers", "Tracking site visits and property leads across spreadsheets"),
            ("D2C & E-Commerce Founders", "Scaling online orders and automating customer follow-ups"),
        ):
            pitch = generate_pro_english_outreach(niche_name, bio=niche_name, reel_caption=sample_cap)
            prospects.append({
                "username": niche_name,
                "followers": "-",
                "website": "",
                "email": "",
                "top_reel_url": "https://www.instagram.com/explore/tags/webapp/",
                "likes": "-",
                "comments": "-",
                "caption_preview": sample_cap,
                **pitch,
            })
    return prospects


def post_first_comment(media_id: str, message: str) -> dict[str, Any]:
    """Post an automatic engaging first comment right after publishing a Reel to spark algorithmic debate."""
    if not is_instagram_configured() or not media_id or not message.strip():
        return {"ok": False}
    base = _get_graph_base(IG_ACCESS_TOKEN)
    try:
        with httpx.Client(timeout=15.0) as client:
            r = client.post(
                f"{base}/{media_id}/comments",
                data={"message": message.strip()[:400], "access_token": IG_ACCESS_TOKEN},
            )
            return r.json() if r.is_success else {"ok": False, "error": r.text[:200]}
    except Exception as exc:
        return {"ok": False, "error": str(exc)}
