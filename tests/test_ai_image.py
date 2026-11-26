"""Tests for Multi-Tier AI Image Generation and Fallback Engine."""
from __future__ import annotations

import base64
import io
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

@patch("src.ai_image._generate_cloudflare")
@patch("src.ai_image._generate_huggingface")
def test_fallback_cloudflare_to_huggingface(mock_hf, mock_cf):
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


@patch("src.ai_image._generate_cloudflare")
@patch("src.ai_image._generate_huggingface")
@patch("src.ai_image._generate_pollinations")
def test_fallback_to_pollinations(mock_polli, mock_hf, mock_cf):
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


@patch("src.ai_image._generate_cloudflare")
@patch("src.ai_image._generate_huggingface")
@patch("src.ai_image._generate_pollinations")
def test_all_tiers_fail_returns_none(mock_polli, mock_hf, mock_cf):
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
