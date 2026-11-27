"""Multi-Platform Social Media Publisher.

Unified publishing dispatcher for:
- Instagram (Single image, Carousel up to 10 cards, Vertical Reels, First Comment)
- Facebook Page (Feed Photos, Carousel posts, Facebook Reels)
- YouTube (Shorts & Videos via YouTube Data API v3)

Supports dry-run simulations, retry locks, and per-platform status reporting.
"""
from __future__ import annotations

import logging
import os
import re
import time
from pathlib import Path
from typing import Any, Optional, Union

import requests

from src.instagram_api import (
    publish_post,
    publish_reel as ig_publish_reel,
    check_token_health,
)

logger = logging.getLogger(__name__)

GRAPH_VERSION = "v21.0"
GRAPH_URL = f"https://graph.facebook.com/{GRAPH_VERSION}"
YT_TOKEN_URL = "https://oauth2.googleapis.com/token"
YT_UPLOAD_URL = "https://www.googleapis.com/upload/youtube/v3/videos"
YT_API_URL = "https://www.googleapis.com/youtube/v3"


# ---------------------------------------------------------------------------
# Platform status helpers
# ---------------------------------------------------------------------------

def is_instagram_enabled() -> bool:
    return bool(os.environ.get("IG_USER_ID") and os.environ.get("IG_ACCESS_TOKEN"))


def is_facebook_enabled() -> bool:
    return bool(os.environ.get("FB_PAGE_ID") and (os.environ.get("FB_PAGE_TOKEN") or os.environ.get("IG_ACCESS_TOKEN")))


def is_youtube_enabled() -> bool:
    return bool(
        os.environ.get("YT_CLIENT_ID")
        and os.environ.get("YT_CLIENT_SECRET")
        and os.environ.get("YT_REFRESH_TOKEN")
    )


def get_available_platforms() -> list[str]:
    """Return list of platforms configured with valid API credentials."""
    available = []
    if is_instagram_enabled():
        available.append("instagram")
    if is_facebook_enabled():
        available.append("facebook")
    if is_youtube_enabled():
        available.append("youtube")
    return available


# ---------------------------------------------------------------------------
# Facebook Page Publishing
# ---------------------------------------------------------------------------

def _get_facebook_page_token(page_id: str) -> str:
    """Fetch or use Page Access Token for Facebook."""
    direct_token = os.environ.get("FB_PAGE_TOKEN", "").strip()
    if direct_token:
        return direct_token

    meta_token = os.environ.get("IG_ACCESS_TOKEN", "").strip()
    if not meta_token:
        raise RuntimeError("No Meta access token found for Facebook publishing.")

    r = requests.get(
        f"{GRAPH_URL}/{page_id}",
        params={"fields": "access_token", "access_token": meta_token},
        timeout=30,
    )
    data = r.json()
    if "access_token" in data:
        return data["access_token"]

    raise RuntimeError(
        f"Could not retrieve Facebook Page token for page {page_id}: {data.get('error', data)}"
    )


def publish_facebook_photo(
    image_url: str,
    caption: str,
    page_id: Optional[str] = None,
) -> str:
    """Publish a photo to the Facebook Page feed. Returns post/photo ID."""
    page_id = (page_id or os.environ.get("FB_PAGE_ID", "")).strip()
    if not page_id:
        raise ValueError("FB_PAGE_ID is required for Facebook posting.")

    token = _get_facebook_page_token(page_id)
    payload = {
        "url": image_url,
        "caption": caption[:2200],
        "access_token": token,
    }

    resp = requests.post(f"{GRAPH_URL}/{page_id}/photos", data=payload, timeout=60)
    data = resp.json()

    if resp.status_code != 200 or "id" not in data:
        raise RuntimeError(f"Facebook photo publish failed: {data.get('error', data)}")

    photo_id = data["id"]
    logger.info("Facebook photo published successfully: %s", photo_id)
    return str(photo_id)


def publish_facebook_reel(
    video_url: str,
    caption: str,
    page_id: Optional[str] = None,
) -> str:
    """Publish a video reel to the Facebook Page. Returns reel ID."""
    page_id = (page_id or os.environ.get("FB_PAGE_ID", "")).strip()
    if not page_id:
        raise ValueError("FB_PAGE_ID is required for Facebook posting.")

    token = _get_facebook_page_token(page_id)

    # 1. Initialize Reel upload
    start_resp = requests.post(
        f"{GRAPH_URL}/{page_id}/video_reels",
        data={"upload_phase": "start", "access_token": token},
        timeout=60,
    ).json()

    if "video_id" not in start_resp:
        raise RuntimeError(f"Facebook reel start failed: {start_resp.get('error', start_resp)}")

    video_id = start_resp["video_id"]
    upload_url = start_resp.get("upload_url") or f"https://rupload.facebook.com/video-upload/{GRAPH_VERSION}/{video_id}"

    # 2. Upload video binary / transfer
    up_resp = requests.post(
        upload_url,
        headers={"Authorization": f"OAuth {token}", "file_url": video_url},
        timeout=300,
    )
    if up_resp.status_code >= 300:
        raise RuntimeError(f"Facebook reel video upload failed ({up_resp.status_code}): {up_resp.text[:200]}")

    # 3. Finish & Publish
    for attempt in range(5):
        time.sleep(10)
        finish_resp = requests.post(
            f"{GRAPH_URL}/{page_id}/video_reels",
            data={
                "upload_phase": "finish",
                "video_id": video_id,
                "video_state": "PUBLISHED",
                "description": caption[:2200],
                "access_token": token,
            },
            timeout=60,
        ).json()

        if finish_resp.get("success"):
            logger.info("Facebook Reel published successfully: %s", video_id)
            return str(video_id)

    raise RuntimeError(f"Facebook reel publish timeout or error: {finish_resp}")


# ---------------------------------------------------------------------------
# YouTube Shorts / Videos Publishing
# ---------------------------------------------------------------------------

def _get_youtube_access_token() -> str:
    """Exchange refresh token for a fresh Google/YouTube access token."""
    client_id = os.environ.get("YT_CLIENT_ID", "").strip()
    client_secret = os.environ.get("YT_CLIENT_SECRET", "").strip()
    refresh_token = os.environ.get("YT_REFRESH_TOKEN", "").strip()

    if not (client_id and client_secret and refresh_token):
        raise RuntimeError("Missing YouTube credentials in environment.")

    r = requests.post(
        YT_TOKEN_URL,
        data={
            "client_id": client_id,
            "client_secret": client_secret,
            "refresh_token": refresh_token,
            "grant_type": "refresh_token",
        },
        timeout=30,
    )
    if r.status_code != 200:
        raise RuntimeError(f"YouTube auth failed ({r.status_code}): {r.text[:200]}")

    return r.json()["access_token"]


def publish_youtube_short(
    video_url_or_path: Union[str, Path],
    title: str,
    description: str,
    tags: Optional[list[str]] = None,
) -> str:
    """Upload a vertical Short to YouTube. Returns the video ID."""
    token = _get_youtube_access_token()

    clean_title = re.sub(r"[<>]", "", title).strip()[:85]
    if "#Shorts" not in clean_title and "#shorts" not in clean_title:
        clean_title = f"{clean_title} #Shorts"

    tag_list = [t.lstrip("#") for t in (tags or [])][:15]

    metadata = {
        "snippet": {
            "title": clean_title,
            "description": description[:5000],
            "tags": tag_list,
            "categoryId": "28",  # Science & Technology
        },
        "status": {
            "privacyStatus": os.environ.get("YT_PRIVACY", "public"),
            "selfDeclaredMadeForKids": False,
        },
    }

    # Upload video
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json; charset=UTF-8",
        "X-Upload-Content-Type": "video/mp4",
    }

    init_resp = requests.post(
        f"{YT_UPLOAD_URL}?uploadType=resumable&part=snippet,status",
        headers=headers,
        json=metadata,
        timeout=30,
    )
    if init_resp.status_code != 200:
        raise RuntimeError(f"YouTube upload init failed: {init_resp.status_code} {init_resp.text[:200]}")

    upload_url = init_resp.headers.get("Location")
    if not upload_url:
        raise RuntimeError("YouTube upload failed: No Location header in resumable init.")

    # Read binary (from local path or remote URL)
    if isinstance(video_url_or_path, Path) or (isinstance(video_url_or_path, str) and os.path.exists(video_url_or_path)):
        video_bytes = Path(video_url_or_path).read_bytes()
    else:
        dl = requests.get(str(video_url_or_path), timeout=120)
        video_bytes = dl.content

    upload_resp = requests.put(
        upload_url,
        headers={"Content-Type": "video/mp4"},
        data=video_bytes,
        timeout=300,
    )
    if upload_resp.status_code not in (200, 201):
        raise RuntimeError(f"YouTube binary upload failed ({upload_resp.status_code}): {upload_resp.text[:200]}")

    video_id = upload_resp.json().get("id")
    logger.info("YouTube Short published successfully: %s", video_id)
    return str(video_id)


# ---------------------------------------------------------------------------
# Unified Multi-Platform Dispatcher
# ---------------------------------------------------------------------------

def publish_social_post(
    platforms: list[str],
    caption: str,
    image_urls: Optional[list[str]] = None,
    video_url: Optional[str] = None,
    cover_url: Optional[str] = None,
    title: str = "",
    hashtags: Optional[list[str]] = None,
    first_comment: Optional[str] = None,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Publish a social post across all requested platforms.

    Args:
        platforms: List of platform names (e.g. ['instagram', 'facebook', 'youtube']).
        caption: Full post caption.
        image_urls: URLs of feed images (for single image or carousel).
        video_url: URL or path of reel / video.
        cover_url: Optional thumbnail cover for reels.
        title: Post headline/topic (used for YouTube and Facebook headers).
        hashtags: List of hashtags.
        first_comment: Optional first comment (Instagram).
        dry_run: If True, simulate all publishing without hitting APIs.

    Returns:
        Dict with execution summary and IDs per platform.
    """
    image_urls = image_urls or []
    hashtags = hashtags or []
    norm_platforms = [p.lower().strip() for p in platforms]
    results: dict[str, Any] = {}
    overall_success = True

    logger.info("Executing multi-platform publish targeting: %s", norm_platforms)

    # 1. Instagram
    if "instagram" in norm_platforms:
        if dry_run:
            logger.info("[DRY RUN] Would publish to Instagram (Feed/Reel)")
            results["instagram"] = {"status": "simulated", "id": "dry_run_ig_id"}
        elif not is_instagram_enabled():
            logger.warning("Instagram credentials (IG_USER_ID, IG_ACCESS_TOKEN) not set. Skipping.")
            results["instagram"] = {"status": "skipped", "reason": "Credentials not configured"}
        else:
            try:
                if video_url:
                    ig_id = ig_publish_reel(Path(video_url), caption, cover_path=Path(cover_url) if cover_url else None)
                elif image_urls:
                    paths = [Path(u) for u in image_urls]
                    post_res = publish_post(image_paths=paths, caption=caption, alt_text=title, first_comment=first_comment or "")
                    ig_id = post_res.get("media_id", "")
                else:
                    raise ValueError("No images or video URL provided for Instagram")

                results["instagram"] = {"status": "success", "id": ig_id}

                results["instagram"] = {"status": "success", "id": ig_id}
            except Exception as e:
                logger.error("Instagram publish failed: %s", e)
                results["instagram"] = {"status": "failed", "error": str(e)}
                overall_success = False

    # 2. Facebook Page
    if "facebook" in norm_platforms:
        if dry_run:
            logger.info("[DRY RUN] Would publish to Facebook Page (Reel/Photo)")
            results["facebook"] = {"status": "simulated", "id": "dry_run_fb_id"}
        elif not is_facebook_enabled():
            logger.info("Facebook Page ID (FB_PAGE_ID) not configured. Skipping.")
            results["facebook"] = {"status": "skipped", "reason": "FB_PAGE_ID not configured"}
        else:
            try:
                if video_url:
                    fb_id = publish_facebook_reel(video_url, caption)
                elif image_urls:
                    fb_id = publish_facebook_photo(image_urls[0], caption)
                else:
                    raise ValueError("No media provided for Facebook publish")
                results["facebook"] = {"status": "success", "id": fb_id}
            except Exception as e:
                logger.error("Facebook publish failed: %s", e)
                results["facebook"] = {"status": "failed", "error": str(e)}
                overall_success = False

    # 3. YouTube Shorts
    if "youtube" in norm_platforms:
        if not video_url:
            logger.info("Skipping YouTube: Post does not contain a video/reel.")
            results["youtube"] = {"status": "skipped", "reason": "No video asset for YouTube"}
        elif dry_run:
            logger.info("[DRY RUN] Would upload YouTube Short: %s", title or "Short")
            results["youtube"] = {"status": "simulated", "id": "dry_run_yt_id"}
        elif not is_youtube_enabled():
            logger.info("YouTube API credentials not configured. Skipping.")
            results["youtube"] = {"status": "skipped", "reason": "YT credentials not configured"}
        else:
            try:
                yt_id = publish_youtube_short(
                    video_url_or_path=video_url,
                    title=title or "AI in 60 Seconds",
                    description=caption,
                    tags=hashtags,
                )
                results["youtube"] = {"status": "success", "id": yt_id}
            except Exception as e:
                logger.error("YouTube publish failed: %s", e)
                results["youtube"] = {"status": "failed", "error": str(e)}
                overall_success = False

    return {
        "success": overall_success,
        "results": results,
    }
