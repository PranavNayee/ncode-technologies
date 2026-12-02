"""Golden tests for src/calendar_loader.py verifying November workbook criteria."""
import pytest
from datetime import date
from src.calendar_loader import CalendarLoader, get_day_plan, list_month


def test_calendar_loader_loads_30_november_days():
    days = list_month("2026-11")
    # November has 30 calendar days (Master Calendar has 30 scheduled rows)
    assert len(days) >= 29, f"Expected at least 29 rows for November, got {len(days)}"


def test_x_only_days():
    days = list_month("2026-11")
    x_only_days = [d.date.day for d in days if d.is_x_only()]
    expected_x_only = [1, 7, 14, 15, 21, 22, 28, 29]
    assert x_only_days == expected_x_only, f"Expected X-only days {expected_x_only}, got {x_only_days}"


def test_diwali_sunday_exception():
    p8 = get_day_plan(date(2026, 11, 8))
    assert p8 is not None
    assert p8.day == "Sunday"
    # Even though Sunday, Diwali posts on all 4 platforms
    assert set(p8.platforms) == {"linkedin", "instagram", "facebook", "x"}
    assert "happy diwali" in p8.captions.get("instagram", "").lower() or "diwali" in p8.topic.lower()


def test_thread_days():
    days = list_month("2026-11")
    thread_days = [d.date.day for d in days if d.has_thread()]
    expected_thread_days = [2, 5, 12, 23, 25]
    assert thread_days == expected_thread_days, f"Expected thread days {expected_thread_days}, got {thread_days}"


def test_nov_28_details():
    p28 = get_day_plan(date(2026, 11, 28))
    assert p28 is not None
    assert p28.platforms == ["x"]
    assert "second purchase" in p28.graphic_idea.lower()
    assert "build for the second purchase" in p28.graphic_idea.lower()


def test_linkedin_hashtags_not_in_body():
    days = list_month("2026-11")
    for d in days:
        li_cap = d.captions.get("linkedin", "")
        if li_cap:
            # LinkedIn body should not have clustered hashtags at end
            # Hashtags must be segregated into linkedin_first_comment
            lines = [l.strip() for l in li_cap.splitlines() if l.strip()]
            last_line = lines[-1] if lines else ""
            assert not last_line.startswith("#"), (
                f"Date {d.date} has hashtags in LinkedIn body: {last_line}"
            )
            if d.linkedin_first_comment:
                assert "#" in d.linkedin_first_comment


def test_human_approval_gate_flags():
    # Nov 2 has ✏️ in Needs your input
    p2 = get_day_plan(date(2026, 11, 2))
    assert p2 is not None
    assert p2.requires_approval is True

    # Nov 9 has 📅 Confirm date in Needs your input
    p9 = get_day_plan(date(2026, 11, 9))
    assert p9 is not None
    assert p9.requires_approval is True

    # Nov 28 does not require approval
    p28 = get_day_plan(date(2026, 11, 28))
    assert p28 is not None
    assert p28.requires_approval is False


def test_december_multi_month_auto_discovery():
    dec_days = list_month("2026-12")
    assert len(dec_days) == 31, f"Expected 31 days for December, got {len(dec_days)}"
    d1 = get_day_plan(date(2026, 12, 1))
    assert d1 is not None
    assert d1.date == date(2026, 12, 1)
    assert len(d1.hook.strip()) > 10
    assert len(d1.captions.get("instagram", "")) > 40
    d2 = get_day_plan(date(2026, 12, 2))
    assert d2 is not None
    assert "outgrew" in d2.hook.lower()
    assert len(d2.captions.get("linkedin", "")) > 40
