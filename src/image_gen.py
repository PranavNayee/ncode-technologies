"""Image generation orchestrator.

Picks the right template for a ContentPlan and PostContent,
renders images, saves as JPEG to assets/generated/.
"""
from __future__ import annotations

import logging
import re
import uuid
from datetime import date
from pathlib import Path
from typing import Optional

from PIL import Image

from src.llm import PostContent
from src.content_planner import ContentPlan
from src.utils import ROOT

logger = logging.getLogger(__name__)

GEN_DIR = ROOT / "assets" / "generated"


def _ensure_gen_dir() -> None:
    GEN_DIR.mkdir(parents=True, exist_ok=True)


def _save_jpeg(img: Image.Image, path: Path) -> None:
    """Save image as JPEG (Instagram requires JPEG)."""
    rgb = img.convert("RGB")
    rgb.save(str(path), format="JPEG", quality=95, optimize=True)
    logger.info("Saved image: %s (%d KB)", path.name, path.stat().st_size // 1024)


def _make_filename(prefix: str, index: int = 0) -> Path:
    uid = uuid.uuid4().hex[:8]
    suffix = f"_{index}" if index > 0 else ""
    return GEN_DIR / f"{prefix}{suffix}_{uid}.jpg"


# ---------------------------------------------------------------------------
# Template dispatch
# ---------------------------------------------------------------------------

def _render_single(
    plan: ContentPlan,
    content: PostContent,
    force_ai_image: bool = False,
    target_date: Optional[date] = None,
) -> Image.Image:
    """Render a single image using the template appropriate for the pillar."""
    pillar = plan.pillar
    import os

    # 0. High-craft Obsidian Tech Renderer (3D AI Hero visual + Technical Benchmark Architecture)
    cal = plan.calendar_entry
    target_d = target_date or getattr(plan, "date", None) or (getattr(cal, "date", None) if cal else None)
    if target_d:
        try:
            from src.calendar_loader import get_day_plan
            from src.creative_director import CreativeDirector
            from src.renderer import render_portrait

            day_plan = get_day_plan(target_d)
            if day_plan:
                cd = CreativeDirector()
                brief = cd.create_brief(day_plan)
                if brief.layout not in ("loop_diagram", "staircase_minimal", "stat_spotlight"):
                    brief.layout = "stat_spotlight"
                logger.info("Generating high-craft Obsidian Tech portrait via src.renderer (layout=%s)", brief.layout)
                return render_portrait(brief)
        except Exception as e:
            logger.warning("High-craft renderer failed, trying template fallback: %s", e)

    # 0b. Calendar Scheduled Entry (Fallback template dispatch)
    if plan.calendar_entry and not force_ai_image:
        from src.templates.social_photo_card import render as render_photo_card
        cal = plan.calendar_entry
        layout_val = getattr(cal, "layout", None) or getattr(content, "layout", None)
        palette_val = getattr(cal, "palette", None) or getattr(content, "palette", "A") or "A"
        badge_val = getattr(cal, "kicker", "") or getattr(content, "kicker", "") or (getattr(cal, "post_type", "POST") or "TECH INSIGHTS").upper().replace("_", " ")

        if layout_val == "portrait_hero" and (getattr(cal, "tagline", "") or getattr(content, "headline", "")):
            headline_val = getattr(content, "headline", "") or getattr(cal, "tagline", "")
            topic_val = getattr(content, "hook_line", "") or getattr(content, "topic", "") or cal.topic
            tagline_val = getattr(content, "supporting_line", "") or getattr(cal, "tagline", "")
        else:
            headline_val = getattr(content, "headline", "") or getattr(content, "image_headline", "") or cal.topic
            topic_val = cal.topic or plan.topic_title
            tagline_val = getattr(cal, "tagline", "") or getattr(content, "supporting_line", "") or content.image_subtext or ""

        highlight_val = getattr(content, "highlight_word", "") or getattr(cal, "highlight", "")

        logger.info(
            "Rendering Social Photo Card with Topic: %r | Headline: %r | Layout: %r | Palette: %r",
            topic_val, headline_val, layout_val, palette_val,
        )
        return render_photo_card(
            topic=topic_val,
            tagline=tagline_val,
            badge=badge_val,
            category="NCODE TECHNOLOGIES",
            layout=layout_val,
            target_date=getattr(plan, "date", None),
            highlight=highlight_val,
            points=getattr(cal, "points", []) or getattr(content, "supporting_points", []),
            author=getattr(cal, "author", "") or "Ashish Shah",
            author_role=getattr(cal, "author_role", "") or "Managing Director · NCode Technologies",
            photo=getattr(cal, "photo", ""),
            post_type=getattr(cal, "post_type", "single_image"),
            headline=headline_val,
            supporting_line=getattr(content, "supporting_line", "") or tagline_val,
            palette=palette_val,
            photo_plan=getattr(content, "photo_plan", None),
            cta_text=getattr(content, "cta_text", "ncodetechnologies.com"),
            kicker=badge_val,
        )

    # Check if AI image generation should be attempted (Gemini -> Cloudflare -> HF -> Pollinations -> Template fallback)
    enable_ai = force_ai_image or os.environ.get("ENABLE_AI_IMAGE_GEN", "").lower() in ("true", "1", "yes")
    has_keys = bool(os.environ.get("GEMINI_API_KEY") or os.environ.get("CLOUDFLARE_API_TOKEN") or os.environ.get("HF_TOKEN") or os.environ.get("HUGGINGFACE_API_TOKEN"))

    if (enable_ai or has_keys) and pillar != "festival":
        try:
            from src.ai_image import build_image_prompt, generate_ai_hero_image
            from src.templates.ai_hero_card import render as render_ai_hero

            prompt = build_image_prompt(topic=plan.topic_title, pillar=pillar, alt_text=content.alt_text)
            ai_img = generate_ai_hero_image(prompt, aspect_ratio="4:5")
            if ai_img is not None:
                logger.info("Using AI Hero Card with generated 3D visual.")
                return render_ai_hero(
                    headline=content.image_headline,
                    subtext=content.image_subtext,
                    ai_image=ai_img,
                    category_label=plan.topic_title[:22] if plan.topic_title else "AI INNOVATION",
                )
        except Exception as e:
            logger.warning("AI image generation pipeline encountered error, falling back to template: %s", e)

    if pillar == "festival":
        from src.templates.festival import render
        return render(
            headline=content.image_headline,
            subtext=content.image_subtext,
            festival_name=plan.topic_title,
            emoji_hint=plan.topic_data.get("emoji_hint", ""),
            tone=plan.topic_data.get("tone", "celebratory"),
            festival_id=plan.topic_data.get("id", "") or plan.topic_id,
        )

    elif pillar == "service_spotlight":
        from src.templates.service_spotlight import render
        techs = plan.topic_data.get("technologies", [])
        return render(
            headline=content.image_headline,
            subtext=content.image_subtext,
            service_name=plan.topic_title,
            technologies=techs,
        )

    elif pillar == "portfolio":
        from src.templates.portfolio_card import render
        return render(
            headline=content.image_headline,
            subtext=content.image_subtext,
            project_name=plan.topic_data.get("project", ""),
            project_type=plan.topic_data.get("type", ""),
        )

    elif pillar == "trust":
        topic_data = plan.topic_data
        stack = topic_data.get("stack", "")
        if stack:
            from src.templates.hire_card import render
            return render(
                headline=content.image_headline,
                subtext=content.image_subtext,
                stack_name=stack,
            )
        else:
            from src.templates.stat_card import render
            return render(
                headline=content.image_headline,
                subtext=content.image_subtext,
                show_stats=True,
            )

    elif pillar in ("culture", "trending_tech"):
        from src.templates.quote_card import render
        return render(
            headline=content.image_headline.removeprefix("Quote:").strip(),
            subtext=content.image_subtext,
            quote_text=content.image_headline.removeprefix("Quote:").strip(),
        )

    elif pillar == "engagement":
        from src.templates.tip_card import render
        return render(
            headline=content.image_headline,
            subtext=content.image_subtext,
            tip_number=0,
        )

    else:  # education default
        from src.templates.tip_card import render
        return render(
            headline=content.image_headline,
            subtext=content.image_subtext,
            tip_number=0,
        )


def _render_carousel(plan: ContentPlan, content: PostContent) -> list[Image.Image]:
    """Render all carousel slides using the creative engine or tip cards."""
    # Calendar scheduled carousel with custom points
    if plan.calendar_entry and (getattr(plan.calendar_entry, "points", []) or getattr(plan.calendar_entry, "layout", "") == "carousel"):
        from src.templates.creative_engine import render_creative_carousel_slide
        cal = plan.calendar_entry
        pts = cal.points or [content.image_headline, content.image_subtext]
        topic_title = cal.topic or plan.topic_title
        category = getattr(cal, "kicker", "") or "FULL-STACK ARCHITECTURE"
        total = len(pts) + 1  # 1 cover slide + N points slides
        images: list[Image.Image] = []

        # Slide 1: Cover slide
        cover_img = render_creative_carousel_slide(
            topic=topic_title,
            slide_headline=topic_title,
            slide_body=cal.tagline or "Swipe across for the complete architectural breakdown.",
            slide_idx=0,
            total_slides=total,
            category=category,
        )
        images.append(cover_img)

        # Slides 2..N: Individual point slides
        for idx, pt in enumerate(pts):
            pt_parts = pt.split(":", 1) if ":" in pt else (pt.split("-", 1) if "-" in pt else [f"Pillar #{idx+1}", pt])
            head = pt_parts[0].strip()
            body = pt_parts[1].strip() if len(pt_parts) > 1 else pt
            img = render_creative_carousel_slide(
                topic=topic_title,
                slide_headline=head,
                slide_body=body,
                slide_idx=idx + 1,
                total_slides=total,
                category=category,
            )
            images.append(img)
        return images

    from src.templates.tip_card import render

    slides = content.slides
    if not slides:
        # Create slides from image_headline / image_subtext if no structured slides
        slides = [
            type("S", (), {"headline": content.image_headline, "body": content.image_subtext})(),
        ]

    images: list[Image.Image] = []
    total = len(slides)
    for i, slide in enumerate(slides):
        is_last = (i == total - 1)
        img = render(
            headline=slide.headline if hasattr(slide, "headline") else str(slide),
            subtext=slide.body if hasattr(slide, "body") else "",
            tip_number=i + 1,
            slide_total=total,
            is_first_slide=(i == 0),
            is_last_slide=is_last,
        )
        images.append(img)

    return images


# ---------------------------------------------------------------------------
# Public interface
# ---------------------------------------------------------------------------

def generate_images(
    plan: ContentPlan,
    content: PostContent,
    target_date: date,
    use_ai_image: bool = False,
) -> list[Path]:
    """Generate and save image(s) for the post. Returns list of JPEG paths.

    Single posts return a 1-item list; carousels return 3-7 items.
    """
    _ensure_gen_dir()
    safe_topic = re.sub(r"[^a-zA-Z0-9_\-]", "_", plan.topic_id).strip("_")[:30] or "post"
    prefix = f"{target_date.isoformat()}_{safe_topic}"

    paths: list[Path] = []

    try:
        if plan.is_carousel and content.slides:
            images = _render_carousel(plan, content)
            for i, img in enumerate(images):
                path = _make_filename(prefix, i + 1)
                _save_jpeg(img, path)
                paths.append(path)
        else:
            img = _render_single(plan, content, force_ai_image=use_ai_image, target_date=target_date)
            path = _make_filename(prefix)
            _save_jpeg(img, path)
            paths.append(path)

    except Exception as e:
        logger.error("Image generation failed: %s", e, exc_info=True)
        # Try evergreen fallback
        paths = _evergreen_fallback(prefix)

    return paths


def _evergreen_fallback(prefix: str) -> list[Path]:
    """Generate a minimal branded fallback image if all templates fail."""
    _ensure_gen_dir()
    try:
        from src.templates.stat_card import render
        img = render(
            headline="You Think, We Build",
            subtext="Enterprise software and digital solutions from NCode Technologies.",
            show_stats=True,
        )
        path = _make_filename(f"{prefix}_fallback")
        _save_jpeg(img, path)
        return [path]
    except Exception as e:
        logger.critical("Evergreen fallback also failed: %s", e)
        return []


def verify_image(path: Path) -> bool:
    """Verify the file exists and is a valid JPEG."""
    if not path.exists():
        logger.error("Image file not found: %s", path)
        return False
    try:
        img = Image.open(path)
        img.verify()
        if img.format != "JPEG":
            logger.error("Image is not JPEG: %s (format=%s)", path, img.format)
            return False
        return True
    except Exception as e:
        logger.error("Image verification failed for %s: %s", path, e)
        return False


def generate_story_image(
    plan: ContentPlan,
    content: PostContent,
    target_date: date,
) -> Path:
    """Generate and save a 9:16 vertical Instagram Story companion card. Returns JPEG path."""
    _ensure_gen_dir()
    safe_topic = re.sub(r"[^a-zA-Z0-9_\-]", "_", plan.topic_id).strip("_")[:28] or "story"
    path = GEN_DIR / f"{target_date.isoformat()}_{safe_topic}_story_{uuid.uuid4().hex[:8]}.jpg"

    try:
        from src.calendar_loader import get_day_plan
        from src.creative_director import CreativeDirector
        from src.renderer import render_story
        day_plan = get_day_plan(target_date)
        if day_plan:
            cd = CreativeDirector()
            brief = cd.create_brief(day_plan)
            render_story(brief, path)
            logger.info("Saved high-craft Story companion card via src.renderer: %s (%d KB)", path.name, path.stat().st_size // 1024)
            return path
    except Exception as e:
        logger.warning("High-craft story renderer failed, falling back: %s", e)

    from src.templates.creative_engine import render_creative_story

    headline = content.image_headline or plan.topic_title
    subtext = content.image_subtext or content.hook_line
    cal = plan.calendar_entry
    cat_str = getattr(cal, "kicker", "") or plan.pillar.replace("_", " ").upper()

    img = render_creative_story(
        topic=headline,
        tagline=subtext,
        badge="NEW POST ON FEED",
        category=cat_str,
        layout=getattr(cal, "layout", None) if cal else None,
        target_date=target_date,
        author=getattr(cal, "author", "") if cal else "",
    )
    _save_jpeg(img, path)
    logger.info("Saved Story companion card: %s", path.name)
    return path


def generate_from_calendar_entry(
    entry: Any,
    use_ai_image: bool = False,
    output_path: Optional[Union[str, Path]] = None,
) -> Path:
    """Generate image directly from a CalendarEntry's hook & graphic idea."""
    from src.templates.creative_engine import render_from_graphic_idea
    _img, saved_path = render_from_graphic_idea(entry, use_ai_image=use_ai_image, output_path=output_path)
    return saved_path
