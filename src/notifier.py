"""Telegram notification helper (optional — silently skips if not configured).

Supports:
- HTML text messages via sendMessage
- High-res photo uploads via multipart sendPhoto (for mobile visual approval)
- Token expiry alerts & weekly growth reports
"""
from __future__ import annotations

import html
import json
import logging
import os
import urllib.error
import urllib.parse
import urllib.request
import uuid
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)


def _send_telegram(text: str) -> None:
    bot_token = os.environ.get("TELEGRAM_BOT_TOKEN", "")
    chat_id = os.environ.get("TELEGRAM_CHAT_ID", "")
    if not bot_token or not chat_id:
        return  # Not configured — silent skip

    url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
    payload = {"chat_id": chat_id, "text": text, "parse_mode": "HTML"}
    data = json.dumps(payload).encode()
    req = urllib.request.Request(
        url, data=data, headers={"Content-Type": "application/json"}, method="POST"
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            resp.read()
        logger.info("Telegram text notification sent.")
    except Exception as e:
        logger.warning("Telegram notification failed: %s", e)


def _send_telegram_photo(image_path: Path, caption: str) -> bool:
    """Send an image directly to Telegram via sendPhoto with multipart/form-data."""
    bot_token = os.environ.get("TELEGRAM_BOT_TOKEN", "")
    chat_id = os.environ.get("TELEGRAM_CHAT_ID", "")
    if not bot_token or not chat_id or not image_path.exists():
        return False

    url = f"https://api.telegram.org/bot{bot_token}/sendPhoto"
    boundary = f"----FormBoundary{uuid.uuid4().hex}"
    lines: list[bytes] = []

    # chat_id
    lines.append(f"--{boundary}".encode())
    lines.append(b'Content-Disposition: form-data; name="chat_id"\r\n')
    lines.append(chat_id.encode())

    # parse_mode
    lines.append(f"--{boundary}".encode())
    lines.append(b'Content-Disposition: form-data; name="parse_mode"\r\n')
    lines.append(b"HTML")

    # caption (max 1024 chars for Telegram photo captions)
    clean_caption = caption[:1000]
    lines.append(f"--{boundary}".encode())
    lines.append(b'Content-Disposition: form-data; name="caption"\r\n')
    lines.append(clean_caption.encode("utf-8"))

    # photo file
    try:
        photo_bytes = image_path.read_bytes()
    except Exception as e:
        logger.warning("Failed to read image %s for Telegram: %s", image_path, e)
        return False

    lines.append(f"--{boundary}".encode())
    lines.append(f'Content-Disposition: form-data; name="photo"; filename="{image_path.name}"'.encode())
    lines.append(b"Content-Type: image/jpeg\r\n")
    lines.append(photo_bytes)

    # closing boundary
    lines.append(f"--{boundary}--\r\n".encode())

    body = b"\r\n".join(lines)
    content_type = f"multipart/form-data; boundary={boundary}"

    req = urllib.request.Request(
        url,
        data=body,
        headers={"Content-Type": content_type, "Content-Length": str(len(body))},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            resp.read()
        logger.info("Telegram photo notification sent successfully: %s", image_path.name)
        return True
    except Exception as e:
        logger.warning("Telegram sendPhoto failed: %s; falling back to text", e)
        return False


def notify_success(
    topic: str,
    pillar: str,
    permalink: Optional[str],
    is_dry_run: bool = False,
) -> None:
    safe_topic = html.escape(topic or "unknown")
    safe_pillar = html.escape(pillar or "unknown")
    if is_dry_run:
        msg = (
            f"🧪 <b>[DRY RUN] NCode Technologies Social Media Agent</b>\n"
            f"Topic: {safe_topic}\n"
            f"Pillar: {safe_pillar}\n"
            f"No post was published."
        )
    else:
        link_text = f'\n<a href="{permalink}">View post</a>' if permalink else ""
        msg = (
            f"✅ <b>NCode Technologies Bot — Post Published</b>\n"
            f"Topic: {safe_topic}\n"
            f"Pillar: {safe_pillar}{link_text}"
        )
    _send_telegram(msg)


def notify_failure(error: str, topic: str = "") -> None:
    safe_topic = html.escape(topic or "unknown")
    safe_error = html.escape(str(error)[:400])
    msg = (
        f"❌ <b>NCode Technologies Social Media Agent — Post FAILED</b>\n"
        f"Topic: {safe_topic}\n"
        f"Error: {safe_error}"
    )
    _send_telegram(msg)


def notify_approval_pending(
    topic: str,
    caption: str,
    image_path: str,
) -> None:
    safe_topic = html.escape(topic or "unknown")
    safe_caption = html.escape(caption[:450])
    path = Path(image_path) if image_path else None
    image_name = html.escape(path.name) if path else "N/A"

    # Photo caption format (concise, high-impact)
    photo_caption = (
        f"🔔 <b>NCode Technologies Post Approval Needed</b>\n\n"
        f"<b>Topic:</b> {safe_topic}\n"
        f"<b>Preview:</b>\n{safe_caption}…\n\n"
        f"👉 Run 'approve' workflow to publish to Instagram."
    )

    # Attempt to send the actual high-res photo first if file exists
    if path and path.exists():
        if _send_telegram_photo(path, photo_caption):
            return

    # Text fallback
    msg = (
        f"🔔 <b>NCode Technologies Social Media Agent — Approval Needed</b>\n"
        f"Topic: {safe_topic}\n"
        f"Image: <code>{image_name}</code>\n\n"
        f"Caption preview:\n{safe_caption}…\n\n"
        f"👉 Run the 'approve' workflow_dispatch to publish."
    )
    _send_telegram(msg)


def notify_token_expiry_warning(days_left: int) -> None:
    """Send an alert when Instagram Access Token is nearing expiration."""
    msg = (
        f"⚠️ <b>NCode Technologies Instagram Token Alert</b>\n\n"
        f"Your Instagram Graph API Access Token will expire in <b>{days_left} days</b>.\n"
        f"Please regenerate a 60-day Long-Lived Token at developers.facebook.com to avoid auto-posting interruptions."
    )
    _send_telegram(msg)


def notify_weekly_growth(report_summary: str) -> None:
    """Send weekly performance insights and reach summary."""
    safe_summary = html.escape(report_summary[:900])
    msg = (
        f"📈 <b>NCode Technologies Social Media Agent — Weekly Reach Report</b>\n\n"
        f"{safe_summary}\n\n"
        f"Algorithms and hook styles adjusted for maximum reach."
    )
    _send_telegram(msg)
