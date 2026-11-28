"""LinkedIn PDF Carousel Generator for NCode Social Autopilot.

Converts multi-point checklist / framework posts into clean, multi-slide PDF documents
optimized for LinkedIn document carousels to maximize dwell time and algorithmic reach.
"""
from __future__ import annotations

import logging
from pathlib import Path
from typing import Optional

from PIL import Image

from src.calendar_loader import DayPlan
from src.creative_director import CreativeBrief
from src.renderer import render_portrait

logger = logging.getLogger(__name__)

ROOT = Path(__file__).resolve().parent.parent


def generate_linkedin_carousel_pdf(
    plan: DayPlan,
    brief: CreativeBrief,
    output_path: Optional[Path] = None
) -> Path:
    """Generate a 3-to-5 slide PDF document for LinkedIn carousels."""
    target_path = output_path or (ROOT / "outputs" / plan.date.isoformat() / "linkedin" / "carousel_document.pdf")
    target_path.parent.mkdir(parents=True, exist_ok=True)

    slides: list[Image.Image] = []

    # Slide 1: Cover Slide
    cover_img = render_portrait(brief)
    slides.append(cover_img.convert("RGB"))

    # Slide 2: Deep Dive (Points / Tenets)
    # Re-render with focused tenets
    brief_slide2 = brief.model_copy(deep=True)
    brief_slide2.headline = "The Core Architecture"
    brief_slide2.supporting_line = "Three non-negotiables for high-scale enterprise systems."
    slide2 = render_portrait(brief_slide2).convert("RGB")
    slides.append(slide2)

    # Slide 3: Actionable Summary / CTA
    brief_slide3 = brief.model_copy(deep=True)
    brief_slide3.headline = "Next Steps for Your Stack"
    brief_slide3.supporting_line = "Connect with NCode Technologies to modernize your infrastructure."
    slide3 = render_portrait(brief_slide3).convert("RGB")
    slides.append(slide3)

    # Save multi-page PDF
    slides[0].save(
        str(target_path),
        save_all=True,
        append_images=slides[1:],
        resolution=100.0,
        quality=95,
    )
    logger.info("LinkedIn Carousel PDF generated at %s (%d slides)", target_path, len(slides))
    return target_path
