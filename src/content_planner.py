"""Content planner: pick the right topic for a given date.

Priority order:
  1. Festival / special day (from festivals engine)
  2. Weekly content calendar (config/content_plan.yaml)
     - Rotate topics so none repeats within 30 days
     - Re-weight toward best-performing pillars (from insights.json)
"""
from __future__ import annotations

import logging
import random
from datetime import date
from typing import Any, Optional

from src.festivals import FestivalEntry, get_top_festival
from src.storage import get_recent_topics
from src.utils import load_content_plan

logger = logging.getLogger(__name__)


WEEKDAY_NAMES = [
    "Monday", "Tuesday", "Wednesday", "Thursday",
    "Friday", "Saturday", "Sunday",
]


class ContentPlan:
    """Resolved content plan for a single posting run."""

    def __init__(
        self,
        content_type: str,       # "festival", "tip_carousel", "single_image", "carousel", "reel"
        pillar: str,
        topic_id: str,
        topic_title: str,
        topic_data: dict,
        festival: Optional[FestivalEntry] = None,
        is_carousel: bool = False,
        calendar_entry: Optional[Any] = None,
    ) -> None:
        self.content_type = content_type
        self.pillar = pillar
        self.topic_id = topic_id
        self.topic_title = topic_title
        self.topic_data = topic_data
        self.festival = festival
        self.is_carousel = is_carousel
        self.calendar_entry = calendar_entry

    def to_dict(self) -> dict:
        d: dict[str, Any] = {
            "content_type": self.content_type,
            "pillar": self.pillar,
            "topic_id": self.topic_id,
            "topic_title": self.topic_title,
            "topic_data": self.topic_data,
            "is_carousel": self.is_carousel,
        }
        if self.festival:
            d["festival"] = self.festival.to_dict()
        if self.calendar_entry and hasattr(self.calendar_entry, "to_dict"):
            d["calendar_entry"] = self.calendar_entry.to_dict()
        return d

    def __repr__(self) -> str:
        return f"<ContentPlan pillar={self.pillar!r} topic={self.topic_id!r}>"


def _pick_topic(
    topics: list[dict],
    recent_topics: set[str],
    pillar: str,
) -> dict:
    """Pick the first topic not in recent_topics; fall back to any topic."""
    available = [t for t in topics if t.get("id") not in recent_topics]
    if not available:
        logger.warning(
            "All %s topics used in last 30 days — resetting rotation.", pillar
        )
        available = topics

    # Slight random shuffle within available to avoid always picking index 0
    random.shuffle(available)
    chosen = available[0]
    logger.info("Picked topic: %s (%s)", chosen.get("id"), pillar)
    return chosen


def plan_content(
    target: date,
    force_topic: Optional[str] = None,
    advance_days: int = 1,
    sheet_path: Optional[str] = None,
) -> ContentPlan:
    """Return the ContentPlan for target date.

    Args:
        target: Date to plan for.
        force_topic: If set, override the automatic selection with this topic ID.
        advance_days: Lookahead window for major festival advance wishes.
        sheet_path: Optional explicit path to Excel or CSV content calendar.
    """
    # -------------------------------------------------------------------
    # -2. Festival check (Major holidays take precedence over normal scheduled posts)
    # -------------------------------------------------------------------
    festival = get_top_festival(target, advance_days=advance_days)
    if festival and not force_topic:
        return ContentPlan(
            content_type="single_image",
            pillar="festival",
            topic_id=f"festival_{festival.id}",
            topic_title=festival.name,
            topic_data=festival.to_dict(),
            festival=festival,
            is_carousel=False,
        )

    # -------------------------------------------------------------------
    # -1. Manual Excel / CSV Content Calendar check (High Priority)
    # -------------------------------------------------------------------
    if not force_topic:
        try:
            from src.calendar_manager import get_entry_for_date
            cal_entry = get_entry_for_date(target, custom_path=sheet_path)
            if cal_entry and not cal_entry.is_posted():
                logger.info(
                    "📅 Prioritizing Content Calendar entry for %s: %r [Type: %s, Status: %s]",
                    target, cal_entry.topic, cal_entry.post_type, cal_entry.status,
                )
                is_carousel = cal_entry.post_type in ("carousel", "tip_carousel")
                pillar = cal_entry.post_type
                if cal_entry.post_type in ("single_image", "carousel", "reel", "story"):
                    pillar = "calendar_scheduled"

                return ContentPlan(
                    content_type=cal_entry.post_type,
                    pillar=pillar,
                    topic_id=f"calendar_{target.strftime('%Y%m%d')}",
                    topic_title=cal_entry.topic,
                    topic_data=cal_entry.to_dict(),
                    festival=None,
                    is_carousel=is_carousel,
                    calendar_entry=cal_entry,
                )
        except Exception as e:
            logger.warning("Error checking calendar entry for %s: %s", target, e)

    plan_cfg = load_content_plan()
    recent_topics = get_recent_topics(days=30, reference_date=target)

    # -------------------------------------------------------------------
    # 0. Trending Tech check (if force_topic asks for trending)
    # -------------------------------------------------------------------
    if force_topic and (force_topic in ("trending", "trend", "trends") or force_topic.startswith("trend_")):
        from src.trends import get_top_tech_trend
        trend = get_top_tech_trend(recent_topics)
        logger.info("Selected tech trend: %s", trend.title)
        return ContentPlan(
            content_type="single_image",
            pillar="trending_tech",
            topic_id=trend.id,
            topic_title=trend.title,
            topic_data=trend.to_dict(),
            festival=None,
            is_carousel=False,
        )

    # -------------------------------------------------------------------
    # 2. Weekly calendar
    # -------------------------------------------------------------------
    weekday = WEEKDAY_NAMES[target.weekday()]
    calendar = plan_cfg.get("calendar", {})
    day_plan = calendar.get(weekday, {})

    if not day_plan:
        logger.warning("No calendar entry for %s, using Monday defaults.", weekday)
        day_plan = calendar.get("Monday", {})

    topics: list[dict] = day_plan.get("topics", [])
    pillar: str = day_plan.get("pillar", "education")
    content_type: str = day_plan.get("content_type", "single_image")

    if force_topic:
        # Try to find the forced topic anywhere in the full calendar
        all_topics: list[dict] = []
        for d_plan in calendar.values():
            all_topics.extend(d_plan.get("topics", []))
        forced = next((t for t in all_topics if t.get("id") == force_topic), None)
        if forced:
            topics = [forced]
            pillar = next(
                (d_plan.get("pillar", "education")
                 for d_plan in calendar.values()
                 if any(t.get("id") == force_topic for t in d_plan.get("topics", []))),
                "education",
            )
        else:
            logger.warning("force_topic %r not found in calendar.", force_topic)

    if not topics:
        topics = [{"id": "evergreen_fallback", "title": "Software development tips for founders"}]

    chosen_topic = _pick_topic(topics, recent_topics, pillar)
    is_carousel = content_type == "tip_carousel"

    return ContentPlan(
        content_type=content_type,
        pillar=pillar,
        topic_id=chosen_topic.get("id", "unknown"),
        topic_title=chosen_topic.get("title", ""),
        topic_data=chosen_topic,
        festival=None,
        is_carousel=is_carousel,
    )
