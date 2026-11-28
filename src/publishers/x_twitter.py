"""X (Twitter) Publisher for NCode Social Autopilot.

Supports dual modes:
- X_MODE=api: Autonomous tweet + banner image + thread chain via X API v2.
- X_MODE=pack: Generates a complete Ready-to-Post Pack in outputs/YYYY-MM-DD/x/.
"""
from __future__ import annotations

import json
import logging
import os
import shutil
from pathlib import Path
from typing import Any, Optional

import requests

logger = logging.getLogger(__name__)

ROOT = Path(__file__).resolve().parent.parent.parent


def is_x_api_ready() -> bool:
    bearer = os.environ.get("TWITTER_BEARER_TOKEN", "").strip()
    api_key = os.environ.get("TWITTER_API_KEY", "").strip()
    token = os.environ.get("TWITTER_ACCESS_TOKEN", "").strip()
    return bool(bearer or (api_key and token))


def generate_x_pack(
    tweet_text: str,
    image_path: Optional[Path],
    thread_tweets: Optional[list[str]],
    date_str: str,
    output_dir: Optional[Path] = None,
) -> dict[str, Any]:
    """Create a structured Ready-to-Post package for X."""
    target_dir = output_dir or (ROOT / "outputs" / date_str / "x")
    target_dir.mkdir(parents=True, exist_ok=True)

    # 1. Copy Banner image
    saved_img = None
    if image_path and Path(image_path).exists():
        saved_img = target_dir / "x_banner_1600x900.jpg"
        shutil.copyfile(image_path, saved_img)

    # 2. Write Tweet 1
    t1_path = target_dir / "tweet_1.txt"
    t1_path.write_text(tweet_text.strip(), encoding="utf-8")

    # 3. Write Thread Chain if present
    thread_path = None
    if thread_tweets:
        thread_path = target_dir / "thread_chain.txt"
        thread_content = "\n\n---\n\n".join(thread_tweets)
        thread_path.write_text(thread_content.strip(), encoding="utf-8")

    # 4. Write Execution Manifest
    manifest = {
        "platform": "x",
        "date": date_str,
        "format": "banner_1600x900",
        "has_image": bool(saved_img),
        "is_thread": bool(thread_tweets),
        "thread_length": len(thread_tweets) if thread_tweets else 0,
        "instructions": (
            "1. Upload x_banner_1600x900.jpg to X. 2. Post tweet_1.txt. "
            + ("3. Post thread_chain.txt sequentially as replies." if thread_tweets else "")
        )
    }
    manifest_path = target_dir / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    logger.info("X Ready-to-Post Pack created at: %s", target_dir)
    return {
        "success": True,
        "mode": "pack",
        "status": "PACK_GENERATED",
        "pack_dir": str(target_dir),
        "manifest": manifest,
    }


def publish_x(
    tweet_text: str,
    image_path: Optional[Path] = None,
    thread_tweets: Optional[list[str]] = None,
    date_str: str = "",
    dry_run: bool = False,
) -> dict[str, Any]:
    """Publish to X (Twitter) or fall back to Ready-to-Post Pack."""
    mode = os.environ.get("X_MODE", "auto").lower()

    if dry_run:
        logger.info("[DRY-RUN] Simulating X publish (%d chars, thread=%d)", len(tweet_text), len(thread_tweets or []))
        pack = generate_x_pack(tweet_text, image_path, thread_tweets, date_str or "dry-run")
        pack["status"] = "DRY_RUN_SUCCESS"
        return pack

    # Check if API is ready and requested
    if mode == "api" or (mode == "auto" and is_x_api_ready()):
        bearer = os.environ.get("TWITTER_BEARER_TOKEN", "").strip()
        headers = {
            "Authorization": f"Bearer {bearer}",
            "Content-Type": "application/json",
        }
        # Post Tweet 1
        payload = {"text": tweet_text[:280]}
        try:
            res = requests.post("https://api.twitter.com/2/tweets", json=payload, headers=headers, timeout=30)
            if res.status_code in (200, 201):
                t1_id = res.json().get("data", {}).get("id", "")
                last_id = t1_id
                posted_ids = [t1_id]

                # Thread replies
                if thread_tweets:
                    for reply in thread_tweets:
                        r_payload = {"text": reply[:280], "reply": {"in_reply_to_tweet_id": last_id}}
                        r_res = requests.post("https://api.twitter.com/2/tweets", json=r_payload, headers=headers, timeout=30)
                        if r_res.status_code in (200, 201):
                            last_id = r_res.json().get("data", {}).get("id", "")
                            posted_ids.append(last_id)

                return {"success": True, "mode": "api", "post_ids": posted_ids, "status": "POSTED"}
            else:
                logger.warning("X API returned %d (%s); falling back to Pack.", res.status_code, res.text[:200])
        except Exception as e:
            logger.warning("X API connection failed (%s); falling back to Pack.", e)

    return generate_x_pack(tweet_text, image_path, thread_tweets, date_str or "unconfigured")
