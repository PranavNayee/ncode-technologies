"""Tests for Excel & CSV Content Calendar Management."""
import csv
from datetime import date
from pathlib import Path
import pytest

from src.calendar_manager import (
    parse_calendar_date,
    _map_headers,
    load_calendar,
    get_entry_for_date,
    update_calendar_status,
    create_sample_calendar,
    CalendarEntry,
)
from src.content_planner import plan_content


def test_parse_flexible_date():
    assert parse_calendar_date("2026-11-26") == date(2026, 11, 26)
    assert parse_calendar_date("26-11-2026") == date(2026, 11, 26)
    assert parse_calendar_date("26/11/2026") == date(2026, 11, 26)
    assert parse_calendar_date("26.11.2026") == date(2026, 11, 26)
    assert parse_calendar_date("Nov 26, 2026") == date(2026, 11, 26)
    assert parse_calendar_date("26 November 2026") == date(2026, 11, 26)
    # Excel serial number ~Nov 2026
    serial_val = 46352  # approx 2026
    parsed = parse_calendar_date(serial_val)
    assert parsed is not None and parsed.year == 2026


def test_map_headers_synonyms():
    headers = ["Posting Date", "Post Title", "Post Caption", "Post Format", "Platforms", "Status"]
    col_map = _map_headers(headers)
    assert col_map["date"] == 0
    assert col_map["topic"] == 1
    assert col_map["caption"] == 2
    assert col_map["post_type"] == 3
    assert col_map["platforms"] == 4
    assert col_map["status"] == 5


def test_csv_calendar_roundtrip(tmp_path):
    csv_file = tmp_path / "test_calendar.csv"
    with csv_file.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["Date", "Topic", "Caption", "Post_Type", "Platforms", "Status"])
        writer.writerow(["2026-12-05", "Custom Launch Post", "Exact manual caption here!", "carousel", "instagram, facebook", "PENDING"])

    entries = load_calendar(csv_file)
    assert len(entries) == 1
    e = entries[0]
    assert e.date == date(2026, 12, 5)
    assert e.topic == "Custom Launch Post"
    assert e.caption == "Exact manual caption here!"
    assert e.post_type == "carousel"
    assert "facebook" in e.platforms
    assert e.status == "PENDING"

    # Test status update
    ok = update_calendar_status(date(2026, 12, 5), status="POSTED", post_id="ig_999", custom_path=csv_file)
    assert ok is True

    updated_entry = get_entry_for_date(date(2026, 12, 5), custom_path=csv_file)
    assert updated_entry is not None
    assert updated_entry.status == "POSTED"
    assert updated_entry.post_id == "ig_999"


def test_xlsx_calendar_creation_and_load(tmp_path):
    xlsx_file = tmp_path / "sample.xlsx"
    p = create_sample_calendar(target_path=xlsx_file, start_date=date(2026, 11, 26), format="xlsx")
    assert p.exists()

    entries = load_calendar(xlsx_file)
    assert len(entries) >= 5
    assert entries[0].date == date(2026, 11, 26)
    assert len(entries[0].topic) > 5
    assert any("AI Automation" in e.topic for e in entries)
    assert len(entries[0].caption) > 20

    # In-place update in xlsx
    ok = update_calendar_status(date(2026, 11, 26), status="POSTED", post_id="test_media_123", custom_path=xlsx_file)
    assert ok is True
    re_entry = get_entry_for_date(date(2026, 11, 26), custom_path=xlsx_file)
    assert re_entry.status == "POSTED"
    assert re_entry.post_id == "test_media_123"


def test_content_planner_prioritizes_calendar(tmp_path):
    csv_file = tmp_path / "plan_test.csv"
    target_d = date(2026, 11, 10)  # a normal Tuesday
    with csv_file.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["Date", "Topic", "Caption", "Post_Type", "Status"])
        writer.writerow(["2026-11-10", "Manual Calendar Priority Topic", "Preserved caption body.", "single_image", "PENDING"])

    plan = plan_content(target_d, sheet_path=str(csv_file))
    assert plan.calendar_entry is not None
    assert plan.calendar_entry.topic == "Manual Calendar Priority Topic"
    assert plan.calendar_entry.caption == "Preserved caption body."


def test_content_planner_falls_back_when_no_entry_in_calendar(tmp_path):
    csv_file = tmp_path / "empty_plan.csv"
    with csv_file.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["Date", "Topic", "Caption", "Status"])
        writer.writerow(["2026-11-11", "Different Day Topic", "Caption", "PENDING"])

    # Target 2026-11-08 (Diwali) — should fall back to festival
    plan = plan_content(date(2026, 11, 8), sheet_path=str(csv_file))
    assert plan.calendar_entry is None
    assert plan.pillar == "festival"
    assert "diwali" in plan.topic_id


def test_master_multi_sheet_and_remaining():
    from src.calendar_manager import load_calendar, get_remaining_entries
    entries = load_calendar()
    assert len(entries) >= 28
    remaining = get_remaining_entries()
    assert len(remaining) >= 20
    # Test Nov 28
    e28 = [e for e in entries if e.date == date(2026, 11, 28)][0]
    assert e28.hook == "A sale doesn't create customers."
    assert "Build for the second purchase" in e28.graphic_idea
    assert "Black Friday reminder" in e28.get_caption_for_platform("twitter")
    assert "twitter" in e28.platforms


def test_import_calendar_file(tmp_path):
    from src.calendar_manager import import_calendar_file
    sample_csv = tmp_path / "january_calendar.csv"
    with sample_csv.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["Date", "Topic", "Caption", "Platforms", "Status"])
        writer.writerow(["2027-01-05", "New Year Tech Goals", "Starting 2027 with clarity", "Instagram, LinkedIn", "PENDING"])
        writer.writerow(["2027-01-06", "Enterprise Modernization", "Modernize your legacy stack", "LinkedIn", "PENDING"])

    target_dir = tmp_path / "data_import"
    res = import_calendar_file(sample_csv, target_dir=target_dir, rebuild_dashboard=False)
    assert res["status"] == "SUCCESS"
    assert res["total_entries"] == 2
    assert res["start_date"] == "2027-01-05"
    assert res["end_date"] == "2027-01-06"
    assert Path(res["imported_file"]).exists()


def test_scheduler_dual_schema_idempotency():
    from src.scheduler import is_already_posted
    # Test our live post from today
    assert is_already_posted("2026-11-29", "instagram") is True
    assert is_already_posted("2026-11-29", "facebook") is True
    assert is_already_posted("2026-11-29", "linkedin") is False
    assert is_already_posted("2099-01-01", "instagram") is False
