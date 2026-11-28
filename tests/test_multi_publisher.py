"""Tests for Multi-Platform Social Media Publisher."""
from pathlib import Path
import pytest

from src.multi_publisher import (
    publish_social_post,
    is_instagram_enabled,
    is_facebook_enabled,
    is_youtube_enabled,
    get_available_platforms,
)


def test_platform_enablement_flags(monkeypatch):
    monkeypatch.delenv("IG_USER_ID", raising=False)
    monkeypatch.delenv("IG_ACCESS_TOKEN", raising=False)
    assert is_instagram_enabled() is False

    monkeypatch.setenv("IG_USER_ID", "123")
    monkeypatch.setenv("IG_ACCESS_TOKEN", "tok")
    assert is_instagram_enabled() is True

    monkeypatch.delenv("FB_PAGE_ID", raising=False)
    assert is_facebook_enabled() is False
    monkeypatch.setenv("FB_PAGE_ID", "page_123")
    assert is_facebook_enabled() is True


def test_publish_social_post_dry_run():
    res = publish_social_post(
        platforms=["instagram", "facebook", "youtube"],
        caption="Sample multi-channel post",
        image_urls=["https://example.com/img1.jpg"],
        video_url="https://example.com/video.mp4",
        title="Sample Headline",
        dry_run=True,
    )
    assert res["success"] is True
    results = res["results"]
    assert results["instagram"]["status"] == "simulated"
    assert results["facebook"]["status"] == "simulated"
    assert results["youtube"]["status"] == "simulated"


def test_publish_social_post_skips_youtube_if_no_video():
    res = publish_social_post(
        platforms=["instagram", "youtube"],
        caption="Photo only post",
        image_urls=["https://example.com/photo.jpg"],
        video_url=None,
        dry_run=True,
    )
    assert res["results"]["youtube"]["status"] == "skipped"


def test_publish_calendar_entry_multi_platform():
    from src.multi_publisher import publish_calendar_entry
    from src.calendar_manager import CalendarEntry
    from datetime import date

    entry = CalendarEntry(
        date=date(2026, 11, 28),
        topic="🛒 eCommerce",
        hook="A sale doesn't create customers.",
        platforms=["instagram", "facebook", "linkedin", "twitter"],
        platform_captions={
            "instagram": "IG caption",
            "linkedin": "LinkedIn caption",
            "facebook": "FB caption",
            "twitter": "Tweet text",
        },
        platform_hashtags={
            "linkedin": "#NCode #eCommerce",
        },
        image_paths=[Path("assets/logo.png")],
    )
    res = publish_calendar_entry(entry, dry_run=True)
    assert res["success"] is True
    assert res["results"]["instagram"]["status"] == "simulated"
    assert res["results"]["facebook"]["status"] == "simulated"
    assert res["results"]["linkedin"]["status"] == "simulated"
    assert res["results"]["twitter"]["status"] == "simulated"
