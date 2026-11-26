from datetime import date

import pytest

from src import storage


@pytest.fixture(autouse=True)
def tmp_log(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, "LOG_PATH", tmp_path / "posted_log.json")


def test_duplicate_guard_blocks_second_post_same_day():
    assert not storage.already_posted_today(date(2026, 11, 8))
    storage.save_post_entry({"date": "2026-11-08", "topic": "x", "hashtags": ["#a"]})
    assert storage.already_posted_today(date(2026, 11, 8))
    assert not storage.already_posted_today(date(2026, 11, 9))


def test_last_hashtag_set_and_recent_topics():
    assert storage.get_last_hashtag_set() is None
    today = date.today().isoformat()
    storage.save_post_entry({"date": today, "topic": "t1", "hashtags": ["#a", "#b"]})
    assert storage.get_last_hashtag_set() == {"#a", "#b"}
    assert "t1" in storage.get_recent_topics(30)


def test_corrupt_log_is_tolerated(tmp_path):
    storage.LOG_PATH.write_text("{not json", encoding="utf-8")
    assert storage.already_posted_today(date(2026, 1, 1)) is False
