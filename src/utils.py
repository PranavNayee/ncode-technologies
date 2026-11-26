"""Shared utility functions and constants."""
from __future__ import annotations

import hashlib
import logging
import os
import re
import sys
from datetime import date, datetime
from pathlib import Path
from typing import Any

import yaml

logger = logging.getLogger(__name__)

ROOT = Path(__file__).resolve().parent.parent


def load_dotenv(path: Path | None = None) -> None:
    """Load key-value pairs from .env into os.environ without overwriting existing vars."""
    env_file = path or (ROOT / ".env")
    if not env_file.exists():
        return
    try:
        for line in env_file.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            k = k.strip()
            v = v.strip().strip("'\"")
            if k and k not in os.environ:
                os.environ[k] = v
    except Exception as e:
        logger.debug("Failed to load .env: %s", e)


load_dotenv()


# ---------------------------------------------------------------------------
# Config loaders
# ---------------------------------------------------------------------------

def load_yaml(path: Path | str) -> dict[str, Any]:
    """Load a YAML file and return its content as a dict."""
    p = Path(path) if not isinstance(path, Path) else path
    with p.open("r", encoding="utf-8") as fh:
        return yaml.safe_load(fh) or {}


def load_brand() -> dict[str, Any]:
    return load_yaml(ROOT / "config" / "brand.yaml")


def load_content_plan() -> dict[str, Any]:
    return load_yaml(ROOT / "config" / "content_plan.yaml")


def load_schedule() -> dict[str, Any]:
    return load_yaml(ROOT / "config" / "schedule.yaml")


# ---------------------------------------------------------------------------
# Logging setup
# ---------------------------------------------------------------------------

def configure_logging(level: str = "INFO") -> None:
    """Configure root logger; never emit secret values."""
    logging.basicConfig(
        level=getattr(logging, level.upper(), logging.INFO),
        format="%(asctime)s [%(levelname)s] %(name)s — %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
        stream=sys.stdout,
    )


# ---------------------------------------------------------------------------
# Date helpers
# ---------------------------------------------------------------------------

def now_ist() -> datetime:
    """Return current datetime in Asia/Kolkata timezone."""
    try:
        from zoneinfo import ZoneInfo
    except ImportError:
        from backports.zoneinfo import ZoneInfo  # type: ignore[no-redef]
    return datetime.now(ZoneInfo("Asia/Kolkata"))


def today_ist() -> date:
    """Return today's date in Asia/Kolkata timezone."""
    return now_ist().date()


def parse_date(date_str: str) -> date:
    return date.fromisoformat(date_str)


# ---------------------------------------------------------------------------
# Text helpers
# ---------------------------------------------------------------------------

def caption_hash(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()[:16]


def strip_secrets(text: str) -> str:
    """Very basic scrubber — replace anything that looks like a token."""
    return re.sub(r"[A-Za-z0-9_\-]{30,}", "***", text)


def count_emojis(text: str) -> int:
    """Count emoji characters in a string."""
    emoji_pattern = re.compile(
        "["
        "\U0001F600-\U0001F64F"
        "\U0001F300-\U0001F5FF"
        "\U0001F680-\U0001F6FF"
        "\U0001F1E0-\U0001F1FF"
        "\U00002700-\U000027BF"
        "\U0001F900-\U0001F9FF"
        "\U0001FA00-\U0001FAFF"
        "\U00002600-\U000026FF"
        "]+",
        flags=re.UNICODE,
    )
    return len(emoji_pattern.findall(text))


def truncate_caption(text: str, max_chars: int = 2200) -> str:
    if len(text) <= max_chars:
        return text
    logger.warning("Caption exceeds %d chars — truncating.", max_chars)
    return text[: max_chars - 3] + "..."


def sanitize_hashtags(tags: list[str]) -> list[str]:
    """Ensure each tag starts with # and contains no spaces."""
    result = []
    for t in tags:
        t = t.strip()
        if not t.startswith("#"):
            t = "#" + t
        t = re.sub(r"\s+", "", t)
        if t not in result:
            result.append(t)
    return result


# ---------------------------------------------------------------------------
# GitHub Step Summary
# ---------------------------------------------------------------------------

def write_step_summary(lines: list[str]) -> None:
    summary_file = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary_file:
        with open(summary_file, "a", encoding="utf-8") as fh:
            fh.write("\n".join(lines) + "\n")


# ---------------------------------------------------------------------------
# Font path helper
# ---------------------------------------------------------------------------

def font_path(filename: str) -> Path:
    p = ROOT / "assets" / "fonts" / filename
    if not p.exists():
        # Fallback to any available system font
        logger.warning("Font %s not found, will use PIL default.", filename)
    return p


# ---------------------------------------------------------------------------
# Git helper (images must be public BEFORE Instagram can fetch them)
# ---------------------------------------------------------------------------

def commit_and_push(paths: list[str], message: str) -> bool:
    """Commit and push files from inside GitHub Actions. No-op elsewhere.

    Instagram downloads images from raw.githubusercontent.com, so the files must
    be on the remote branch before the media container is created.
    """
    import subprocess

    if os.environ.get("GITHUB_ACTIONS") != "true":
        logger.info("Not running in GitHub Actions — skipping git push.")
        return False

    def git(*args: str) -> subprocess.CompletedProcess:
        return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True)

    git("config", "user.name", "github-actions[bot]")
    git("config", "user.email", "github-actions[bot]@users.noreply.github.com")
    git("add", "--", *paths)
    if git("diff", "--cached", "--quiet").returncode == 0:
        return True
    git("commit", "-m", message)
    for _ in range(3):
        if git("push").returncode == 0:
            return True
        git("pull", "--rebase")
    logger.error("git push failed after retries.")
    return False
