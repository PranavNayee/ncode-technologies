import json
from datetime import date, timedelta
from unittest.mock import MagicMock

from src import insights


def test_engagement_score_calculation():
    metrics = {
        "saves": 10,     # 10 * 3.0 = 30
        "shares": 4,     # 4 * 2.5 = 10
        "comments": 5,   # 5 * 2.0 = 10
        "likes": 20,     # 20 * 1.0 = 20
        "reach": 1000,   # 1000 * 0.01 = 10
    }
    score = insights._engagement_score(metrics)
    assert score == (30 + 10 + 10 + 20 + 10)


def test_insights_dry_run_does_not_mutate_insights_json(tmp_path, monkeypatch):
    temp_report = tmp_path / "insights_report.md"
    temp_insights = tmp_path / "insights.json"
    temp_log = tmp_path / "posted_log.json"

    initial_insights = {
        "pillar_weights": {"education": 0.5, "service_spotlight": 0.5},
        "hook_style_weights": {"how_to": 0.5, "question": 0.5},
    }
    temp_insights.write_text(json.dumps(initial_insights), encoding="utf-8")
    temp_log.write_text("[]", encoding="utf-8")

    monkeypatch.setattr(insights, "INSIGHTS_REPORT", temp_report)
    monkeypatch.setattr("src.storage.INSIGHTS_PATH", temp_insights)
    monkeypatch.setattr("src.storage.LOG_PATH", temp_log)

    insights.run_insights_job(dry_run=True)

    # Dry run should write markdown report
    assert temp_report.exists()
    content = temp_report.read_text(encoding="utf-8")
    assert "Weekly Instagram Insights" in content

    # But insights.json should remain unchanged
    after_data = json.loads(temp_insights.read_text(encoding="utf-8"))
    assert after_data == initial_insights


def test_insights_job_processes_recent_posts_and_updates(tmp_path, monkeypatch):
    temp_report = tmp_path / "insights_report.md"
    temp_insights = tmp_path / "insights.json"
    temp_log = tmp_path / "posted_log.json"

    today_str = date.today().isoformat()
    yesterday_str = (date.today() - timedelta(days=1)).isoformat()
    old_str = (date.today() - timedelta(days=40)).isoformat()

    mock_entries = [
        {
            "date": today_str,
            "topic": "flutter_tips",
            "pillar": "education",
            "hook_style": "how_to",
            "media_id": "MEDIA_1",
            "posted_at": f"{today_str}T11:00:00+05:30",
        },
        {
            "date": yesterday_str,
            "topic": "spotlight_mobile",
            "pillar": "service_spotlight",
            "hook_style": "question",
            "media_id": "MEDIA_2",
            "posted_at": f"{yesterday_str}T12:00:00+05:30",
        },
        {
            "date": old_str,  # older than 30 days -> should be excluded
            "topic": "old_topic",
            "pillar": "trust",
            "hook_style": "stat",
            "media_id": "MEDIA_OLD",
            "posted_at": f"{old_str}T11:00:00+05:30",
        },
        {
            "date": today_str,
            "topic": "dry_run_post",
            "pillar": "culture",
            "media_id": "DRY_RUN",  # DRY_RUN -> should be excluded
        },
    ]

    temp_log.write_text(json.dumps(mock_entries), encoding="utf-8")
    temp_insights.write_text("{}", encoding="utf-8")

    monkeypatch.setattr(insights, "INSIGHTS_REPORT", temp_report)
    monkeypatch.setattr("src.storage.INSIGHTS_PATH", temp_insights)
    monkeypatch.setattr("src.storage.LOG_PATH", temp_log)

    def fake_fetch_post_insights(media_id: str):
        if media_id == "MEDIA_1":
            return {"likes": 50, "comments": 10, "saves": 15, "shares": 8, "reach": 500}
        elif media_id == "MEDIA_2":
            return {"likes": 20, "comments": 2, "saves": 3, "shares": 1, "reach": 200}
        return {}

    monkeypatch.setattr(insights, "_fetch_post_insights", fake_fetch_post_insights)

    insights.run_insights_job(dry_run=False)

    saved_data = json.loads(temp_insights.read_text(encoding="utf-8"))
    assert saved_data["posts_analyzed"] == 2
    assert "pillar_weights" in saved_data
    assert "hook_style_weights" in saved_data
    assert saved_data["pillar_weights"]["education"] > saved_data["pillar_weights"]["service_spotlight"]

    report_text = temp_report.read_text(encoding="utf-8")
    assert "Posts analyzed: 2" in report_text
    assert "Top 5 Posts by Engagement" in report_text
