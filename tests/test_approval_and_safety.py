import json
from datetime import date
from pathlib import Path
from unittest.mock import MagicMock

from src import main, storage
from src.utils import ROOT, load_brand

BRAND = load_brand()


def test_safety_check_comprehensive_rules(tmp_path):
    valid_jpg = tmp_path / "valid.jpg"
    valid_jpg.write_bytes(b"\xff\xd8\xff\xe0" + b"\x00" * 10)

    # Valid check passes
    errs = main.safety_check(
        caption="A valid post for founders",
        hashtags=["#a", "#b", "#c", "#d", "#e"],
        image_paths=[valid_jpg],
        brand=BRAND,
    )
    assert errs == []

    # Exceeding 30 hashtags
    errs = main.safety_check(
        caption="A valid post",
        hashtags=[f"#tag{i}" for i in range(35)],
        image_paths=[valid_jpg],
        brand=BRAND,
    )
    assert any("Too many hashtags" in e for e in errs)

    # Empty images
    errs = main.safety_check(
        caption="A valid post",
        hashtags=["#a", "#b", "#c", "#d", "#e"],
        image_paths=[],
        brand=BRAND,
    )
    assert any("No images provided" in e for e in errs)

    # More than 10 carousel images
    too_many_imgs = [tmp_path / f"img_{i}.jpg" for i in range(12)]
    for p in too_many_imgs:
        p.write_bytes(b"x")
    errs = main.safety_check(
        caption="A valid post",
        hashtags=["#a", "#b", "#c", "#d", "#e"],
        image_paths=too_many_imgs,
        brand=BRAND,
    )
    assert any("Too many images" in e for e in errs)


def test_approval_mode_saves_pending_state(tmp_path, monkeypatch):
    pending_file = tmp_path / "data" / "pending_post.json"
    fake_log = tmp_path / "data" / "posted_log.json"
    fake_img = tmp_path / "assets" / "generated" / "test.jpg"
    fake_img.parent.mkdir(parents=True, exist_ok=True)
    fake_img.write_bytes(b"\xff\xd8\xff\xe0")

    monkeypatch.setattr(main, "ROOT", tmp_path)
    monkeypatch.setattr(storage, "LOG_PATH", fake_log)
    monkeypatch.setattr(storage, "ROOT", tmp_path)

    schedule_cfg = {
        "approval_mode": True,
        "content": {"festival_advance_days": 1, "image_retention_days": 30},
    }
    monkeypatch.setattr(main, "load_schedule", lambda: schedule_cfg)

    # Mock content generation & image generation
    mock_content = MagicMock()
    mock_content.caption = "Approval test caption"
    mock_content.hashtags = ["#one", "#two", "#three", "#four", "#five"]
    mock_content.alt_text = "Alt text"
    mock_content.hook_style = "how_to"
    mock_content.first_comment = ""
    monkeypatch.setattr(main, "generate_post_content", lambda *a, **k: mock_content)
    monkeypatch.setattr(main, "generate_images", lambda *a, **k: [fake_img])
    monkeypatch.setattr(main, "generate_story_image", lambda *a, **k: fake_img)
    monkeypatch.setattr(main, "commit_and_push", lambda *a, **k: True)

    telegram_called = []
    monkeypatch.setattr(main, "notify_approval_pending", lambda *a: telegram_called.append(a))
    monkeypatch.setattr("src.calendar_manager.get_entry_for_date", lambda *a, **k: None)

    exit_code = main.run(dry_run=False, target_date=date(2026, 12, 7))
    assert exit_code == 0
    assert len(telegram_called) == 1
    assert pending_file.exists()

    saved_pending = json.loads(pending_file.read_text(encoding="utf-8"))
    assert saved_pending["date"] == "2026-12-07"
    assert saved_pending["caption"] == "Approval test caption"


def test_approve_pending_publishes_and_logs(tmp_path, monkeypatch):
    pending_file = tmp_path / "data" / "pending_post.json"
    pending_file.parent.mkdir(parents=True, exist_ok=True)
    fake_log = tmp_path / "data" / "posted_log.json"
    fake_img = tmp_path / "assets" / "generated" / "test.jpg"
    fake_img.parent.mkdir(parents=True, exist_ok=True)
    fake_img.write_bytes(b"\xff\xd8\xff\xe0")

    pending_data = {
        "date": "2026-12-07",
        "topic_id": "spotlight_mobile",
        "pillar": "service_spotlight",
        "caption": "Approved caption",
        "hashtags": ["#a", "#b", "#c", "#d", "#e"],
        "alt_text": "Alt text",
        "first_comment": "",
        "image_paths": [str(fake_img)],
        "image_paths_rel": ["assets/generated/test.jpg"],
        "hook_style": "how_to",
    }
    pending_file.write_text(json.dumps(pending_data), encoding="utf-8")

    monkeypatch.setattr(main, "ROOT", tmp_path)
    monkeypatch.setattr(storage, "LOG_PATH", fake_log)
    monkeypatch.setattr(storage, "ROOT", tmp_path)

    publish_called = []

    def fake_publish(**kwargs):
        publish_called.append(kwargs)
        return {"media_id": "APPROVED_MEDIA_123", "permalink": "https://instagram.com/p/approved"}

    monkeypatch.setattr(main, "publish_post", fake_publish)
    monkeypatch.setattr(main, "notify_success", lambda *a, **k: None)

    exit_code = main.approve_pending()
    assert exit_code == 0
    assert len(publish_called) == 1
    # Pending file should be unlinked
    assert not pending_file.exists()

    # Log should contain the entry
    entries = storage.get_all_log_entries()
    assert len(entries) == 1
    assert entries[0]["topic"] == "spotlight_mobile"
    assert entries[0]["media_id"] == "APPROVED_MEDIA_123"
