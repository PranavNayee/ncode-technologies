"""LLM provider abstraction: Gemini (primary) → Groq (fallback).

Produces structured JSON validated by pydantic PostContent model.
"""
from __future__ import annotations

import json
import logging
import os
import time
from typing import Any, Optional

from pydantic import BaseModel, Field, ValidationError, field_validator

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Pydantic output model
# ---------------------------------------------------------------------------

class SlideContent(BaseModel):
    headline: str
    body: str


class PostContent(BaseModel):
    hook_line: str = Field(..., max_length=125)
    caption: str = Field(..., max_length=2200)
    cta: str
    hashtags: list[str] = Field(..., min_length=5, max_length=8)
    alt_text: str = Field(..., max_length=500)
    image_headline: str = Field(..., max_length=80)
    image_subtext: str = Field(..., max_length=120)
    slides: list[SlideContent] = Field(default_factory=list)
    topic: str
    content_pillar: str
    hook_style: str = Field(
        default="how_to",
        description="One of: question, stat, myth_buster, how_to, bold_claim"
    )
    first_comment: str = Field(default="")

    @field_validator("hashtags")
    @classmethod
    def clean_hashtags(cls, v: list[str]) -> list[str]:
        result = []
        for tag in v:
            tag = tag.strip()
            if not tag.startswith("#"):
                tag = "#" + tag
            result.append(tag)
        return result

    @field_validator("hook_style")
    @classmethod
    def valid_hook_style(cls, v: str) -> str:
        valid = {"question", "stat", "myth_buster", "how_to", "bold_claim"}
        return v if v in valid else "how_to"


# ---------------------------------------------------------------------------
# Prompt builder
# ---------------------------------------------------------------------------

def _build_system_prompt(brand: dict) -> str:
    company = brand.get("company", {})
    stats = brand.get("stats", {})
    cta_lines = brand.get("cta_lines", [])
    banned = brand.get("banned_words", [])
    banned_topics = brand.get("banned_topics", [])
    return f"""You are a social media content writer for {company.get('name', 'Zentora Digital')}.

BRAND FACTS (use ONLY these — never invent numbers or claims):
- Company: {company.get('name', 'Zentora Digital')}
- Tagline: "{company.get('tagline', 'Innovate. Automate. Elevate.')}"
- Slogan: "{company.get('slogan', 'Build Smarter. Scale Faster. Grow Bigger.')}"
- Mission: "{company.get('headline', 'Digital Solutions That Drive Real Growth.')}"
- Core Services: Web Development, App Development, Automation Solutions, Digital Marketing
- Why Choose Us: Reliable & Secure Solutions, Result-Oriented Approach, Innovative & Creative, Client-Centric Support, On-Time Delivery, Scalable for Growth
- Website: {company.get('website', 'https://www.zentoradigital.com')}
- Instagram: {company.get('instagram_handle', '@zentoradigital')}
- Contact: {company.get('email', 'nayenpranav727@gmail.com')} | WhatsApp {company.get('whatsapp', '+91-8780664338')}

VOICE: Innovative, ambitious, professional, friendly, confident, simple English. Max 3 emojis total.
Focus on tangible client outcomes: how smart automation, custom software, and modern apps save time and drive revenue.

INSTAGRAM ALGORITHM & REACH OPTIMIZATION:
- First 125 characters (Hook Line): Must be a scroll-stopping, curiosity-driven statement or surprising insight. This is before the "...more" fold and determines if users stay.
- Formatting: Short, punchy 1-2 sentence paragraphs with whitespace. Never giant walls of text.
- Save/Share Focus: Structure content so readers want to BOOKMARK it (actionable checklists, lessons, architectural decisions).
- SEO Discovery: Seamlessly incorporate natural high-intent search terms (e.g. web development, custom app development, workflow automation, digital marketing).

BANNED WORDS: {', '.join(banned)}
BANNED TOPICS: {', '.join(banned_topics)}

CTA OPTIONS (pick one that fits): {'; '.join(cta_lines[:5])}

OUTPUT FORMAT: Return ONLY valid JSON matching this schema exactly:
{{
  "hook_line": "...",          // scroll-stopping first line, under 125 chars
  "caption": "...",            // full caption, max 2200 chars, starts with hook_line
  "cta": "...",                // one clear call-to-action
  "hashtags": ["#tag1",...],   // 5-8 tags, mix niche + mid-size + #ZentoraDigital
  "alt_text": "...",           // image description for accessibility, max 500 chars
  "image_headline": "...",     // main text on image, max 80 chars
  "image_subtext": "...",      // secondary text on image, max 120 chars
  "slides": [],                // array of {{headline, body}} for carousels; [] for single
  "topic": "...",              // topic ID or brief label
  "content_pillar": "...",     // education|service_spotlight|portfolio|trust|culture|engagement|festival
  "hook_style": "...",         // question|stat|bold_claim|how_to|story
  "first_comment": "..."       // optional first comment
}}
Return only the JSON object — no markdown, no explanation."""


def _build_user_prompt(
    plan_dict: dict,
    brand: dict,
    hook_style_weights: dict[str, float],
) -> str:
    # Bias hook style toward best-performing
    best_hook = max(hook_style_weights, key=hook_style_weights.get) if hook_style_weights else "how_to"

    festival_info = ""
    if plan_dict.get("festival"):
        f = plan_dict["festival"]
        festival_info = f"""
FESTIVAL CONTEXT:
  Name: {f.get('name')}
  Tone: {f.get('tone')}
  Content note: {f.get('content_note')}
  Emoji hint: {f.get('emoji_hint', '')}
  Is advance wish: {f.get('is_advance', False)}
  IMPORTANT: No hard sales pitch on this festival post. Warm greeting, then subtle tech brand tie-in.
"""

    carousel_note = ""
    if plan_dict.get("is_carousel"):
        carousel_note = """
This should be a CAROUSEL post. Create 4-6 slides.
Each slide: short punchy headline + 1-3 line body.
Slide 1: strong hook/problem statement.
Slides 2-N: one tip or point each.
Last slide: CTA + @zentoradigital.
Populate the "slides" array accordingly.
"""

    return f"""Create an Instagram post for Zentora Digital.

Topic: {plan_dict.get('topic_title', '')}
Topic ID: {plan_dict.get('topic_id', '')}
Pillar: {plan_dict.get('pillar', '')}
Content type: {plan_dict.get('content_type', '')}
Preferred hook style: {best_hook}

{festival_info}{carousel_note}

Write a compelling post that serves Zentora Digital's audience of founders, startups, and SMBs.
Remember: max 3 emojis, no banned words, no fabricated stats."""


# ---------------------------------------------------------------------------
# Provider implementations
# ---------------------------------------------------------------------------

# Google retires Gemini models regularly (gemini-2.0-flash shut down 2026-06-01).
# Override with the GEMINI_MODEL env var (comma-separated, tried in order).
DEFAULT_GEMINI_MODELS = ["gemini-2.5-flash", "gemini-2.5-pro", "gemini-1.5-flash"]
DEFAULT_GROQ_MODEL = "openai/gpt-oss-120b"


def _gemini_models() -> list[str]:
    raw = os.environ.get("GEMINI_MODEL", "")
    models = [m.strip() for m in raw.split(",") if m.strip()]
    return models or DEFAULT_GEMINI_MODELS


def _call_gemini(system: str, user: str, api_key: str, model: str = "", max_tokens: int = 4096) -> str:
    """Call Google Gemini API with native JSON mode and generous token allocation."""
    import urllib.request

    model = model or _gemini_models()[0]
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
    payload = {
        "contents": [
            {
                "parts": [
                    {"text": system + "\n\n" + user}
                ]
            }
        ],
        "generationConfig": {
            "maxOutputTokens": max_tokens,
            "temperature": 0.7,
            "responseMimeType": "application/json",
        },
    }
    data = json.dumps(payload).encode()
    req = urllib.request.Request(
        url,
        data=data,
        headers={
            "Content-Type": "application/json",
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7)",
            "x-goog-api-key": api_key,
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        result = json.loads(resp.read().decode())

    candidates = result.get("candidates", [])
    if not candidates:
        raise ValueError(f"Gemini returned no candidates: {result}")
    content = candidates[0].get("content", {})
    parts = content.get("parts", [])
    if not parts or "text" not in parts[0]:
        finish_reason = candidates[0].get("finishReason", "UNKNOWN")
        raise ValueError(f"Gemini returned empty parts (finishReason: {finish_reason}): {result}")
    text = parts[0]["text"]
    return text


def _call_groq(system: str, user: str, api_key: str, max_tokens: int = 4096) -> str:
    """Call Groq API with native JSON mode as fallback."""
    import urllib.request

    url = "https://api.groq.com/openai/v1/chat/completions"
    payload = {
        "model": os.environ.get("GROQ_MODEL", DEFAULT_GROQ_MODEL),
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        "max_tokens": max_tokens,
        "temperature": 0.7,
        "response_format": {"type": "json_object"},
    }
    data = json.dumps(payload).encode()
    req = urllib.request.Request(
        url,
        data=data,
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}",
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7)",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        result = json.loads(resp.read().decode())

    choices = result.get("choices", [])
    if not choices or "message" not in choices[0]:
        raise ValueError(f"Groq returned no valid choices: {result}")
    return choices[0]["message"]["content"]


def _extract_json(text: str) -> str:
    """Extract JSON object from LLM response (strip markdown fences)."""
    text = text.strip()
    if text.startswith("```"):
        lines = text.split("\n")
        # Remove opening fence
        lines = lines[1:]
        # Remove closing fence
        if lines and lines[-1].strip().startswith("```"):
            lines = lines[:-1]
        text = "\n".join(lines).strip()
    # Find the outermost {...}
    start = text.find("{")
    end = text.rfind("}") + 1
    if start != -1 and end > start:
        return text[start:end]
    return text


def call_llm(system_prompt: str, user_prompt: str, response_format: str = "text") -> str:
    """Unified LLM call interface trying Gemini then Groq. Returns raw or JSON string."""
    gemini_key = os.environ.get("GEMINI_API_KEY", "")
    groq_key = os.environ.get("GROQ_API_KEY", "")

    last_err = None
    if gemini_key:
        for m in _gemini_models():
            try:
                res = _call_gemini(system_prompt, user_prompt, gemini_key, model=m)
                if response_format == "json":
                    return _extract_json(res)
                return res
            except Exception as e:
                last_err = e
    if groq_key:
        try:
            res = _call_groq(system_prompt, user_prompt, groq_key)
            if response_format == "json":
                return _extract_json(res)
            return res
        except Exception as e:
            last_err = e

    raise RuntimeError(f"All LLM providers failed or unconfigured: {last_err}")


# ---------------------------------------------------------------------------
# Public interface
# ---------------------------------------------------------------------------

def generate_post_content(
    plan_dict: dict,
    brand: dict,
    hook_style_weights: Optional[dict[str, float]] = None,
    max_retries: int = 3,
) -> PostContent:
    """Generate and validate post content. Retries up to max_retries times.

    Provider order: Gemini → Groq → template fallback.
    """
    if hook_style_weights is None:
        hook_style_weights = {"how_to": 0.2, "question": 0.2, "stat": 0.2,
                              "myth_buster": 0.2, "bold_claim": 0.2}

    gemini_key = os.environ.get("GEMINI_API_KEY", "")
    groq_key = os.environ.get("GROQ_API_KEY", "")

    system = _build_system_prompt(brand)
    user = _build_user_prompt(plan_dict, brand, hook_style_weights)

    providers: list[tuple[str, Any]] = []
    if gemini_key:
        for _m in _gemini_models():
            providers.append((f"gemini:{_m}", lambda s, u, _m=_m: _call_gemini(s, u, gemini_key, _m)))
    if groq_key:
        providers.append(("groq", lambda s, u: _call_groq(s, u, groq_key)))

    last_error: Optional[Exception] = None

    if not providers:
        logger.warning("No LLM API keys configured — using template fallback.")
        return _template_fallback(plan_dict, brand)

    dead: set[str] = set()  # providers that returned 400/403/404 (retired model, bad key)
    for attempt in range(max_retries):
        for provider_name, caller in providers:
            if provider_name in dead:
                continue
            try:
                logger.info("LLM attempt %d via %s", attempt + 1, provider_name)
                raw = caller(system, user)
                json_str = _extract_json(raw)
                parsed = json.loads(json_str)
                content = PostContent(**parsed)
                logger.info("LLM success via %s on attempt %d", provider_name, attempt + 1)
                return content
            except (ValidationError, json.JSONDecodeError, KeyError, ValueError) as e:
                logger.warning(
                    "LLM attempt %d via %s failed validation: %s",
                    attempt + 1, provider_name, e
                )
                last_error = e
            except Exception as e:
                code = getattr(e, "code", None)
                if code in (400, 403, 404):
                    dead.add(provider_name)
                    logger.warning("%s unavailable (HTTP %s) — skipping it for this run.", provider_name, code)
                else:
                    logger.warning(
                        "LLM attempt %d via %s network error: %s",
                        attempt + 1, provider_name, e
                    )
                last_error = e

        if attempt < max_retries - 1:
            wait = 2 ** attempt
            logger.info("Waiting %ds before retry…", wait)
            time.sleep(wait)

    logger.error("All LLM attempts failed. Using template fallback. Last error: %s", last_error)
    return _template_fallback(plan_dict, brand)


def _template_fallback(plan_dict: dict, brand: dict) -> PostContent:
    """Pre-written template fallback when all LLM calls fail."""
    stats = brand.get("stats", {})
    pillar = plan_dict.get("pillar", "education")
    title = plan_dict.get("topic_title", "Software development for your business")

    festival = plan_dict.get("festival")
    if festival:
        name = festival.get("name", "this special day")
        hook = f"Warm wishes from Zentora Digital on {name}! 🎉"
        caption = (
            f"{hook}\n\n"
            f"On behalf of our entire team, we wish you joy, innovation, and continuous growth.\n\n"
            f"Zentora Digital — Innovate. Automate. Elevate.\n"
            f"Transforming ideas into powerful digital solutions for businesses worldwide.\n\n"
            f"💬 DM us or WhatsApp +91 8780664338 to connect."
        )
        return PostContent(
            hook_line=hook,
            caption=caption,
            cta="DM us or WhatsApp +91 8780664338",
            hashtags=["#ZentoraDigital", "#FestivalGreetings", "#HappyFestival", "#ITCompany", "#DigitalGrowth"],
            alt_text=f"Zentora Digital wishes you a Happy {name}",
            image_headline=f"Happy {name}!",
            image_subtext="From the Zentora Digital Family",
            slides=[],
            topic=plan_dict.get("topic_id", "festival"),
            content_pillar="festival",
            hook_style="bold_claim",
            first_comment="",
        )

    hook = "Build Smarter. Scale Faster. Grow Bigger. Ready to elevate your digital presence?"
    caption = (
        f"{hook}\n\n"
        f"{title}\n\n"
        f"At Zentora Digital, we help businesses transform ideas into powerful digital solutions that deliver real results.\n\n"
        f"From responsive Web Development and custom App Development to workflow Automation and result-driven Digital Marketing — we build technology that drives measurable growth.\n\n"
        f"💬 DM us or WhatsApp +91 8780664338 for a free technical consultation."
    )
    return PostContent(
        hook_line=hook[:125],
        caption=caption,
        cta="DM us or WhatsApp +91 8780664338",
        hashtags=["#ZentoraDigital", "#WebDevelopment", "#AppDevelopment", "#AutomationSolutions", "#DigitalMarketing"],
        alt_text=f"Zentora Digital: {title}",
        image_headline=title[:80],
        image_subtext="Innovate. Automate. Elevate.",
        slides=[],
        topic=plan_dict.get("topic_id", "fallback"),
        content_pillar=pillar,
        hook_style="stat",
        first_comment="",
    )
