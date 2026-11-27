"""Unit tests for NCode Technologies Instagram Reels Module."""
import os
import tempfile
from pathlib import Path
from unittest.mock import patch, MagicMock

import pytest
from PIL import Image, ImageDraw

from src.reels.script import (
    ReelScript,
    ReelScene,
    generate_reel_script,
    FALLBACK_SCRIPTS,
)
from src.reels.voice import (
    clean_for_tts,
    estimate_words,
    synthesize_scene_audio,
)
from src.reels.render import (
    W,
    H,
    get_base_bg,
    draw_chrome,
    draw_hook,
    draw_bullets,
    draw_stat,
    draw_chat,
    draw_compare,
    draw_flow,
    draw_code,
    draw_takeaway,
    draw_cta,
    make_caption_chunks,
    draw_captions,
)
from src.instagram_api import publish_reel, _create_reel_container


# ---------------------------------------------------------------------------
# Script Tests
# ---------------------------------------------------------------------------

def test_fallback_scripts_valid():
    """Verify all curated fallback scripts have complete scene structures."""
    for key, script in FALLBACK_SCRIPTS.items():
        assert len(script.scenes) >= 4
        assert script.pillar in ("automation", "web", "app", "marketing")
        assert len(script.hashtags) >= 3
        for sc in script.scenes:
            assert sc.kind in ("hook", "bullets", "stat", "flow", "compare", "code", "chat", "takeaway", "cta")
            assert len(sc.narration.split()) >= 3


def test_generate_reel_script_fallback():
    """When LLM is mocked or unavailable, generate_reel_script returns valid fallback."""
    with patch("src.reels.script.call_llm", side_effect=RuntimeError("Offline")):
        script = generate_reel_script(pillar="automation")
        assert isinstance(script, ReelScript)
        assert script.pillar == "automation"
        assert len(script.scenes) >= 4


def test_generate_reel_script_with_mock_llm():
    """Verify LLM output parsing into ReelScript."""
    mock_json = """{
        "pillar": "web",
        "topic_id": "test_web",
        "title": "Next.js Speed Secrets",
        "headline": "Why Next.js 15 is Unstoppable ⚡",
        "caption": "Test caption value proposition.",
        "hashtags": ["#ncodetechnologies", "#webdev"],
        "scenes": [
            {"kind": "hook", "narration": "Why is Next.js 15 so fast?", "visual": {"text": "Speed Secrets", "emoji": "⚡"}},
            {"kind": "stat", "narration": "It delivers sub-second load times.", "visual": {"big": "0.4s", "caption": "Global Latency"}},
            {"kind": "cta", "narration": "Follow NCode Technologies for more.", "visual": {"text": "Follow NCode"}}
        ]
    }"""
    with patch("src.reels.script.call_llm", return_value=mock_json):
        script = generate_reel_script(pillar="web")
        assert script.title == "Next.js Speed Secrets"
        assert len(script.scenes) == 3
        assert script.scenes[0].kind == "hook"


# ---------------------------------------------------------------------------
# Voice & Audio Tests
# ---------------------------------------------------------------------------

def test_clean_for_tts():
    raw = "Stop doing manual work in 2026! 🚀 **Bold** and #Hashtag"
    cleaned = clean_for_tts(raw)
    assert "🚀" not in cleaned
    assert "**" not in cleaned
    assert "#" not in cleaned
    assert "Stop doing manual work in 2026" in cleaned


def test_estimate_words():
    text = "NCode Technologies builds smarter and scales faster"
    dur = 3.0
    words = estimate_words(text, dur)
    assert len(words) == len(text.split())
    # Verify chronological ordering
    for i in range(len(words) - 1):
        assert words[i][0] <= words[i][1]
        assert words[i][1] <= words[i + 1][0]
    assert words[-1][1] <= dur


def test_synthesize_scene_audio_offline():
    """Verify offline fallback synthesis produces a valid WAV file and word timings."""
    with tempfile.TemporaryDirectory() as td:
        out_wav = Path(td) / "test_scene.wav"
        dur, words = synthesize_scene_audio(
            text="Welcome to NCode Technologies automation solutions.",
            out_path=out_wav,
            offline_fallback=True,
        )
        assert out_wav.exists()
        assert dur > 1.0
        assert len(words) == 6


# ---------------------------------------------------------------------------
# Visual Rendering & Drawer Tests
# ---------------------------------------------------------------------------

def test_base_bg_dimensions():
    bg = get_base_bg()
    assert bg.size == (W, H)
    assert bg.mode == "RGB"


def test_drawers_render_without_error():
    """Verify every visual scene drawer executes cleanly on a test canvas."""
    frame = get_base_bg()
    draw_chrome(frame, t=1.0, total_dur=20.0, label="AUTOMATION")

    d = ImageDraw.Draw(frame, "RGBA")

    # Test all drawers with dummy visuals
    draw_hook(frame, d, {"text": "Automate in 2026", "emoji": "⚡"}, t=0.5, dur=3.0)
    draw_compare(frame, d, {
        "left_title": "Old", "right_title": "New",
        "left": ["Slow", "Manual"], "right": ["Fast", "AI"],
    }, t=0.5, dur=3.0)
    draw_stat(frame, d, {"big": "10X", "caption": "Speed Increase", "emoji": "🚀"}, t=0.5, dur=3.0)
    draw_chat(frame, d, {"user": "Help me automate", "ai": "Done in seconds!"}, t=0.5, dur=3.0)
    draw_bullets(frame, d, {"heading": "Stack", "items": ["Next.js", "FastAPI", "Postgres"]}, t=0.5, dur=3.0)
    draw_flow(frame, d, {"heading": "Pipeline", "steps": [{"label": "A", "emoji": "1"}, {"label": "B", "emoji": "2"}]}, t=0.5, dur=3.0)
    draw_code(frame, d, {"heading": "Code", "lines": ["const app = express();", "app.listen(3000);"]}, t=0.5, dur=3.0)
    draw_takeaway(frame, d, {"text": "Scale faster", "terms": ["AI", "Web", "Cloud"]}, t=0.5, dur=3.0)
    draw_cta(frame, d, {"text": "DM us AUTOMATE", "brand": "NCODE TECHNOLOGIES"}, t=0.5, dur=3.0)

    assert frame.size == (W, H)


def test_caption_chunks_and_draw():
    words = [(0.0, 0.4, "Stop"), (0.4, 0.8, "doing"), (0.8, 1.2, "manual"), (1.2, 1.6, "work")]
    chunks = make_caption_chunks(words, chunk_size=2)
    assert len(chunks) == 2
    assert chunks[0]["full_text"] == "Stop doing"

    frame = get_base_bg()
    d = ImageDraw.Draw(frame, "RGBA")
    draw_captions(frame, d, chunks[0], current_time=0.2)
    assert frame.size == (W, H)


# ---------------------------------------------------------------------------
# Instagram API Reels Tests
# ---------------------------------------------------------------------------

def test_publish_reel_dry_run(monkeypatch):
    monkeypatch.setenv("IG_USER_ID", "12345")
    monkeypatch.setenv("IG_ACCESS_TOKEN", "mock_token")

    res = publish_reel(
        video_path=Path("dummy_reel.mp4"),
        caption="NCode Reel Caption",
        dry_run=True,
    )
    assert res["media_id"] == "DRY_RUN_REEL"
    assert res["is_reel"] is True


def test_create_reel_container(monkeypatch):
    monkeypatch.setenv("IG_ACCESS_TOKEN", "mock_token")

    mock_post = MagicMock(return_value={"id": "container_reel_999"})
    with patch("src.instagram_api._api_post", mock_post):
        cid = _create_reel_container(
            user_id="user_123",
            video_url="https://example.com/ncode/reel.mp4",
            caption="Test Caption",
            cover_url="https://example.com/ncode/cover.jpg",
            share_to_feed=True,
        )
        assert cid == "container_reel_999"
        mock_post.assert_called_once()
        args, kwargs = mock_post.call_args
        assert args[0] == "user_123/media"
        params = args[1]
        assert params["media_type"] == "REELS"
        assert params["share_to_feed"] == "true"
        assert params["video_url"] == "https://example.com/ncode/reel.mp4"
