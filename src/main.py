"""Zentora Digital Instagram Auto-Posting Bot — Main Orchestrator.

Usage:
    python -m src.main                          # normal run (uses today's date)
    python -m src.main --dry-run                # generate & preview, no post
    python -m src.main --dry-run --date 2026-11-08   # test a specific date
    python -m src.main --force-topic spotlight_mobile  # override topic
"""
from __future__ import annotations

import argparse
import hashlib
import json
import logging
import os
import re
import sys
from datetime import date, datetime
from pathlib import Path
from typing import Optional

try:
    from zoneinfo import ZoneInfo
except ImportError:
    from backports.zoneinfo import ZoneInfo  # type: ignore[no-redef]

from src.utils import (
    configure_logging, today_ist, now_ist, parse_date, load_brand, load_schedule,
    write_step_summary, caption_hash, commit_and_push, ROOT,
)
from src.storage import (
    already_posted_today, save_post_entry, cleanup_old_images,
    get_last_hashtag_set, load_insights,
)
from src.content_planner import plan_content
from src.llm import generate_post_content
from src.captions import validate_caption, validate_hashtags, pick_hashtags, build_first_comment
from src.image_gen import generate_images, generate_story_image, verify_image
from src.instagram_api import publish_post, publish_reel, check_token_health
from src.reels import generate_full_reel
from src.notifier import notify_success, notify_failure, notify_approval_pending

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Zentora Digital Instagram Bot")
    parser.add_argument("--dry-run", action="store_true", help="Generate without posting")
    parser.add_argument("--reel", action="store_true", help="Generate & post vertical AI Instagram Reel")
    parser.add_argument("--voice", type=str, default=None, help="TTS voice (e.g. Charon, hi-IN-MadhurNeural, en-US-ChristopherNeural)")
    parser.add_argument("--lang", type=str, default="hinglish", help="Language style (hinglish or english)")
    parser.add_argument("--date", type=str, default=None, help="Override date (YYYY-MM-DD)")
    parser.add_argument("--force-topic", type=str, default=None, help="Force a specific topic ID")
    parser.add_argument("--approve", action="store_true", help="Publish the pending post (approval mode)")
    parser.add_argument("--ai-image", action="store_true", help="Generate AI 3D hero artwork for image posts")
    parser.add_argument("--log-level", type=str, default="INFO", help="Logging level")
    return parser.parse_args()


# ---------------------------------------------------------------------------
# Safety checks
# ---------------------------------------------------------------------------

def safety_check(
    caption: str,
    hashtags: list[str],
    image_paths: list[Path],
    brand: dict,
) -> list[str]:
    """Run pre-publish checks. Returns list of error strings (empty = OK)."""
    errors: list[str] = []

    # Caption length
    if len(caption) > 2200:
        errors.append(f"Caption too long: {len(caption)} chars (max 2200)")

    # Banned words (whole-word boundary)
    banned = brand.get("banned_words", [])
    for word in banned:
        pattern = rf"\b{re.escape(word.lower())}\b"
        if re.search(pattern, caption.lower()):
            errors.append(f"Banned word in caption: {word!r}")

    # Hashtag count
    if len(hashtags) < 5:
        errors.append(f"Too few hashtags: {len(hashtags)}")
    elif len(hashtags) > 30:
        errors.append(f"Too many hashtags: {len(hashtags)} (max 30)")

    # Images
    if not image_paths:
        errors.append("No images provided")
    elif len(image_paths) > 10:
        errors.append(f"Too many images for carousel: {len(image_paths)} (max 10)")

    for path in image_paths:
        if not path.exists():
            errors.append(f"Image not found: {path}")
        elif path.suffix.lower() not in (".jpg", ".jpeg"):
            errors.append(f"Image is not JPEG: {path}")

    return errors


# ---------------------------------------------------------------------------
# Main flow
# ---------------------------------------------------------------------------

def run(
    dry_run: bool = False,
    target_date: Optional[date] = None,
    force_topic: Optional[str] = None,
    is_reel: bool = False,
    voice: Optional[str] = None,
    lang: str = "hinglish",
    ai_image: bool = False,
) -> int:
    """Execute one full posting run. Returns exit code (0=success, 1=fail)."""
    if is_reel:
        return run_reel(
            dry_run=dry_run,
            target_date=target_date,
            force_topic=force_topic,
            voice=voice,
            language=lang,
        )

    brand = load_brand()
    schedule = load_schedule()
    approval_mode: bool = bool(schedule.get("approval_mode", schedule.get("content", {}).get("approval_mode", False)))

    # 1. Determine target date
    if target_date is None:
        target_date = today_ist()
    logger.info("Target date: %s", target_date.isoformat())

    # Proactive token health check (alerts Telegram if expiring within 10 days)
    if not dry_run and os.environ.get("IG_ACCESS_TOKEN"):
        check_token_health()

    # 2. Idempotency guard
    if not dry_run and already_posted_today(target_date):
        logger.info("Post already published for %s — exiting successfully.", target_date)
        write_step_summary([
            f"## ✅ Already posted today ({target_date})",
            "Nothing to do.",
        ])
        return 0

    # 3. Plan content
    logger.info("Planning content…")
    advance_days = schedule.get("content", {}).get("festival_advance_days", 1)
    plan = plan_content(target_date, force_topic=force_topic, advance_days=advance_days)
    logger.info("Content plan: %s", plan)

    # 4. Generate LLM content
    logger.info("Generating post content via LLM…")
    insights = load_insights()
    hook_weights = insights.get("hook_style_weights", {})
    llm_retries = schedule.get("content", {}).get("llm_max_retries", 3)

    content = generate_post_content(
        plan_dict=plan.to_dict(),
        brand=brand,
        hook_style_weights=hook_weights,
        max_retries=llm_retries,
    )

    # 5. Validate & finalize caption
    try:
        caption = validate_caption(
            content.caption,
            banned_words=brand.get("banned_words", []),
        )
    except ValueError as e:
        logger.warning("Caption validation warning: %s", e)
        caption = content.caption[:2200]

    # 6. Finalise hashtags
    schedule_cfg = schedule.get("content", {})
    max_tags = schedule_cfg.get("max_hashtags", 8)
    min_tags = schedule_cfg.get("min_hashtags", 5)
    prev_tags = get_last_hashtag_set()

    hashtags = content.hashtags
    if plan.pillar == "festival":
        # Make sure the festival's own tags are present and unrelated festival tags are not
        specific = pick_hashtags("festival", n_total=3, festival=True, festival_id=plan.topic_id)[:2]
        hashtags = list(dict.fromkeys(specific + hashtags))[:max_tags]
    if len(hashtags) < min_tags or (prev_tags and set(hashtags) == prev_tags):
        hashtags = pick_hashtags(
            pillar=plan.pillar,
            n_total=max_tags,
            previous_set=prev_tags,
            festival=(plan.pillar == "festival"),
            festival_id=plan.topic_id,
        )

    try:
        hashtags = validate_hashtags(hashtags, min_tags=min_tags, max_tags=max_tags)
    except ValueError as e:
        logger.warning("Hashtag validation: %s", e)

    # Build first comment
    first_comment = build_first_comment(content, plan.pillar)

    # 7. Generate images
    logger.info("Generating images…")
    image_paths = generate_images(plan, content, target_date, use_ai_image=ai_image)

    if not image_paths:
        logger.error("No images generated — aborting.")
        notify_failure("Image generation failed", plan.topic_id)
        return 1

    # Generate companion 9:16 Instagram Story card
    try:
        story_path: Optional[Path] = generate_story_image(plan, content, target_date)
    except Exception as e:
        logger.warning("Story companion generation failed: %s", e)
        story_path = None

    # 8. Safety checks
    errors = safety_check(caption, hashtags, image_paths, brand)
    if errors:
        for e in errors:
            logger.error("Safety check failed: %s", e)
        # Non-fatal warnings for caption issues; fatal for missing images
        if any("Image" in e for e in errors):
            notify_failure("; ".join(errors), plan.topic_id)
            return 1

    # 9. Dry-run mode
    if dry_run:
        logger.info("=" * 60)
        logger.info("[DRY RUN] PREVIEW")
        logger.info("Topic: %s", plan.topic_id)
        logger.info("Pillar: %s", plan.pillar)
        logger.info("Hook style: %s", content.hook_style)
        logger.info("Caption:\n%s", caption)
        logger.info("Hashtags: %s", " ".join(hashtags))
        logger.info("Alt text: %s", content.alt_text)
        logger.info("Image files: %s", [str(p) for p in image_paths])
        if story_path:
            logger.info("Story file (9:16): %s", str(story_path))
        logger.info("=" * 60)

        summary_lines = [
            "## 🧪 Dry Run Preview",
            f"**Topic:** {plan.topic_id}",
            f"**Pillar:** {plan.pillar}",
            f"**Hook style:** {content.hook_style}",
            "",
            "### Caption",
            f"```\n{caption[:800]}…\n```",
            "",
            f"**Hashtags:** {' '.join(hashtags)}",
            "",
            f"**Feed images:** {len(image_paths)}",
        ]
        if story_path:
            summary_lines.append(f"**9:16 Story card:** `{story_path.name}`")
        write_step_summary(summary_lines)

        notify_success(plan.topic_id, plan.pillar, None, is_dry_run=True)
        return 0

    # 10. Approval mode
    if approval_mode:
        logger.info("Approval mode: sending preview to Telegram, waiting for dispatch.")
        notify_approval_pending(plan.topic_id, caption, str(image_paths[0]))
        # Save pending state to a temp file (picked up by approve workflow)
        def _rel_or_str(p: Path) -> str:
            try:
                return str(p.relative_to(ROOT))
            except ValueError:
                return str(p)

        story_rel = _rel_or_str(story_path) if story_path else ""
        pending = {
            "date": target_date.isoformat(),
            "topic_id": plan.topic_id,
            "pillar": plan.pillar,
            "caption": caption,
            "hashtags": hashtags,
            "alt_text": content.alt_text,
            "first_comment": first_comment,
            "image_paths": [str(p) for p in image_paths],
            "image_paths_rel": [_rel_or_str(p) for p in image_paths],
            "story_path": str(story_path) if story_path else "",
            "story_path_rel": story_rel,
            "hook_style": content.hook_style,
        }
        pending_file = ROOT / "data" / "pending_post.json"
        pending_file.parent.mkdir(parents=True, exist_ok=True)
        pending_file.write_text(
            json.dumps(pending, indent=2), encoding="utf-8"
        )
        commit_files = [*pending["image_paths_rel"], *story_rel, "data/pending_post.json"]
        commit_and_push(
            commit_files,
            f"bot: pending post {target_date.isoformat()} [skip ci]",
        )
        return 0

    # 11. Publish (images must be on GitHub first so Instagram can fetch them)
    logger.info("Publishing to Instagram…")
    full_caption = caption + "\n\n" + " ".join(hashtags)
    rel_images = [str(p.relative_to(ROOT)) for p in image_paths]
    if not commit_and_push(rel_images, f"bot: images {target_date.isoformat()} [skip ci]"):
        logger.warning("Images were not pushed; Instagram fetch may fail.")

    try:
        result = publish_post(
            image_paths=image_paths,
            caption=full_caption,
            alt_text=content.alt_text,
            first_comment=first_comment,
            dry_run=False,
        )
    except Exception as e:
        logger.error("Publishing failed: %s", e, exc_info=True)
        notify_failure(str(e), plan.topic_id)
        return 1

    # 12. Save to log
    now_ist_str = now_ist().isoformat()
    log_entry = {
        "date": target_date.isoformat(),
        "posted_at": now_ist_str,
        "topic": plan.topic_id,
        "pillar": plan.pillar,
        "content_type": plan.content_type,
        "hook_style": content.hook_style,
        "media_id": result.get("media_id", ""),
        "permalink": result.get("permalink", ""),
        "caption_hash": caption_hash(caption),
        "hashtags": hashtags,
        "is_carousel": result.get("is_carousel", False),
        "image_paths": [str(p) for p in image_paths],
    }
    save_post_entry(log_entry)

    # 13. Clean up old images
    retention = schedule.get("content", {}).get("image_retention_days", 30)
    cleanup_old_images(retention_days=retention)

    # 14. Summary + notification
    permalink = result.get("permalink") or "N/A"
    logger.info("✅ Posted successfully! Permalink: %s", permalink)

    write_step_summary([
        "## ✅ Post Published",
        f"**Topic:** {plan.topic_id}",
        f"**Pillar:** {plan.pillar}",
        f"**Media ID:** {result.get('media_id')}",
        f"**Permalink:** {permalink}",
        f"**Images:** {len(image_paths)}",
        f"**Carousel:** {result.get('is_carousel', False)}",
    ])

    notify_success(plan.topic_id, plan.pillar, permalink)
    return 0


def run_reel(
    dry_run: bool = False,
    target_date: Optional[date] = None,
    force_topic: Optional[str] = None,
    voice: Optional[str] = None,
    language: str = "hinglish",
) -> int:
    """Execute one full vertical video Reel generation/publishing run."""
    schedule = load_schedule()
    approval_mode: bool = bool(schedule.get("approval_mode", schedule.get("content", {}).get("approval_mode", False)))

    if target_date is None:
        target_date = today_ist()
    logger.info("Target date (Reel): %s", target_date.isoformat())

    if not dry_run and os.environ.get("IG_ACCESS_TOKEN"):
        check_token_health()

    tag = f"{target_date.isoformat()}_reel"
    out_dir = ROOT / "assets" / "generated"

    pillar = None
    if force_topic:
        ft_low = force_topic.lower()
        if any(p in ft_low for p in ("auto", "ai")):
            pillar = "automation"
        elif any(p in ft_low for p in ("web", "speed", "next")):
            pillar = "web"
        elif any(p in ft_low for p in ("app", "flutter", "mobile")):
            pillar = "app"
        elif any(p in ft_low for p in ("market", "growth", "seo")):
            pillar = "marketing"

    logger.info("Generating Zentora Digital Reel (%s, voice=%s, lang=%s)…", pillar or "curated", voice or "default", language)
    reel_data = generate_full_reel(
        pillar=pillar,
        topic=force_topic,
        out_dir=out_dir,
        tag=tag,
        voice=voice,
        language=language,
    )

    script = reel_data["script"]
    video_path: Path = reel_data["video_path"]
    cover_path: Path = reel_data["cover_path"]
    caption = f"{script.headline}\n\n{script.caption}\n\n{' '.join(script.hashtags)}"
    first_comment = "What is your biggest business bottleneck in 2026? Drop a comment or DM us 'AUTOMATE' to scale faster! 🚀"

    if dry_run:
        logger.info("=" * 60)
        logger.info("[DRY RUN] REEL PREVIEW")
        logger.info("Title: %s", script.title)
        logger.info("Pillar: %s", script.pillar)
        logger.info("Scenes: %d scenes (%.1fs duration)", len(script.scenes), reel_data["duration"])
        logger.info("Video file: %s", video_path)
        logger.info("Cover frame: %s", cover_path)
        logger.info("Caption:\n%s", caption)
        logger.info("=" * 60)

        write_step_summary([
            "## 🎬 Dry Run Reel Preview",
            f"**Title:** {script.title}",
            f"**Pillar:** {script.pillar}",
            f"**Duration:** {reel_data['duration']:.1f}s",
            f"**Scenes:** {len(script.scenes)}",
            f"**Video:** `{video_path.name}`",
            f"**Cover:** `{cover_path.name}`",
            "",
            "### Caption",
            f"```\n{caption[:800]}…\n```",
        ])
        return 0

    if approval_mode:
        logger.info("Approval mode active — saving pending Reel…")
        pending = {
            "media_type": "REELS",
            "date": target_date.isoformat(),
            "topic_id": script.topic_id,
            "pillar": script.pillar,
            "title": script.title,
            "caption": f"{script.headline}\n\n{script.caption}",
            "hashtags": script.hashtags,
            "video_path": str(video_path),
            "video_path_rel": str(video_path.relative_to(ROOT)),
            "cover_path": str(cover_path) if cover_path.exists() else None,
            "cover_path_rel": str(cover_path.relative_to(ROOT)) if cover_path.exists() else None,
            "first_comment": first_comment,
        }
        pending_file = ROOT / "data" / "pending_post.json"
        pending_file.write_text(json.dumps(pending, indent=2), encoding="utf-8")
        notify_approval_pending(script.topic_id, script.pillar, [cover_path] if cover_path.exists() else [])
        return 0

    # Live publish
    logger.info("Committing and pushing reel to GitHub…")
    commit_and_push(
        paths_to_add=[video_path, cover_path],
        commit_msg=f"chore(reels): add reel for {target_date} [skip ci]",
    )

    logger.info("Publishing Reel to Instagram…")
    try:
        result = publish_reel(
            video_path=video_path,
            caption=caption,
            cover_path=cover_path,
            share_to_feed=True,
            first_comment=first_comment,
            dry_run=False,
        )
    except Exception as e:
        logger.error("Reel publishing failed: %s", e, exc_info=True)
        notify_failure(str(e), script.topic_id)
        return 1

    # Save to log
    log_entry = {
        "date": target_date.isoformat(),
        "posted_at": now_ist().isoformat(),
        "topic": script.topic_id,
        "pillar": script.pillar,
        "content_type": "reel",
        "media_id": result.get("media_id", ""),
        "permalink": result.get("permalink", ""),
        "caption_hash": caption_hash(caption),
        "hashtags": script.hashtags,
        "is_reel": True,
        "video_path": str(video_path),
    }
    save_post_entry(log_entry)

    permalink = result.get("permalink") or "N/A"
    logger.info("✅ Reel posted successfully! Permalink: %s", permalink)
    write_step_summary([
        "## ✅ Reel Published",
        f"**Topic:** {script.topic_id}",
        f"**Pillar:** {script.pillar}",
        f"**Media ID:** {result.get('media_id')}",
        f"**Permalink:** {permalink}",
        f"**Video:** `{video_path.name}`",
    ])
    notify_success(script.topic_id, script.pillar, permalink)
    return 0


def approve_pending() -> int:
    """Publish data/pending_post.json (approval mode). Returns exit code."""
    path = ROOT / "data" / "pending_post.json"
    if not path.exists():
        logger.error("No pending post to approve.")
        return 1
    p = json.loads(path.read_text(encoding="utf-8"))
    target = date.fromisoformat(p["date"])
    if already_posted_today(target):
        logger.info("Already posted for %s.", target)
        path.unlink()
        return 0

    if p.get("media_type") == "REELS":
        video = ROOT / p["video_path_rel"]
        cover = ROOT / p["cover_path_rel"] if p.get("cover_path_rel") else None
        try:
            result = publish_reel(
                video_path=video,
                caption=p["caption"] + "\n\n" + " ".join(p["hashtags"]),
                cover_path=cover,
                first_comment=p.get("first_comment", ""),
            )
        except Exception as e:
            logger.error("Publishing Reel failed: %s", e)
            notify_failure(str(e), p["topic_id"])
            return 1
        save_post_entry({
            "date": p["date"], "posted_at": now_ist().isoformat(),
            "topic": p["topic_id"], "pillar": p["pillar"],
            "media_id": result.get("media_id", ""), "permalink": result.get("permalink", ""),
            "caption_hash": caption_hash(p["caption"]), "hashtags": p["hashtags"],
            "is_reel": True, "video_path": str(video),
        })
        path.unlink()
        permalink = result.get("permalink") or "N/A"
        write_step_summary([
            "## ✅ Reel Approved and Published",
            f"**Topic:** {p['topic_id']}",
            f"**Pillar:** {p['pillar']}",
            f"**Media ID:** {result.get('media_id')}",
            f"**Permalink:** {permalink}",
            f"**Video:** `{video.name}`",
        ])
        notify_success(p["topic_id"], p["pillar"], permalink)
        return 0

    images = [ROOT / r for r in p["image_paths_rel"]]
    try:
        result = publish_post(
            image_paths=images,
            caption=p["caption"] + "\n\n" + " ".join(p["hashtags"]),
            alt_text=p["alt_text"], first_comment=p.get("first_comment", ""),
        )
    except Exception as e:  # noqa: BLE001
        logger.error("Publishing failed: %s", e)
        notify_failure(str(e), p["topic_id"])
        return 1
    save_post_entry({
        "date": p["date"], "posted_at": now_ist().isoformat(),
        "topic": p["topic_id"], "pillar": p["pillar"], "hook_style": p.get("hook_style", ""),
        "media_id": result.get("media_id", ""), "permalink": result.get("permalink", ""),
        "caption_hash": caption_hash(p["caption"]), "hashtags": p["hashtags"],
        "is_carousel": result.get("is_carousel", False), "image_paths": p["image_paths"],
    })
    path.unlink()

    # Clean up old images
    schedule = load_schedule()
    retention = schedule.get("content", {}).get("image_retention_days", 30)
    cleanup_old_images(retention_days=retention)

    permalink = result.get("permalink") or "N/A"
    write_step_summary([
        "## ✅ Post Approved and Published",
        f"**Topic:** {p['topic_id']}",
        f"**Pillar:** {p['pillar']}",
        f"**Media ID:** {result.get('media_id')}",
        f"**Permalink:** {permalink}",
        f"**Images:** {len(images)}",
        f"**Carousel:** {result.get('is_carousel', False)}",
    ])

    notify_success(p["topic_id"], p["pillar"], result.get("permalink"))
    return 0


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def main() -> None:
    args = parse_args()
    configure_logging(args.log_level)

    target_date: Optional[date] = None
    if args.date:
        try:
            target_date = parse_date(args.date)
        except ValueError:
            logger.error("Invalid date format: %s (expected YYYY-MM-DD)", args.date)
            sys.exit(1)

    if args.approve:
        sys.exit(approve_pending())

    exit_code = run(
        dry_run=args.dry_run,
        target_date=target_date,
        force_topic=args.force_topic,
        is_reel=args.reel,
        voice=args.voice,
        lang=args.lang,
        ai_image=args.ai_image,
    )
    sys.exit(exit_code)


if __name__ == "__main__":
    main()
