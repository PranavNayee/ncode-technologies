"""Unit tests for Tech Trend Radar and 9:16 Instagram Story Companion Generator."""
import pytest
from datetime import date
from pathlib import Path
from PIL import Image

from src.trends import _match_category, get_top_tech_trend, TrendStory, CURATED_TRENDS
from src.content_planner import plan_content
from src.templates.story import render_story, SW, SH
from src.image_gen import generate_story_image
from src.llm import PostContent


def test_match_category_keywords():
    assert _match_category("Deploying LLM Autonomous Agents in Production")[0] == "ai"
    assert _match_category("Flutter 3.27 Architecture Best Practices")[0] == "mobile"
    assert _match_category("Scaling AWS Kubernetes Clusters for High Load")[0] == "cloud"
    assert _match_category("Next.js vs FastAPI Fullstack Benchmarks")[0] == "web"
    assert _match_category("Irrelevant Non-Tech Headline") is None


def test_get_top_tech_trend_curated_fallback():
    # When no recent topics, should return the first curated trend
    trend = get_top_tech_trend(recent_topics=set())
    assert isinstance(trend, TrendStory)
    assert trend.id.startswith("trend_")
    assert len(trend.title) > 10
    assert trend.category in ("ai", "mobile", "cloud", "engineering", "web")

    # When all except one are recent, picks the remaining available
    recent = {CURATED_TRENDS[0]["id"], CURATED_TRENDS[1]["id"]}
    t2 = get_top_tech_trend(recent_topics=recent)
    assert t2.id not in recent


def test_content_planner_handles_trending_force_topic():
    plan = plan_content(date(2026, 11, 24), force_topic="trending")
    assert plan.pillar == "trending_tech"
    assert plan.topic_id.startswith("trend_")
    assert len(plan.topic_title) > 5


def test_render_story_dimensions_and_mode():
    img = render_story(
        headline="Scalable Microservices Built for Enterprise Growth",
        subtext="How we architect fault-tolerant systems for 600+ global clients.",
        category_label="SERVICE SPOTLIGHT",
    )
    assert isinstance(img, Image.Image)
    assert img.size == (SW, SH)  # 1080 x 1920
    assert img.mode == "RGB"


def test_generate_story_image_creates_valid_file(tmp_path, monkeypatch):
    from src import image_gen
    monkeypatch.setattr(image_gen, "GEN_DIR", tmp_path)

    plan = plan_content(date(2026, 11, 24), force_topic="trending")
    content = PostContent(
        hook_line="How do you architect scalable cloud systems in 2026?",
        caption="Full caption for the post...",
        cta="DM us to get started.",
        hashtags=["#Tech", "#Cloud", "#Software", "#NCodeTechnologies", "#AWS"],
        alt_text="A high tech story card",
        image_headline="Modern Cloud Architecture",
        image_subtext="Built for scale and security",
        topic=plan.topic_id,
        content_pillar=plan.pillar,
    )

    story_path = generate_story_image(plan, content, date(2026, 11, 24))
    assert story_path.exists()
    assert story_path.suffix.lower() == ".jpg"

    # Verify dimensions
    with Image.open(story_path) as im:
        assert im.size == (1080, 1920)
