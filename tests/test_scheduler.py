"""Tests for src/scheduler.py."""
import shutil
import tempfile
from datetime import date, datetime, time
from pathlib import Path
from zoneinfo import ZoneInfo
from src.scheduler import (
    AutopilotScheduler,
    parse_time_ist,
    is_already_posted,
    record_posted,
    update_master_excel_status,
)

IST = ZoneInfo("Asia/Kolkata")


def test_parse_time_ist():
    assert parse_time_ist("9:00 AM") == time(9, 0)
    assert parse_time_ist("10:30 AM") == time(10, 30)
    assert parse_time_ist("12:00 PM") == time(12, 0)


def test_human_gate_blocks_needs_approval():
    scheduler = AutopilotScheduler()
    # Nov 2 has ✏️ in Needs your input
    res = scheduler.run_cycle(target_date=date(2026, 11, 2), dry_run=True)
    assert res["status"] == "NEEDS_APPROVAL"
    assert "pencil" in res.get("reason", "") or "✏️" in res.get("reason", "")


def test_mock_clock_waiting_for_slot():
    scheduler = AutopilotScheduler()
    # Nov 28 scheduled at 9:00 AM IST
    # Simulate early morning 06:00 AM IST
    mock_early = datetime(2026, 11, 28, 6, 0, tzinfo=IST)
    # Target date None uses mock_now
    res = scheduler.run_cycle(mock_now=mock_early, dry_run=True)
    assert res["status"] == "WAITING_FOR_SLOT"
    assert res["slot_time_ist"] == "9:00 AM"


def test_idempotency_prevents_double_posting(tmp_path, monkeypatch):
    test_log = tmp_path / "test_posted_log.json"
    import src.scheduler as sched
    monkeypatch.setattr(sched, "POSTED_LOG_PATH", test_log)

    test_date = "2026-11-28"
    assert not sched.is_already_posted(test_date, "test_plat")
    sched.record_posted(test_date, "test_plat", post_id="test_123")
    assert sched.is_already_posted(test_date, "test_plat")


def test_atomic_excel_status_writeback(tmp_path):
    orig = Path("./CEO_November2026_Calendar.xlsx")
    if not orig.exists():
        orig = Path("./CEO_November2026_Calendar (1).xlsx")
    assert orig.exists()

    copy_path = tmp_path / "test_calendar.xlsx"
    shutil.copyfile(orig, copy_path)

    ok = update_master_excel_status(copy_path, date(2026, 11, 28), "✅ Posted")
    assert ok is True

    # Verify openpyxl can read it back cleanly
    import openpyxl
    wb = openpyxl.load_workbook(copy_path, data_only=True)
    assert "Master Calendar" in wb.sheetnames
    assert "LinkedIn" in wb.sheetnames
    ws = wb["Master Calendar"]
    # Check row 30 (Nov 28) Status cell
    status_val = ws.cell(30, 10).value
    assert "Posted" in str(status_val)
