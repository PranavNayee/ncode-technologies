"""Social Photo Card Template — High-Impact Instagram Feed Card (1080x1350).

Powered by the elite multi-layout Creative Post Engine:
- 1080x1350 (4:5 vertical aspect ratio for maximum feed screen real estate).
- 2x Supersampled rendering (2160x2700) downsampled with Lanczos for razor-sharp typography.
- 6 Visual Layouts + Carousel (Executive Quote, Bento Grid, Tech Blueprint, Editorial Bold, Stat Spotlight, Minimal Luxury).
- Displays Topic, Tagline, Highlight, Points, Author, and Photo directly from the Excel sheet.
- NCode Technologies branding: Obsidian navy background, NCode coral & gold glows, crisp typography.
- WCAG AAA high-contrast typography and vector-rendered micro-elements.
"""
from __future__ import annotations

from datetime import date
from typing import Optional, Sequence, Union

from PIL import Image

from src.templates.creative_engine import render_creative_post, Layout, Archetype


def render(
    topic: str,
    tagline: str = "",
    badge: str = "TECH INSIGHTS",
    category: str = "DIGITAL INNOVATION",
    layout: Optional[Union[Layout, str]] = None,
    archetype: Optional[Union[Layout, str]] = None,
    target_date: Optional[date] = None,
    highlight: str = "",
    points: Sequence[str] = (),
    author: str = "",
    author_role: str = "",
    photo: str = "",
    post_type: str = "single_image",
    headline: str = "",
    supporting_line: str = "",
    palette: str = "A",
    photo_plan: Optional[dict] = None,
    cta_text: str = "ncodetechnologies.com",
    kicker: str = "",
) -> Image.Image:
    """Render a premium branded Instagram feed photo card (1080x1350)."""
    return render_creative_post(
        topic=topic,
        tagline=tagline,
        badge=badge,
        category=category,
        layout=layout,
        archetype=archetype,
        target_date=target_date,
        highlight=highlight,
        points=points,
        author=author,
        author_role=author_role,
        photo=photo,
        post_type=post_type,
        headline=headline,
        supporting_line=supporting_line,
        palette=palette,
        photo_plan=photo_plan,
        cta_text=cta_text,
        kicker=kicker,
    )
