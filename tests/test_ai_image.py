"""Tests for Multi-Tier AI Image Generation and Fallback Engine."""
from __future__ import annotations

import base64
import io
import json
from unittest.mock import MagicMock, patch
from PIL import Image

from src.ai_image import (
    build_image_prompt,
    _generate_cloudflare,
    _generate_huggingface,
    _generate_pollinations,
    generate_ai_hero_image,
)
from src.templates.ai_hero_card import render as render_ai_hero


def _create_dummy_image(w: int = 100, h: int = 100, color: str = "red") -> Image.Image:
    return Image.new("RGB", (w, h), color=color)


def _image_to_bytes(img: Image.Image, fmt: str = "JPEG") -> bytes:
    buf = io.BytesIO()
    img.save(buf, format=fmt)
    return buf.getvalue()


# ---------------------------------------------------------------------------
# Prompt Building Tests
# ---------------------------------------------------------------------------

def test_build_image_prompt_contains_brand_keywords():
    prompt = build_image_prompt(
        topic="AI Workflow Automation",
        pillar="service_spotlight",
        alt_text="Interconnected data streams and glowing robot nodes",
    )
    assert "Interconnected data streams" in prompt
    assert "neon cyan" in prompt.lower()
    assert "magenta" in prompt.lower()
    assert "obsidian" in prompt.lower()
    assert "no text" in prompt.lower()


# ---------------------------------------------------------------------------
# Provider 1: Cloudflare Tests
# ---------------------------------------------------------------------------

@patch("requests.post")
def test_cloudflare_binary_success(mock_post):
    dummy_bytes = _image_to_bytes(_create_dummy_image())
    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.headers = {"content-type": "image/jpeg"}
    mock_resp.content = dummy_bytes
    mock_post.return_value = mock_resp

    img = _generate_cloudflare("test prompt", "dummy_acc", "dummy_token")
    assert img is not None
    assert isinstance(img, Image.Image)


@patch("requests.post")
def test_cloudflare_json_base64_success(mock_post):
    dummy_bytes = _image_to_bytes(_create_dummy_image())
    b64_str = base64.b64encode(dummy_bytes).decode("utf-8")
    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.headers = {"content-type": "application/json"}
    mock_resp.json.return_value = {"result": {"image": b64_str}}
    mock_post.return_value = mock_resp

    img = _generate_cloudflare("test prompt", "dummy_acc", "dummy_token")
    assert img is not None
    assert isinstance(img, Image.Image)


@patch("requests.post")
def test_cloudflare_error_returns_none(mock_post):
    mock_resp = MagicMock()
    mock_resp.status_code = 429
    mock_resp.text = "Exceeded daily neuron quota"
    mock_post.return_value = mock_resp

    img = _generate_cloudflare("test prompt", "dummy_acc", "dummy_token")
    assert img is None


# ---------------------------------------------------------------------------
# Provider 2: Hugging Face Tests
# ---------------------------------------------------------------------------

@patch("requests.post")
def test_huggingface_success(mock_post):
    dummy_bytes = _image_to_bytes(_create_dummy_image())
    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.content = dummy_bytes
    mock_post.return_value = mock_resp

    img = _generate_huggingface("test prompt", "hf_dummy_token")
    assert img is not None
    assert isinstance(img, Image.Image)


@patch("requests.post")
def test_huggingface_error_returns_none(mock_post):
    mock_resp = MagicMock()
    mock_resp.status_code = 401
    mock_resp.text = "Invalid token"
    mock_post.return_value = mock_resp

    img = _generate_huggingface("test prompt", "hf_dummy_token")
    assert img is None


# ---------------------------------------------------------------------------
# Multi-Tier Fallback Orchestrator Tests
# ---------------------------------------------------------------------------

@patch("src.ai_image._generate_gemini", return_value=None)
@patch("src.ai_image._generate_cloudflare")
@patch("src.ai_image._generate_huggingface")
def test_fallback_cloudflare_to_huggingface(mock_hf, mock_cf, mock_gem):
    # Tier 1 fails (exhausted free neurons)
    mock_cf.return_value = None
    # Tier 2 succeeds
    mock_hf.return_value = _create_dummy_image(color="cyan")

    img = generate_ai_hero_image(
        "test prompt",
        cloudflare_account_id="acc123",
        cloudflare_api_token="tok123",
        hf_token="hf123",
    )
    assert img is not None
    mock_cf.assert_called_once()
    mock_hf.assert_called_once()


@patch("src.ai_image._generate_gemini", return_value=None)
@patch("src.ai_image._generate_cloudflare")
@patch("src.ai_image._generate_huggingface")
@patch("src.ai_image._generate_pollinations")
def test_fallback_to_pollinations(mock_polli, mock_hf, mock_cf, mock_gem):
    mock_cf.return_value = None
    mock_hf.return_value = None
    mock_polli.return_value = _create_dummy_image(color="magenta")

    img = generate_ai_hero_image(
        "test prompt",
        cloudflare_account_id="acc123",
        cloudflare_api_token="tok123",
        hf_token="hf123",
    )
    assert img is not None
    mock_polli.assert_called_once()


@patch("src.ai_image._generate_gemini", return_value=None)
@patch("src.ai_image._generate_cloudflare")
@patch("src.ai_image._generate_huggingface")
@patch("src.ai_image._generate_pollinations")
def test_all_tiers_fail_returns_none(mock_polli, mock_hf, mock_cf, mock_gem):
    mock_cf.return_value = None
    mock_hf.return_value = None
    mock_polli.return_value = None

    img = generate_ai_hero_image(
        "test prompt",
        cloudflare_account_id="acc123",
        cloudflare_api_token="tok123",
        hf_token="hf123",
    )
    assert img is None


# ---------------------------------------------------------------------------
# AI Hero Card Template Rendering Tests
# ---------------------------------------------------------------------------

def test_ai_hero_card_render_with_image():
    dummy = _create_dummy_image(w=800, h=600, color="blue")
    img = render_ai_hero(
        headline="AI Automation for High-Growth Startups",
        subtext="Eliminate 80% of repetitive workflows with autonomous AI agents.",
        ai_image=dummy,
        category_label="AUTOPILOT BLUEPRINT",
    )
    assert img.size == (1080, 1350)
    assert img.mode == "RGB"


def test_ai_hero_card_render_without_image():
    img = render_ai_hero(
        headline="Reliable Cloud Infrastructure",
        subtext="Scalable architectures built with zero downtime guarantees.",
        ai_image=None,
    )
    assert img.size == (1080, 1350)
    assert img.mode == "RGB"


# ---------------------------------------------------------------------------
# Gemini Image Provider Tests
# ---------------------------------------------------------------------------

@patch("requests.post")
def test_gemini_multimodal_success_aspect_ratios(mock_post):
    from src.ai_image import _generate_gemini
    dummy_bytes = _image_to_bytes(_create_dummy_image(w=500, h=500))
    b64_str = base64.b64encode(dummy_bytes).decode("utf-8")
    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = {
        "candidates": [
            {
                "content": {
                    "parts": [
                        {"inlineData": {"data": b64_str, "mimeType": "image/jpeg"}}
                    ]
                }
            }
        ]
    }
    mock_post.return_value = mock_resp

    # Test 4:5 Feed post
    img_45 = _generate_gemini("test prompt", aspect_ratio="4:5", api_key="dummy_gemini_key")
    assert img_45 is not None
    assert img_45.size == (1080, 1350)

    # Test 16:9 X Banner
    img_169 = _generate_gemini("test prompt", aspect_ratio="16:9", api_key="dummy_gemini_key")
    assert img_169 is not None
    assert img_169.size == (1600, 900)

    # Test 9:16 Story
    img_916 = _generate_gemini("test prompt", aspect_ratio="9:16", api_key="dummy_gemini_key")
    assert img_916 is not None
    assert img_916.size == (1080, 1920)


@patch("requests.post")
def test_gemini_imagen_predict_success(mock_post):
    from src.ai_image import _generate_gemini
    dummy_bytes = _image_to_bytes(_create_dummy_image(w=600, h=600))
    b64_str = base64.b64encode(dummy_bytes).decode("utf-8")
    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = {
        "predictions": [
            {"bytesBase64Encoded": b64_str, "mimeType": "image/jpeg"}
        ]
    }
    mock_post.return_value = mock_resp

    img = _generate_gemini("test prompt", model="imagen-3.0-generate-002", aspect_ratio="4:5", api_key="dummy_key")
    assert img is not None
    assert img.size == (1080, 1350)


@patch("src.ai_image._generate_cloudflare")
@patch("requests.post")
@patch("src.notifier._send_telegram")
def test_gemini_quota_error_fast_failover_and_telegram(mock_tele, mock_post, mock_cf, tmp_path, monkeypatch):
    import src.ai_image as ai_mod
    monkeypatch.setattr(ai_mod, "CACHE_DIR", tmp_path / "cache")
    monkeypatch.setattr(ai_mod, "USAGE_FILE", tmp_path / "usage.json")
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    ai_mod._TELEGRAM_WARNING_SENT = False  # Reset warning guard

    # Gemini returns 429 quota error
    mock_resp = MagicMock()
    mock_resp.status_code = 429
    mock_resp.text = json.dumps({"error": {"code": 429, "message": "RESOURCE_EXHAUSTED", "status": "RESOURCE_EXHAUSTED"}})
    mock_post.return_value = mock_resp

    # Cloudflare secondary succeeds
    mock_cf.return_value = _create_dummy_image(w=1080, h=1350, color="green")

    img = generate_ai_hero_image(
        prompt="unique prompt for quota failover test",
        aspect_ratio="4:5",
        gemini_api_key="dummy_key",
        cloudflare_account_id="cf_acc",
        cloudflare_api_token="cf_tok",
    )
    assert img is not None
    # Verify Gemini was called once and immediately aborted without retry loop
    assert mock_post.call_count == 1
    # Verify fallback to Cloudflare succeeded
    mock_cf.assert_called_once()
    # Verify one-time Telegram alert was dispatched
    mock_tele.assert_called_once()
    assert "Gemini image quota/billing issue" in mock_tele.call_args[0][0]


@patch("requests.post")
def test_gemini_safety_blocked_fallback(mock_post):
    from src.ai_image import _generate_gemini
    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = {
        "candidates": [
            {"finishReason": "SAFETY", "content": {"parts": []}}
        ]
    }
    mock_post.return_value = mock_resp

    img = _generate_gemini("safety trigger prompt", api_key="dummy_key")
    assert img is None


def test_daily_cap_and_ist_reset(tmp_path, monkeypatch):
    import src.ai_image as ai_mod
    test_usage_file = tmp_path / "test_ai_usage.json"
    monkeypatch.setattr(ai_mod, "USAGE_FILE", test_usage_file)
    monkeypatch.setenv("GEMINI_IMAGE_DAILY_CAP", "5")

    current_date = ai_mod._get_ist_date()

    # Case 1: Cap reached for today
    test_usage_file.write_text(json.dumps({
        "date_ist": current_date,
        "gemini_images_count": 5,
        "daily_cap": 5,
        "provider_stats": {"gemini": 5}
    }))
    assert ai_mod._check_daily_cap() is False

    # Case 2: New IST date resets the counter
    yesterday_date = "2020-01-01"
    test_usage_file.write_text(json.dumps({
        "date_ist": yesterday_date,
        "gemini_images_count": 5,
        "daily_cap": 5,
        "provider_stats": {"gemini": 5}
    }))
    assert ai_mod._check_daily_cap() is True
    usage_reset = ai_mod._load_usage()
    assert usage_reset["gemini_images_count"] == 0
    assert usage_reset["date_ist"] == current_date


def test_cache_hit_prevents_network_call(tmp_path, monkeypatch):
    import src.ai_image as ai_mod
    monkeypatch.setattr(ai_mod, "CACHE_DIR", tmp_path)

    prompt = "unique test cache prompt"
    model = "gemini-2.5-flash-image"
    cache_file = ai_mod._get_cache_path(prompt, model, "4:5", "background")
    _create_dummy_image(w=1080, h=1350, color="yellow").save(cache_file, format="JPEG")

    with patch("requests.post") as mock_post:
        img = ai_mod._generate_gemini(prompt, aspect_ratio="4:5", model=model, api_key="dummy_key")
        assert img is not None
        assert img.size == (1080, 1350)
        # HTTP call should be bypassed due to cache hit
        mock_post.assert_not_called()


def test_no_credentials_pure_pillow_fallback(monkeypatch, tmp_path):
    import src.ai_image as ai_mod
    from src.image_gen import verify_image
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("CLOUDFLARE_ACCOUNT_ID", raising=False)
    monkeypatch.delenv("CLOUDFLARE_API_TOKEN", raising=False)
    monkeypatch.delenv("HF_TOKEN", raising=False)
    monkeypatch.delenv("HUGGINGFACE_API_TOKEN", raising=False)
    monkeypatch.setenv("AI_IMAGE_PROVIDERS", "gemini,cloudflare,huggingface")

    img = ai_mod.generate_ai_hero_image("prompt with no credentials")
    assert img is None

    # Verify that a pure Pillow render without AI image passes verify_image
    test_img = render_ai_hero(
        headline="Pure Pillow Architecture",
        subtext="Generated with zero external AI visual dependencies.",
        ai_image=None,
    )
    test_path = tmp_path / "test_pillow_post.jpg"
    test_img.save(test_path, format="JPEG", quality=95)
    assert verify_image(test_path) is True


def test_prompt_builder_hexes_negatives_and_no_hook_text_in_background_mode():
    class DummyBrief:
        def __init__(self):
            self.visual_metaphor = MagicMock(concept="Decentralized multi-region mesh network")
            self.palette = "A"
            self.hook_text = "DO NOT LEAK THIS SECRET HOOK"
            self.headline = "DO NOT LEAK THIS SECRET HEADLINE"

    brief = DummyBrief()
    prompt = build_image_prompt(brief=brief, mode="background")

    # Check palette hexes
    assert "#0C1962" in prompt
    assert "#FF5B2E" in prompt
    assert "#FFE8DE" in prompt

    # Check negative list
    assert "people" in prompt.lower()
    assert "faces" in prompt.lower()
    assert "no text" in prompt.lower()

    # Non-negotiable rule: hook and headline are never leaked into model prompt in background mode
    assert "DO NOT LEAK THIS SECRET HOOK" not in prompt
    assert "DO NOT LEAK THIS SECRET HEADLINE" not in prompt


def test_prompt_builder_palette_b():
    prompt = build_image_prompt(topic="Cloud Observability", palette="B", mode="background")
    assert "#0A0F1F" in prompt
    assert "#00E5FF" in prompt
    assert "#FF5440" in prompt


@patch("requests.post")
def test_log_redaction_secrets_never_appear(mock_post, caplog):
    import logging
    import src.ai_image as ai_mod

    secret_key = "AIzaSyB3123456789012345678901234567890"
    mock_resp = MagicMock()
    mock_resp.status_code = 500
    mock_resp.text = "Internal Server Error"
    mock_post.return_value = mock_resp

    with caplog.at_level(logging.DEBUG):
        ai_mod._generate_gemini("test prompt", api_key=secret_key)

    # Check that the secret key never leaked into captured logs
    for record in caplog.records:
        assert secret_key not in record.message
        assert secret_key not in str(record.args)
