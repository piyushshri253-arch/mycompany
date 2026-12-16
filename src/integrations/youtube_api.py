"""YouTube Data API v3 integration for automatic Shorts & Long Video uploads."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any
import httpx

from src.config import YOUTUBE_CLIENT_ID, YOUTUBE_CLIENT_SECRET, YOUTUBE_REFRESH_TOKEN


def is_youtube_configured() -> bool:
    """Return True if YouTube OAuth client & refresh token are set."""
    return bool(YOUTUBE_CLIENT_ID and YOUTUBE_CLIENT_SECRET and YOUTUBE_REFRESH_TOKEN)


def _get_access_token() -> str:
    """Exchange YouTube refresh token for a fresh OAuth access token."""
    resp = httpx.post(
        "https://oauth2.googleapis.com/token",
        data={
            "client_id": YOUTUBE_CLIENT_ID,
            "client_secret": YOUTUBE_CLIENT_SECRET,
            "refresh_token": YOUTUBE_REFRESH_TOKEN,
            "grant_type": "refresh_token",
        },
        timeout=15.0,
    )
    resp.raise_for_status()
    return resp.json()["access_token"]


def upload_youtube_video(
    mp4_path: str | Path,
    title: str,
    description: str,
    tags: list[str] | None = None,
    is_short: bool = True,
    privacy_status: str = "public",
    thumbnail_path: str | Path | None = None,
) -> dict[str, Any]:
    """Upload an MP4 as a YouTube Short (9:16 <=60s) or Long Video via YouTube Data API v3."""
    if not is_youtube_configured():
        raise RuntimeError("YouTube API not configured (set YOUTUBE_CLIENT_ID, YOUTUBE_CLIENT_SECRET, YOUTUBE_REFRESH_TOKEN).")

    file_path = Path(mp4_path)
    if not file_path.exists():
        raise FileNotFoundError(f"Video file not found: {file_path}")

    token = _get_access_token()
    clean_title = (title or "Tech & AI Breakdown").replace("<", "").replace(">", "").strip()[:90]
    if is_short and "#shorts" not in clean_title.lower():
        clean_title = f"{clean_title[:82]} #Shorts"

    desc = (description or "").replace("<", "").replace(">", "").strip()
    if is_short and "#shorts" not in desc.lower():
        desc = f"{desc}\n\n#Shorts".strip()

    clean_tags = [t.lstrip("#").strip() for t in (tags or ["AI", "Python", "React", "Coding", "Shorts"]) if t.strip()][:15]
    metadata = {
        "snippet": {
            "title": clean_title,
            "description": desc[:4800],
            "tags": clean_tags,
            "categoryId": "28",  # Science & Technology
        },
        "status": {
            "privacyStatus": privacy_status if privacy_status in ("public", "private", "unlisted") else "public",
            "selfDeclaredMadeForKids": False,
        },
    }

    # Resumable upload works reliably for both 10MB Shorts and large 16:9 Long Videos
    with httpx.Client(timeout=120.0) as client:
        init_resp = client.post(
            "https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status",
            headers={
                "Authorization": f"Bearer {token}",
                "Content-Type": "application/json; charset=UTF-8",
                "X-Upload-Content-Type": "video/mp4",
                "X-Upload-Content-Length": str(file_path.stat().st_size),
            },
            content=json.dumps(metadata),
        )
        init_resp.raise_for_status()
        upload_url = init_resp.headers["Location"]
        up_resp = client.put(
            upload_url,
            headers={"Authorization": f"Bearer {token}", "Content-Type": "video/mp4"},
            content=file_path.read_bytes(),
        )
        up_resp.raise_for_status()
        res = up_resp.json()
        vid_id = res.get("id", "")
        thumb_set = False
        default_cover = Path(thumbnail_path) if thumbnail_path else (Path(__file__).resolve().parent.parent.parent / "assets" / "default_reel_cover.png")
        if vid_id and default_cover.exists():
            try:
                t_bytes = default_cover.read_bytes()
                if len(t_bytes) > 1_900_000:
                    from PIL import Image
                    import io
                    buf = io.BytesIO()
                    Image.open(default_cover).convert("RGB").save(buf, format="JPEG", quality=90)
                    t_bytes = buf.getvalue()
                    t_mime = "image/jpeg"
                else:
                    t_mime = "image/png"
                t_resp = client.post(
                    f"https://www.googleapis.com/upload/youtube/v3/thumbnails/set?videoId={vid_id}&uploadType=media",
                    headers={"Authorization": f"Bearer {token}", "Content-Type": t_mime},
                    content=t_bytes,
                )
                thumb_set = t_resp.is_success
            except Exception:
                thumb_set = False
        return {
            "ok": True,
            "youtube_id": vid_id,
            "thumbnail_set": thumb_set,
            "url": f"https://youtube.com/shorts/{vid_id}" if is_short else f"https://youtu.be/{vid_id}",
        }
