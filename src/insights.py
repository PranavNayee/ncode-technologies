"""Weekly insights: pull Instagram post metrics, compute engagement scores,
re-weight the content calendar, and update hook-style performance memory.
"""
from __future__ import annotations

import json
import logging
import os
import urllib.parse
import urllib.request
from datetime import date, datetime, timedelta, timezone
from typing import Any, Optional

from src.storage import (
    get_all_log_entries, load_insights, save_insights, update_pillar_weights
)
from src.utils import ROOT, load_content_plan

logger = logging.getLogger(__name__)

BASE_URL = "https://graph.facebook.com/v19.0"
INSIGHTS_REPORT = ROOT / "data" / "insights_report.md"


def _api_get(endpoint: str, params: dict) -> dict:
    token = os.environ.get("IG_ACCESS_TOKEN", "")
    params["access_token"] = token
    qs = urllib.parse.urlencode(params)
    url = f"{BASE_URL}/{endpoint}?{qs}"
    with urllib.request.urlopen(url, timeout=30) as resp:
        return json.loads(resp.read().decode())


def _fetch_post_insights(media_id: str) -> dict[str, int]:
    """Fetch reach, saved, shares, likes, comments for a media object."""
    metrics = {}
    try:
        # Basic metrics from the media object
        result = _api_get(media_id, {"fields": "like_count,comments_count"})
        metrics["likes"] = result.get("like_count", 0)
        metrics["comments"] = result.get("comments_count", 0)
    except Exception as e:
        logger.debug("Could not fetch basic metrics for %s: %s", media_id, e)

    try:
        # Insights endpoint (requires instagram_manage_insights permission)
        result = _api_get(
            f"{media_id}/insights",
            {"metric": "reach,saved,shares"},
        )
        for item in result.get("data", []):
            metrics[item["name"]] = item.get("values", [{}])[0].get("value", 0)
    except Exception as e:
        logger.debug("Insights endpoint not available for %s: %s", media_id, e)

    return metrics


def _engagement_score(metrics: dict[str, int]) -> float:
    """Compute a weighted engagement score."""
    # Saves and shares are most valuable for reach
    score = (
        metrics.get("saves", metrics.get("saved", 0)) * 3.0
        + metrics.get("shares", 0) * 2.5
        + metrics.get("comments", 0) * 2.0
        + metrics.get("likes", 0) * 1.0
        + metrics.get("reach", 0) * 0.01
    )
    return score


def run_insights_job(dry_run: bool = False) -> None:
    """Fetch metrics for the last 30 posts and update pillar weights."""
    logger.info("Starting weekly insights job.")
    entries = get_all_log_entries()

    # Filter last 30 days
    cutoff = date.today() - timedelta(days=30)
    recent = [
        e for e in entries
        if e.get("media_id") and e.get("media_id") not in ("DRY_RUN", "")
        and date.fromisoformat(e.get("date", "2000-01-01")) >= cutoff
    ]

    logger.info("Analyzing %d recent posts.", len(recent))

    pillar_scores: dict[str, list[float]] = {}
    hook_scores: dict[str, list[float]] = {}
    hour_scores: dict[int, list[float]] = {}

    post_data: list[dict[str, Any]] = []

    for entry in recent:
        media_id = entry.get("media_id", "")
        pillar = entry.get("pillar", "unknown")
        hook_style = entry.get("hook_style", "how_to")
        posted_at = entry.get("posted_at", "")

        metrics = _fetch_post_insights(media_id)
        score = _engagement_score(metrics)

        # Accumulate by pillar
        pillar_scores.setdefault(pillar, []).append(score)

        # Accumulate by hook style
        hook_scores.setdefault(hook_style, []).append(score)

        # Accumulate by hour
        try:
            hour = int(posted_at[11:13]) if posted_at else -1
            if hour >= 0:
                hour_scores.setdefault(hour, []).append(score)
        except (ValueError, IndexError):
            pass

        post_data.append({
            "date": entry.get("date"),
            "topic": entry.get("topic"),
            "pillar": pillar,
            "hook_style": hook_style,
            "metrics": metrics,
            "score": score,
        })

    # -------------------------------------------------
    # Compute new pillar weights
    # -------------------------------------------------
    plan_cfg = load_content_plan()
    min_shares: dict[str, float] = plan_cfg.get("pillar_min_share", {})
    all_pillars = list(min_shares.keys()) or list(pillar_scores.keys())

    avg_scores: dict[str, float] = {
        p: (sum(v) / len(v)) if v else 0.0
        for p in all_pillars
        for v in [pillar_scores.get(p, [0.0])]
    }

    total_score = sum(avg_scores.values()) or 1.0
    raw_weights = {p: avg_scores[p] / total_score for p in all_pillars}

    # Apply minimum share floor
    new_weights: dict[str, float] = {}
    for p in all_pillars:
        new_weights[p] = max(raw_weights.get(p, 0.0), min_shares.get(p, 0.05))

    # Renormalize
    total_w = sum(new_weights.values()) or 1.0
    new_weights = {p: w / total_w for p, w in new_weights.items()}

    # -------------------------------------------------
    # Compute hook style weights
    # -------------------------------------------------
    hook_avgs: dict[str, float] = {
        h: (sum(v) / len(v)) if v else 0.2
        for h in ["question", "stat", "myth_buster", "how_to", "bold_claim"]
        for v in [hook_scores.get(h, [1.0])]
    }
    hook_total = sum(hook_avgs.values()) or 1.0
    new_hook_weights = {h: v / hook_total for h, v in hook_avgs.items()}

    # Top posting hours
    top_hours = sorted(hour_scores, key=lambda h: sum(hour_scores[h]) / len(hour_scores[h]),
                       reverse=True)[:3] if hour_scores else []

    # -------------------------------------------------
    # Save
    # -------------------------------------------------
    insights = load_insights()
    insights["pillar_weights"] = new_weights
    insights["hook_style_weights"] = new_hook_weights
    insights["top_posting_hours"] = top_hours
    insights["pillar_performance"] = {
        p: {"avg_score": avg_scores.get(p, 0), "post_count": len(pillar_scores.get(p, []))}
        for p in all_pillars
    }
    insights["posts_analyzed"] = len(recent)
    insights["last_updated"] = datetime.now(timezone.utc).isoformat()

    if not dry_run:
        save_insights(insights)
        logger.info("Insights saved. New pillar weights: %s", new_weights)
    else:
        logger.info("[DRY RUN] Insights computed but not saved: %s", new_weights)

    # -------------------------------------------------
    # Write markdown report
    # -------------------------------------------------
    _write_report(insights, post_data, top_hours)


def _write_report(
    insights: dict,
    post_data: list[dict],
    top_hours: list[int],
) -> None:
    lines = [
        "# NCode Technologies — Weekly Instagram Insights",
        f"Generated: {insights.get('last_updated', 'N/A')[:19]}",
        f"Posts analyzed: {insights.get('posts_analyzed', 0)}",
        "",
        "## Pillar Performance",
        "| Pillar | Avg Score | Posts |",
        "|--------|-----------|-------|",
    ]
    for p, data in insights.get("pillar_performance", {}).items():
        lines.append(f"| {p} | {data.get('avg_score', 0):.1f} | {data.get('post_count', 0)} |")

    lines += [
        "",
        "## New Pillar Weights",
        "| Pillar | Weight |",
        "|--------|--------|",
    ]
    for p, w in insights.get("pillar_weights", {}).items():
        lines.append(f"| {p} | {w:.1%} |")

    lines += [
        "",
        "## Hook Style Performance",
        "| Style | Weight |",
        "|-------|--------|",
    ]
    for h, w in insights.get("hook_style_weights", {}).items():
        lines.append(f"| {h} | {w:.1%} |")

    if top_hours:
        lines += ["", f"## Best Posting Hours (IST)", f"Top hours: {top_hours}"]

    if post_data:
        top5 = sorted(post_data, key=lambda x: x.get("score", 0), reverse=True)[:5]
        lines += ["", "## Top 5 Posts by Engagement", "| Date | Topic | Score |", "|------|-------|-------|"]
        for p in top5:
            lines.append(f"| {p.get('date')} | {p.get('topic', '')[:40]} | {p.get('score', 0):.0f} |")

    INSIGHTS_REPORT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    logger.info("Insights report written to %s", INSIGHTS_REPORT)


if __name__ == "__main__":
    import argparse

    from src.utils import configure_logging

    _p = argparse.ArgumentParser(description="Weekly Instagram insights job")
    _p.add_argument("--dry-run", action="store_true")
    _a = _p.parse_args()
    configure_logging()
    run_insights_job(dry_run=_a.dry_run)
