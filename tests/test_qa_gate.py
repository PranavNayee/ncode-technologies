"""Tests for src/qa_gate.py."""
from datetime import date
from pathlib import Path
from src.calendar_loader import get_day_plan
from src.creative_director import CreativeDirector
from src.renderer import render_portrait
from src.qa_gate import QAGate, QAReport


def test_qa_gate_passes_clean_render(tmp_path):
    p28 = get_day_plan(date(2026, 11, 28))
    assert p28 is not None

    cd = CreativeDirector()
    brief = cd.create_brief(p28)

    img_path = tmp_path / "test_28.jpg"
    render_portrait(brief, img_path)

    qa = QAGate()
    report = qa.evaluate(img_path, brief, p28)

    assert isinstance(report, QAReport)
    assert report.passed is True
    assert report.score >= 8.0
    assert report.rule_checks["hook_verbatim"] is True
    assert report.rule_checks["headline_length"] is True
    assert report.rule_checks["no_banned_words"] is True
    assert (tmp_path / "test_28_qa_report.json").exists()


def test_qa_gate_fails_banned_words(tmp_path):
    p28 = get_day_plan(date(2026, 11, 28))
    assert p28 is not None

    cd = CreativeDirector()
    brief = cd.create_brief(p28)
    # Inject banned hype word
    brief.headline = "Guaranteed 100% Best in the World"

    img_path = tmp_path / "test_banned.jpg"
    render_portrait(brief, img_path)

    qa = QAGate()
    report = qa.evaluate(img_path, brief, p28)

    assert report.passed is False
    assert report.rule_checks["no_banned_words"] is False
    assert any("banned" in v.lower() for v in report.violations)
