"""Tests for SQLite database engine and schema manager."""
import sqlite3
from datetime import date
from pathlib import Path
import pytest

from src.db import (
    init_db,
    get_connection,
    is_already_posted,
    record_posted,
    upsert_calendar_entry,
    get_db_stats,
)


def test_db_initialization(tmp_path):
    test_db = tmp_path / "test_zentora.db"
    init_db(test_db)
    assert test_db.exists()

    conn = get_connection(test_db)
    cur = conn.cursor()
    cur.execute("SELECT name FROM sqlite_master WHERE type='table';")
    tables = {row[0] for row in cur.fetchall()}
    conn.close()

    assert "content_calendar" in tables
    assert "posted_log" in tables
    assert "social_insights" in tables
    assert "image_cache" in tables


def test_db_idempotency_flow(tmp_path):
    test_db = tmp_path / "test_zentora.db"
    init_db(test_db)

    # Initially not posted
    assert is_already_posted("2026-12-01", "instagram", db_path=test_db) is False

    # Record post
    record_posted("2026-12-01", "instagram", post_id="ig_12345", permalink="https://instagram.com/p/test", db_path=test_db)

    # Now posted
    assert is_already_posted("2026-12-01", "instagram", db_path=test_db) is True
    # Different platform should still be False
    assert is_already_posted("2026-12-01", "linkedin", db_path=test_db) is False


def test_db_calendar_upsert(tmp_path):
    test_db = tmp_path / "test_zentora.db"
    init_db(test_db)

    entry = {
        "date": "2026-12-15",
        "day": "Tuesday",
        "topic": "Enterprise Cloud Architecture",
        "hook": "Zero downtime is not an accident.",
        "caption": "Full caption text goes here.",
        "platforms": ["linkedin", "instagram"],
        "post_type": "single_image",
        "layout": "tech_blueprint",
        "status": "PENDING",
    }
    upsert_calendar_entry(entry, db_path=test_db)

    stats = get_db_stats(db_path=test_db)
    assert stats["scheduled_calendar_entries"] == 1
    assert "2026-12-15" in stats["date_range"]
