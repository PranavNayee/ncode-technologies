import os
import sys
from pathlib import Path
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))


@pytest.fixture(autouse=True)
def _isolate_live_api_keys(monkeypatch):
    """Ensure local .env API keys never leak into deterministic offline unit tests."""
    for var in (
        "OPENAI_API_KEY",
        "GEMINI_API_KEY",
        "GROQ_API_KEY",
        "HF_TOKEN",
        "HUGGINGFACE_API_TOKEN",
        "CLOUDFLARE_ACCOUNT_ID",
        "CLOUDFLARE_API_TOKEN",
        "TELEGRAM_BOT_TOKEN",
        "TELEGRAM_CHAT_ID",
        "IG_ACCESS_TOKEN",
        "IG_USER_ID",
        "FB_PAGE_TOKEN",
        "LINKEDIN_ACCESS_TOKEN",
        "TWITTER_BEARER_TOKEN",
    ):
        monkeypatch.delenv(var, raising=False)
