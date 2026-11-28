"""Tests for src/publishers/linkedin.py and src/publishers/x_twitter.py."""
from datetime import date
from pathlib import Path
from src.calendar_loader import get_day_plan
from src.publishers.linkedin import publish_linkedin
from src.publishers.x_twitter import publish_x
from src.multi_publisher import publish_day_plan


def test_linkedin_pack_generation(tmp_path):
    p2 = get_day_plan(date(2026, 11, 2))
    assert p2 is not None

    dummy_img = tmp_path / "dummy_portrait.jpg"
    dummy_img.write_text("fake image content")

    res = publish_linkedin(
        caption=p2.captions["linkedin"],
        image_path=dummy_img,
        first_comment=p2.linkedin_first_comment,
        date_str="2026-11-02",
        dry_run=True,
    )

    assert res["success"] is True
    pack_dir = Path(res["pack_dir"])
    assert (pack_dir / "caption.txt").exists()
    assert (pack_dir / "first_comment_hashtags.txt").exists()
    assert (pack_dir / "manifest.json").exists()


def test_x_pack_generation(tmp_path):
    p2 = get_day_plan(date(2026, 11, 2))
    assert p2 is not None
    assert p2.has_thread() is True

    dummy_img = tmp_path / "dummy_banner.jpg"
    dummy_img.write_text("fake banner content")

    res = publish_x(
        tweet_text=p2.tweet,
        image_path=dummy_img,
        thread_tweets=p2.thread,
        date_str="2026-11-02",
        dry_run=True,
    )

    assert res["success"] is True
    pack_dir = Path(res["pack_dir"])
    assert (pack_dir / "tweet_1.txt").exists()
    assert (pack_dir / "thread_chain.txt").exists()
    assert (pack_dir / "manifest.json").exists()


def test_publish_day_plan_dry_run(tmp_path):
    p28 = get_day_plan(date(2026, 11, 28))
    assert p28 is not None

    dummy_p = tmp_path / "p.jpg"
    dummy_b = tmp_path / "b.jpg"
    dummy_p.write_text("p")
    dummy_b.write_text("b")

    res = publish_day_plan(
        plan=p28,
        image_paths={"portrait": dummy_p, "banner": dummy_b},
        dry_run=True,
    )

    assert res["success"] is True
    # Nov 28 is X-only in the master schedule
    assert "x" in res["results"]
