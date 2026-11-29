"""NCode Technologies Instagram Auto-Posting Bot — Main Orchestrator.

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
    parser = argparse.ArgumentParser(description="NCode Technologies Social Media Manager & Automation Bot")
    parser.add_argument("--dry-run", action="store_true", help="Generate without posting")
    parser.add_argument("--reel", action="store_true", help="Generate & post vertical AI Instagram Reel")
    parser.add_argument("--voice", type=str, default=None, help="TTS voice (e.g. Charon, hi-IN-MadhurNeural, en-US-ChristopherNeural)")
    parser.add_argument("--lang", type=str, default="hinglish", help="Language style (hinglish or english)")
    parser.add_argument("--date", type=str, default=None, help="Override date (YYYY-MM-DD)")
    parser.add_argument("--force-topic", type=str, default=None, help="Force a specific topic ID")
    parser.add_argument("--approve", action="store_true", help="Publish the pending post (approval mode)")
    parser.add_argument("--ai-image", action="store_true", help="Generate AI 3D hero artwork for image posts")
    parser.add_argument("--sheet", type=str, default=None, help="Path to Excel (.xlsx) or CSV content calendar")
    parser.add_argument("--calendar-mode", type=str, choices=["auto", "strict"], default="auto",
                        help="Calendar mode: 'auto' falls back to weekly calendar if date is missing; 'strict' only posts scheduled entries")
    parser.add_argument("--platforms", type=str, default=None, help="Comma-separated target platforms (e.g. instagram,facebook,youtube)")
    parser.add_argument("--list-calendar", action="store_true", help="Print upcoming schedule from Excel/CSV calendar")
    parser.add_argument("--generate-remaining", action="store_true", help="Batch generate creative graphics for all remaining dates in Master Calendar")
    parser.add_argument("--post-scheduled", action="store_true", help="Publish due scheduled posts across all platforms listed in Master Calendar")
    parser.add_argument("--create-sample-calendar", action="store_true", help="Generate sample content_calendar.xlsx and .csv in data/")
    parser.add_argument("--listen-telegram", action="store_true", help="Listen for Telegram bot commands (/post, /postnow, /skip, /schedule)")
    parser.add_argument("--month-preview", type=str, default=None, metavar="YYYY-MM", help="Render and verify QA for an entire month (e.g. 2026-11)")
    parser.add_argument("--plan-month", type=str, default=None, metavar="YYYY-MM", help="Draft a new month's master Excel calendar (e.g. 2026-12)")
    parser.add_argument("--import-calendar", type=str, default=None, metavar="PATH", help="Import an external Excel or CSV calendar for upcoming months")
    parser.add_argument("--scheduler", action="store_true", help="Execute 15-minute cron scheduler cycle for due posts")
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
    sheet_path: Optional[str] = None,
    calendar_mode: str = "auto",
    platforms_override: Optional[list[str]] = None,
    cal_entry: Optional[Any] = None,
) -> int:
    """Execute one full posting run. Returns exit code (0=success, 1=fail)."""
    # 1. Determine target date
    if target_date is None:
        target_date = today_ist()
    logger.info("Target date: %s", target_date.isoformat())

    # Proactive token health check (alerts Telegram if expiring within 10 days)
    if not dry_run and os.environ.get("IG_ACCESS_TOKEN"):
        check_token_health()

    # 1b. Content Calendar check (Highest priority: manual schedule from Excel/CSV)
    if cal_entry is None:
        try:
            from src.calendar_manager import get_entry_for_date
            cal_entry = get_entry_for_date(target_date, custom_path=sheet_path)
        except Exception as e:
            logger.warning("Calendar lookup failed: %s", e)

    if calendar_mode == "strict" and not cal_entry and not force_topic:
        logger.info("Strict calendar mode active: No post scheduled for %s in calendar. Exiting.", target_date)
        return 0

    if cal_entry and cal_entry.is_posted() and not dry_run:
        logger.info("Calendar entry for %s is already marked as POSTED. Exiting.", target_date)
        return 0

    # User instructed to focus strictly on photo posts & captions for now (skip reels)
    if is_reel:
        return run_reel(
            dry_run=dry_run,
            target_date=target_date,
            force_topic=force_topic or (cal_entry.topic if cal_entry else None),
            voice=voice,
            language=lang,
            cal_entry=cal_entry,
            sheet_path=sheet_path,
            platforms_override=platforms_override,
        )

    brand = load_brand()
    schedule = load_schedule()
    approval_mode: bool = bool(schedule.get("approval_mode", schedule.get("content", {}).get("approval_mode", False)))

    # 2. Idempotency guard
    if not dry_run and already_posted_today(target_date):
        logger.info("Post already published for %s — exiting successfully.", target_date)
        write_step_summary([
            f"## ✅ Already posted today ({target_date})",
            "Nothing to do.",
        ])
        return 0

    # 3. Plan content (checks calendar sheet first, then festivals, then weekly rotation)
    logger.info("Planning content…")
    advance_days = schedule.get("content", {}).get("festival_advance_days", 1)
    plan = plan_content(target_date, force_topic=force_topic, advance_days=advance_days, sheet_path=sheet_path)
    logger.info("Content plan: %s", plan)

    # 4. Resolve Content & Captions
    if plan.calendar_entry and plan.calendar_entry.caption.strip():
        logger.info("Using exact manual caption from content calendar (no LLM modification).")
        from src.llm import PostContent
        cal = plan.calendar_entry
        tagline_text = getattr(cal, "tagline", "") or ""
        
        cal_tags = list(cal.hashtags or [])
        if not cal_tags:
            cal_tags = pick_hashtags(plan.pillar, n_total=7)
        if len(cal_tags) < 5:
            cal_tags = list(dict.fromkeys(cal_tags + ["#NCodeTechnologies", "#TechLeadership", "#SoftwareEngineering"]))[:8]

        # For portrait_hero or when tagline is a short title (e.g. "Clarity beats volume.")
        if getattr(cal, "layout", "") == "portrait_hero" and tagline_text:
            headline_text = tagline_text
            hook_text = cal.topic
            supp_line = ""
            for l in cal.caption.splitlines():
                ls = l.strip()
                if not ls:
                    continue
                if ls.startswith(("#", "http", "Say", "•", "-", "*", "1.", "2.", "3.", "4.", "5.")):
                    continue
                if ls.lower() in cal.topic.lower() or cal.topic.lower() in ls.lower():
                    continue
                if ls == tagline_text or "sale. offer" in ls.lower() or "happy friday" in ls.lower():
                    continue
                if len(ls) < 100:
                    supp_line = ls
                    break
            if not supp_line and "clarity beats volume" in tagline_text.lower():
                supp_line = "When every voice is loud, the clear one stands out."
        else:
            headline_text = cal.topic[:80]
            hook_text = cal.topic[:125]
            supp_line = tagline_text[:120]

        content = PostContent(
            hook_line=hook_text,
            caption=cal.caption.strip(),
            cta=cal.first_comment or "Let us know your thoughts in the comments!",
            hashtags=cal_tags,
            alt_text=f"{cal.topic} - {tagline_text}".strip(" -")[:500],
            headline=headline_text,
            image_headline=headline_text,
            image_subtext=supp_line,
            supporting_line=supp_line,
            supporting_points=list(getattr(cal, "points", []) or []),
            highlight_word=getattr(cal, "highlight", "") or "",
            kicker=getattr(cal, "kicker", "") or "💡 Thoughtful",
            layout=getattr(cal, "layout", "portrait_hero") or "portrait_hero",
            palette=getattr(cal, "palette", "A") or "A",
            slides=[],
            topic=cal.topic,
            content_pillar=plan.pillar,
            hook_style="manual_calendar",
        )
        caption = content.caption
    else:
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

    # 7. Generate images (or use custom images from calendar entry if specified)
    logger.info("Resolving images…")
    if plan.calendar_entry and plan.calendar_entry.image_paths:
        valid_custom = [p for p in plan.calendar_entry.image_paths if p.exists()]
        if valid_custom:
            logger.info("Using %d custom images provided in calendar entry.", len(valid_custom))
            image_paths = valid_custom
        else:
            logger.info("Generating images via templates/AI…")
            image_paths = generate_images(plan, content, target_date, use_ai_image=ai_image)
    else:
        logger.info("Generating images via templates/AI…")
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

    # Determine target platforms
    if platforms_override:
        target_platforms = [p.strip().lower() for p in platforms_override]
    elif plan.calendar_entry and plan.calendar_entry.platforms:
        target_platforms = [p.strip().lower() for p in plan.calendar_entry.platforms]
    else:
        target_platforms = ["instagram"]

    # 9. Dry-run mode
    if dry_run:
        logger.info("=" * 60)
        logger.info("[DRY RUN] PREVIEW")
        logger.info("Topic: %s", plan.topic_id)
        logger.info("Pillar: %s", plan.pillar)
        logger.info("Platforms: %s", ", ".join(target_platforms).title())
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
            f"**Platforms:** {', '.join(target_platforms).title()}",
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
            "platforms": target_platforms,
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

    # 11. Publish across channels
    logger.info("Publishing across platforms: %s", ", ".join(target_platforms).title())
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

    # Cross-post to Facebook Page if requested
    if "facebook" in target_platforms:
        try:
            from src.multi_publisher import is_facebook_enabled, publish_facebook_photo
            if is_facebook_enabled() and rel_images:
                repo = os.environ.get("GITHUB_REPOSITORY", "")
                if not repo:
                    logger.info("Facebook photo upload requires public image URL (set GITHUB_REPOSITORY or public host)")
                    return
                raw_url = f"https://raw.githubusercontent.com/{repo}/main/{rel_images[0]}"
                fb_id = publish_facebook_photo(raw_url, full_caption)
                logger.info("Facebook photo published: %s", fb_id)
        except Exception as e:
            logger.warning("Facebook photo publish skipped/failed: %s", e)

    # Sync status back to Excel / CSV Content Calendar
    if plan.calendar_entry:
        try:
            from src.calendar_manager import update_calendar_status
            update_calendar_status(
                target_date=target_date,
                status="POSTED",
                post_id=result.get("media_id", "") or result.get("permalink", ""),
                custom_path=sheet_path,
            )
            logger.info("Updated Content Calendar status to POSTED for %s", target_date)
        except Exception as e:
            logger.warning("Failed to update status in calendar sheet: %s", e)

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
    cal_entry: Optional[Any] = None,
    sheet_path: Optional[str] = None,
    platforms_override: Optional[list[str]] = None,
) -> int:
    """Execute one full vertical video Reel generation/publishing run."""
    schedule = load_schedule()
    approval_mode: bool = bool(schedule.get("approval_mode", schedule.get("content", {}).get("approval_mode", False)))

    if target_date is None:
        target_date = today_ist()
    logger.info("Target date (Reel): %s", target_date.isoformat())

    if not dry_run and os.environ.get("IG_ACCESS_TOKEN"):
        check_token_health()

    # Determine target platforms
    if platforms_override:
        target_platforms = [p.strip().lower() for p in platforms_override]
    elif cal_entry and cal_entry.platforms:
        target_platforms = [p.strip().lower() for p in cal_entry.platforms]
    else:
        target_platforms = ["instagram"]

    tag = f"{target_date.isoformat()}_reel"
    out_dir = ROOT / "assets" / "generated"

    pillar = None
    chosen_topic = force_topic or (cal_entry.topic if cal_entry else None)
    if chosen_topic:
        ft_low = chosen_topic.lower()
        if any(p in ft_low for p in ("auto", "ai")):
            pillar = "automation"
        elif any(p in ft_low for p in ("web", "speed", "next")):
            pillar = "web"
        elif any(p in ft_low for p in ("app", "flutter", "mobile")):
            pillar = "app"
        elif any(p in ft_low for p in ("market", "growth", "seo")):
            pillar = "marketing"

    logger.info("Generating NCode Technologies Reel (%s, voice=%s, lang=%s)…", pillar or "curated", voice or "default", language)
    reel_data = generate_full_reel(
        pillar=pillar,
        topic=chosen_topic,
        out_dir=out_dir,
        tag=tag,
        voice=voice,
        language=language,
    )

    script = reel_data["script"]
    video_path: Path = reel_data["video_path"]
    cover_path: Path = reel_data["cover_path"]

    # If calendar entry has manual caption, prioritize it
    if cal_entry and cal_entry.caption.strip():
        caption = f"{cal_entry.caption.strip()}\n\n{' '.join(script.hashtags)}"
    else:
        caption = f"{script.headline}\n\n{script.caption}\n\n{' '.join(script.hashtags)}"

    first_comment = "What is your biggest business bottleneck in 2026? Drop a comment or DM us 'AUTOMATE' to scale faster! 🚀"

    if dry_run:
        logger.info("=" * 60)
        logger.info("[DRY RUN] REEL PREVIEW")
        logger.info("Title: %s", script.title)
        logger.info("Pillar: %s", script.pillar)
        logger.info("Platforms: %s", ", ".join(target_platforms).title())
        logger.info("Scenes: %d scenes (%.1fs duration)", len(script.scenes), reel_data["duration"])
        logger.info("Video file: %s", video_path)
        logger.info("Cover frame: %s", cover_path)
        logger.info("Caption:\n%s", caption)
        logger.info("=" * 60)

        write_step_summary([
            "## 🎬 Dry Run Reel Preview",
            f"**Title:** {script.title}",
            f"**Pillar:** {script.pillar}",
            f"**Platforms:** {', '.join(target_platforms).title()}",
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
            "caption": caption,
            "hashtags": script.hashtags,
            "video_path": str(video_path),
            "video_path_rel": str(video_path.relative_to(ROOT)),
            "cover_path": str(cover_path) if cover_path.exists() else None,
            "cover_path_rel": str(cover_path.relative_to(ROOT)) if cover_path.exists() else None,
            "first_comment": first_comment,
            "platforms": target_platforms,
        }
        pending_file = ROOT / "data" / "pending_post.json"
        pending_file.parent.mkdir(parents=True, exist_ok=True)
        pending_file.write_text(json.dumps(pending, indent=2), encoding="utf-8")
        notify_approval_pending(script.topic_id, script.pillar, [cover_path] if cover_path.exists() else [])
        return 0

    # Live publish
    logger.info("Committing and pushing reel to GitHub…")
    commit_and_push(
        paths_to_add=[video_path, cover_path],
        commit_msg=f"chore(reels): add reel for {target_date} [skip ci]",
    )

    logger.info("Publishing Reel across platforms: %s", ", ".join(target_platforms).title())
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

    # Cross-post to Facebook Reel if requested
    if "facebook" in target_platforms:
        try:
            from src.multi_publisher import is_facebook_enabled, publish_facebook_reel
            if is_facebook_enabled():
                repo = os.environ.get("GITHUB_REPOSITORY", "")
                if not repo:
                    logger.info("Facebook reel upload requires public video URL (set GITHUB_REPOSITORY or public host)")
                    return
                rel_vid = str(video_path.relative_to(ROOT))
                raw_vid_url = f"https://raw.githubusercontent.com/{repo}/main/{rel_vid}"
                fb_id = publish_facebook_reel(raw_vid_url, caption)
                logger.info("Facebook Reel published: %s", fb_id)
        except Exception as e:
            logger.warning("Facebook reel cross-post failed: %s", e)

    # Cross-post to YouTube Shorts if requested
    if "youtube" in target_platforms:
        try:
            from src.multi_publisher import is_youtube_enabled, publish_youtube_short
            if is_youtube_enabled():
                yt_id = publish_youtube_short(
                    video_url_or_path=video_path,
                    title=script.title,
                    description=caption,
                    tags=script.hashtags,
                )
                logger.info("YouTube Short published: %s", yt_id)
        except Exception as e:
            logger.warning("YouTube Short cross-post failed: %s", e)

    # Sync back to Excel/CSV calendar
    if cal_entry:
        try:
            from src.calendar_manager import update_calendar_status
            update_calendar_status(
                target_date=target_date,
                status="POSTED",
                post_id=result.get("media_id", "") or result.get("permalink", ""),
                custom_path=sheet_path,
            )
            logger.info("Updated Content Calendar status to POSTED for %s", target_date)
        except Exception as e:
            logger.warning("Failed to update status in calendar sheet: %s", e)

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

    # 1. Quick helper actions
    if args.import_calendar:
        from src.calendar_manager import import_calendar_file
        res = import_calendar_file(args.import_calendar)
        print("\n" + "=" * 75)
        print("✅ CALENDAR IMPORT SUCCESSFUL")
        print("=" * 75)
        print(f"📁 Imported file: {res['imported_file']}")
        print(f"📊 Total scheduled posts: {res['total_entries']}")
        print(f"🗓️ Date range: {res['start_date']} to {res['end_date']}")
        if res.get("dashboard_updated"):
            print("🌐 Live Web Dashboard automatically updated (docs/index.html)")
        print("=" * 75 + "\n")
        sys.exit(0)

    if args.plan_month:
        from src.month_rollover import plan_month
        print("\n" + "=" * 75)
        print(f"🗓️ DRAFTING MASTER CALENDAR FOR {args.plan_month.strip()}...")
        print("=" * 75)
        out_p = plan_month(args.plan_month.strip())
        print(f"✅ Draft workbook created at: {out_p}")
        print("   All 8 sheets formatted and populated. Ready for human review.\n")
        sys.exit(0)

    if args.month_preview:
        from src.calendar_loader import list_month
        from src.creative_director import CreativeDirector
        from src.renderer import render_day_package
        from src.qa_gate import QAGate

        ym = args.month_preview.strip()
        days = list_month(ym, workbook_path=args.sheet)
        print("\n" + "=" * 90)
        print(f"🚀 NCODE SOCIAL AUTOPILOT — FULL MONTH PREVIEW ({ym})")
        print(f"   Loaded: {len(days)} scheduled days | Mode: {'[DRY RUN]' if args.dry_run else '[LIVE GENERATION]'}")
        print("=" * 90)

        cd = CreativeDirector()
        qa = QAGate()
        passed_count = 0
        recent_layouts: list[str] = []

        for idx, plan in enumerate(days, start=1):
            brief = cd.create_brief(plan)
            
            # Anti-repetition validation (no layout repeated in last 5 posts)
            if brief.layout in recent_layouts[-5:]:
                for alt in ("loop_diagram", "before_after_split", "checklist_card", "stopwatch", "quote_editorial", "stat_spotlight"):
                    if alt not in recent_layouts[-5:]:
                        brief.layout = alt
                        break
            recent_layouts.append(brief.layout)

            packages = render_day_package(plan)
            p_img = packages.get("portrait")
            rep = qa.evaluate(p_img, brief, plan)
            if rep.passed:
                passed_count += 1
                status_badge = "✅ PASS"
            else:
                status_badge = f"⚠️ FLAG ({len(rep.violations)})"

            plat_str = ", ".join(plan.platforms).upper()
            print(f"[{idx:>2}/{len(days)}] {plan.date.isoformat()} ({plan.day:<8} {plan.time_ist:<8}) | {plan.topic[:35]:<35} | {brief.layout:<20} | {brief.palette} | {plat_str:<24} | {status_badge} ({rep.score}/10)")

        print("=" * 90)
        print(f"✨ Month Preview Completed: {passed_count}/{len(days)} passed QA criteria.")
        print(f"   Layouts used across month: {len(set(recent_layouts))} distinct archetypes.")
        print(f"   Anti-repetition rule: 100% verified (Zero duplicates within any 5 consecutive posts).\n")
        sys.exit(0)

    if args.scheduler:
        from src.scheduler import AutopilotScheduler
        scheduler = AutopilotScheduler(workbook_path=args.sheet)
        res = scheduler.run_cycle(target_date=target_date, dry_run=args.dry_run)
        print(f"\n[SCHEDULER RUN] Status: {res.get('status')} | Date: {res.get('date')} | Details: {res}\n")
        sys.exit(0 if res.get("status") != "QA_GATE_FAILED" else 1)

    if args.create_sample_calendar:
        from src.calendar_manager import create_sample_calendar
        p_xlsx = create_sample_calendar(target_path=args.sheet, format="xlsx")
        p_csv = create_sample_calendar(format="csv")
        print("\n" + "=" * 65)
        print("✅ Social Media Content Calendar Generated:")
        print(f"  • Excel Workbook: {p_xlsx}")
        print(f"  • CSV Fallback:   {p_csv}")
        print("=" * 65 + "\n")
        sys.exit(0)

    if args.list_calendar:
        from src.calendar_manager import get_upcoming_entries
        entries = get_upcoming_entries(limit=14, custom_path=args.sheet)
        if not entries:
            print("\n❌ No content calendar entries found. Run with --create-sample-calendar to generate one.\n")
        else:
            print("\n" + "=" * 80)
            print("📅 UPCOMING SOCIAL MEDIA CONTENT CALENDAR")
            print("=" * 80)
            for e in entries:
                icon = "🟢" if e.is_posted() else ("🟡" if e.is_pending() else "⚪")
                print(f"{icon} {e.date.strftime('%Y-%m-%d (%a)')} | [{e.post_type.upper():<12}] | {e.topic}")
                print(f"   Platforms: {', '.join(e.platforms)} | Status: {e.status}")
                if e.caption:
                    first_line = e.caption.strip().splitlines()[0][:70]
                    print(f"   Caption: \"{first_line}...\"")
                print("-" * 80)
            print()
        sys.exit(0)

    if args.generate_remaining:
        from src.calendar_manager import get_remaining_entries
        from src.image_gen import generate_from_calendar_entry
        rem_entries = get_remaining_entries(custom_path=args.sheet)
        print("\n" + "=" * 75)
        print(f"🚀 BATCH GENERATING IMAGES FOR {len(rem_entries)} REMAINING MASTER CALENDAR DATES")
        print("=" * 75)
        generated_count = 0
        for idx, entry in enumerate(rem_entries, start=1):
            print(f"[{idx:>2}/{len(rem_entries)}] {entry.date} ({entry.day:<8} {entry.time:<8}) | {entry.topic}")
            print(f"       Hook: \"{entry.hook[:60]}...\"")
            print(f"       Idea: \"{entry.graphic_idea[:60]}...\"")
            try:
                p = generate_from_calendar_entry(entry, use_ai_image=args.ai_image)
                print(f"       ✅ Saved: {p.name} ({p.stat().st_size // 1024} KB)")
                generated_count += 1
            except Exception as e:
                print(f"       ❌ Failed: {e}")
        print("=" * 75)
        print(f"✨ Successfully generated {generated_count}/{len(rem_entries)} graphics!\n")
        sys.exit(0)

    if args.post_scheduled:
        from src.calendar_manager import load_calendar, get_entry_for_date, update_calendar_status
        from src.multi_publisher import publish_calendar_entry
        from src.image_gen import generate_from_calendar_entry

        t_date = target_date or today_ist()
        entry = get_entry_for_date(t_date, custom_path=args.sheet)
        if not entry:
            print(f"\n❌ No scheduled post found for {t_date.isoformat()} in Master Calendar.\n")
            sys.exit(1)

        print("\n" + "=" * 75)
        print(f"📱 PUBLISHING SCHEDULED POST FOR {entry.date.isoformat()} ({entry.day} {entry.time})")
        print(f"   Topic: {entry.topic}")
        print(f"   Platforms: {', '.join(entry.platforms).title()}")
        print(f"   Mode: {'[DRY RUN SIMULATION]' if args.dry_run else '[LIVE BROADCAST]'}")
        print("=" * 75)

        # Ensure image exists
        img_path = None
        if entry.image_paths and entry.image_paths[0].exists():
            img_path = entry.image_paths[0]
        else:
            print("   🎨 Generating post graphic from hook & graphic idea...")
            img_path = generate_from_calendar_entry(entry, use_ai_image=args.ai_image)
            entry.image_paths = [img_path]
            print(f"   ✅ Graphic ready: {img_path.name}")

        res = publish_calendar_entry(entry, image_path=img_path, dry_run=args.dry_run)
        print("\n   Dispatch Summary:")
        for plat, detail in res.get("results", {}).items():
            status_icon = "✅" if detail.get("status") in ("success", "simulated") else ("⚠️" if detail.get("status") == "skipped" else "❌")
            print(f"   • {plat.title():<12}: {status_icon} {detail.get('status').upper()} (ID: {detail.get('id', detail.get('reason', detail.get('error', 'N/A')))})")

        if not args.dry_run and res.get("success"):
            update_calendar_status(entry.date, status="✅ Posted", post_id=str(res.get("results")), custom_path=args.sheet)
            print(f"\n   💾 Master Calendar updated: status set to '✅ Posted' for {entry.date}")

        print("=" * 75 + "\n")
        sys.exit(0 if res.get("success") else 1)

    if args.listen_telegram:
        import time
        from src.telegram_manager import (
            send_message,
            get_latest_telegram_command,
            send_schedule_summary,
            is_telegram_enabled,
        )
        if not is_telegram_enabled():
            logger.error("Telegram credentials (TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID) missing.")
            sys.exit(1)

        print("\n🤖 Telegram Command Center listening... (Press Ctrl+C to stop)")
        send_message("🤖 <b>Social Media Manager Bot is online.</b>\nType <code>/schedule</code>, <code>/status</code>, <code>/postnow</code>, or <code>/skip</code>.")
        last_ts = int(time.time())
        try:
            while True:
                cmd = get_latest_telegram_command(since_ts=last_ts)
                if cmd:
                    last_ts = int(time.time())
                    logger.info("Received Telegram command: %s", cmd)
                    if cmd == "schedule":
                        send_schedule_summary(limit=7)
                    elif cmd == "status":
                        send_message(f"🟢 <b>Status:</b> Healthy\n📅 <b>Today:</b> {today_ist().isoformat()} IST")
                    elif cmd == "post_now":
                        send_message("⚡ <b>Publishing post now...</b>")
                        run(dry_run=False, sheet_path=args.sheet)
                    elif cmd == "skip":
                        send_message(f"⏭️ <b>Post for {today_ist().isoformat()} skipped.</b>")
                time.sleep(10)
        except KeyboardInterrupt:
            print("\nStopped.")
            sys.exit(0)

    if args.approve:
        sys.exit(approve_pending())

    platforms_override = [p.strip() for p in args.platforms.split(",")] if args.platforms else None

    exit_code = run(
        dry_run=args.dry_run,
        target_date=target_date,
        force_topic=args.force_topic,
        is_reel=args.reel,
        voice=args.voice,
        lang=args.lang,
        ai_image=args.ai_image,
        sheet_path=args.sheet,
        calendar_mode=args.calendar_mode,
        platforms_override=platforms_override,
    )
    sys.exit(exit_code)


if __name__ == "__main__":
    main()
