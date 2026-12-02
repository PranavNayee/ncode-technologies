"""Instagram Graph API client.

Supports:
  - Single image posts
  - Carousel posts (child containers)
  - Container status polling
  - Retries with exponential backoff
  - First-comment posting (silent skip if permission absent)
"""
from __future__ import annotations

import json
import logging
import os
import ssl
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)

BASE_URL = "https://graph.facebook.com/v19.0"
GITHUB_RAW = "https://raw.githubusercontent.com"


def _ssl_context() -> ssl.SSLContext:
    """Return default TLS context using certifi CA bundle when available (fixes macOS Python SSL)."""
    try:
        import certifi
        return ssl.create_default_context(cafile=certifi.where())
    except ImportError:
        return ssl.create_default_context()


def _get_credentials() -> tuple[str, str]:
    """Read IG_USER_ID and IG_ACCESS_TOKEN from environment."""
    user_id = os.environ.get("IG_USER_ID", "")
    token = os.environ.get("IG_ACCESS_TOKEN", "")
    if not user_id or not token:
        raise EnvironmentError(
            "IG_USER_ID and IG_ACCESS_TOKEN must be set as environment variables."
        )
    return user_id, token


def _api_post(
    endpoint: str,
    params: dict,
    retries: int = 5,
    backoff_base: int = 2,
) -> dict:
    """POST to the Graph API with retry + exponential backoff."""
    token = os.environ.get("IG_ACCESS_TOKEN", "")
    params["access_token"] = token

    url = f"{BASE_URL}/{endpoint}"
    data = urllib.parse.urlencode(params).encode()

    for attempt in range(1, retries + 1):
        try:
            req = urllib.request.Request(url, data=data, method="POST")
            with urllib.request.urlopen(req, timeout=30, context=_ssl_context()) as resp:
                result = json.loads(resp.read().decode())
                return result
        except urllib.error.HTTPError as e:
            body = e.read().decode("utf-8", errors="ignore")
            try:
                err_json = json.loads(body)
            except json.JSONDecodeError:
                err_json = {"message": body}

            code = err_json.get("error", {}).get("code", 0)
            msg = err_json.get("error", {}).get("message", "Unknown error")

            # Token expired — do not retry
            if code in (190, 102):
                raise RuntimeError(f"Instagram token expired or invalid: {msg}")

            # Rate limit — wait longer
            if code == 4 or "rate limit" in msg.lower():
                wait = 60 * attempt
                logger.warning("Rate limited. Waiting %ds before retry %d.", wait, attempt)
                time.sleep(wait)
                continue

            logger.warning("API error (attempt %d/%d): [%d] %s", attempt, retries, code, msg)
            if attempt == retries:
                raise RuntimeError(f"Graph API error after {retries} attempts: {msg}")

        except Exception as e:
            logger.warning("Network error (attempt %d/%d): %s", attempt, retries, e)
            if attempt == retries:
                raise

        wait = backoff_base ** attempt
        logger.info("Retrying in %ds…", wait)
        time.sleep(wait)

    raise RuntimeError("API call failed after all retries.")


def _api_get(endpoint: str, params: dict) -> dict:
    token = os.environ.get("IG_ACCESS_TOKEN", "")
    params["access_token"] = token
    qs = urllib.parse.urlencode(params)
    url = f"{BASE_URL}/{endpoint}?{qs}"
    with urllib.request.urlopen(url, timeout=30, context=_ssl_context()) as resp:
        return json.loads(resp.read().decode())


def _build_raw_url(image_path: Path) -> str:
    """Build raw.githubusercontent.com URL for committed image.

    Expects GITHUB_REPOSITORY (owner/repo) and GITHUB_REF_NAME env vars,
    which are automatically set in GitHub Actions.
    """
    repo = os.environ.get("GITHUB_REPOSITORY", "")
    branch = os.environ.get("GITHUB_REF_NAME", "main")
    if not repo:
        raise EnvironmentError("GITHUB_REPOSITORY env var not set.")

    # Path relative to repo root
    root = Path(__file__).resolve().parent.parent
    rel = image_path.relative_to(root)
    return f"{GITHUB_RAW}/{repo}/{branch}/{rel}"


def _poll_until_200(url: str, max_wait: int = 120) -> bool:
    """Poll a URL until it returns HTTP 200 (image is live on GitHub)."""
    for attempt in range(max_wait // 5):
        try:
            req = urllib.request.Request(url, method="HEAD")
            with urllib.request.urlopen(req, timeout=10, context=_ssl_context()) as resp:
                if resp.status == 200:
                    logger.info("Image URL is live: %s", url)
                    return True
        except Exception:
            pass
        time.sleep(5)
    logger.warning("Image URL did not become available within %ds: %s", max_wait, url)
    return False


def _poll_container_status(
    container_id: str,
    user_id: str,
    max_attempts: int = 60,
    poll_interval: int = 5,
) -> bool:
    """Poll container status_code until FINISHED or error."""
    for attempt in range(max_attempts):
        try:
            result = _api_get(
                container_id,
                {"fields": "status_code,status"}
            )
            status = result.get("status_code", "")
            logger.debug("Container %s status: %s (attempt %d)", container_id, status, attempt + 1)

            if status == "FINISHED":
                return True
            elif status in ("ERROR", "EXPIRED"):
                logger.error("Container %s failed with status: %s", container_id, status)
                return False
        except Exception as e:
            logger.warning("Container poll error: %s", e)

        time.sleep(poll_interval)

    logger.error("Container %s did not finish within timeout.", container_id)
    return False


def _create_single_container(
    user_id: str,
    image_url: str,
    caption: str,
    alt_text: str,
) -> str:
    """Create a single-image media container. Returns container ID."""
    result = _api_post(
        f"{user_id}/media",
        {
            "image_url": image_url,
            "caption": caption,
            "alt_text": alt_text,
        },
    )
    container_id = result.get("id")
    if not container_id:
        raise RuntimeError(f"No container ID in response: {result}")
    logger.info("Created single container: %s", container_id)
    return container_id


def _create_child_container(user_id: str, image_url: str) -> str:
    """Create a carousel child media container. Returns container ID."""
    result = _api_post(
        f"{user_id}/media",
        {
            "image_url": image_url,
            "is_carousel_item": "true",
        },
    )
    container_id = result.get("id")
    if not container_id:
        raise RuntimeError(f"No child container ID: {result}")
    logger.info("Created child container: %s", container_id)
    return container_id


def _create_carousel_container(
    user_id: str,
    child_ids: list[str],
    caption: str,
    alt_text: str,
) -> str:
    """Create a carousel container. Returns container ID."""
    result = _api_post(
        f"{user_id}/media",
        {
            "media_type": "CAROUSEL",
            "children": ",".join(child_ids),
            "caption": caption,
            "alt_text": alt_text,
        },
    )
    container_id = result.get("id")
    if not container_id:
        raise RuntimeError(f"No carousel container ID: {result}")
    logger.info("Created carousel container: %s", container_id)
    return container_id


def _create_reel_container(
    user_id: str,
    video_url: str,
    caption: str,
    cover_url: Optional[str] = None,
    share_to_feed: bool = True,
) -> str:
    """Create a Reel video container. Returns container ID."""
    params: dict = {
        "media_type": "REELS",
        "video_url": video_url,
        "caption": caption[:2200],
        "share_to_feed": "true" if share_to_feed else "false",
    }
    if cover_url:
        params["cover_url"] = cover_url
    result = _api_post(f"{user_id}/media", params)
    container_id = result.get("id")
    if not container_id:
        raise RuntimeError(f"No Reel container ID: {result}")
    logger.info("Created Reel container: %s", container_id)
    return container_id


def _publish_container(user_id: str, container_id: str) -> dict:
    """Publish a ready container. Returns the published media object."""
    result = _api_post(
        f"{user_id}/media_publish",
        {"creation_id": container_id},
    )
    media_id = result.get("id")
    if not media_id:
        raise RuntimeError(f"No media_id in publish response: {result}")
    logger.info("Published media: %s", media_id)
    return result


def _get_permalink(media_id: str) -> Optional[str]:
    """Fetch permalink for a published media object."""
    try:
        result = _api_get(media_id, {"fields": "permalink"})
        return result.get("permalink")
    except Exception as e:
        logger.warning("Could not fetch permalink: %s", e)
        return None


def _post_first_comment(media_id: str, comment_text: str) -> None:
    """Post the first comment on a media object (best-effort)."""
    if not comment_text.strip():
        return
    try:
        user_id, _ = _get_credentials()
        _api_post(
            f"{media_id}/comments",
            {"message": comment_text},
        )
        logger.info("Posted first comment on %s", media_id)
    except Exception as e:
        logger.info("First comment skipped (permission may be absent): %s", e)


# ---------------------------------------------------------------------------
# Public publish interface
# ---------------------------------------------------------------------------

def publish_post(
    image_paths: list[Path],
    caption: str,
    alt_text: str,
    first_comment: str = "",
    dry_run: bool = False,
) -> dict:
    """Publish a single or carousel post to Instagram.

    Returns:
        dict with keys: media_id, permalink, is_carousel
    """
    user_id, _ = _get_credentials()

    if dry_run:
        logger.info("[DRY RUN] Would publish %d image(s).", len(image_paths))
        logger.info("[DRY RUN] Caption:\n%s", caption)
        return {"media_id": "DRY_RUN", "permalink": None, "is_carousel": len(image_paths) > 1}

    if not image_paths:
        raise ValueError("No images provided for publishing.")

    # Build raw GitHub URLs and wait for them to be live
    image_urls: list[str] = []
    for path in image_paths:
        url = _build_raw_url(path)
        logger.info("Waiting for image to be available: %s", url)
        if not _poll_until_200(url):
            logger.warning("Image may not be fully available yet, proceeding anyway.")
        image_urls.append(url)

    if len(image_paths) == 1:
        # Single image
        container_id = _create_single_container(user_id, image_urls[0], caption, alt_text)
        if not _poll_container_status(container_id, user_id):
            raise RuntimeError(f"Container {container_id} failed to reach FINISHED status.")
        result = _publish_container(user_id, container_id)
        media_id = result["id"]
        permalink = _get_permalink(media_id)
        _post_first_comment(media_id, first_comment)
        return {"media_id": media_id, "permalink": permalink, "is_carousel": False}

    else:
        # Carousel
        child_ids: list[str] = []
        for url in image_urls:
            cid = _create_child_container(user_id, url)
            # Poll each child
            if not _poll_container_status(cid, user_id):
                raise RuntimeError(f"Child container {cid} failed.")
            child_ids.append(cid)

        carousel_id = _create_carousel_container(user_id, child_ids, caption, alt_text)
        if not _poll_container_status(carousel_id, user_id):
            raise RuntimeError(f"Carousel container {carousel_id} failed.")

        result = _publish_container(user_id, carousel_id)
        media_id = result["id"]
        permalink = _get_permalink(media_id)
        _post_first_comment(media_id, first_comment)
        return {"media_id": media_id, "permalink": permalink, "is_carousel": True}


def publish_reel(
    video_path: Path,
    caption: str,
    cover_path: Optional[Path] = None,
    share_to_feed: bool = True,
    first_comment: str = "",
    dry_run: bool = False,
) -> dict:
    """Publish a vertical video Reel to Instagram Reels.

    Returns:
        dict with keys: media_id, permalink, is_reel (True)
    """
    user_id, _ = _get_credentials()

    if dry_run:
        logger.info("[DRY RUN] Would publish Reel: %s", video_path)
        logger.info("[DRY RUN] Caption:\n%s", caption)
        return {"media_id": "DRY_RUN_REEL", "permalink": None, "is_reel": True}

    if not video_path.exists():
        raise FileNotFoundError(f"Reel video not found: {video_path}")

    # Build raw URL
    video_url = _build_raw_url(video_path)
    if not _poll_until_200(video_url):
        logger.warning("Video may not be fully available on GitHub yet, proceeding.")

    cover_url = None
    if cover_path and cover_path.exists():
        cover_url = _build_raw_url(cover_path)
        _poll_until_200(cover_url)

    container_id = _create_reel_container(
        user_id=user_id,
        video_url=video_url,
        caption=caption,
        cover_url=cover_url,
        share_to_feed=share_to_feed,
    )

    # Poll status (Reel videos may take up to 2-3 minutes to transcode on Instagram's backend)
    if not _poll_container_status(container_id, user_id, max_attempts=48, poll_interval=10):
        raise RuntimeError(f"Reel container {container_id} failed to finish processing.")

    result = _publish_container(user_id, container_id)
    media_id = result["id"]
    permalink = _get_permalink(media_id)
    _post_first_comment(media_id, first_comment)
    return {"media_id": media_id, "permalink": permalink, "is_reel": True}


def check_token_health() -> dict:
    """Verify Instagram Access Token validity and remaining lifetime.

    Returns dict with keys: is_valid, days_left, scopes, error.
    Triggers Telegram alert if token expires in <= 10 days.
    """
    token = os.environ.get("IG_ACCESS_TOKEN", "")
    if not token:
        return {"is_valid": False, "error": "No token in environment"}

    try:
        url = f"https://graph.facebook.com/debug_token?input_token={token}&access_token={token}"
        req = urllib.request.Request(url, method="GET")
        with urllib.request.urlopen(req, timeout=15, context=_ssl_context()) as resp:
            data = json.loads(resp.read().decode()).get("data", {})

        is_valid = data.get("is_valid", False)
        expires_at = data.get("expires_at", 0)
        days_left = int((expires_at - time.time()) / 86400) if expires_at > 0 else 999

        if is_valid and 0 < days_left <= 10:
            logger.warning("Instagram token will expire in %d days!", days_left)
            try:
                from src.notifier import notify_token_expiry_warning
                notify_token_expiry_warning(days_left)
            except Exception as e:
                logger.warning("Failed to send token expiry warning: %s", e)

        return {
            "is_valid": is_valid,
            "days_left": days_left,
            "scopes": data.get("scopes", []),
            "app_id": data.get("app_id", ""),
        }
    except Exception as e:
        logger.warning("Could not check token health: %s", e)
        return {"is_valid": False, "error": str(e)}
