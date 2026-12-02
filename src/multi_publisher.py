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


def is_linkedin_enabled() -> bool:
    return bool(
        os.environ.get("LINKEDIN_ACCESS_TOKEN")
        and (
            os.environ.get("LINKEDIN_PERSON_URN")
            or os.environ.get("LINKEDIN_ORGANIZATION_URN")
            or os.environ.get("LINKEDIN_URN")
        )
    )


def is_twitter_enabled() -> bool:
    return bool(
        os.environ.get("TWITTER_BEARER_TOKEN")
        or (
            os.environ.get("TWITTER_API_KEY")
            and os.environ.get("TWITTER_ACCESS_TOKEN")
        )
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
    if is_linkedin_enabled():
        available.append("linkedin")
    if is_twitter_enabled():
        available.append("twitter")
    return available


# ---------------------------------------------------------------------------
# LinkedIn Publishing
# ---------------------------------------------------------------------------

def publish_linkedin_post(
    caption: str,
    image_url_or_path: Optional[Union[str, Path]] = None,
    first_comment: str = "",
) -> str:
    """Publish a post to LinkedIn personal profile or company page via UGC API."""
    token = os.environ.get("LINKEDIN_ACCESS_TOKEN", "").strip()
    author_urn = (
        os.environ.get("LINKEDIN_PERSON_URN", "")
        or os.environ.get("LINKEDIN_ORGANIZATION_URN", "")
        or os.environ.get("LINKEDIN_URN", "")
    ).strip()

    if not token or not author_urn:
        raise RuntimeError("LinkedIn credentials (LINKEDIN_ACCESS_TOKEN, LINKEDIN_URN) not configured.")

    if not author_urn.startswith("urn:li:"):
        author_urn = f"urn:li:person:{author_urn}"

    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "X-Restli-Protocol-Version": "2.0.0",
    }

    payload = {
        "author": author_urn,
        "lifecycleState": "PUBLISHED",
        "specificContent": {
            "com.linkedin.ugc.ShareContent": {
                "shareCommentary": {"text": caption},
                "shareMediaCategory": "NONE",
            }
        },
        "visibility": {"com.linkedin.ugc.MemberNetworkVisibility": "PUBLIC"},
    }

    resp = requests.post("https://api.linkedin.com/v2/ugcPosts", json=payload, headers=headers, timeout=30)
    if resp.status_code not in (200, 201):
        raise RuntimeError(f"LinkedIn UGC post failed ({resp.status_code}): {resp.text[:200]}")

    post_id = resp.json().get("id") or resp.headers.get("x-restli-id", "")
    logger.info("LinkedIn post published successfully: %s", post_id)
    return str(post_id)


# ---------------------------------------------------------------------------
# Twitter / X Publishing
# ---------------------------------------------------------------------------

def publish_twitter_post(
    text: str,
    image_url_or_path: Optional[Union[str, Path]] = None,
) -> str:
    """Publish a tweet to Twitter/X via API v2."""
    bearer = os.environ.get("TWITTER_BEARER_TOKEN", "").strip()
    if not bearer:
        raise RuntimeError("Twitter bearer token (TWITTER_BEARER_TOKEN) not configured.")

    headers = {
        "Authorization": f"Bearer {bearer}",
        "Content-Type": "application/json",
    }
    payload = {"text": text[:280]}

    resp = requests.post("https://api.twitter.com/2/tweets", json=payload, headers=headers, timeout=30)
    if resp.status_code not in (200, 201):
        raise RuntimeError(f"Twitter post failed ({resp.status_code}): {resp.text[:200]}")

    tweet_id = resp.json().get("data", {}).get("id", "")
    logger.info("Twitter post published successfully: %s", tweet_id)
    return str(tweet_id)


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
    image_url_or_path: Union[str, Path],
    caption: str,
    page_id: Optional[str] = None,
) -> str:
    """Publish a photo to the Facebook Page feed. Returns post/photo ID."""
    page_id = (page_id or os.environ.get("FB_PAGE_ID", "")).strip()
    if not page_id:
        raise ValueError("FB_PAGE_ID is required for Facebook posting.")

    token = _get_facebook_page_token(page_id)

    # If it is a local file path, upload directly via multipart/form-data
    p = Path(image_url_or_path) if not str(image_url_or_path).startswith(("http://", "https://")) else None
    if p and p.exists():
        with open(p, "rb") as f:
            resp = requests.post(
                f"{GRAPH_URL}/{page_id}/photos",
                data={"caption": caption[:2200], "access_token": token},
                files={"source": f},
                timeout=120,
            )
    else:
        payload = {
            "url": str(image_url_or_path),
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
    captions: Optional[dict[str, str]] = None,
    first_comments: Optional[dict[str, str]] = None,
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
        platforms: List of platform names (e.g. ['instagram', 'facebook', 'linkedin', 'twitter']).
        caption: Default/fallback post caption.
        captions: Optional platform-specific caption mapping (e.g. {'linkedin': '...', 'instagram': '...'}).
        first_comments: Optional platform-specific first-comment mapping (e.g. {'linkedin': '#tags'}).
        image_urls: URLs or file paths of feed images.
        video_url: URL or path of reel / video.
        cover_url: Optional thumbnail cover for reels.
        title: Post headline/topic.
        hashtags: List of hashtags.
        first_comment: Optional first comment (Instagram).
        dry_run: If True, simulate all publishing without hitting APIs.

    Returns:
        Dict with execution summary and IDs per platform.
    """
    image_urls = image_urls or []
    hashtags = hashtags or []
    captions = captions or {}
    first_comments = first_comments or {}
    norm_platforms = [p.lower().strip() for p in platforms]
    results: dict[str, Any] = {}
    overall_success = True

    logger.info("Executing multi-platform publish targeting: %s (dry_run=%s)", norm_platforms, dry_run)

    # 1. Instagram
    if "instagram" in norm_platforms:
        ig_caption = captions.get("instagram") or caption
        ig_comment = first_comments.get("instagram") or first_comment or ""
        if dry_run:
            logger.info("[DRY RUN] Would publish to Instagram (Feed/Reel)")
            results["instagram"] = {"status": "simulated", "id": "dry_run_ig_id"}
        elif not is_instagram_enabled():
            logger.warning("Instagram credentials (IG_USER_ID, IG_ACCESS_TOKEN) not set. Skipping.")
            results["instagram"] = {"status": "skipped", "reason": "Credentials not configured"}
        else:
            try:
                if video_url:
                    ig_id = ig_publish_reel(Path(video_url), ig_caption, cover_path=Path(cover_url) if cover_url else None)
                elif image_urls:
                    paths = [Path(u) for u in image_urls]
                    post_res = publish_post(image_paths=paths, caption=ig_caption, alt_text=title, first_comment=ig_comment)
                    ig_id = post_res.get("media_id", "")
                else:
                    raise ValueError("No images or video URL provided for Instagram")

                results["instagram"] = {"status": "success", "id": ig_id}
            except Exception as e:
                logger.error("Instagram publish failed: %s", e)
                results["instagram"] = {"status": "failed", "error": str(e)}
                overall_success = False

    # 2. Facebook Page
    if "facebook" in norm_platforms:
        fb_caption = captions.get("facebook") or caption
        if dry_run:
            logger.info("[DRY RUN] Would publish to Facebook Page (Reel/Photo)")
            results["facebook"] = {"status": "simulated", "id": "dry_run_fb_id"}
        elif not is_facebook_enabled():
            logger.info("Facebook Page ID (FB_PAGE_ID) not configured. Skipping.")
            results["facebook"] = {"status": "skipped", "reason": "FB_PAGE_ID not configured"}
        else:
            try:
                if video_url:
                    fb_id = publish_facebook_reel(video_url, fb_caption)
                elif image_urls:
                    fb_id = publish_facebook_photo(image_urls[0], fb_caption)
                else:
                    raise ValueError("No media provided for Facebook publish")
                results["facebook"] = {"status": "success", "id": fb_id}
            except Exception as e:
                logger.error("Facebook publish failed: %s", e)
                results["facebook"] = {"status": "failed", "error": str(e)}
                overall_success = False

    # 3. LinkedIn
    if "linkedin" in norm_platforms:
        li_caption = captions.get("linkedin") or caption
        li_comment = first_comments.get("linkedin") or ""
        if dry_run:
            logger.info("[DRY RUN] Would publish to LinkedIn: %s...", li_caption[:60])
            results["linkedin"] = {"status": "simulated", "id": "dry_run_li_id"}
        elif not is_linkedin_enabled():
            logger.info("LinkedIn credentials (LINKEDIN_ACCESS_TOKEN, LINKEDIN_URN) not configured. Skipping.")
            results["linkedin"] = {"status": "skipped", "reason": "LinkedIn credentials not configured"}
        else:
            try:
                li_img = image_urls[0] if image_urls else None
                li_id = publish_linkedin_post(li_caption, image_url_or_path=li_img, first_comment=li_comment)
                results["linkedin"] = {"status": "success", "id": li_id}
            except Exception as e:
                logger.error("LinkedIn publish failed: %s", e)
                results["linkedin"] = {"status": "failed", "error": str(e)}
                overall_success = False

    # 4. Twitter / X
    if any(k in norm_platforms for k in ("twitter", "x")):
        tw_text = captions.get("twitter") or captions.get("x") or caption
        if dry_run:
            logger.info("[DRY RUN] Would publish to Twitter/X: %s...", tw_text[:60])
            results["twitter"] = {"status": "simulated", "id": "dry_run_tw_id"}
        elif not is_twitter_enabled():
            logger.info("Twitter credentials (TWITTER_BEARER_TOKEN) not configured. Skipping.")
            results["twitter"] = {"status": "skipped", "reason": "Twitter credentials not configured"}
        else:
            try:
                tw_img = image_urls[0] if image_urls else None
                tw_id = publish_twitter_post(tw_text, image_url_or_path=tw_img)
                results["twitter"] = {"status": "success", "id": tw_id}
            except Exception as e:
                logger.error("Twitter publish failed: %s", e)
                results["twitter"] = {"status": "failed", "error": str(e)}
                overall_success = False

    # 5. YouTube Shorts
    if "youtube" in norm_platforms:
        yt_caption = captions.get("youtube") or caption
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
                    description=yt_caption,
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


def publish_calendar_entry(
    entry: Any,
    image_path: Optional[Union[str, Path]] = None,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Publish a CalendarEntry using its specific platform captions and target platforms."""
    img_urls = [str(image_path)] if image_path else ([str(p) for p in getattr(entry, "image_paths", [])] or [])
    platforms = getattr(entry, "platforms", ["instagram"])
    captions = getattr(entry, "platform_captions", {})
    first_comments = getattr(entry, "platform_hashtags", {})
    default_caption = getattr(entry, "caption", "")
    title = getattr(entry, "hook", "") or getattr(entry, "topic", "")
    hashtags = getattr(entry, "hashtags", [])

    return publish_social_post(
        platforms=platforms,
        caption=default_caption,
        captions=captions,
        first_comments=first_comments,
        image_urls=img_urls,
        title=title,
        hashtags=hashtags,
        dry_run=dry_run,
    )


def publish_day_plan(
    plan: Any,
    image_paths: dict[str, Path],
    dry_run: bool = False,
) -> dict[str, Any]:
    """Publish a DayPlan across all specified platforms with Ready-to-Post Pack support."""
    from src.publishers.linkedin import publish_linkedin
    from src.publishers.x_twitter import publish_x

    date_str = plan.date.isoformat() if hasattr(plan.date, "isoformat") else str(plan.date)
    results: dict[str, Any] = {}
    overall_success = True

    # 1. LinkedIn
    if "linkedin" in plan.platforms:
        li_caption = plan.captions.get("linkedin", "")
        if li_caption:
            try:
                res = publish_linkedin(
                    caption=li_caption,
                    image_path=image_paths.get("portrait"),
                    first_comment=getattr(plan, "linkedin_first_comment", ""),
                    date_str=date_str,
                    dry_run=dry_run,
                )
                results["linkedin"] = res
            except Exception as e:
                logger.error("LinkedIn publish failed: %s", e)
                results["linkedin"] = {"success": False, "error": str(e)}
                overall_success = False

    # 2. Instagram
    if "instagram" in plan.platforms:
        ig_caption = plan.captions.get("instagram", "") or getattr(plan, "caption", "")
        portrait_path = image_paths.get("portrait")
        if ig_caption:
            if dry_run or not is_instagram_enabled():
                # Generate pack / simulated success
                results["instagram"] = {
                    "success": True,
                    "mode": "dry_run" if dry_run else "pack",
                    "status": "SIMULATED_POST",
                    "image": str(portrait_path or ""),
                }
            else:
                try:
                    if not portrait_path or not Path(portrait_path).exists():
                        raise FileNotFoundError(f"Portrait image missing for Instagram: {portrait_path}")
                    ig_res = publish_post(
                        image_paths=[Path(portrait_path)],
                        caption=ig_caption,
                        alt_text=(getattr(plan, "topic", "") or "NCode Technologies")[:500],
                        dry_run=False,
                    )
                    results["instagram"] = {
                        "success": True,
                        "mode": "api",
                        "post_id": ig_res.get("media_id", ""),
                        "permalink": ig_res.get("permalink", ""),
                        "status": "POSTED",
                    }
                except Exception as e:
                    logger.error("Instagram publish failed: %s", e)
                    results["instagram"] = {"success": False, "error": str(e)}
                    overall_success = False

    # 3. Facebook
    if "facebook" in plan.platforms:
        fb_caption = plan.captions.get("facebook", "") or getattr(plan, "caption", "")
        portrait_path = image_paths.get("portrait")
        if fb_caption:
            if dry_run or not is_facebook_enabled():
                results["facebook"] = {
                    "success": True,
                    "mode": "dry_run" if dry_run else "pack",
                    "status": "SIMULATED_POST",
                    "image": str(portrait_path or ""),
                }
            else:
                try:
                    if not portrait_path or not Path(portrait_path).exists():
                        raise FileNotFoundError(f"Portrait image missing for Facebook: {portrait_path}")
                    p_id = publish_facebook_photo(
                        image_url_or_path=Path(portrait_path),
                        caption=fb_caption,
                    )
                    results["facebook"] = {"success": True, "mode": "api", "post_id": p_id, "status": "POSTED"}
                except Exception as e:
                    logger.error("Facebook publish failed: %s", e)
                    results["facebook"] = {"success": False, "error": str(e)}
                    overall_success = False

    # 4. X (Twitter)
    if "x" in plan.platforms:
        x_tweet = getattr(plan, "tweet", "") or plan.captions.get("x", "")
        if x_tweet:
            try:
                res = publish_x(
                    tweet_text=x_tweet,
                    image_path=image_paths.get("banner"),
                    thread_tweets=getattr(plan, "thread", []),
                    date_str=date_str,
                    dry_run=dry_run,
                )
                results["x"] = res
            except Exception as e:
                logger.error("X publish failed: %s", e)
                results["x"] = {"success": False, "error": str(e)}
                overall_success = False

    return {
        "success": overall_success,
        "date": date_str,
        "results": results,
    }
