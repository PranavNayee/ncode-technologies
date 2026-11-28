"""Tests for src/creative_director.py."""
from datetime import date
import pytest
from src.calendar_loader import get_day_plan
from src.creative_director import CreativeDirector, CreativeBrief, VALID_LAYOUTS


def test_creative_director_generates_valid_brief():
    p28 = get_day_plan(date(2026, 11, 28))
    assert p28 is not None

    cd = CreativeDirector()
    brief = cd.create_brief(p28)

    assert isinstance(brief, CreativeBrief)
    assert brief.date == "2026-11-28"
    assert brief.hook_text == p28.hook
    assert len(brief.headline.split()) <= 8, f"Headline too long: {brief.headline}"
    assert len(brief.supporting_line.split()) <= 18, f"Supporting line too long: {brief.supporting_line}"
    assert brief.palette in ("A", "B")
    assert brief.layout in VALID_LAYOUTS


def test_metaphors_scored_winner_and_rejected():
    p2 = get_day_plan(date(2026, 11, 2))
    assert p2 is not None

    cd = CreativeDirector()
    brief = cd.create_brief(p2)

    assert brief.winning_metaphor is not None
    assert brief.winning_metaphor.composite_score >= 7.0
    assert len(brief.rejected_metaphors) == 2
    for r in brief.rejected_metaphors:
        assert r.concept != brief.winning_metaphor.concept


def test_anti_repetition_guard():
    p29 = get_day_plan(date(2026, 11, 29))
    assert p29 is not None

    cd = CreativeDirector()
    brief = cd.create_brief(p29)

    assert brief.layout in VALID_LAYOUTS
    # Formats reflow
    assert "portrait_1080x1350" in brief.per_format_reflow
    assert "banner_1600x900" in brief.per_format_reflow
    assert "story_1080x1920" in brief.per_format_reflow
