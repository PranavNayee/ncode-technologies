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
