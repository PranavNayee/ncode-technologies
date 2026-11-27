"""Caption validation and hashtag management."""
from __future__ import annotations

import logging
import random
import re
from pathlib import Path
from typing import Optional

import yaml

from src.utils import ROOT, count_emojis, truncate_caption, sanitize_hashtags
from src.storage import get_last_hashtag_set

logger = logging.getLogger(__name__)

HASHTAGS_PATH = ROOT / "data" / "hashtags.yaml"


def _load_hashtags() -> dict:
    if not HASHTAGS_PATH.exists():
        return {}
    with HASHTAGS_PATH.open("r", encoding="utf-8") as fh:
        return yaml.safe_load(fh) or {}


def pick_hashtags(
    pillar: str,
    n_total: int = 7,
    previous_set: Optional[set[str]] = None,
    festival: bool = False,
    festival_id: Optional[str] = None,
) -> list[str]:
    """Pick n_total hashtags using the Triple-Tier Reach Engine (Niche + Mid + Broad + Branded)."""
    pool = _load_hashtags()
    branded = pool.get("branded", ["#NCodeTechnologies"])
    target_pool = "festival" if festival else pillar
    pillar_pool = pool.get(target_pool, pool.get("education", {}))

    niche_tags: list[str] = list(pillar_pool.get("niche", []))
    mid_tags: list[str] = list(pillar_pool.get("mid_size", []))
    broad_tags: list[str] = list(pillar_pool.get("broad", []))

    random.shuffle(niche_tags)
    random.shuffle(mid_tags)
    random.shuffle(broad_tags)

    # Triple-Tier Allocation:
    # 2 Niche (10k-50k ranking) + 2 Mid (authority) + 2 Broad (explore discovery) + 1 Branded
    specific: list[str] = []
    if festival and festival_id:
        specific = list(pool.get("festival_specific", {}).get(festival_id.removeprefix("festival_"), []))[:3]

    chosen = specific + niche_tags[:2] + mid_tags[:2] + broad_tags[:2] + branded[:1]
    # Fallback if any tier is thin
    if len(chosen) < n_total:
        chosen += (niche_tags[2:] + mid_tags[2:] + broad_tags[2:])[:n_total - len(chosen)]
    chosen = sanitize_hashtags(chosen)

    # Ensure we don't repeat the identical set
    if previous_set and set(chosen) == previous_set:
        random.shuffle(niche_tags)
        random.shuffle(mid_tags)
        random.shuffle(broad_tags)
        chosen = specific + niche_tags[:2] + mid_tags[:2] + broad_tags[:2] + branded[:1]
        chosen = sanitize_hashtags(chosen)

    # Keep the branded tag even when trimming to n_total
    brand_tag = sanitize_hashtags(branded[:1])
    trimmed = [t for t in chosen if t not in brand_tag][: n_total - len(brand_tag)]
    return trimmed + brand_tag


# ---------------------------------------------------------------------------
# Caption validation
# ---------------------------------------------------------------------------

class CaptionValidationError(ValueError):
    pass


def validate_caption(
    caption: str,
    banned_words: list[str],
    max_chars: int = 2200,
    max_emojis: int = 3,
) -> str:
    """Validate and clean caption. Raise CaptionValidationError on hard failures."""
    if not caption or not caption.strip():
        raise CaptionValidationError("Caption is empty.")

    # Truncate if needed
    caption = truncate_caption(caption, max_chars)

    # Check banned words (case-insensitive, whole-word matching)
    lower = caption.lower()
    for word in banned_words:
        pattern = rf"\b{re.escape(word.lower())}\b"
        if re.search(pattern, lower):
            raise CaptionValidationError(
                f"Caption contains banned word: {word!r}"
            )

    # Check emoji count
    emoji_count = count_emojis(caption)
    if emoji_count > max_emojis:
        logger.warning(
            "Caption has %d emojis (max %d) — will proceed but should be fixed.",
            emoji_count, max_emojis
        )

    return caption.strip()


def validate_hashtags(
    tags: list[str],
    min_tags: int = 5,
    max_tags: int = 8,
) -> list[str]:
    """Validate hashtag list constraints."""
    tags = sanitize_hashtags(tags)
    if len(tags) < min_tags:
        raise CaptionValidationError(
            f"Too few hashtags: {len(tags)} (min {min_tags})"
        )
    return tags[:max_tags]


def build_first_comment(
    post_content: "PostContent",  # type: ignore[name-defined]
    pillar: str,
) -> str:
    """Build the first-comment text with extra hashtags/context."""
    if post_content.first_comment:
        return post_content.first_comment

    pool = _load_hashtags()
    target_pool = pillar
    pillar_pool = pool.get(target_pool, pool.get("education", {}))
    extra_tags: list[str] = pillar_pool.get("mid_size", [])
    random.shuffle(extra_tags)
    # Pick 3-5 extra tags not in the main caption
    main_tags = set(post_content.hashtags)
    extras = [t for t in sanitize_hashtags(extra_tags) if t not in main_tags][:5]
    if extras:
        return " ".join(extras)
    return ""
