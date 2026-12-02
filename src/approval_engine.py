"""Approval & Regeneration Engine for NCode Technologies Social Command Center.

Enforces human-in-the-loop content review:
1. Approve Post:
   User approves -> post publishes across ALL platforms (Instagram, Facebook, LinkedIn, X)
   at the scheduled slot time (or immediately if post-now is triggered).
2. Decline Post:
   User declines -> agent immediately regenerates the post (fresh angle, hook, graphic idea,
   creative archetype, and multi-platform captions) and re-queues it as PENDING for review.
3. Fallback Auto-Post (Neither Approved nor Declined):
   If user neither approves nor declines before the scheduled slot time, the engine
   automatically dispatches the currently available draft so the publishing schedule
   is never missed.
"""
from __future__ import annotations

import json
import logging
import os
import shutil
from datetime import date, datetime, time
from pathlib import Path
from typing import Any, Optional, Tuple
from zoneinfo import ZoneInfo

from src.utils import ROOT, today_ist

logger = logging.getLogger(__name__)

APPROVAL_STATE_PATH = ROOT / "data" / "approval_status.json"
IST = ZoneInfo("Asia/Kolkata")


def _now_ist_str() -> str:
    return datetime.now(IST).isoformat()


def load_raw_approval_data() -> dict[str, Any]:
    """Load or initialize the approval status JSON document."""
    default_data: dict[str, Any] = {
        "posts": {},
        "approved": [],
        "declined": [],
        "pending_approvals": [],
        "auto_posted": [],
        "last_updated": _now_ist_str(),
    }
    if not APPROVAL_STATE_PATH.exists():
        APPROVAL_STATE_PATH.parent.mkdir(parents=True, exist_ok=True)
        APPROVAL_STATE_PATH.write_text(json.dumps(default_data, indent=2), encoding="utf-8")
        return default_data

    try:
        data = json.loads(APPROVAL_STATE_PATH.read_text(encoding="utf-8"))
        if "posts" not in data:
            data["posts"] = {}
        if "approved" not in data:
            data["approved"] = []
        if "declined" not in data:
            data["declined"] = []
        if "pending_approvals" not in data:
            data["pending_approvals"] = []
        if "auto_posted" not in data:
            data["auto_posted"] = []
        return data
    except Exception as exc:
        logger.warning("Error reading approval_status.json: %s. Reinitializing.", exc)
        return default_data


def save_raw_approval_data(data: dict[str, Any]) -> None:
    """Save approval state atomically."""
    data["last_updated"] = _now_ist_str()
    APPROVAL_STATE_PATH.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = APPROVAL_STATE_PATH.with_suffix(".tmp")
    tmp_path.write_text(json.dumps(data, indent=2), encoding="utf-8")
    tmp_path.replace(APPROVAL_STATE_PATH)


def get_approval_state(date_str: str, create_if_missing: bool = False) -> dict[str, Any]:
    """Get the current approval record for a specific date.

    When create_if_missing is False (default), returns an in-memory PENDING template
    without mutating approval_status.json on disk.
    """
    data = load_raw_approval_data()
    post_record = data["posts"].get(date_str)

    if not post_record:
        # Build default pending state
        now_str = _now_ist_str()
        post_record = {
            "date": date_str,
            "status": "PENDING",  # "PENDING" | "APPROVED" | "DECLINED"
            "approved_at": None,
            "approved_by": None,
            "declined_at": None,
            "declined_reason": None,
            "regenerated_count": 0,
            "version": 1,
            "last_updated": now_str,
            "history": [
                {
                    "action": "INIT_PENDING",
                    "timestamp": now_str,
                    "note": "Draft scheduled awaiting human review or slot auto-post fallback",
                }
            ],
        }
        if create_if_missing:
            data["posts"][date_str] = post_record
            if date_str not in data["pending_approvals"]:
                data["pending_approvals"].append(date_str)
            save_raw_approval_data(data)

    return post_record


def approve_post(date_str: str, approved_by: str = "User") -> dict[str, Any]:
    """Explicitly mark a post as APPROVED.

    Will post to all platforms at the scheduled slot time or immediately when triggered.
    """
    data = load_raw_approval_data()
    post_record = data["posts"].get(date_str) or {
        "date": date_str,
        "regenerated_count": 0,
        "version": 1,
        "history": [],
    }

    now_str = _now_ist_str()
    post_record["status"] = "APPROVED"
    post_record["approved_at"] = now_str
    post_record["approved_by"] = approved_by
    post_record["last_updated"] = now_str
    post_record["history"].append({
        "action": "APPROVED",
        "timestamp": now_str,
        "approved_by": approved_by,
        "note": "User approved post for multi-platform broadcasting",
    })

    data["posts"][date_str] = post_record
    if date_str not in data["approved"]:
        data["approved"].append(date_str)
    if date_str in data["pending_approvals"]:
        data["pending_approvals"].remove(date_str)
    if date_str in data["declined"]:
        data["declined"].remove(date_str)

    save_raw_approval_data(data)
    logger.info("Post for %s APPROVED by %s", date_str, approved_by)

    # Sync calendar Excel / CSV status if possible
    _sync_calendar_status(date_str, "APPROVED")
    return post_record


def decline_post(
    date_str: str,
    reason: str = "User requested creative regeneration",
    auto_regenerate: bool = True,
) -> dict[str, Any]:
    """Decline upcoming post and trigger creative regeneration."""
    data = load_raw_approval_data()
    post_record = data["posts"].get(date_str) or {
        "date": date_str,
        "regenerated_count": 0,
        "version": 1,
        "history": [],
    }

    now_str = _now_ist_str()
    post_record["status"] = "DECLINED"
    post_record["declined_at"] = now_str
    post_record["declined_reason"] = reason
    post_record["last_updated"] = now_str
    post_record["history"].append({
        "action": "DECLINED",
        "timestamp": now_str,
        "reason": reason,
        "note": "User declined post. Initiating creative regeneration.",
    })

    data["posts"][date_str] = post_record
    if date_str not in data["declined"]:
        data["declined"].append(date_str)
    if date_str in data["approved"]:
        data["approved"].remove(date_str)
    if date_str in data["pending_approvals"]:
        data["pending_approvals"].remove(date_str)

    save_raw_approval_data(data)
    logger.info("Post for %s DECLINED. Reason: %s", date_str, reason)

    if auto_regenerate:
        return regenerate_post(date_str, reason=reason)
    return post_record


def regenerate_post(date_str: str, reason: str = "") -> dict[str, Any]:
    """Regenerate a declined post with a fresh angle, hook, graphic idea, and captions.

    Re-queues the draft back into PENDING state for user approval.
    """
    logger.info("Regenerating creative post package for %s (feedback: %s)...", date_str, reason)
    data = load_raw_approval_data()
    post_record = data["posts"].get(date_str) or {
        "date": date_str,
        "regenerated_count": 0,
        "version": 1,
        "history": [],
    }

    reg_count = post_record.get("regenerated_count", 0) + 1
    new_version = post_record.get("version", 1) + 1

    # Load existing calendar entry to get base topic or pillar
    from src.calendar_manager import load_calendar, get_entry_for_date
    try:
        t_date = date.fromisoformat(date_str)
    except Exception:
        t_date = today_ist()

    cal_entry = get_entry_for_date(t_date)
    base_topic = cal_entry.topic if cal_entry else "Enterprise Architecture & Scalability"

    # Creative angles pool for high-craft tech leadership
    creative_angles = [
        {
            "hook": "Your software stack shouldn't depend on fragile spreadsheet formulas.",
            "topic": "Why Modern Enterprises Replace Legacy Spreadsheets with Dedicated Web Apps",
            "tagline": "Spreadsheet fragility vs. High-Availability Custom Web Architecture",
            "kicker": "ENTERPRISE SOFTWARE",
            "graphic_idea": "Obsidian 3D Split: Excel Grid Cracking Under Load vs. Resilient Cloud Microservice SLA 99.99%",
            "highlight": "Spreadsheets cap at 1M rows. Custom web systems scale limitlessly.",
            "archetype": "stat_spotlight",
        },
        {
            "hook": "Data security begins when your mission-critical formulas leave personal hard drives.",
            "topic": "Spreadsheets Are Prototypes. Web Applications Are Enterprise Assets.",
            "tagline": "Audit trails, RBAC, and real-time concurrency for scaling businesses",
            "kicker": "CLOUD ARCHITECTURE",
            "graphic_idea": "Architecture Blueprint: Unrestricted CSV Exports vs. Zero-Trust Web API & Encrypted DB",
            "highlight": "78% of enterprise spreadsheet models contain silent calculation errors.",
            "archetype": "comparison_split",
        },
        {
            "hook": "A single corrupted spreadsheet cell can cost millions in silent miscalculations.",
            "topic": "The Hidden Operational Risk of Running Core Business Operations on Sheets",
            "tagline": "Automate data validation and user permissions with tailored web systems",
            "kicker": "TECH LEADERSHIP",
            "graphic_idea": "3D Obsidian Diagnostic: Fragile Desktop Sheet vs. Multi-Region Serverless React/Node Stack",
            "highlight": "Scale with confidence: 0 formula errors, 100% audit logging.",
            "archetype": "executive_quote",
        },
    ]

    chosen = creative_angles[(reg_count - 1) % len(creative_angles)]

    # Attempt LLM-assisted refinement if API keys are available
    new_topic = chosen["topic"]
    new_hook = chosen["hook"]
    new_graphic_idea = chosen["graphic_idea"]
    new_tagline = chosen["tagline"]
    new_kicker = chosen["kicker"]

    try:
        from src.llm import call_llm
        sys_prompt = "You are the Principal Creative Copywriter for NCode Technologies (IT consulting, custom software, eCommerce, web development). Write authoritative, visionary, concise post copy without marketing fluff."
        user_prompt = (
            f"Write high-craft social media post copy.\n"
            f"Topic: {new_topic}\n"
            f"Hook: {new_hook}\n"
            f"Tagline: {new_tagline}\n"
            f"Requirements:\n"
            f"- 2-3 short, punchy paragraphs.\n"
            f"- Bullet points emphasizing system reliability, concurrency, and enterprise ROI.\n"
            f"- Clear call to action to connect with NCode Technologies."
        )
        llm_out = call_llm(sys_prompt, user_prompt)
        if llm_out and len(llm_out) > 50:
            new_caption = llm_out.strip()
        else:
            new_caption = _build_default_caption(new_topic, new_hook, new_tagline)
    except Exception as llm_err:
        logger.warning("LLM generation notice: %s. Using high-craft editorial template.", llm_err)
        new_caption = _build_default_caption(new_topic, new_hook, new_tagline)

    # Multi-platform captions
    multi_captions = {
        "instagram": f"{new_hook}\n\n{new_topic}\n\nKey takeaways for scaling CTOs:\n• Formula errors cost more than proper web builds\n• Concurrency limits break multi-branch workflows\n• Role-based security turns internal chaos into compliance\n\nSave this post for your 2027 tech roadmap review. 📲\n\n📞 +91-9825752757 | 🌐 www.ncodetechnologies.com\n\n#SoftwareDevelopment #EnterpriseArchitecture #NCodeTechnologies #CloudScaling #CustomWebApps",
        "linkedin": f"{new_hook}\n\n{new_topic}\n\nSpreadsheets are incredible for early prototyping. But when your operations scale past 50 team members, personal formulas become organizational liabilities.\n\nBuilding a dedicated web application provides:\n→ Single source of truth with real-time multi-user concurrency\n→ Granular RBAC (Role-Based Access Control) & compliance audits\n→ Automated background backups with 99.99% uptime\n\nHow is your organization transitioning from ad-hoc spreadsheets to durable digital platforms?\n\n#SoftwareDevelopment #DigitalTransformation #CloudArchitecture #NCodeTechnologies",
        "facebook": f"{new_hook}\n\n{new_topic}\n\nTurn fragile desktop files into resilient, secure business software. Our engineering teams at NCode Technologies build high-performance web systems tailored to your workflows.\n\nSchedule a consultation:\n📞 +91-9825752757 | 🌐 www.ncodetechnologies.com\n\n#BusinessGrowth #WebDevelopment #SoftwareEngineering #NCodeTechnologies",
        "x": f"{new_hook}\n\nSpreadsheets are great prototypes. Web apps are enterprise assets.\n\nBuild software that scales without capacity caps. 🚀\n\n#TechLeadership #SoftwareEngineering #NCodeTechnologies",
    }

    # Render fresh creative graphic
    generated_img_path = None
    try:
        from src.templates.creative_engine import render_creative_post
        from PIL import Image

        img = render_creative_post(
            topic=new_topic,
            tagline=new_tagline,
            category=new_kicker,
            target_date=t_date,
            layout=chosen["archetype"],
            highlight=chosen["highlight"],
            author="Ashish Shah",
            author_role="Managing Director · NCode Technologies",
        )
        out_name = f"{date_str}_regenerated_v{new_version}.jpg"
        save_p = ROOT / "assets" / "generated" / out_name
        save_p.parent.mkdir(parents=True, exist_ok=True)
        img.save(save_p, format="JPEG", quality=92)
        generated_img_path = f"assets/generated/{out_name}"

        # Mirror to docs/assets/generated/
        docs_dest = ROOT / "docs" / "assets" / "generated" / out_name
        docs_dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(save_p, docs_dest)
        logger.info("New creative artwork rendered and mirrored: %s", out_name)
    except Exception as img_err:
        logger.warning("Render error during regeneration: %s", img_err)

    now_str = _now_ist_str()
    post_record["status"] = "PENDING"  # Re-queued for approval!
    post_record["regenerated_count"] = reg_count
    post_record["version"] = new_version
    post_record["last_updated"] = now_str
    post_record["draft"] = {
        "topic": new_topic,
        "hook": new_hook,
        "tagline": new_tagline,
        "kicker": new_kicker,
        "graphic_idea": new_graphic_idea,
        "highlight": chosen["highlight"],
        "caption": new_caption,
        "platform_captions": multi_captions,
        "image_path": generated_img_path or "",
        "regenerated_at": now_str,
    }
    post_record["history"].append({
        "action": f"REGENERATED_V{new_version}",
        "timestamp": now_str,
        "new_topic": new_topic,
        "note": "Generated fresh creative package; re-queued awaiting user approval",
    })

    data["posts"][date_str] = post_record
    if date_str not in data["pending_approvals"]:
        data["pending_approvals"].append(date_str)
    if date_str in data["declined"]:
        data["declined"].remove(date_str)
    if date_str in data["approved"]:
        data["approved"].remove(date_str)

    save_raw_approval_data(data)
    logger.info("Post for %s successfully regenerated to version %d. Awaiting user approval.", date_str, new_version)
    return post_record


def _build_default_caption(topic: str, hook: str, tagline: str) -> str:
    return (
        f"{hook} 🚀✨\n\n"
        f"{topic}\n\n"
        f"Three architectural principles:\n"
        f"⚡ High Availability & Concurrency\n"
        f"🎯 Role-Based Access & Data Integrity\n"
        f"🤝 Automated Backups & Scalable Cloud APIs\n\n"
        f"Save this post for your next engineering review! 📲\n\n"
        f"📞 +91-9825752757 | 🌐 www.ncodetechnologies.com\n\n"
        f"#SoftwareDevelopment #EnterpriseArchitecture #NCodeTechnologies #TechLeadership #WebApps"
    )


def is_eligible_to_post(
    date_str: str,
    mock_now: Optional[datetime] = None,
    slot_time_ist: Optional[time] = None,
) -> Tuple[bool, str]:
    """Evaluate whether a scheduled post is eligible to be broadcasted.

    Rules:
    1. If status is 'APPROVED' -> True (Approved by user; post to every platform).
    2. If status is 'DECLINED' -> False (Declined by user; wait for regeneration and re-approval).
    3. If status is 'PENDING' (neither approved nor declined):
       - If current time >= scheduled slot time -> True (Fallback auto-post: post currently available draft).
       - Else -> False (Waiting within approval window before scheduled time).
    """
    state = get_approval_state(date_str)
    status = state.get("status", "PENDING").upper()

    now_ist = mock_now or datetime.now(IST)
    effective_slot = slot_time_ist or time(9, 0)  # Default 09:00 AM IST

    if status == "APPROVED":
        return True, f"APPROVED_BY_USER: Post for {date_str} was approved by {state.get('approved_by', 'User')}. Publishing to all platforms."

    if status == "DECLINED":
        return False, f"DECLINED_BY_USER: Post for {date_str} was declined. Holding publish until new draft is approved."

    # Status is PENDING (neither approved nor declined)
    target_d = date.fromisoformat(date_str)
    is_slot_reached = (now_ist.date() > target_d) or (
        now_ist.date() == target_d and now_ist.time() >= effective_slot
    )

    if is_slot_reached:
        # Fallback rule: Neither approved nor declined before scheduled time -> auto-post available draft!
        data = load_raw_approval_data()
        if date_str not in data.get("auto_posted", []):
            data.setdefault("auto_posted", []).append(date_str)
            save_raw_approval_data(data)
        return True, (
            f"FALLBACK_AUTO_POST: User neither approved nor declined post for {date_str} "
            f"before scheduled slot time ({effective_slot.strftime('%I:%M %p')}). "
            f"Auto-publishing currently available draft as fallback."
        )

    return False, (
        f"WAITING_FOR_REVIEW_OR_SLOT: Post for {date_str} is PENDING approval. "
        f"Current time ({now_ist.strftime('%I:%M %p')}) is before slot time ({effective_slot.strftime('%I:%M %p')})."
    )


def record_auto_posted(date_str: str) -> None:
    """Record that fallback auto-post executed."""
    data = load_raw_approval_data()
    if date_str not in data.get("auto_posted", []):
        data.setdefault("auto_posted", []).append(date_str)
    save_raw_approval_data(data)


def _sync_calendar_status(date_str: str, status_text: str) -> None:
    """Best-effort update to Master Calendar workbook."""
    try:
        from src.calendar_manager import update_calendar_status
        d = date.fromisoformat(date_str)
        update_calendar_status(d, status=f"✅ {status_text}")
    except Exception as exc:
        logger.debug("Calendar status sync notice: %s", exc)
