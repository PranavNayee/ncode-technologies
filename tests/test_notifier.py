import json
from unittest.mock import MagicMock

from src import notifier


def test_notifier_skips_silently_when_unconfigured(monkeypatch):
    monkeypatch.delenv("TELEGRAM_BOT_TOKEN", raising=False)
    monkeypatch.delenv("TELEGRAM_CHAT_ID", raising=False)
    # Should not raise any error
    notifier.notify_success("topic", "pillar", "https://ig.com/p/1")
    notifier.notify_failure("some error")
    notifier.notify_approval_pending("topic", "caption", "img.jpg")


def test_notify_escapes_html_and_formats_payload(monkeypatch):
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "fake_bot_token")
    monkeypatch.setenv("TELEGRAM_CHAT_ID", "12345")

    sent_payloads = []

    def fake_urlopen(req, timeout=15):
        body = json.loads(req.data.decode("utf-8"))
        sent_payloads.append(body)
        mock_resp = MagicMock()
        mock_resp.read.return_value = b'{"ok": true}'
        return mock_resp

    monkeypatch.setattr(notifier.urllib.request, "urlopen", fake_urlopen)

    # 1. Success dry-run
    notifier.notify_success("<topic_id & more>", "education", None, is_dry_run=True)
    assert len(sent_payloads) == 1
    text1 = sent_payloads[0]["text"]
    assert "&lt;topic_id &amp; more&gt;" in text1
    assert "DRY RUN" in text1

    # 2. Success live
    notifier.notify_success("normal_topic", "trust", "https://instagram.com/p/abc")
    assert len(sent_payloads) == 2
    text2 = sent_payloads[1]["text"]
    assert '<a href="https://instagram.com/p/abc">View post</a>' in text2

    # 3. Failure with HTML-like error message
    notifier.notify_failure("Error: <Response [500]> & trace", topic="<bad_topic>")
    assert len(sent_payloads) == 3
    text3 = sent_payloads[2]["text"]
    assert "&lt;Response [500]&gt; &amp; trace" in text3
    assert "&lt;bad_topic&gt;" in text3

    # 4. Approval pending
    notifier.notify_approval_pending("<topic>", "Use <div> tag & enjoy", "/path/to/img_123.jpg")
    assert len(sent_payloads) == 4
    text4 = sent_payloads[3]["text"]
    assert "&lt;div&gt; tag &amp; enjoy" in text4
    assert "<code>img_123.jpg</code>" in text4


def test_notifier_handles_network_failure_gracefully(monkeypatch):
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "fake_bot_token")
    monkeypatch.setenv("TELEGRAM_CHAT_ID", "12345")

    def boom(req, timeout=15):
        raise OSError("Network down")

    monkeypatch.setattr(notifier.urllib.request, "urlopen", boom)
    # Should not raise exception
    notifier.notify_success("t", "p", None)
    notifier.notify_token_expiry_warning(5)
    notifier.notify_weekly_growth("Weekly summary")


def test_notify_approval_photo_upload(tmp_path, monkeypatch):
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "fake_bot_token")
    monkeypatch.setenv("TELEGRAM_CHAT_ID", "12345")

    test_img = tmp_path / "test.jpg"
    test_img.write_bytes(b"\xff\xd8\xff\xe0testjpeg")

    calls = []

    def mock_urlopen(req, timeout=30):
        calls.append(req)
        mock_resp = MagicMock()
        mock_resp.read.return_value = b'{"ok": true}'
        return mock_resp

    monkeypatch.setattr(notifier.urllib.request, "urlopen", mock_urlopen)

    notifier.notify_approval_pending("custom_software", "Awesome caption", str(test_img))
    assert len(calls) == 1
    assert "sendPhoto" in calls[0].full_url
    assert "multipart/form-data" in calls[0].headers.get("Content-type", "")
