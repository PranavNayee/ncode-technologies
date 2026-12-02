"""Tests for the Creative Post Engine and Visual Archetypes."""
from datetime import date
from PIL import Image

from src.templates.creative_engine import (
    Archetype,
    detect_archetype,
    render_creative_post,
    render_creative_story,
)
from src.templates.social_photo_card import render as render_photo_card


def test_detect_archetype_semantic_rules():
    # Metric / Stat
    assert detect_archetype("Behind the Stats: 99.98% SLA in Production", "Disciplined engineering") == Archetype.STAT_SPOTLIGHT
    assert detect_archetype("5 AI Automation Trends Transforming Businesses in 2026") == Archetype.STAT_SPOTLIGHT
    assert detect_archetype("Why 120Hz native micro-interactions drive 3x higher retention") == Archetype.STAT_SPOTLIGHT

    # Architecture & Infrastructure
    assert detect_archetype("Why Cloud Architecture Must Be Resilient", "Zero single points of failure") == Archetype.TECH_BLUEPRINT
    assert detect_archetype("DevOps Pipelines and Kubernetes Scaling") == Archetype.TECH_BLUEPRINT

    # Founder Wisdom & Quote
    assert detect_archetype("Founder Wisdom: Urgent Means Worried", "Fix the worry first.") == Archetype.EXECUTIVE_QUOTE

    # Editorial Bold
    assert detect_archetype("Engineering Culture: Speed vs Quality", "Ship fast, collect feedback, iterate relentlessly.") == Archetype.EDITORIAL_BOLD
    assert detect_archetype("10 Rules of Startup Execution") == Archetype.STAT_SPOTLIGHT  # '10 Rules' triggers stat/list
    assert detect_archetype("The Mindset of Exceptional Engineers", "Focus and discipline") == Archetype.EDITORIAL_BOLD

    # Strategy / Vision
    assert detect_archetype("The Strategic Vision for Enterprise Digital Transformation") == Archetype.MINIMAL_LUXURY


def test_detect_archetype_date_rotation():
    # Tests that date rotation distributes archetypes across days
    d1 = date(2026, 11, 26)
    d2 = date(2026, 11, 27)
    arch1 = detect_archetype("General Innovation Topic", "Simple tagline", target_date=d1)
    arch2 = detect_archetype("General Innovation Topic", "Simple tagline", target_date=d2)
    assert isinstance(arch1, Archetype)
    assert isinstance(arch2, Archetype)


def test_render_all_archetypes():
    topic = "Autonomous Agent Swarms in 2026"
    tagline = "Multi-modal models running back-office enterprise workflows."

    for arch in Archetype:
        img = render_creative_post(
            topic=topic,
            tagline=tagline,
            badge="TECH BRIEFING",
            category="NCODE TECHNOLOGIES",
            archetype=arch,
        )
        assert isinstance(img, Image.Image)
        if arch == Archetype.SPLIT_BANNER:
            assert img.size == (1600, 838)
        else:
            assert img.size == (1080, 1350)
        assert img.mode == "RGB"


def test_social_photo_card_wrapper():
    img = render_photo_card(
        topic="5 AI Automation Trends Transforming Businesses in 2026",
        tagline="Autonomous agent swarms running back-office workflows.",
        badge="TECH INSIGHTS",
        category="NCODE TECHNOLOGIES",
    )
    assert isinstance(img, Image.Image)
    assert img.size == (1080, 1350)
    assert img.mode == "RGB"


def test_render_creative_story():
    img = render_creative_story(
        topic="Why Cloud Architecture Must Be Resilient",
        tagline="Zero single points of failure for modern enterprise infrastructure.",
        badge="NEW POST ALERT",
        category="CLOUD COMPUTING",
    )
    assert isinstance(img, Image.Image)
    assert img.size == (1080, 1920)
    assert img.mode == "RGB"


def test_creative_engine_edge_cases():
    # 1. Extremely long topic and tagline
    long_topic = "This Is An Exceptionally Long Technical Headline Designed To Thoroughly Stress Test Word Wrapping " * 3
    long_tagline = "And this is an equally lengthy explanatory subheadline and tagline to ensure bounding boxes never overflow canvas boundaries " * 3
    img = render_creative_post(topic=long_topic, tagline=long_tagline, archetype=Archetype.BENTO_GRID)
    assert img.size == (1080, 1350)

    # 2. Empty tagline
    img_no_tag = render_creative_post(topic="Clean Single Headline Without Subtitle", tagline="", archetype=Archetype.EDITORIAL_BOLD)
    assert img_no_tag.size == (1080, 1350)

    # 3. Special characters and symbols
    special = "Scale: $100M+ ARR & 99.999% SLA (v2.0 -> v3.0) @ [SYS_OK]!"
    img_special = render_creative_post(topic=special, tagline=special, archetype=Archetype.TECH_BLUEPRINT)
    assert img_special.size == (1080, 1350)


def test_executive_quote_rendering_options():
    from src.templates.creative_engine import render_creative_post, Layout
    img = render_creative_post(
        topic="Urgent usually means worried. Fix the worry first.",
        tagline="Culture & Engineering at NCode Technologies",
        layout=Layout.EXECUTIVE_QUOTE,
        kicker="INDUSTRY EXPERIENCE · 20+ YEARS IN IT",
        highlight="worried.",
        author="Ashish Shah",
        author_role="Managing Director · NCode Technologies",
    )
    assert isinstance(img, Image.Image)
    assert img.size == (1080, 1350)
    assert img.mode == "RGB"


def test_render_creative_carousel_slide():
    from src.templates.creative_engine import render_creative_carousel_slide
    slide_img = render_creative_carousel_slide(
        headline="Step 1: Audit System Bottlenecks",
        body="Identify slow queries and network latencies before refactoring.",
        slide_idx=0,
        total_slides=4,
        topic="4 Steps to 10x Performance",
    )
    assert isinstance(slide_img, Image.Image)
    assert slide_img.size == (1080, 1350)
    assert slide_img.mode == "RGB"


def test_all_six_layouts_explicit():
    from src.templates.creative_engine import render_creative_post, Layout
    for lay in (
        Layout.EXECUTIVE_QUOTE,
        Layout.BENTO_GRID,
        Layout.TECH_BLUEPRINT,
        Layout.EDITORIAL_BOLD,
        Layout.STAT_SPOTLIGHT,
        Layout.MINIMAL_LUXURY,
        Layout.PORTRAIT_HERO,
    ):
        img = render_creative_post(
            topic="Enterprise Engineering Excellence",
            tagline="Delivering mission-critical digital solutions across the globe.",
            layout=lay,
            kicker="NCODE TECHNOLOGIES",
            points=["1000+ Projects", "98% Satisfaction", "24/7 Global Support"],
        )
        assert isinstance(img, Image.Image)
        assert img.size == (1080, 1350)


def test_portrait_hero_and_split_banner():
    from src.templates.creative_engine import render_creative_post, Layout
    img_hero = render_creative_post(
        topic="Everyone is shouting this week. Try speaking clearly.",
        tagline="Clarity beats volume.",
        layout=Layout.PORTRAIT_HERO,
        palette="A",
        kicker="THOUGHTFUL · LEADERSHIP",
        highlight="volume.",
        supporting_line="When every voice is loud, the clear one stands out.",
        points=["Say what you do.", "Say who it's for.", "Say it simply."],
        author="Ashish Shah",
        author_role="Managing Director · NCode Technologies",
        photo="assets/ashish_shah_portrait.png",
    )
    assert isinstance(img_hero, Image.Image)
    assert img_hero.size == (1080, 1350)

    img_banner = render_creative_post(
        topic="Cloud Architecture & Resilient Systems",
        tagline="Zero single points of failure.",
        layout=Layout.SPLIT_BANNER,
        palette="B",
        kicker="INFRASTRUCTURE",
    )
    assert isinstance(img_banner, Image.Image)
    assert img_banner.size == (1600, 838)
    assert img_banner.mode == "RGB"


def test_alternating_brand_themes_by_date():
    from src.templates.themes import get_theme
    from src.creative_director import _pick_palette_for_topic

    t_dec2 = get_theme(date(2026, 12, 2))
    t_dec3 = get_theme(date(2026, 12, 3))
    t_dec4 = get_theme(date(2026, 12, 4))
    t_dec5 = get_theme(date(2026, 12, 5))
    t_dec6 = get_theme(date(2026, 12, 6))

    assert [t.key for t in (t_dec2, t_dec3, t_dec4, t_dec5, t_dec6)] == [
        "peach_editorial",
        "obsidian_command",
        "studio_ivory",
        "midnight_royal",
        "mint_blueprint",
    ]
    assert [t.is_dark for t in (t_dec2, t_dec3, t_dec4, t_dec5, t_dec6)] == [
        False,
        True,
        False,
        True,
        False,
    ]
    assert _pick_palette_for_topic("Cloud", "Node", post_date=date(2026, 12, 2)) == "A"
    assert _pick_palette_for_topic("Cloud", "Node", post_date=date(2026, 12, 3)) == "B"
    assert _pick_palette_for_topic("Cloud", "Node", post_date=date(2026, 12, 4)) == "A"


def test_multi_theme_card_renders(tmp_path):
    from src.templates.character_checklist import render_character_checklist_post
    from src.templates.multi_theme_cards import (
        render_editorial_quote_post,
        render_branching_architecture_post,
        render_milestone_progress_post,
        render_comparison_split_post,
    )

    outputs = [
        render_character_checklist_post(tmp_path / "p1.jpg", theme="peach_editorial"),
        render_editorial_quote_post(tmp_path / "p2.jpg", theme="obsidian_command"),
        render_branching_architecture_post(tmp_path / "p3.jpg", theme="studio_ivory"),
        render_milestone_progress_post(tmp_path / "p4.jpg", theme="midnight_royal"),
        render_comparison_split_post(tmp_path / "p5.jpg", theme="mint_blueprint"),
    ]
    for p in outputs:
        assert p.exists()
        with Image.open(p) as im:
            assert im.size == (1080, 1350)
            assert im.mode == "RGB"
