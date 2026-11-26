from datetime import date, datetime
from pathlib import Path

from src import utils


def test_count_emojis_supports_modern_and_diya():
    assert utils.count_emojis("No emojis here") == 0
    assert utils.count_emojis("One smiley 😊") == 1
    # Diya lamp \U0001FA94 should be detected
    assert utils.count_emojis("Happy Diwali 🪔") == 1
    assert utils.count_emojis("✨ 🪔 🎉") == 3


def test_now_ist_and_today_ist():
    now = utils.now_ist()
    today = utils.today_ist()
    assert isinstance(now, datetime)
    assert isinstance(today, date)
    assert now.date() == today


def test_strip_secrets():
    token = "EAABwzLixnjYBO1234567890abcdefghijklmnopqrstuvwxyz"
    text = f"My token is {token} and it works"
    scrubbed = utils.strip_secrets(text)
    assert token not in scrubbed
    assert "***" in scrubbed


def test_truncate_caption():
    short = "Hello world"
    assert utils.truncate_caption(short, 100) == short
    long_text = "a" * 150
    truncated = utils.truncate_caption(long_text, 100)
    assert len(truncated) == 100
    assert truncated.endswith("...")


def test_sanitize_hashtags():
    raw = ["tag1", "#tag2", "tag with spaces", " #tag3 "]
    sanitized = utils.sanitize_hashtags(raw)
    assert sanitized == ["#tag1", "#tag2", "#tagwithspaces", "#tag3"]


def test_caption_hash():
    h1 = utils.caption_hash("Caption A")
    h2 = utils.caption_hash("Caption A")
    h3 = utils.caption_hash("Caption B")
    assert h1 == h2
    assert h1 != h3
    assert len(h1) == 16


def test_font_path():
    p = utils.font_path("Poppins-Bold.ttf")
    assert p.exists()
    fallback = utils.font_path("NonExistentFont.ttf")
    assert not fallback.exists()
