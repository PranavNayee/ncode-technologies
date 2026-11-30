"""Unit tests for Supabase Client with mocked HTTP requests."""
import json
from unittest.mock import MagicMock, patch
import pytest

from src.supabase_client import (
    SupabaseClient,
    get_supabase_config,
)


@pytest.mark.skipif(
    not __import__("os").environ.get("SUPABASE_URL"),
    reason="SUPABASE_URL not set – skipped in CI",
)
def test_supabase_config():
    url, key, anon = get_supabase_config()
    assert url.startswith("https://")
    assert len(key) > 10


def test_supabase_headers():
    client = SupabaseClient(base_url="https://test.supabase.co", api_key="test_key_123")
    headers = client._headers(prefer="resolution=merge-duplicates")
    assert headers["apikey"] == "test_key_123"
    assert headers["Authorization"] == "Bearer test_key_123"
    assert headers["Prefer"] == "resolution=merge-duplicates"


def test_supabase_select_mocked():
    client = SupabaseClient(base_url="https://test.supabase.co", api_key="test_key_123")
    fake_response = [
        {"post_date": "2026-12-01", "topic": "Test Cloud Topic", "status": "PENDING"}
    ]

    mock_resp = MagicMock()
    mock_resp.read.return_value = json.dumps(fake_response).encode("utf-8")
    mock_resp.__enter__.return_value = mock_resp

    with patch("urllib.request.urlopen", return_value=mock_resp):
        rows = client.select("content_calendar", limit=10)
        assert len(rows) == 1
        assert rows[0]["topic"] == "Test Cloud Topic"


def test_supabase_is_already_posted_mocked():
    client = SupabaseClient(base_url="https://test.supabase.co", api_key="test_key_123")

    mock_resp = MagicMock()
    mock_resp.read.return_value = json.dumps([{"id": 1, "status": "POSTED"}]).encode("utf-8")
    mock_resp.__enter__.return_value = mock_resp

    with patch("urllib.request.urlopen", return_value=mock_resp):
        assert client.is_already_posted("2026-11-29", "instagram") is True
