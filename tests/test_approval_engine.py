"""Tests for src/approval_engine.py and 3-state scheduler governance."""
from datetime import date, datetime, time
from pathlib import Path
from zoneinfo import ZoneInfo

import src.approval_engine as ae
from src.scheduler import AutopilotScheduler

IST = ZoneInfo("Asia/Kolkata")


def test_three_state_approval_lifecycle(tmp_path, monkeypatch):
    state_file = tmp_path / "approval_status.json"
    monkeypatch.setattr(ae, "APPROVAL_STATE_PATH", state_file)
    monkeypatch.setattr(ae, "ROOT", tmp_path)
    monkeypatch.setattr(ae, "_sync_calendar_status", lambda *a, **k: None)

    d_str = "2026-12-05"

    # 1. Non-mutating read before any review
    rec = ae.get_approval_state(d_str, create_if_missing=False)
    assert rec["status"] == "PENDING"
    assert not state_file.exists() or d_str not in ae.load_raw_approval_data()["posts"]

    # 2. Before slot time (08:30 AM IST < 09:00 AM IST): held for review
    early = datetime(2026, 12, 5, 8, 30, tzinfo=IST)
    ok, reason = ae.is_eligible_to_post(d_str, mock_now=early, slot_time_ist=time(9, 0))
    assert ok is False
    assert "WAITING_FOR_REVIEW_OR_SLOT" in reason

    # 3. User approves -> eligible even before slot / for dispatch
    ae.approve_post(d_str, approved_by="CEO")
    ok, reason = ae.is_eligible_to_post(d_str, mock_now=early, slot_time_ist=time(9, 0))
    assert ok is True
    assert "APPROVED_BY_USER" in reason

    # 4. User declines -> triggers regeneration & returns to PENDING
    rec_after_decline = ae.decline_post(d_str, reason="Try a sharper CTO angle", auto_regenerate=True)
    assert rec_after_decline["status"] == "PENDING"
    assert rec_after_decline["version"] == 2
    assert rec_after_decline["regenerated_count"] == 1
    assert "draft" in rec_after_decline
    assert all(p in rec_after_decline["draft"]["platform_captions"] for p in ("instagram", "linkedin", "facebook", "x"))

    # Before slot after regeneration -> still held awaiting approval
    ok_wait, _ = ae.is_eligible_to_post(d_str, mock_now=early, slot_time_ist=time(9, 0))
    assert ok_wait is False

    # 5. At/after slot time (09:05 AM IST) with neither approve nor decline -> auto-post fallback
    at_slot = datetime(2026, 12, 5, 9, 5, tzinfo=IST)
    ok_fallback, reason_fallback = ae.is_eligible_to_post(d_str, mock_now=at_slot, slot_time_ist=time(9, 0))
    assert ok_fallback is True
    assert "FALLBACK_AUTO_POST" in reason_fallback


def test_scheduler_respects_mock_now_and_regenerated_draft(tmp_path, monkeypatch):
    state_file = tmp_path / "approval_status.json"
    monkeypatch.setattr(ae, "APPROVAL_STATE_PATH", state_file)
    monkeypatch.setattr(ae, "_sync_calendar_status", lambda *a, **k: None)

    # Dec 2 is scheduled at 9:00 AM IST in CEO_December2026_Calendar.xlsx
    scheduler = AutopilotScheduler()

    # At 08:50 AM IST -> waiting for slot
    mock_before_slot = datetime(2026, 12, 2, 8, 50, tzinfo=IST)
    res_wait = scheduler.run_cycle(mock_now=mock_before_slot, dry_run=True)
    assert res_wait["status"] == "WAITING_FOR_SLOT"

    # At 09:05 AM IST -> slot reached, unreviewed Dec 2 triggers fallback auto-post (dry_run)
    mock_after_slot = datetime(2026, 12, 2, 9, 5, tzinfo=IST)
    res_post = scheduler.run_cycle(mock_now=mock_after_slot, dry_run=True)
    assert res_post["status"] == "DRY_RUN_COMPLETE"
    assert res_post["date"] == "2026-12-02"
    assert set(res_post["platforms"]) >= {"linkedin", "instagram", "facebook", "x"}
