"""Persistent storage for posted log and insights data."""
from __future__ import annotations

import json
import logging
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Optional

logger = logging.getLogger(__name__)

ROOT = Path(__file__).resolve().parent.parent
LOG_PATH = ROOT / "data" / "posted_log.json"
INSIGHTS_PATH = ROOT / "data" / "insights.json"


# ---------------------------------------------------------------------------
# Posted log
# ---------------------------------------------------------------------------

def _load_log() -> list[dict]:
    if not LOG_PATH.exists():
        return []
    try:
        with LOG_PATH.open("r", encoding="utf-8") as fh:
            data = json.load(fh)
            return data if isinstance(data, list) else []
    except (json.JSONDecodeError, OSError) as e:
        logger.error("Failed to read posted_log.json: %s", e)
        return []


def _save_log(entries: list[dict]) -> None:
    LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    with LOG_PATH.open("w", encoding="utf-8") as fh:
        json.dump(entries, fh, indent=2, default=str)


def already_posted_today(target: date) -> bool:
    """Return True if any entry in the log has date == target."""
    entries = _load_log()
    target_str = target.isoformat()
    return any(e.get("date") == target_str for e in entries)


def get_recent_topics(days: int = 30, reference_date: Optional[date] = None) -> set[str]:
    """Return topic IDs posted in the last `days` days."""
    entries = _load_log()
    ref = reference_date or date.today()
    cutoff = ref - timedelta(days=days)
    result: set[str] = set()
    for e in entries:
        try:
            d = date.fromisoformat(e["date"])
            if d >= cutoff:
                result.add(e.get("topic", ""))
        except (KeyError, ValueError):
            pass
    return result


def get_last_hashtag_set() -> Optional[set[str]]:
    """Return hashtags from the most recent post, or None."""
    entries = _load_log()
    if not entries:
        return None
    last = entries[-1]
    return set(last.get("hashtags", []))


def save_post_entry(entry: dict) -> None:
    """Append a new entry to the log."""
    entries = _load_log()
    entries.append(entry)
    _save_log(entries)
    logger.info("Saved post to log: %s", entry.get("topic"))


def cleanup_old_images(retention_days: int = 30) -> None:
    """Remove generated images older than retention_days from assets/generated/."""
    gen_dir = ROOT / "assets" / "generated"
    if not gen_dir.exists():
        return
    cutoff = datetime.now().timestamp() - retention_days * 86400
    removed = 0
    for f in gen_dir.iterdir():
        if f.is_file() and f.stat().st_mtime < cutoff:
            f.unlink()
            removed += 1
    if removed:
        logger.info("Cleaned up %d old generated images.", removed)


# ---------------------------------------------------------------------------
# Insights storage
# ---------------------------------------------------------------------------

def load_insights() -> dict[str, Any]:
    if not INSIGHTS_PATH.exists():
        return {}
    try:
        with INSIGHTS_PATH.open("r", encoding="utf-8") as fh:
            return json.load(fh)
    except (json.JSONDecodeError, OSError) as e:
        logger.error("Failed to read insights.json: %s", e)
        return {}


def save_insights(data: dict[str, Any]) -> None:
    INSIGHTS_PATH.parent.mkdir(parents=True, exist_ok=True)
    with INSIGHTS_PATH.open("w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=2, default=str)


def get_pillar_weights() -> dict[str, float]:
    insights = load_insights()
    return insights.get("pillar_weights", {})


def get_hook_style_weights() -> dict[str, float]:
    insights = load_insights()
    return insights.get("hook_style_weights", {})


def update_pillar_weights(new_weights: dict[str, float]) -> None:
    insights = load_insights()
    insights["pillar_weights"] = new_weights
    insights["last_updated"] = datetime.now(timezone.utc).isoformat()
    save_insights(insights)


def get_all_log_entries() -> list[dict]:
    return _load_log()
