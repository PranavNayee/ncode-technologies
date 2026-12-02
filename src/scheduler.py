"""Autonomous 15-Minute Scheduler and Non-Destructive Excel Sync for NCode Social Autopilot.

Features:
- Per-row scheduled time evaluation in Asia/Kolkata (IST).
- Dual-tier idempotency check: data/posted_log.json + Master Calendar Status.
- Non-destructive atomic Excel write-back using openpyxl (preserves cell styles and all sheets).
- Human-in-the-loop gate: posts with ✏️ or 📅 in Needs your input require Telegram approval.
- Dry-run and test clock simulation support.
"""
from __future__ import annotations

import json
import logging
import os
import re
import shutil
import tempfile
from datetime import date, datetime, time, timezone
from pathlib import Path
from typing import Any, Optional, Union
from zoneinfo import ZoneInfo

from src.calendar_loader import CalendarLoader, DayPlan, parse_multiline_date
from src.multi_publisher import publish_day_plan
from src.qa_gate import QAGate
from src.renderer import render_day_package
from src.approval_engine import get_approval_state, is_eligible_to_post, record_auto_posted

logger = logging.getLogger(__name__)

ROOT = Path(__file__).resolve().parent.parent
IST = ZoneInfo("Asia/Kolkata")
POSTED_LOG_PATH = ROOT / "data" / "posted_log.json"


def get_current_ist_datetime(mock_now: Optional[datetime] = None) -> datetime:
    """Return the current datetime in Asia/Kolkata timezone."""
    if mock_now:
        if mock_now.tzinfo is None:
            return mock_now.replace(tzinfo=IST)
        return mock_now.astimezone(IST)
    return datetime.now(IST)


def parse_time_ist(time_str: str) -> time:
    """Parse string like '9:00 AM', '10:30 AM', '12:00 PM' to time object."""
    clean = str(time_str or "").strip().upper()
    for fmt in ("%I:%M %p", "%I:%M%p", "%H:%M"):
        try:
            return datetime.strptime(clean, fmt).time()
        except ValueError:
            pass
    return time(9, 0)


def load_posted_log() -> list[dict[str, Any]]:
    if not POSTED_LOG_PATH.exists():
        return []
    try:
        return json.loads(POSTED_LOG_PATH.read_text(encoding="utf-8"))
    except Exception:
        return []


def is_already_posted(date_str: str, platform: str) -> bool:
    """Check if a date+platform has already been published in posted_log.json."""
    logs = load_posted_log()
    key = f"{date_str}:{platform.lower()}"
    p_low = platform.lower()

    for item in logs:
        # Schema 1: scheduler-style {"idempotency_key": "2026-11-29:instagram", "status": "POSTED"}
        if item.get("idempotency_key") == key and item.get("status") in ("POSTED", "SUCCESS", "success"):
            return True

        # Schema 2: storage-style {"date": "2026-11-29", "platforms": {"instagram": {"status": "success"}}}
        if item.get("date") == date_str:
            plat_data = item.get("platforms", {})
            if isinstance(plat_data, dict):
                p_info = plat_data.get(p_low, {})
                if isinstance(p_info, dict) and p_info.get("status") in ("success", "POSTED", "SUCCESS"):
                    return True
                elif isinstance(p_info, str) and p_info.lower() in ("success", "posted"):
                    return True
            elif isinstance(plat_data, list):
                if p_low in [str(p).lower() for p in plat_data]:
                    return True

    return False


def record_posted(date_str: str, platform: str, post_id: str, layout: str = ""):
    """Record successful publication in posted_log.json, respecting both schemas."""
    logs = load_posted_log()
    key = f"{date_str}:{platform.lower()}"
    now_iso = datetime.now(IST).isoformat()

    matched = False
    for item in logs:
        if item.get("idempotency_key") == key:
            item["status"] = "POSTED"
            item["post_id"] = post_id
            item["timestamp_ist"] = now_iso
            matched = True
            break
        elif item.get("date") == date_str and isinstance(item.get("platforms"), dict):
            item["platforms"][platform.lower()] = {
                "status": "success",
                "post_id": post_id,
                "posted_at": now_iso,
            }
            matched = True
            break

    if not matched:
        logs.append({
            "idempotency_key": key,
            "date": date_str,
            "platform": platform.lower(),
            "post_id": post_id,
            "layout": layout,
            "timestamp_ist": now_iso,
            "status": "POSTED",
        })

    POSTED_LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    POSTED_LOG_PATH.write_text(json.dumps(logs, indent=2), encoding="utf-8")


def update_master_excel_status(
    workbook_path: Path,
    target_date: date,
    new_status: str = "✅ Posted",
    published_timestamp: Optional[str] = None
) -> bool:
    """Non-destructively update the Status cell in Master Calendar sheet.
    
    Uses atomic file replacement to guarantee file integrity.
    """
    try:
        import openpyxl  # type: ignore
    except ImportError:
        logger.error("openpyxl required for Excel status update.")
        return False

    if not workbook_path.exists():
        return False

    ts = published_timestamp or datetime.now(IST).strftime("%d %b %Y %I:%M %p IST")
    full_status_text = f"{new_status} ({ts})"

    # Atomic update via temporary file
    temp_fd, temp_file = tempfile.mkstemp(suffix=".xlsx", prefix="cal_update_")
    os.close(temp_fd)

    try:
        wb = openpyxl.load_workbook(workbook_path)
        ws_m = None
        for s in wb.sheetnames:
            if "master" in s.lower() or "calendar" in s.lower():
                ws_m = wb[s]
                break
        if not ws_m:
            ws_m = wb.active

        # Scan rows to find target date
        status_updated = False
        for r in range(2, ws_m.max_row + 1):
            date_val = ws_m.cell(r, 2).value  # Column B = Date
            if not date_val:
                continue
            d_str = str(date_val).splitlines()[0]
            parsed_d = parse_multiline_date(date_val)
            # Match date cleanly (handles datetime cells, '01 Dec 2026', '1 Dec 2026', '2026-12-01')
            if (
                parsed_d == target_date
                or target_date.strftime("%d %b %Y").lower() in d_str.lower()
                or target_date.strftime("%Y-%m-%d") in d_str
            ):
                # Column J is Status (col index 10)
                ws_m.cell(r, 10).value = full_status_text
                status_updated = True
                logger.info("Updated Status in Excel row %d to '%s'", r, full_status_text)
                break

        if status_updated:
            wb.save(temp_file)
            shutil.move(temp_file, workbook_path)
            # Sync to known replica paths
            for copy_p in (ROOT / "data" / workbook_path.name, ROOT / workbook_path.name):
                if copy_p.resolve() != workbook_path.resolve():
                    try:
                        shutil.copyfile(workbook_path, copy_p)
                    except Exception:
                        pass
            return True
    except Exception as e:
        logger.error("Atomic Excel write-back failed: %s", e)
        if os.path.exists(temp_file):
            os.remove(temp_file)
    return False


class AutopilotScheduler:
    """15-minute cron runner that evaluates due posts, runs QA, and dispatches."""

    def __init__(self, workbook_path: Optional[Path] = None):
        self.loader = CalendarLoader(workbook_path)
        self.qa = QAGate()

    def run_cycle(
        self,
        target_date: Optional[date] = None,
        mock_now: Optional[datetime] = None,
        dry_run: bool = True,
    ) -> dict[str, Any]:
        """Run a single 15-minute scheduling evaluation cycle."""
        now_ist = get_current_ist_datetime(mock_now)
        today = target_date or now_ist.date()

        plan = self.loader.get_day_plan(today)
        if not plan:
            return {"status": "NO_POST_SCHEDULED", "date": today.isoformat()}

        # Skip checks (unless target_date was explicitly passed for inspection/override)
        if target_date is None and any(w in plan.status.lower() for w in ("past", "⏮️", "hold", "⏸")):
            return {"status": "SKIPPED", "reason": f"Status is {plan.status}", "date": today.isoformat()}

        # Check due time
        slot_time = parse_time_ist(plan.time_ist)
        is_due = (now_ist.time() >= slot_time) or (target_date is not None)

        if not is_due:
            return {
                "status": "WAITING_FOR_SLOT",
                "date": today.isoformat(),
                "slot_time_ist": plan.time_ist,
                "now_ist": now_ist.strftime("%I:%M %p"),
            }

        # Human-in-the-loop Gate:
        # Legacy manual-input rows (e.g. missing drafted copy) block until Telegram/manual override.
        # Drafted calendar rows ("Review drafted copy" / "Draft (Awaiting Approval)") follow the
        # 3-State Approval Engine (Approve -> post, Decline -> regenerate, Unreviewed -> auto-post at slot).
        needs_low = str(plan.needs_input or "").lower()
        status_low = str(plan.status or "").lower()
        is_auto_draft_row = ("review drafted copy" in needs_low) or ("awaiting approval" in status_low)

        if plan.requires_approval and not is_auto_draft_row and not os.environ.get("FORCE_PUBLISH"):
            if "approved" not in status_low:
                logger.info("Post for %s requires manual input ('%s'). Halting auto-dispatch.", today, plan.needs_input)
                packages = render_day_package(plan)
                return {
                    "status": "NEEDS_APPROVAL",
                    "reason": plan.needs_input,
                    "date": today.isoformat(),
                    "packages": {k: str(v) for k, v in packages.items()},
                }

        # ── 3-State Approval Engine Gate ───────────────────────────────
        #   APPROVED -> eligible to post across all platforms
        #   PENDING before slot -> hold (awaiting user review)
        #   PENDING at/after slot -> auto-post fallback (eligible)
        #   DECLINED -> regenerate triggered, hold until approved
        approval_state = get_approval_state(today.isoformat())
        if "approved" in status_low and approval_state.get("status") == "PENDING":
            # Respect explicit Excel ✅ APPROVED override when approval_status.json has not recorded decline
            eligible, reason = True, f"APPROVED_IN_CALENDAR: {today.isoformat()} marked approved in workbook."
        else:
            eligible, reason = is_eligible_to_post(
                today.isoformat(),
                mock_now=mock_now,
                slot_time_ist=slot_time,
            )

        if not eligible:
            logger.info("Approval engine hold: %s", reason)
            return {
                "status": "HELD_BY_APPROVAL",
                "date": today.isoformat(),
                "reason": reason,
            }
        logger.info("Approval engine: %s", reason)

        # Apply regenerated draft if user previously declined and regenerated
        regen_draft = approval_state.get("draft")
        if isinstance(regen_draft, dict) and approval_state.get("regenerated_count", 0) > 0:
            if regen_draft.get("topic"):
                plan.topic = regen_draft["topic"]
            if regen_draft.get("hook"):
                plan.hook = regen_draft["hook"]
            if regen_draft.get("graphic_idea"):
                plan.graphic_idea = regen_draft["graphic_idea"]
            if isinstance(regen_draft.get("platform_captions"), dict):
                plan.captions.update(regen_draft["platform_captions"])
            if regen_draft.get("platform_captions", {}).get("x"):
                plan.tweet = regen_draft["platform_captions"]["x"]

        # Check platforms that have not been posted yet
        due_platforms = [p for p in plan.platforms if not is_already_posted(today.isoformat(), p)]
        if not due_platforms:
            return {"status": "ALREADY_POSTED", "date": today.isoformat()}

        # Render assets
        packages = render_day_package(plan)
        if isinstance(regen_draft, dict) and approval_state.get("regenerated_count", 0) > 0:
            regen_img = regen_draft.get("image_path")
            if regen_img and (ROOT / regen_img).exists():
                packages["portrait"] = ROOT / regen_img

        # Run QA Gate on portrait
        p_img = packages.get("portrait")
        if p_img:
            from src.creative_director import CreativeDirector
            brief = CreativeDirector().create_brief(plan)
            qa_rep = self.qa.evaluate(p_img, brief, plan)
            if not qa_rep.passed and not dry_run:
                logger.error("QA Gate failed for %s. Halting publish. Violations: %s", today, qa_rep.violations)
                return {
                    "status": "QA_GATE_FAILED",
                    "date": today.isoformat(),
                    "violations": qa_rep.violations,
                    "qa_report": qa_rep.to_dict(),
                }

        # Publish
        publish_enabled = os.environ.get("PUBLISH_ENABLED", "false").lower() == "true"
        effective_dry_run = dry_run or not publish_enabled

        # Ensure portrait image is pushed to GitHub before IG Graph API fetches raw.githubusercontent.com URL
        if not effective_dry_run and p_img and Path(p_img).exists():
            try:
                from src.utils import commit_and_push
                rel_p = str(Path(p_img).resolve().relative_to(ROOT.resolve()))
                commit_and_push([rel_p], f"bot: scheduler media {today.isoformat()} [skip ci]")
            except Exception as push_exc:
                logger.warning("Pre-publish image commit skipped/failed: %s", push_exc)

        pub_res = publish_day_plan(plan, packages, dry_run=effective_dry_run)

        # Record idempotency and update Excel on live success
        if not effective_dry_run and pub_res.get("success"):
            plat_results = pub_res.get("results", {})
            for plat in due_platforms:
                p_detail = plat_results.get(plat, {}) if isinstance(plat_results, dict) else {}
                pid = str(p_detail.get("post_id") or p_detail.get("media_id") or f"pub_{plat}")
                record_posted(today.isoformat(), plat, post_id=pid)
            target_wb = Path(plan.raw_data["_workbook_path"]) if plan.raw_data.get("_workbook_path") else self.loader.workbook_path
            update_master_excel_status(target_wb, today, "✅ Posted")
            # Mark approval engine as auto-posted (for fallback / approved paths)
            record_auto_posted(today.isoformat())

        return {
            "status": "DISPATCH_COMPLETE" if not effective_dry_run else "DRY_RUN_COMPLETE",
            "date": today.isoformat(),
            "platforms": due_platforms or plan.platforms,
            "results": pub_res,
        }
