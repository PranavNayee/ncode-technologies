"""Multi-tier AI Image Generation Engine with Automatic Fallback.

Priority Chain:
1. Cloudflare Workers AI (FLUX.1 [schnell]) — 10,000 free neurons/day (~30-40 free images daily).
2. Hugging Face Serverless API (FLUX.1 [schnell] / SDXL) — Dynamic free tier failover.
3. Pollinations.ai (FLUX) — Free zero-auth community fallback.
4. Graceful None — Automatically falls back to local Pillow graphic design templates.
"""
from __future__ import annotations

import base64
import io
import json
import logging
import os
import urllib.parse
from typing import Optional

from PIL import Image

logger = logging.getLogger(__name__)

# Primary: Cloudflare Workers AI model
CLOUDFLARE_MODEL = "@cf/black-forest-labs/flux-1-schnell"

# Secondary: Hugging Face models (tried in order)
HF_MODELS = [
    "black-forest-labs/FLUX.1-schnell",
    "stabilityai/stable-diffusion-xl-base-1.0",
]


def build_image_prompt(topic: str, pillar: str = "", alt_text: str = "") -> str:
    """Build a creator-grade 3D tech prompt optimized for FLUX/SDXL models."""
    # Clean topic and alt text
    concept = (alt_text or topic).strip()
    if len(concept) > 200:
        concept = concept[:200].rsplit(" ", 1)[0]

    # Theme guidelines: NCode Cyber Obsidian, Neon Cyan & Amber Accent
    style_keywords = (
        "futuristic 3D isometric render, ultra-detailed technological concept, "
        "glowing electric neon cyan and vibrant cyber magenta holographic lighting, "
        "deep obsidian navy dark background (#060B18), glossy frosted glass textures, "
        "octane render, 8k resolution, cinematic lighting, sleek minimalism, "
        "no text, no letters, no watermark, high contrast"
    )

    return f"{concept}, {style_keywords}"


# ---------------------------------------------------------------------------
# Provider 1: Cloudflare Workers AI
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
                    return Image.open(io.BytesIO(raw_bytes)).convert("RGB")
            else:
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
# Provider 2: Hugging Face Serverless Inference API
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
        # Support both standard router and legacy inference endpoints
        urls = [
            f"https://router.huggingface.co/hf-inference/models/{model_name}",
            f"https://api-inference.huggingface.co/models/{model_name}",
        ]
        for url in urls:
            try:
                response = requests.post(url, headers=headers, json=payload, timeout=30)
                if response.status_code == 200 and response.content:
                    # Valid image response
                    return Image.open(io.BytesIO(response.content)).convert("RGB")
                elif response.status_code == 503:
                    # Model loading or temporarily unavailable, try next
                    logger.info("HF model %s loading (503), trying next option...", model_name)
                    break
                else:
                    logger.debug("HF url %s returned %d: %s", url, response.status_code, response.text[:100])
            except Exception as e:
                logger.debug("HF request error on %s: %s", url, e)
                continue

    return None


# ---------------------------------------------------------------------------
# Provider 3: Pollinations.ai (Free Community Fallback)
# ---------------------------------------------------------------------------

def _generate_pollinations(prompt: str) -> Optional[Image.Image]:
    """Generate image via Pollinations.ai community FLUX endpoint (no key required)."""
    import requests

    encoded_prompt = urllib.parse.quote(prompt)
    url = f"https://image.pollinations.ai/prompt/{encoded_prompt}?width=1024&height=1024&model=flux&nologo=true"

    try:
        response = requests.get(url, timeout=40)
        if response.status_code == 200 and response.content:
            return Image.open(io.BytesIO(response.content)).convert("RGB")
        logger.debug("Pollinations returned status %d", response.status_code)
    except Exception as e:
        logger.debug("Pollinations request failed: %s", e)

    return None


# ---------------------------------------------------------------------------
# Public Orchestrator with Multi-Tier Fallback
# ---------------------------------------------------------------------------

def generate_ai_hero_image(
    prompt: str,
    cloudflare_account_id: str = "",
    cloudflare_api_token: str = "",
    hf_token: str = "",
) -> Optional[Image.Image]:
    """Generate an AI hero visual using the priority fallback chain.

    Tiers:
    1. Cloudflare Workers AI (FLUX.1 schnell)
    2. Hugging Face Serverless API (FLUX.1 / SDXL)
    3. Pollinations.ai (Community FLUX)
    4. None (triggers local template engine fallback)
    """
    cf_acc = cloudflare_account_id or os.environ.get("CLOUDFLARE_ACCOUNT_ID", "").strip()
    cf_tok = cloudflare_api_token or os.environ.get("CLOUDFLARE_API_TOKEN", "").strip()
    hf_tok = hf_token or os.environ.get("HF_TOKEN", "") or os.environ.get("HUGGINGFACE_API_TOKEN", "").strip()

    # Tier 1: Cloudflare Workers AI
    if cf_acc and cf_tok:
        logger.info("[AI Image] Attempting Tier 1: Cloudflare Workers AI (FLUX.1)...")
        img = _generate_cloudflare(prompt, cf_acc, cf_tok)
        if img is not None:
            logger.info("[AI Image] Tier 1 Success: Generated image via Cloudflare Workers AI")
            return img
        logger.warning("[AI Image] Tier 1 failed or exhausted. Failing over to Tier 2...")

    # Tier 2: Hugging Face Serverless Inference
    if hf_tok:
        logger.info("[AI Image] Attempting Tier 2: Hugging Face Serverless Inference...")
        img = _generate_huggingface(prompt, hf_tok)
        if img is not None:
            logger.info("[AI Image] Tier 2 Success: Generated image via Hugging Face")
            return img
        logger.warning("[AI Image] Tier 2 failed or throttled. Failing over to Tier 3...")

    # Tier 3: Pollinations.ai (Zero-Auth community fallback)
    logger.info("[AI Image] Attempting Tier 3: Pollinations.ai community FLUX...")
    img = _generate_pollinations(prompt)
    if img is not None:
        logger.info("[AI Image] Tier 3 Success: Generated image via Pollinations.ai")
        return img

    logger.warning("[AI Image] All AI image providers exhausted/unavailable. Returning None for local template fallback.")
    return None
