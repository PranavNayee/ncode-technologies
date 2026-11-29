import json
from datetime import date

from src import llm
from src.content_planner import plan_content
from src.main import safety_check
from src.utils import load_brand

BRAND = load_brand()

GOOD = {
    "hook_line": "Stop losing leads", "caption": "Stop losing leads.\n\nBody.", "cta": "DM us",
    "hashtags": ["a", "b", "c", "d", "e"], "alt_text": "alt", "image_headline": "Head",
    "image_subtext": "Sub", "slides": [], "topic": "t", "content_pillar": "education",
    "hook_style": "nonsense",
}


def test_extract_json_strips_fences():
    raw = "```json\n" + json.dumps(GOOD) + "\n```"
    assert json.loads(llm._extract_json(raw))["topic"] == "t"


def test_valid_llm_output_is_normalised(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "k")
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.setattr(llm, "_call_gemini", lambda *a, **k: json.dumps(GOOD))
    c = llm.generate_post_content({"pillar": "education"}, BRAND)
    assert c.hashtags[0] == "#a" and c.hook_style == "how_to"


def test_invalid_then_valid_retries(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "k")
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.setattr(llm.time, "sleep", lambda s: None)
    outputs = iter(["not json", json.dumps(GOOD)])
    monkeypatch.setattr(llm, "_call_gemini", lambda *a, **k: next(outputs))
    assert llm.generate_post_content({"pillar": "education"}, BRAND).topic == "t"


def test_groq_used_when_gemini_fails(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "k")
    monkeypatch.setenv("GROQ_API_KEY", "g")
    monkeypatch.setattr(llm.time, "sleep", lambda s: None)

    def boom(*a, **k):
        raise OSError("down")

    monkeypatch.setattr(llm, "_call_gemini", boom)
    monkeypatch.setattr(llm, "_call_groq", lambda *a, **k: json.dumps(GOOD))
    assert llm.generate_post_content({"pillar": "education"}, BRAND).topic == "t"


def test_template_fallback_when_all_providers_fail(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    c = llm.generate_post_content({"pillar": "education", "topic_title": "T"}, BRAND)
    assert "++" not in c.caption and len(c.hashtags) >= 5


def test_planner_weekday_pillars(monkeypatch):
    monkeypatch.setattr("src.calendar_manager.get_entry_for_date", lambda *a, **k: None)
    expected = {date(2026, 12, 7): "education", date(2026, 12, 8): "service_spotlight",
                date(2026, 12, 9): "portfolio", date(2026, 12, 11): "trust",
                date(2026, 12, 12): "culture", date(2026, 12, 13): "engagement"}
    for d, pillar in expected.items():
        assert plan_content(d).pillar == pillar


def test_planner_festival_overrides_calendar():
    p = plan_content(date(2026, 11, 8))
    assert p.pillar == "festival" and p.topic_id == "festival_diwali"


def test_force_topic():
    assert plan_content(date(2026, 12, 7), force_topic="hire_mern").topic_id == "hire_mern"


def test_safety_check_flags_problems(tmp_path):
    png = tmp_path / "a.png"
    png.write_bytes(b"x")
    errs = safety_check("x" * 2300 + " guaranteed", ["#a"], [png, tmp_path / "nope.jpg"], BRAND)
    text = " ".join(errs)
    assert "too long" in text and "Banned" in text and "Too few" in text and "not JPEG" in text and "not found" in text


def test_retired_model_is_skipped_and_next_model_used(monkeypatch):
    import urllib.error

    monkeypatch.setenv("GEMINI_MODEL", "old-model,new-model")
    monkeypatch.setenv("GEMINI_API_KEY", "k")
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.setattr(llm.time, "sleep", lambda s: None)
    seen = []

    def fake(system, user, key, model="", **kw):
        seen.append(model)
        if model == "old-model":
            raise urllib.error.HTTPError("u", 404, "gone", {}, None)
        return json.dumps(GOOD)

    monkeypatch.setattr(llm, "_call_gemini", fake)
    assert llm.generate_post_content({"pillar": "education"}, BRAND).topic == "t"
    assert seen == ["old-model", "new-model"]
