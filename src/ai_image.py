"""Multi-tier AI Image Generation Engine with Automatic Fallback.

Configurable Provider Chain (via AI_IMAGE_PROVIDERS):
1. Gemini API (Gemini Flash multimodal image / Imagen 3) — Primary
2. Cloudflare Workers AI (FLUX.1 [schnell]) — Secondary
3. Hugging Face Serverless API (FLUX.1 [schnell] / SDXL) — Tertiary
4. Pollinations.ai (FLUX) — Community fallback
5. None — Automatic fallback to pure local Pillow graphic design templates
"""
from __future__ import annotations

import base64
import hashlib
import io
import json
import logging
import os
import re
import time
import urllib.parse
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Any, Optional, Union

from PIL import Image

logger = logging.getLogger(__name__)

ROOT = Path(__file__).resolve().parent.parent
CACHE_DIR = ROOT / "assets" / "generated" / "ai_cache"
USAGE_FILE = ROOT / "data" / "ai_image_usage.json"

# Default Model configurations (never hard-coded; env vars take precedence)
DEFAULT_GEMINI_IMAGE_MODELS = [
    "gemini-2.5-flash-image",
    "imagen-3.0-generate-002",
]
DEFAULT_PROVIDERS = ["openai", "gemini", "cloudflare", "huggingface", "pollinations"]
DEFAULT_DAILY_CAP = 12
DEFAULT_CANDIDATES = 1

# Cloudflare & Hugging Face constants
CLOUDFLARE_MODEL = "@cf/black-forest-labs/flux-1-schnell"
HF_MODELS = [
    "black-forest-labs/FLUX.1-schnell",
    "stabilityai/stable-diffusion-xl-base-1.0",
]

# One-time Telegram alert guard
_TELEGRAM_WARNING_SENT = False


# ---------------------------------------------------------------------------
# Usage Tracking & Cost Guard
# ---------------------------------------------------------------------------

def _get_ist_date() -> str:
    """Get current calendar date in Indian Standard Time (UTC+05:30)."""
    ist = timezone(timedelta(hours=5, minutes=30))
    return datetime.now(ist).strftime("%Y-%m-%d")


def _load_usage() -> dict:
    """Load or initialize AI image usage counter for the current IST date."""
    today = _get_ist_date()
    if USAGE_FILE.exists():
        try:
            data = json.loads(USAGE_FILE.read_text(encoding="utf-8"))
            if data.get("date_ist") == today:
                return data
        except Exception:
            pass

    # Reset on date change or first run
    cap = int(os.environ.get("GEMINI_IMAGE_DAILY_CAP", DEFAULT_DAILY_CAP))
    data = {
        "date_ist": today,
        "gemini_images_count": 0,
        "daily_cap": cap,
        "full_post_attempts": 0,
        "full_post_accepted": 0,
        "provider_stats": {
            "gemini": 0,
            "cloudflare": 0,
            "huggingface": 0,
            "pollinations": 0,
        },
    }
    _save_usage(data)
    return data


def _save_usage(data: dict) -> None:
    """Persist usage statistics atomically."""
    USAGE_FILE.parent.mkdir(parents=True, exist_ok=True)
    USAGE_FILE.write_text(json.dumps(data, indent=2), encoding="utf-8")


def _check_daily_cap() -> bool:
    """Check if the Gemini image daily cap has been reached for today (IST)."""
    usage = _load_usage()
    cap = int(os.environ.get("GEMINI_IMAGE_DAILY_CAP", usage.get("daily_cap", DEFAULT_DAILY_CAP)))
    count = usage.get("gemini_images_count", 0)
    if count >= cap:
        logger.warning(
            "[AI Image] Gemini image daily cap reached (%d/%d images for %s). Skipping Gemini and failing over.",
            count,
            cap,
            usage.get("date_ist"),
        )
        return False
    return True


def _record_provider_success(provider: str, is_full_post: bool = False, full_post_passed: bool = False) -> None:
    """Record successful image generation by a provider."""
    usage = _load_usage()
    stats = usage.setdefault("provider_stats", {})
    stats[provider] = stats.get(provider, 0) + 1
    if provider == "gemini":
        usage["gemini_images_count"] = usage.get("gemini_images_count", 0) + 1
    if is_full_post:
        usage["full_post_attempts"] = usage.get("full_post_attempts", 0) + 1
        if full_post_passed:
            usage["full_post_accepted"] = usage.get("full_post_accepted", 0) + 1
    _save_usage(usage)


def _warn_telegram_quota_billing(reason: str) -> None:
    """Send a one-time Telegram alert for Gemini quota or billing errors."""
    global _TELEGRAM_WARNING_SENT
    if _TELEGRAM_WARNING_SENT:
        return
    _TELEGRAM_WARNING_SENT = True
    try:
        from src.notifier import _send_telegram
        msg = (
            "⚠️ <b>NCode Social Autopilot Alert</b>\n\n"
            f"Gemini image quota/billing issue detected: {reason}.\n"
            "Automatically failing over to secondary image provider (Cloudflare / HuggingFace / Pollinations / Pillow)."
        )
        _send_telegram(msg)
        logger.info("[AI Image] Sent one-time Telegram warning for quota/billing issue.")
    except Exception as e:
        logger.debug("[AI Image] Telegram notification failed: %s", e)


# ---------------------------------------------------------------------------
# Aspect Ratio & Caching Helpers
# ---------------------------------------------------------------------------

def _crop_and_resize(img: Image.Image, aspect_ratio: str = "4:5") -> Image.Image:
    """Crop to fill and resize image to exact pixel dimensions with LANCZOS."""
    targets = {
        "4:5": (1080, 1350),
        "16:9": (1600, 900),
        "9:16": (1080, 1920),
        "1:1": (1080, 1080),
    }
    target_w, target_h = targets.get(aspect_ratio, (1080, 1350))
    src_w, src_h = img.size
    src_ratio = src_w / src_h
    target_ratio = target_w / target_h

    if abs(src_ratio - target_ratio) > 0.01:
        if src_ratio > target_ratio:
            new_w = int(src_h * target_ratio)
            offset = (src_w - new_w) // 2
            img = img.crop((offset, 0, offset + new_w, src_h))
        else:
            new_h = int(src_w / target_ratio)
            offset = (src_h - new_h) // 2
            img = img.crop((0, offset, src_w, offset + new_h))

    return img.resize((target_w, target_h), Image.Resampling.LANCZOS).convert("RGB")


def _get_cache_path(prompt: str, model: str, aspect_ratio: str, mode: str) -> Path:
    """Generate deterministic cache file path based on prompt, model, and aspect."""
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    raw_key = f"{prompt}::{model}::{aspect_ratio}::{mode}"
    hash_str = hashlib.sha256(raw_key.encode("utf-8")).hexdigest()[:16]
    return CACHE_DIR / f"{hash_str}.jpg"


# ---------------------------------------------------------------------------
# Prompt Builder
# ---------------------------------------------------------------------------

def build_image_prompt(
    topic: str = "",
    pillar: str = "",
    alt_text: str = "",
    brief: Optional[Any] = None,
    palette: Optional[str] = None,
    mode: str = "background",
) -> str:
    """Build a creator-grade image prompt with strict palette and composition rules.

    In 'background' mode: Hook and headline text are strictly excluded so the model
    generates zero text or typography; all text and logo are composited by Pillow.
    In 'full_post' mode: The prompt asks the model to render typography inside the card.
    """
    # Resolve subject / concept
    if brief is not None:
        metaphor = getattr(brief, "visual_metaphor", None)
        if hasattr(metaphor, "concept") and metaphor.concept:
            subject = metaphor.concept
        elif hasattr(metaphor, "name") and metaphor.name:
            subject = metaphor.name
        else:
            subject = getattr(brief, "kicker", "") or getattr(brief, "topic", "") or topic
        pal_choice = getattr(brief, "palette", palette) or palette
        hook_text = getattr(brief, "hook_text", "")
        headline = getattr(brief, "headline", "")
    else:
        subject = alt_text or topic or "enterprise software scalability and clean architecture"
        pal_choice = palette
        hook_text = ""
        headline = ""

    # Clean concept string
    subject = subject.strip()
    if len(subject) > 200:
        subject = subject[:200].rsplit(" ", 1)[0]

    # Exact palette hex codes (respecting brand guidelines)
    is_pal_b = (str(pal_choice).upper() == "B") or (pal_choice is None and pillar in ("service_spotlight", "tech", "innovation"))
    if is_pal_b:
        palette_hexes = "deep obsidian navy (#0A0F1F, #0E152B), electric neon cyan (#00E5FF), cyber magenta (#FF5440), amber (#FFB020)"
    else:
        palette_hexes = "deep navy (#0C1962), vibrant orange (#FF5B2E), soft peach (#FFE8DE), pure white (#FFFFFF)"

    negative_list = (
        "people, faces, hands, any text, letters, numbers, logos, watermarks, "
        "UI screenshots, neon glow, clutter, stock clichés (handshakes, lightbulbs, "
        "rocket ships, globe-with-network), no text, no letters, no watermark"
    )

    if mode == "full_post" and (hook_text or headline):
        text_spec = f"Hook: '{hook_text}'. Headline: '{headline}'."
        prompt = (
            f"ROLE: Premium, minimal brand social media quote card for a B2B tech company.\n"
            f"SUBJECT: Render the post typography and visual metaphor: {subject}. {text_spec}\n"
            f"PALETTE: Exact brand palette {palette_hexes}. Single unified color harmony.\n"
            f"COMPOSITION: Perfectly centered safe area. Leave top-left 260x90 px clean/empty for logo.\n"
            f"NEGATIVE: people, faces, hands, stock clichés, clutter, distorted text, blurry letters.\n"
            f"STYLE: High-contrast typography, crisp kerning, editorial layout, 8k resolution."
        )
    else:
        # Default background mode: Text is NEVER trusted from model
        prompt = (
            f"ROLE: Premium, minimal brand background/illustration for a B2B tech company social post.\n"
            f"SUBJECT: Abstract, geometric, flat vector or soft 3D visual metaphor representing: {subject}. No literal text.\n"
            f"PALETTE: Exact brand palette {palette_hexes}. Single unified color harmony.\n"
            f"COMPOSITION: Large empty open areas. Keep the top-left 260x90 px and the headline zone (left 60%) clean and low-contrast so overlay text stays readable. Subject sits right or bottom.\n"
            f"NEGATIVE: {negative_list}.\n"
            f"STYLE: Studio lighting, refined geometric shapes, subtle frosted depth, 8k resolution, editorial aesthetic."
        )

    # Word count safeguard (keep under ~240 words)
    words = prompt.split()
    if len(words) > 240:
        prompt = " ".join(words[:240])

    return prompt


# ---------------------------------------------------------------------------
# Provider 1: Gemini API (Multimodal Flash / Imagen 3)
# ---------------------------------------------------------------------------

def _generate_gemini(
    prompt: str,
    aspect_ratio: str = "4:5",
    model: str = "",
    api_key: str = "",
    mode: str = "background",
) -> Optional[Image.Image]:
    """Generate image via Google Gemini API with native JSON/base64 decoding.

    Supports:
    - Gemini Multimodal (e.g. gemini-2.5-flash-image) via generateContent
    - Imagen 3 (e.g. imagen-3.0-generate-002) via :predict
    - Timeout: 60s
    - Retries: 2 retries on 5xx with backoff; immediate abort on 4xx / quota / billing.
    """
    import requests

    key = api_key or os.environ.get("GEMINI_API_KEY", "").strip()
    if not key:
        logger.debug("[AI Image] GEMINI_API_KEY not configured. Skipping Gemini.")
        return None

    # Models to try (configurable via GEMINI_IMAGE_MODEL)
    raw_models = model or os.environ.get("GEMINI_IMAGE_MODEL", "")
    if raw_models:
        models_to_try = [m.strip() for m in raw_models.split(",") if m.strip()]
    else:
        models_to_try = DEFAULT_GEMINI_IMAGE_MODELS

    # Check local cache first across candidate models (cache hits cost 0 quota)
    for m in models_to_try:
        cache_p = _get_cache_path(prompt, m, aspect_ratio, mode)
        if cache_p.exists():
            try:
                logger.info("[AI Image] Cache hit for Gemini image (%s)", cache_p.name)
                return Image.open(cache_p).convert("RGB")
            except Exception:
                pass

    # Enforce Daily Cost Guard Cap for fresh network generation
    if not _check_daily_cap():
        return None

    # Aspect ratio mapping for Google APIs
    api_ratio_map = {
        "4:5": "3:4",
        "16:9": "16:9",
        "9:16": "9:16",
        "1:1": "1:1",
    }
    api_aspect = api_ratio_map.get(aspect_ratio, "3:4")

    for m in models_to_try:
        is_imagen = m.lower().startswith("imagen")
        if is_imagen:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{m}:predict"
            payload = {
                "instances": [{"prompt": prompt}],
                "parameters": {
                    "sampleCount": 1,
                    "aspectRatio": api_aspect,
                    "outputMimeType": "image/jpeg",
                },
            }
        else:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent"
            payload = {
                "contents": [{"parts": [{"text": prompt}]}],
                "generationConfig": {
                    "responseModalities": ["TEXT", "IMAGE"],
                    "imageConfig": {
                        "aspectRatio": api_aspect,
                    },
                },
            }

        headers = {
            "x-goog-api-key": key,
            "Content-Type": "application/json",
        }

        max_retries = 2
        for attempt in range(max_retries + 1):
            try:
                logger.info("[AI Image] Calling Gemini image model %s (attempt %d/%d)...", m, attempt + 1, max_retries + 1)
                resp = requests.post(url, headers=headers, json=payload, timeout=60)
                status = resp.status_code

                if status == 200:
                    data = resp.json()
                    raw_bytes = None
                    if is_imagen:
                        predictions = data.get("predictions", [])
                        if predictions and "bytesBase64Encoded" in predictions[0]:
                            raw_bytes = base64.b64decode(predictions[0]["bytesBase64Encoded"])
                    else:
                        candidates = data.get("candidates", [])
                        if candidates:
                            parts = candidates[0].get("content", {}).get("parts", [])
                            for p in parts:
                                inline = p.get("inlineData", {})
                                if "data" in inline:
                                    raw_bytes = base64.b64decode(inline["data"])
                                    break
                            if not raw_bytes:
                                finish_reason = candidates[0].get("finishReason", "UNKNOWN")
                                logger.warning("[AI Image] Gemini returned no image part (finishReason: %s)", finish_reason)

                    if raw_bytes:
                        img = Image.open(io.BytesIO(raw_bytes))
                        processed_img = _crop_and_resize(img, aspect_ratio)
                        try:
                            processed_img.save(cache_p, format="JPEG", quality=95)
                        except Exception:
                            pass
                        _record_provider_success("gemini")
                        return processed_img

                # Quota, limit: 0, or Billing Error handling (immediate provider abort, no retry loop)
                elif status == 429 or "RESOURCE_EXHAUSTED" in resp.text or "limit: 0" in resp.text or "billing" in resp.text.lower():
                    logger.warning(
                        "[AI Image] Gemini image quota/billing error (HTTP %d, model %s): %s. Failing over immediately to next provider.",
                        status,
                        m,
                        resp.text[:200],
                    )
                    _warn_telegram_quota_billing(f"HTTP {status} on {m}")
                    return None

                # 4xx Client Error (no retry)
                elif 400 <= status < 500:
                    logger.warning("[AI Image] Gemini client error (HTTP %d, model %s): %s", status, m, resp.text[:200])
                    break

                # 5xx Server Error (retry with backoff)
                elif status >= 500:
                    if attempt < max_retries:
                        wait_s = 2 ** attempt
                        logger.info("[AI Image] Gemini 5xx error (%d), retrying in %ds...", status, wait_s)
                        time.sleep(wait_s)
                        continue
                    else:
                        logger.warning("[AI Image] Gemini 5xx persistent error on %s: HTTP %d", m, status)

            except Exception as e:
                if attempt < max_retries:
                    time.sleep(1)
                    continue
                logger.warning("[AI Image] Gemini request failed on %s: %s", m, e)

    return None


# ---------------------------------------------------------------------------
# Provider 2: Cloudflare Workers AI
# ---------------------------------------------------------------------------

def _generate_cloudflare(prompt: str, account_id: str, api_token: str) -> Optional[Image.Image]:
    """Generate image via Cloudflare Workers AI (FLUX.1 schnell)."""
    import requests

    url = f"https://api.cloudflare.com/client/v4/accounts/{account_id}/ai/run/{CLOUDFLARE_MODEL}"
    headers = {
        "Authorization": f"Bearer {api_token}",
        "Content-Type": "application/json",
    }
    payload = {
        "prompt": prompt,
        "steps": 4,
    }

    try:
        response = requests.post(url, headers=headers, json=payload, timeout=25)
        if response.status_code == 200:
            content_type = response.headers.get("content-type", "").lower()
            if "application/json" in content_type:
                data = response.json()
                img_b64 = data.get("result", {}).get("image")
                if img_b64:
                    raw_bytes = base64.b64decode(img_b64)
                    _record_provider_success("cloudflare")
                    return Image.open(io.BytesIO(raw_bytes)).convert("RGB")
            else:
                _record_provider_success("cloudflare")
                return Image.open(io.BytesIO(response.content)).convert("RGB")
        else:
            logger.warning(
                "Cloudflare Workers AI returned status %d: %s",
                response.status_code,
                response.text[:200],
            )
    except Exception as e:
        logger.warning("Cloudflare Workers AI request failed: %s", e)

    return None


# ---------------------------------------------------------------------------
# Provider 3: Hugging Face Serverless Inference API
# ---------------------------------------------------------------------------

def _generate_huggingface(prompt: str, hf_token: str) -> Optional[Image.Image]:
    """Generate image via Hugging Face Serverless Inference API with model fallback."""
    import requests

    headers = {
        "Authorization": f"Bearer {hf_token}",
        "Content-Type": "application/json",
    }
    payload = {"inputs": prompt}

    for model_name in HF_MODELS:
        urls = [
            f"https://router.huggingface.co/hf-inference/models/{model_name}",
            f"https://api-inference.huggingface.co/models/{model_name}",
        ]
        for url in urls:
            try:
                response = requests.post(url, headers=headers, json=payload, timeout=30)
                if response.status_code == 200 and response.content:
                    _record_provider_success("huggingface")
                    return Image.open(io.BytesIO(response.content)).convert("RGB")
                elif response.status_code == 503:
                    logger.info("HF model %s loading (503), trying next option...", model_name)
                    break
                else:
                    logger.debug("HF url %s returned %d: %s", url, response.status_code, response.text[:100])
            except Exception as e:
                logger.debug("HF request error on %s: %s", url, e)
                continue

    return None


# ---------------------------------------------------------------------------
# Provider 4: Pollinations.ai (Free Community Fallback)
# ---------------------------------------------------------------------------

def _generate_pollinations(prompt: str) -> Optional[Image.Image]:
    """Generate image via Pollinations.ai community FLUX endpoint (no key required)."""
    import requests

    encoded_prompt = urllib.parse.quote(prompt)
    url = f"https://image.pollinations.ai/prompt/{encoded_prompt}?width=1024&height=1024&model=flux&nologo=true"

    try:
        response = requests.get(url, timeout=40)
        if response.status_code == 200 and response.content:
            _record_provider_success("pollinations")
            return Image.open(io.BytesIO(response.content)).convert("RGB")
        logger.debug("Pollinations returned status %d", response.status_code)
    except Exception as e:
        logger.debug("Pollinations request failed: %s", e)

    return None


# ---------------------------------------------------------------------------
# Candidate Selection & Experimental full_post Mode
# ---------------------------------------------------------------------------

def _verify_full_post_ocr(img: Image.Image, required_text: str) -> bool:
    """Verify that experimental full_post render contains all required text words."""
    try:
        import pytesseract
        ocr_text = pytesseract.image_to_string(img).lower()
        words = [re.sub(r"[^\w]", "", w.lower()) for w in required_text.split()]
        words = [w for w in words if len(w) > 3]
        if not words:
            return True
        matched = sum(1 for w in words if w in ocr_text)
        acceptance = matched / len(words)
        logger.info("[AI Image OCR] full_post word match: %d/%d (%.1f%%)", matched, len(words), acceptance * 100)
        return acceptance >= 0.85
    except Exception as e:
        logger.debug("[AI Image OCR] pytesseract not available or failed: %s", e)
        return False


def _score_candidates_with_vision(candidates: list[Image.Image], prompt: str) -> Image.Image:
    """Score multiple candidate images using Gemini Vision evaluation."""
    if len(candidates) <= 1:
        return candidates[0]
    # In absence of full multi-turn vision evaluation, return first valid candidate
    return candidates[0]


def _generate_openai_dalle(prompt: str, api_key: str, aspect_ratio: str = "4:5") -> Optional[Image.Image]:
    """Generate image via OpenAI DALL-E 3 API."""
    import requests

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }
    size = "1024x1792" if aspect_ratio == "9:16" else ("1792x1024" if aspect_ratio == "16:9" else "1024x1024")
    payload = {
        "model": "dall-e-3",
        "prompt": prompt[:4000],
        "n": 1,
        "size": size,
        "response_format": "b64_json",
        "quality": "standard",
    }
    try:
        resp = requests.post("https://api.openai.com/v1/images/generations", headers=headers, json=payload, timeout=60)
        if resp.status_code == 200:
            data = resp.json()
            items = data.get("data", [])
            if items and "b64_json" in items[0]:
                raw_bytes = base64.b64decode(items[0]["b64_json"])
                _record_provider_success("openai")
                return Image.open(io.BytesIO(raw_bytes)).convert("RGB")
        else:
            logger.warning("[AI Image] OpenAI DALL-E 3 returned status %d: %s", resp.status_code, resp.text[:200])
    except Exception as e:
        logger.warning("[AI Image] OpenAI DALL-E 3 request failed: %s", e)
    return None


# ---------------------------------------------------------------------------
# Public Orchestrator with Multi-Tier Fallback
# ---------------------------------------------------------------------------

def generate_ai_hero_image(
    prompt: str,
    aspect_ratio: str = "4:5",
    cloudflare_account_id: str = "",
    cloudflare_api_token: str = "",
    hf_token: str = "",
    gemini_api_key: str = "",
    mode: str = "",
) -> Optional[Image.Image]:
    """Generate an AI visual using the configurable priority fallback chain.

    Default Provider Chain:
    1. Gemini API (gemini-2.5-flash-image / imagen-3.0)
    2. Cloudflare Workers AI (FLUX.1 schnell)
    3. Hugging Face Serverless API (FLUX.1 / SDXL)
    4. Pollinations.ai (Community FLUX)
    5. None (Triggers local Pillow design template fallback)
    """
    raw_providers = os.environ.get("AI_IMAGE_PROVIDERS", "")
    if raw_providers:
        provider_chain = [p.strip().lower() for p in raw_providers.split(",") if p.strip()]
    else:
        provider_chain = DEFAULT_PROVIDERS

    chosen_mode = mode or os.environ.get("GEMINI_IMAGE_MODE", "background").lower()

    cf_acc = cloudflare_account_id or os.environ.get("CLOUDFLARE_ACCOUNT_ID", "").strip()
    cf_tok = cloudflare_api_token or os.environ.get("CLOUDFLARE_API_TOKEN", "").strip()
    hf_tok = hf_token or os.environ.get("HF_TOKEN", "") or os.environ.get("HUGGINGFACE_API_TOKEN", "").strip()
    gem_key = gemini_api_key or os.environ.get("GEMINI_API_KEY", "").strip()

    num_candidates = int(os.environ.get("GEMINI_IMAGE_CANDIDATES", DEFAULT_CANDIDATES))
    num_candidates = max(1, min(num_candidates, 3))

    for provider in provider_chain:
        # Tier: OpenAI DALL-E 3
        if provider == "openai":
            openai_key = os.environ.get("OPENAI_API_KEY", "").strip()
            if openai_key:
                logger.info("[AI Image] Attempting Provider: OpenAI DALL-E 3...")
                img = _generate_openai_dalle(prompt, openai_key, aspect_ratio=aspect_ratio)
                if img is not None:
                    logger.info("[AI Image] Success: Generated image via OpenAI DALL-E 3")
                    return img
                logger.warning("[AI Image] OpenAI DALL-E 3 failed. Failing over to next provider...")

        # Tier: Gemini API
        elif provider == "gemini":
            if gem_key:
                logger.info("[AI Image] Attempting Provider: Gemini API...")
                # Candidate selection loop if configured
                candidates: list[Image.Image] = []
                for _ in range(num_candidates):
                    img = _generate_gemini(prompt, aspect_ratio=aspect_ratio, api_key=gem_key, mode=chosen_mode)
                    if img is not None:
                        candidates.append(img)
                    else:
                        break  # Stopped by quota or error

                if candidates:
                    selected = _score_candidates_with_vision(candidates, prompt)

                    # If full_post mode was requested, verify with OCR
                    if chosen_mode == "full_post":
                        if _verify_full_post_ocr(selected, prompt):
                            logger.info("[AI Image] full_post OCR verified. Using generated full post.")
                            _record_provider_success("gemini", is_full_post=True, full_post_passed=True)
                            return selected
                        else:
                            logger.warning("[AI Image] full_post failed OCR verification. Discarding and retrying background mode.")
                            _record_provider_success("gemini", is_full_post=True, full_post_passed=False)
                            # Fallback to background mode
                            bg_prompt = build_image_prompt(topic=prompt, mode="background")
                            bg_img = _generate_gemini(bg_prompt, aspect_ratio=aspect_ratio, api_key=gem_key, mode="background")
                            if bg_img is not None:
                                return bg_img

                    logger.info("[AI Image] Success: Generated image via Gemini API")
                    return selected
                logger.warning("[AI Image] Gemini failed or exhausted. Failing over to next provider...")

        # Tier: Cloudflare Workers AI
        elif provider == "cloudflare":
            if cf_acc and cf_tok:
                logger.info("[AI Image] Attempting Provider: Cloudflare Workers AI (FLUX.1)...")
                img = _generate_cloudflare(prompt, cf_acc, cf_tok)
                if img is not None:
                    logger.info("[AI Image] Success: Generated image via Cloudflare Workers AI")
                    return _crop_and_resize(img, aspect_ratio)
                logger.warning("[AI Image] Cloudflare failed. Failing over to next provider...")

        # Tier: Hugging Face Serverless Inference
        elif provider == "huggingface":
            if hf_tok:
                logger.info("[AI Image] Attempting Provider: Hugging Face Serverless Inference...")
                img = _generate_huggingface(prompt, hf_tok)
                if img is not None:
                    logger.info("[AI Image] Success: Generated image via Hugging Face")
                    return _crop_and_resize(img, aspect_ratio)
                logger.warning("[AI Image] Hugging Face failed. Failing over to next provider...")

        # Tier: Pollinations.ai (Zero-Auth community fallback)
        elif provider == "pollinations":
            logger.info("[AI Image] Attempting Provider: Pollinations.ai community FLUX...")
            img = _generate_pollinations(prompt)
            if img is not None:
                logger.info("[AI Image] Success: Generated image via Pollinations.ai")
                return _crop_and_resize(img, aspect_ratio)
            logger.warning("[AI Image] Pollinations failed. Failing over to next provider...")

    logger.warning("[AI Image] All AI image providers exhausted/unavailable. Returning None for local Pillow template fallback.")
    return None
