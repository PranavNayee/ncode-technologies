"""Festival and special-day detection engine.

Sources:
  1. data/festivals.json  — lunar/regional/tech awareness days
  2. `holidays` library   — statutory public holidays (IN, US, GB, AE)
"""
from __future__ import annotations

import json
import logging
import re
from datetime import date, timedelta
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)

ROOT = Path(__file__).resolve().parent.parent
FESTIVALS_PATH = ROOT / "data" / "festivals.json"


# ---------------------------------------------------------------------------
# Date-rule resolvers
# ---------------------------------------------------------------------------

def _nth_weekday_of_month(year: int, month: int, weekday: int, n: int) -> date:
    """Return the nth occurrence (1-indexed) of weekday (0=Mon) in month/year."""
    first = date(year, month, 1)
    # days until target weekday
    delta = (weekday - first.weekday()) % 7
    first_occurrence = first + timedelta(days=delta)
    return first_occurrence + timedelta(weeks=n - 1)


def _resolve_floating(rule: str, year: int) -> Optional[date]:
    rule = rule.lower()
    # e.g. "second_tuesday_of_february"
    parts = rule.split("_")
    ordinals = {"first": 1, "second": 2, "third": 3, "fourth": 4, "fifth": 5}
    weekdays = {
        "monday": 0, "tuesday": 1, "wednesday": 2, "thursday": 3,
        "friday": 4, "saturday": 5, "sunday": 6,
    }
    months = {
        "january": 1, "february": 2, "march": 3, "april": 4,
        "may": 5, "june": 6, "july": 7, "august": 8,
        "september": 9, "october": 10, "november": 11, "december": 12,
    }
    if len(parts) >= 4 and parts[2] == "of":
        n = ordinals.get(parts[0])
        wd = weekdays.get(parts[1])
        mo = months.get(parts[3])
        if n is not None and wd is not None and mo is not None:
            return _nth_weekday_of_month(year, mo, wd, n)
    return None


def _day_of_year_to_date(year: int, doy: int) -> date:
    return date(year, 1, 1) + timedelta(days=doy - 1)


def resolve_festival_date(rule: dict, year: int) -> Optional[date]:
    """Return the date for a festival given its date_rule, or None if not applicable."""
    rule_type = rule.get("type")

    if rule_type == "fixed":
        try:
            return date(year, rule["month"], rule["day"])
        except ValueError:
            return None

    elif rule_type == "fixed_doy":
        return _day_of_year_to_date(year, rule["day_of_year"])

    elif rule_type == "floating":
        return _resolve_floating(rule["rule"], year)

    elif rule_type == "manual_annual":
        dates: dict = rule.get("dates", {})
        d_str = dates.get(str(year))
        if d_str:
            return date.fromisoformat(d_str)
        return None

    elif rule_type == "month_range":
        # Only post on the specified start day of the month
        try:
            return date(year, rule["month"], rule["post_on_day"])
        except (ValueError, KeyError):
            return None

    return None


# ---------------------------------------------------------------------------
# Main detector
# ---------------------------------------------------------------------------

class FestivalEntry:
    """Represents a matched festival for a given date."""

    def __init__(self, data: dict) -> None:
        self.id: str = data["id"]
        self.name: str = data["name"]
        self.tone: str = data.get("tone", "celebratory")
        self.priority: int = data.get("priority", 5)
        self.allowed_to_post: bool = data.get("allowed_to_post", True)
        self.advance_days: int = data.get("advance_days", 0)
        self.content_note: str = data.get("content_note", "")
        self.emoji_hint: str = data.get("emoji_hint", "")
        self.regions: list[str] = data.get("regions", ["global"])
        self.is_advance: bool = False  # set by detector if matching tomorrow

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "name": self.name,
            "tone": self.tone,
            "priority": self.priority,
            "content_note": self.content_note,
            "emoji_hint": self.emoji_hint,
            "regions": self.regions,
            "is_advance": self.is_advance,
        }

    def __repr__(self) -> str:
        return f"<FestivalEntry {self.id!r} priority={self.priority}>"


def _load_custom_festivals() -> list[dict]:
    if not FESTIVALS_PATH.exists():
        return []
    with FESTIVALS_PATH.open("r", encoding="utf-8") as fh:
        return json.load(fh).get("festivals", [])


def _load_library_holidays(target: date) -> list[FestivalEntry]:
    """Pull from the `holidays` library for IN, US, GB, AE."""
    entries: list[FestivalEntry] = []
    try:
        import holidays as hol

        country_configs = [
            ("IN", None, ["IN"]),
            ("US", None, ["US"]),
            ("GB", None, ["GB"]),
        ]
        for country, subdiv, regions in country_configs:
            try:
                h = hol.country_holidays(country, subdiv=subdiv, years=target.year)
                if target in h:
                    name = h[target]
                    clean_name = re.sub(r"[^a-zA-Z0-9]+", "_", name).strip("_").lower()[:30]
                    entries.append(FestivalEntry({
                        "id": f"lib_{country.lower()}_{clean_name}",
                        "name": name,
                        "tone": "respectful",
                        "priority": 6,
                        "allowed_to_post": True,
                        "advance_days": 0,
                        "content_note": f"Public holiday in {country}. Brief warm greeting.",
                        "emoji_hint": "",
                        "regions": regions,
                    }))
            except Exception as e:
                logger.debug("holidays lib error for %s: %s", country, e)
    except ImportError:
        logger.warning("holidays library not installed — skipping library-based holidays.")
    return entries


def get_festivals_for_date(
    target: date,
    advance_days: int = 1,
) -> list[FestivalEntry]:
    """Return festivals that apply to target date, sorted by priority desc.

    Includes advance-wish entries where today is N days before the festival
    and the festival's advance_days >= N.
    """
    custom = _load_custom_festivals()
    year = target.year
    matched: list[FestivalEntry] = []
    seen_ids: set[str] = set()

    for entry_data in custom:
        if not entry_data.get("allowed_to_post", True):
            continue
        fest = FestivalEntry(entry_data)
        date_rule = entry_data.get("date_rule", {})

        # Check exact match
        fest_date = resolve_festival_date(date_rule, year)
        if fest_date == target:
            if fest.id not in seen_ids:
                matched.append(fest)
                seen_ids.add(fest.id)
            continue

        # Check advance-wish
        if fest.advance_days > 0 and fest_date:
            days_until = (fest_date - target).days
            if 1 <= days_until <= min(fest.advance_days, advance_days):
                adv = FestivalEntry(entry_data)
                adv.is_advance = True
                adv.priority = max(1, adv.priority - 1)  # slight priority reduction
                if adv.id not in seen_ids:
                    matched.append(adv)
                    seen_ids.add(adv.id)

    # Library holidays
    lib_entries = _load_library_holidays(target)
    for le in lib_entries:
        if le.id not in seen_ids:
            matched.append(le)
            seen_ids.add(le.id)

    matched.sort(key=lambda x: x.priority, reverse=True)
    return matched


def get_top_festival(target: date, advance_days: int = 1) -> Optional[FestivalEntry]:
    """Return the single highest-priority festival for target, or None."""
    entries = get_festivals_for_date(target, advance_days=advance_days)
    return entries[0] if entries else None
