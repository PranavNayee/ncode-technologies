"""LLM provider abstraction: Gemini (primary) → Groq (fallback).

Produces structured JSON validated by pydantic PostContent model.
"""
from __future__ import annotations

import json
import logging
import os
import time
from typing import Any, Optional
from pathlib import Path

from pydantic import BaseModel, Field, ValidationError, field_validator, model_validator

logger = logging.getLogger(__name__)

ROOT = Path(__file__).resolve().parent.parent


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
    hashtags: list[str] = Field(..., min_length=1, max_length=30)
    alt_text: str = Field(..., max_length=500)
    image_headline: str = Field(default="", max_length=120)
    image_subtext: str = Field(default="", max_length=200)
    slides: list[SlideContent] = Field(default_factory=list)
    topic: str = Field(default="")
    content_pillar: str = Field(default="")
    hook_style: str = Field(
        default="how_to",
        description="One of: question, stat, myth_buster, how_to, bold_claim"
    )
    first_comment: str = Field(default="")

    # Creative Director fields
    concept: str = Field(default="")
    visual_metaphor: str = Field(default="")
    layout: str = Field(default="portrait_hero")
    palette: str = Field(default="A")
    kicker: str = Field(default="")
    hook_text: str = Field(default="")
    headline: str = Field(default="")
    highlight_word: str = Field(default="")
    supporting_line: str = Field(default="")
    supporting_points: list[str] = Field(default_factory=list)
    cta_text: str = Field(default="ncodetechnologies.com")
    photo_plan: dict = Field(default_factory=dict)
    background_prompt: str = Field(default="")
    decor: list[str] = Field(default_factory=list)
    formats: dict = Field(default_factory=dict)
    design_rationale: str = Field(default="")
    qa: dict = Field(default_factory=dict)

    @model_validator(mode="before")
    @classmethod
    def populate_aliases(cls, data: Any) -> Any:
        if isinstance(data, dict):
            # Unpack Master Creative Director AI nested structures if present
            if isinstance(data.get("caption"), dict):
                cap_dict = data["caption"]
                if not data.get("hook_line"):
                    data["hook_line"] = cap_dict.get("hook_line", "")
                if not data.get("hashtags"):
                    data["hashtags"] = cap_dict.get("hashtags", [])
                if not data.get("cta"):
                    data["cta"] = cap_dict.get("cta", "")
                parts = [
                    cap_dict.get("hook_line", ""),
                    cap_dict.get("body", ""),
                    cap_dict.get("takeaway", ""),
                    cap_dict.get("cta", "")
                ]
                data["caption"] = "\n\n".join([str(p).strip() for p in parts if str(p).strip()])

            if isinstance(data.get("image_copy"), dict):
                copy_dict = data["image_copy"]
                if not data.get("headline"):
                    data["headline"] = copy_dict.get("headline", "")
                if not data.get("supporting_line"):
                    data["supporting_line"] = copy_dict.get("supporting_text", "")
                if not data.get("kicker"):
                    data["kicker"] = copy_dict.get("kicker", "")
                if not data.get("hook_text"):
                    data["hook_text"] = copy_dict.get("original_hook", "")
                if not data.get("highlight_word"):
                    hw = copy_dict.get("highlighted_words")
                    if isinstance(hw, list) and hw:
                        data["highlight_word"] = str(hw[0])
                if not data.get("cta_text"):
                    data["cta_text"] = copy_dict.get("cta", "ncodetechnologies.com")

            if isinstance(data.get("creative_concept"), dict):
                cc = data["creative_concept"]
                if not data.get("concept"):
                    data["concept"] = cc.get("concept_name", "")
                if not data.get("visual_metaphor"):
                    data["visual_metaphor"] = cc.get("visual_metaphor", "")

            if isinstance(data.get("design_direction"), dict):
                dd = data["design_direction"]
                if not data.get("layout"):
                    data["layout"] = dd.get("layout", "portrait_hero")
                if not data.get("palette"):
                    data["palette"] = dd.get("dominant_palette", "A")
                if not data.get("background_prompt"):
                    data["background_prompt"] = dd.get("image_generation_prompt", "")

            # Synchronize headline <-> image_headline
            if data.get("headline") and not data.get("image_headline"):
                data["image_headline"] = data["headline"]
            elif data.get("image_headline") and not data.get("headline"):
                data["headline"] = data["image_headline"]

            # Synchronize supporting_line <-> image_subtext
            if data.get("supporting_line") and not data.get("image_subtext"):
                data["image_subtext"] = data["supporting_line"]
            elif data.get("image_subtext") and not data.get("supporting_line"):
                data["supporting_line"] = data["image_subtext"]

            # Synchronize concept <-> topic
            if data.get("concept") and not data.get("topic"):
                data["topic"] = data["concept"]
            elif data.get("topic") and not data.get("concept"):
                data["concept"] = data["topic"]

            # Synchronize kicker <-> content_pillar
            if data.get("kicker") and not data.get("content_pillar"):
                data["content_pillar"] = data["kicker"]
            elif data.get("content_pillar") and not data.get("kicker"):
                data["kicker"] = data["content_pillar"]

            # Ensure cta fallback from cta_text
            if not data.get("cta"):
                data["cta"] = data.get("cta_text", "ncodetechnologies.com")

            # Ensure hook_line has fallback if missing
            if not data.get("hook_line"):
                data["hook_line"] = data.get("hook_text") or data.get("headline") or "NCode Technologies"
            if len(data["hook_line"]) > 125:
                data["hook_line"] = data["hook_line"][:122] + "..."

            # Ensure hashtags has fallback
            if not data.get("hashtags"):
                data["hashtags"] = ["#NCodeTechnologies", "#TechLeadership", "#SoftwareDevelopment", "#eCommerce", "#WebApps"]

            # Ensure caption has fallback
            if not data.get("caption"):
                data["caption"] = f"{data['hook_line']}\n\nTransforming ideas into digital realities.\n\nConnect with our team at ncodetechnologies.com."

            # Ensure alt_text has fallback
            if not data.get("alt_text"):
                data["alt_text"] = f"{data.get('headline', '')} - {data.get('supporting_line', '')}".strip(" -") or "NCode Technologies post"
        return data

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

def _load_master_prompt() -> str:
    """Load Master Creative Director prompt from config/master_prompt.md if available."""
    prompt_path = ROOT / "config" / "master_prompt.md"
    if prompt_path.exists():
        try:
            return prompt_path.read_text(encoding="utf-8").strip()
        except Exception as e:
            logger.warning("Failed to read master_prompt.md: %s", e)
    return ""


def _build_system_prompt(brand: dict) -> str:
    master = _load_master_prompt()
    if master:
        return master

    company = brand.get("company", {})
    stats = brand.get("stats", {})
    cta_lines = brand.get("cta_lines", [])
    banned = brand.get("banned_words", [])
    banned_topics = brand.get("banned_topics", [])
    return f"""You are a social media content writer for {company.get('name', 'NCode Technologies')}.

BRAND FACTS (use ONLY these — never invent numbers or claims):
- Company: {company.get('name', 'NCode Technologies')}
- Tagline: "{company.get('tagline', 'Transforming Ideas into Digital Realities')}"
- Slogan: "{company.get('slogan', 'Innovate. Transform. Scale.')}"
- Mission: "{company.get('headline', 'Enterprise Web, Mobile, AI & Cloud Engineering.')}"
- Core Services: Web Development, Mobile App Development, eCommerce Solutions, AI & Automation, Digital Marketing, Dedicated Developer Hiring
- Why Choose Us: ISO 9001:2015 Certified, 20+ Years in IT, 1000+ Projects Delivered, 98% Client Satisfaction, 70+ In-House Engineers, 24/7 Global Support
- Website: {company.get('website', 'https://www.ncodetechnologies.com')}
- Instagram: {company.get('instagram_handle', '@ncodetechnologiesinc')}
- Contact: {company.get('email', 'sales@ncodetechnologies.com')} | WhatsApp {company.get('whatsapp', '+91 973 737 6131')}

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
  "hashtags": ["#tag1",...],   // 5-8 tags, mix niche + mid-size + #NCodeTechnologies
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
    # If master prompt is active, format user prompt according to Creative Director specification
    if _load_master_prompt():
        try:
            from src.calendar_manager import get_available_assets
            assets = get_available_assets()
        except Exception:
            assets = []

        cal_data = plan_dict.get("calendar_entry") or plan_dict.get("topic_data") or {}
        from datetime import date as dt_date
        target_date = plan_dict.get("target_date") or cal_data.get("date") or dt_date.today()
        if hasattr(target_date, "strftime"):
            dt_str = target_date.strftime("%Y-%m-%d")
            weekday_str = target_date.strftime("%A")
        else:
            dt_str = str(target_date)
            try:
                from datetime import datetime as dt_datetime
                weekday_str = dt_datetime.strptime(dt_str, "%Y-%m-%d").strftime("%A")
            except Exception:
                weekday_str = "Scheduled Day"

        platforms = cal_data.get("platforms") or ["Instagram", "LinkedIn", "Facebook"]
        if isinstance(platforms, list):
            plat_str = " · ".join([str(p).capitalize() for p in platforms])
        else:
            plat_str = str(platforms)

        time_str = cal_data.get("time") or "9:00 AM"
        category_str = cal_data.get("kicker") or plan_dict.get("pillar") or "Leadership"
        hook_str = cal_data.get("topic") or plan_dict.get("topic_title") or "Build with clarity and focus."
        graphic_idea_str = cal_data.get("notes") or cal_data.get("graphic_idea") or cal_data.get("layout") or "Clean editorial card with vector storytelling."
        recent_layouts = plan_dict.get("recent_layouts") or ["executive_quote", "bento_grid", "stat_spotlight"]
        formats_needed = plan_dict.get("formats_needed") or ["portrait_1080x1350", "story_1080x1920"]

        return f"""CALENDAR ROW INPUT FOR CREATIVE DIRECTOR:
- date: {dt_str}
- weekday: {weekday_str}
- platforms: {plat_str}
- time: {time_str}
- category: {category_str}
- hook: {hook_str}
- graphic_idea: {graphic_idea_str}
- assets: {json.dumps(assets, indent=2)}
- recent_layouts: {json.dumps(recent_layouts)}
- formats_needed: {json.dumps(formats_needed)}

Analyze this input and return ONLY the complete creative brief JSON as specified in your system prompt."""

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
Last slide: CTA + @ncodetechnologiesinc.
Populate the "slides" array accordingly.
"""

    return f"""Create an Instagram post for NCode Technologies.

Topic: {plan_dict.get('topic_title', '')}
Topic ID: {plan_dict.get('topic_id', '')}
Pillar: {plan_dict.get('pillar', '')}
Content type: {plan_dict.get('content_type', '')}
Preferred hook style: {best_hook}

{festival_info}{carousel_note}

Write a compelling post that serves NCode Technologies' audience of founders, startups, and SMBs.
Remember: max 3 emojis, no banned words, no fabricated stats."""


# ---------------------------------------------------------------------------
# Provider implementations
# ---------------------------------------------------------------------------

# Google retires Gemini models regularly (gemini-1.5-flash retired).
# Override with the GEMINI_MODEL env var (comma-separated, tried in order).
DEFAULT_GEMINI_MODELS = ["gemini-2.5-flash", "gemini-2.5-pro", "gemini-2.0-flash"]
DEFAULT_GROQ_MODEL = "openai/gpt-oss-120b"
DEFAULT_OPENAI_MODEL = "gpt-4o"


def _call_openai(system: str, user: str, api_key: str, model: str = "", max_tokens: int = 4096) -> str:
    """Call OpenAI Chat Completions API with native JSON mode."""
    import urllib.request
    import ssl
    import certifi

    model = model or os.environ.get("OPENAI_MODEL", DEFAULT_OPENAI_MODEL)
    url = "https://api.openai.com/v1/chat/completions"
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        "max_tokens": max_tokens,
        "temperature": 0.7,
        "response_format": {"type": "json_object"},
    }
    data = json.dumps(payload).encode()
    ctx = ssl.create_default_context(cafile=certifi.where())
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
    with urllib.request.urlopen(req, context=ctx, timeout=30) as resp:
        result = json.loads(resp.read().decode())

    choices = result.get("choices", [])
    if not choices or "message" not in choices[0]:
        raise ValueError(f"OpenAI returned no valid choices: {result}")
    return choices[0]["message"]["content"]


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
            "temperature": 0.8,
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
    """Unified LLM call interface trying OpenAI, Gemini, then Groq. Returns raw or JSON string."""
    openai_key = os.environ.get("OPENAI_API_KEY", "")
    gemini_key = os.environ.get("GEMINI_API_KEY", "")
    groq_key = os.environ.get("GROQ_API_KEY", "")

    last_err = None
    if openai_key:
        try:
            res = _call_openai(system_prompt, user_prompt, openai_key)
            if response_format == "json":
                return _extract_json(res)
            return res
        except Exception as e:
            last_err = e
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

    Provider order: OpenAI → Gemini → Groq → template fallback.
    """
    if hook_style_weights is None:
        hook_style_weights = {"how_to": 0.2, "question": 0.2, "stat": 0.2,
                              "myth_buster": 0.2, "bold_claim": 0.2}

    openai_key = os.environ.get("OPENAI_API_KEY", "")
    gemini_key = os.environ.get("GEMINI_API_KEY", "")
    groq_key = os.environ.get("GROQ_API_KEY", "")

    system = _build_system_prompt(brand)
    user = _build_user_prompt(plan_dict, brand, hook_style_weights)

    providers: list[tuple[str, Any]] = []
    if openai_key:
        providers.append(("openai:gpt-4o", lambda s, u: _call_openai(s, u, openai_key, model="gpt-4o")))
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
        hook = f"Warm wishes from NCode Technologies on {name}! 🎉"
        caption = (
            f"{hook}\n\n"
            f"On behalf of our entire team, we wish you joy, innovation, and continuous growth.\n\n"
            f"NCode Technologies — Transforming Ideas into Digital Realities.\n"
            f"Enterprise Web, Mobile, AI & Cloud Engineering for businesses worldwide.\n\n"
            f"💬 DM us or contact sales@ncodetechnologies.com to connect."
        )
        return PostContent(
            hook_line=hook,
            caption=caption,
            cta="DM us or contact sales@ncodetechnologies.com",
            hashtags=["#NCodeTechnologies", "#FestivalGreetings", "#HappyFestival", "#ITCompany", "#DigitalGrowth"],
            alt_text=f"NCode Technologies wishes you a Happy {name}",
            image_headline=f"Happy {name}!",
            image_subtext="From the NCode Technologies Family",
            slides=[],
            topic=plan_dict.get("topic_id", "festival"),
            content_pillar="festival",
            hook_style="bold_claim",
            first_comment="",
        )

    hook = "Transforming Ideas into Digital Realities. Ready to elevate your enterprise tech?"
    caption = (
        f"{hook}\n\n"
        f"{title}\n\n"
        f"At NCode Technologies, we help businesses transform vision into high-impact digital solutions that deliver real results.\n\n"
        f"From enterprise Web Development and scalable Mobile Apps to custom AI Automation and dedicated developer teams — we build technology that drives measurable growth.\n\n"
        f"💬 DM us or email sales@ncodetechnologies.com for a free consultation."
    )
    return PostContent(
        hook_line=hook[:125],
        caption=caption,
        cta="DM us or email sales@ncodetechnologies.com",
        hashtags=["#NCodeTechnologies", "#WebDevelopment", "#AppDevelopment", "#AutomationSolutions", "#DigitalMarketing"],
        alt_text=f"NCode Technologies: {title}",
        image_headline=title[:80],
        image_subtext="Transforming Ideas into Digital Realities",
        slides=[],
        topic=plan_dict.get("topic_id", "fallback"),
        content_pillar=pillar,
        hook_style="stat",
        first_comment="",
    )
