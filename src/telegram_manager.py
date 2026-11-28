"""Telegram Interactive Bot & Mobile Command Center.

Supports:
- Pre-flight notifications & interactive post approvals.
- Command listening (/post, /postnow, /skip, /schedule, /status).
- Direct delivery of image/video previews to Telegram chat.
"""
from __future__ import annotations

import logging
import os
import time
from datetime import date, datetime
from pathlib import Path
from typing import Optional, Union

import requests

from src.calendar_manager import get_upcoming_entries, get_entry_for_date
from src.instagram_api import check_token_health

logger = logging.getLogger(__name__)


def _clean_token() -> str:
    token = str(os.environ.get("TELEGRAM_BOT_TOKEN") or "").strip().strip("\"'")
    if token.lower().startswith("bot") and len(token) > 3 and token[3].isdigit():
        token = token[3:]
    return token


def _chat_id() -> str:
    return str(os.environ.get("TELEGRAM_CHAT_ID") or "").strip()


def is_telegram_enabled() -> bool:
    tok = _clean_token()
    return bool(tok and tok != "test" and _chat_id())


def _api(method: str) -> str:
    return f"https://api.telegram.org/bot{_clean_token()}/{method}"


def send_message(text: str, parse_mode: str = "HTML") -> bool:
    """Send text message to configured Telegram chat."""
    if not is_telegram_enabled():
        return False
    try:
        resp = requests.post(
            _api("sendMessage"),
            data={"chat_id": _chat_id(), "text": text[:4000], "parse_mode": parse_mode},
            timeout=30,
        )
        return resp.status_code == 200
    except Exception as e:
        logger.warning("Telegram send_message failed: %s", e)
        return False


def send_photo(photo_path: Union[str, Path], caption: str = "") -> bool:
    """Send photo with caption to configured Telegram chat."""
    if not is_telegram_enabled():
        return False
    path = Path(photo_path)
    if not path.exists():
        return send_message(f"📷 (Image not found: {path.name})\n\n{caption}")

    try:
        with path.open("rb") as f:
            resp = requests.post(
                _api("sendPhoto"),
                data={"chat_id": _chat_id(), "caption": caption[:1024]},
                files={"photo": f},
                timeout=60,
            )
            return resp.status_code == 200
    except Exception as e:
        logger.warning("Telegram send_photo failed: %s", e)
        return send_message(f"{caption}\n\n(Photo upload failed: {e})")


def send_video(video_path: Union[str, Path], caption: str = "") -> bool:
    """Send video with caption to configured Telegram chat."""
    if not is_telegram_enabled():
        return False
    path = Path(video_path)
    if not path.exists():
        return send_message(f"🎥 (Video not found: {path.name})\n\n{caption}")

    try:
        with path.open("rb") as f:
            resp = requests.post(
                _api("sendVideo"),
                data={"chat_id": _chat_id(), "caption": caption[:1024], "supports_streaming": "true"},
                files={"video": f},
                timeout=180,
            )
            return resp.status_code == 200
    except Exception as e:
        logger.warning("Telegram send_video failed: %s", e)
        return send_message(f"{caption}\n\n(Video upload failed: {e})")


def send_post_preview(
    target_date: date,
    topic: str,
    caption: str,
    platforms: list[str],
    media_path: Optional[Union[str, Path]] = None,
    is_reel: bool = False,
) -> bool:
    """Send a rich preview card with interactive approval instructions."""
    plat_str = ", ".join(platforms).title()
    header = (
        f"📋 <b>SOCIAL MEDIA POST PREVIEW</b>\n"
        f"📅 <b>Date:</b> {target_date.strftime('%A, %d %B %Y')}\n"
        f"🎯 <b>Topic:</b> {topic}\n"
        f"🚀 <b>Target Platforms:</b> {plat_str}\n\n"
        f"📝 <b>Caption Preview:</b>\n"
        f"<blockquote>{caption[:400]}...</blockquote>\n\n"
        f"⚡ <b>Commands:</b>\n"
        f"• <code>/postnow</code> — Publish immediately across all channels\n"
        f"• <code>/approve</code> — Approve for scheduled time\n"
        f"• <code>/skip</code> — Skip this post\n"
        f"• <code>/schedule</code> — View next 5 scheduled posts"
    )

    if media_path:
        p = Path(media_path)
        if p.exists():
            if is_reel or p.suffix.lower() in (".mp4", ".mov"):
                return send_video(p, caption=header[:1024])
            else:
                return send_photo(p, caption=header[:1024])

    return send_message(header)


def send_morning_digest(
    plan: Any,
    image_path: Optional[Union[str, Path]] = None,
    qa_score: float = 9.0,
) -> bool:
    """Send the 06:00 IST Executive Morning Digest with multi-platform previews & QA score."""
    dt_str = plan.date.strftime("%A, %d %B %Y") if hasattr(plan.date, "strftime") else str(plan.date)
    plat_str = ", ".join(plan.platforms).upper()
    
    header = (
        f"🌅 <b>NCODE AUTOPILOT — DAILY DIGEST (06:00 IST)</b>\n"
        f"📅 <b>Date:</b> {dt_str} · ⏰ <b>Slot:</b> {plan.time_ist} IST\n"
        f"🎯 <b>Topic:</b> {plan.topic}\n"
        f"🚀 <b>Platforms:</b> <code>{plat_str}</code>\n"
        f"🛡️ <b>QA Craft Score:</b> <b>{qa_score}/10</b> (Verified ✅)\n\n"
        f"📌 <b>Hook / Core Line:</b>\n"
        f"<i>\"{plan.hook}\"</i>\n\n"
        f"⚡ <b>Executive Commands:</b>\n"
        f"• <code>/approve</code> — Authorize auto-publish at {plan.time_ist}\n"
        f"• <code>/postnow</code> — Publish immediately across all channels\n"
        f"• <code>/regen</code> — Rerun Creative Director for new metaphor\n"
        f"• <code>/skip</code> — Hold or skip today's slot\n"
        f"• <code>/status</code> — System health & queue monitor"
    )

    if image_path:
        p = Path(image_path)
        if p.exists():
            return send_photo(p, caption=header[:1024])

    return send_message(header)


def send_comment_assistant_alerts(platform: str, comments: list[dict[str, str]]) -> bool:
    """Suggest contextual reply drafts to help meet the 60-minute response rule."""
    if not comments:
        return True

    lines = [f"💬 <b>COMMENT ASSISTANT — {platform.upper()} (Action Required)</b>\n"]
    for idx, c in enumerate(comments[:3], start=1):
        user = c.get("user", "User")
        comment_text = c.get("text", "")
        suggested = c.get("suggested_reply", "Thank you for the perspective! How is your team handling this?")
        lines.append(
            f"<b>{idx}. @{user}:</b> <i>\"{comment_text}\"</i>\n"
            f"💡 <b>Suggested Reply:</b> <code>{suggested}</code>\n"
        )

    lines.append("<i>Copy the suggested draft or reply directly in the app.</i>")
    return send_message("\n".join(lines))
    """Format and send upcoming content calendar schedule to Telegram."""
    entries = get_upcoming_entries(limit=limit)
    if not entries:
        return send_message("📅 <b>Content Calendar is empty or no upcoming posts found.</b>")

    lines = [f"📅 <b>UPCOMING SOCIAL MEDIA SCHEDULE ({len(entries)} posts)</b>\n"]
    for e in entries:
        status_icon = "🟢" if e.is_posted() else ("🟡" if e.is_pending() else "⚪")
        lines.append(
            f"{status_icon} <b>{e.date.strftime('%d %b (%a)')}</b> — <i>[{e.post_type.upper()}]</i>\n"
            f"   <b>{e.topic}</b>\n"
            f"   Platforms: {', '.join(e.platforms)} | Status: <code>{e.status}</code>\n"
        )

    lines.append("\nType <code>/status</code> for system health.")
    return send_message("\n".join(lines))


def get_latest_telegram_command(since_ts: int = 0) -> Optional[str]:
    """Poll recent commands sent to Telegram bot.

    Returns:
        'post', 'post_now', 'skip', 'schedule', 'status', or None.
    """
    if not is_telegram_enabled():
        return None

    try:
        resp = requests.get(_api("getUpdates"), params={"limit": 100, "timeout": 0}, timeout=15)
        if resp.status_code != 200:
            return None

        cmd = None
        data = resp.json().get("result", [])
        chat_filter = _chat_id()

        for u in data:
            m = u.get("message") or u.get("channel_post") or {}
            msg_chat_id = str(m.get("chat", {}).get("id"))
            msg_date = m.get("date", 0)

            # Match chat ID and timestamp
            if chat_filter and msg_chat_id != chat_filter:
                continue
            if msg_date < since_ts:
                continue

            raw_text = (m.get("text") or "").strip().lower().split("@")[0]
            if raw_text in ("/post", "/approve", "/yes"):
                cmd = "post"
            elif raw_text in ("/postnow", "/now"):
                cmd = "post_now"
            elif raw_text in ("/skip", "/reject", "/no"):
                cmd = "skip"
            elif raw_text in ("/schedule", "/plan", "/calendar"):
                cmd = "schedule"
            elif raw_text in ("/status", "/health"):
                cmd = "status"

        return cmd
    except Exception as e:
        logger.debug("Telegram getUpdates check failed: %s", e)
        return None
