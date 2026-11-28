"""LinkedIn Publisher for NCode Social Autopilot.

Supports dual modes:
- LINKEDIN_MODE=api: Autonomous Company Page post with image upload and 1st comment hashtags.
- LINKEDIN_MODE=pack: Generates a complete Ready-to-Post Pack in outputs/YYYY-MM-DD/linkedin/.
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


def is_linkedin_api_ready() -> bool:
    token = os.environ.get("LINKEDIN_ACCESS_TOKEN", "").strip()
    author_urn = (
        os.environ.get("LINKEDIN_ORGANIZATION_URN", "")
        or os.environ.get("LINKEDIN_PERSON_URN", "")
        or os.environ.get("LINKEDIN_URN", "")
    ).strip()
    return bool(token and author_urn)


def generate_linkedin_pack(
    caption: str,
    image_path: Optional[Path],
    first_comment: str,
    date_str: str,
    output_dir: Optional[Path] = None,
) -> dict[str, Any]:
    """Create a structured Ready-to-Post package when API is in pack mode."""
    target_dir = output_dir or (ROOT / "outputs" / date_str / "linkedin")
    target_dir.mkdir(parents=True, exist_ok=True)

    # 1. Copy image
    saved_img = None
    if image_path and Path(image_path).exists():
        saved_img = target_dir / "linkedin_portrait_1080x1350.jpg"
        shutil.copyfile(image_path, saved_img)

    # 2. Write Caption (verbatim, clean body)
    cap_path = target_dir / "caption.txt"
    cap_path.write_text(caption.strip(), encoding="utf-8")

    # 3. Write First Comment Hashtags
    comment_path = target_dir / "first_comment_hashtags.txt"
    comment_path.write_text(first_comment.strip(), encoding="utf-8")

    # 4. Write Execution Manifest
    manifest = {
        "platform": "linkedin",
        "date": date_str,
        "format": "portrait_1080x1350",
        "has_image": bool(saved_img),
        "has_first_comment": bool(first_comment),
        "caption_length": len(caption),
        "instructions": "1. Upload image to LinkedIn Company Page. 2. Paste caption from caption.txt. 3. Immediately post first_comment_hashtags.txt as first comment."
    }
    manifest_path = target_dir / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    logger.info("LinkedIn Ready-to-Post Pack created at: %s", target_dir)
    return {
        "success": True,
        "mode": "pack",
        "status": "PACK_GENERATED",
        "pack_dir": str(target_dir),
        "manifest": manifest,
    }


def publish_linkedin(
    caption: str,
    image_path: Optional[Path] = None,
    first_comment: str = "",
    date_str: str = "",
    dry_run: bool = False,
) -> dict[str, Any]:
    """Publish to LinkedIn Company Page or fall back to Ready-to-Post Pack."""
    mode = os.environ.get("LINKEDIN_MODE", "auto").lower()

    if dry_run:
        logger.info("[DRY-RUN] Simulating LinkedIn publish (%d chars, first comment=%s)", len(caption), bool(first_comment))
        pack = generate_linkedin_pack(caption, image_path, first_comment, date_str or "dry-run")
        pack["status"] = "DRY_RUN_SUCCESS"
        return pack

    # Check if API is available and requested
    if mode == "api" or (mode == "auto" and is_linkedin_api_ready()):
        token = os.environ.get("LINKEDIN_ACCESS_TOKEN", "").strip()
        author_urn = (
            os.environ.get("LINKEDIN_ORGANIZATION_URN", "")
            or os.environ.get("LINKEDIN_PERSON_URN", "")
            or os.environ.get("LINKEDIN_URN", "")
        ).strip()
        if not author_urn.startswith("urn:li:"):
            author_urn = f"urn:li:organization:{author_urn}"

        headers = {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "X-Restli-Protocol-Version": "2.0.0",
        }

        # Step 1: Upload image if present
        asset_urn = None
        if image_path and Path(image_path).exists():
            try:
                reg_payload = {
                    "registerUploadRequest": {
                        "recipes": ["urn:li:digitalmediaRecipe:feedshare-image"],
                        "owner": author_urn,
                        "serviceRelationships": [{"relationshipType": "OWNER", "identifier": "urn:li:userGeneratedContent"}],
                    }
                }
                reg_res = requests.post("https://api.linkedin.com/v2/assets?action=registerUpload", json=reg_payload, headers=headers, timeout=30)
                if reg_res.status_code in (200, 201):
                    reg_data = reg_res.json()
                    upload_url = reg_data["value"]["uploadMechanism"]["com.linkedin.digitalmedia.uploading.MediaUploadHttpRequest"]["uploadUrl"]
                    asset_urn = reg_data["value"]["asset"]
                    with open(image_path, "rb") as f:
                        requests.post(upload_url, data=f.read(), headers={"Authorization": f"Bearer {token}"}, timeout=60)
            except Exception as e:
                logger.warning("LinkedIn image upload failed (%s); posting text-only.", e)

        # Step 2: Create UGC Post
        media_spec = [{"status": "READY", "description": {"text": "NCode Social Post"}, "media": asset_urn, "title": {"text": "NCode Update"}}] if asset_urn else []
        ugc_payload = {
            "author": author_urn,
            "lifecycleState": "PUBLISHED",
            "specificContent": {
                "com.linkedin.ugc.ShareContent": {
                    "shareCommentary": {"text": caption},
                    "shareMediaCategory": "IMAGE" if asset_urn else "NONE",
                    "media": media_spec,
                }
            },
            "visibility": {"com.linkedin.ugc.MemberNetworkVisibility": "PUBLIC"},
        }
        res = requests.post("https://api.linkedin.com/v2/ugcPosts", json=ugc_payload, headers=headers, timeout=30)
        if res.status_code not in (200, 201):
            logger.warning("LinkedIn API failed (%d: %s); degrading to Ready-to-Post Pack.", res.status_code, res.text[:200])
            return generate_linkedin_pack(caption, image_path, first_comment, date_str or "fallback")

        post_id = res.json().get("id") or res.headers.get("x-restli-id", "")

        # Step 3: First Comment Hashtags
        if first_comment and post_id:
            try:
                comment_payload = {
                    "actor": author_urn,
                    "object": post_id,
                    "message": {"text": first_comment},
                }
                requests.post("https://api.linkedin.com/v2/socialActions/" + post_id + "/comments", json=comment_payload, headers=headers, timeout=20)
            except Exception as e:
                logger.warning("LinkedIn first-comment failed (%s)", e)

        return {"success": True, "mode": "api", "post_id": str(post_id), "status": "POSTED"}

    # Fallback to Ready-to-Post Pack
    return generate_linkedin_pack(caption, image_path, first_comment, date_str or "unconfigured")
