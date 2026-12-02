"""Zero-cost SQLite database engine and schema manager for NCode Technologies.

Features:
- 100% Free & Serverless (Uses Python standard library `sqlite3`).
- ACID compliant with WAL mode for concurrent reads and atomic writes.
- Auto-initialization and automatic migration from flat JSON/Excel files.
- Single-file storage in data/ncode.db.
"""
from __future__ import annotations

import json
import logging
import sqlite3
from datetime import date, datetime
from pathlib import Path
from typing import Any, Optional, Union

logger = logging.getLogger(__name__)

ROOT = Path(__file__).resolve().parent.parent
DB_PATH = ROOT / "data" / "ncode.db"


def get_connection(db_path: Optional[Path] = None) -> sqlite3.Connection:
    """Return a configured SQLite connection with WAL mode enabled."""
    path = db_path or DB_PATH
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path))
    conn.row_factory = sqlite3.Row
    # Enable Write-Ahead Logging for high concurrency and performance
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA foreign_keys=ON;")
    return conn


def init_db(db_path: Optional[Path] = None) -> None:
    """Create all necessary database tables and indexes."""
    conn = get_connection(db_path)
    with conn:
        # 1. Content Calendar Table
        conn.execute("""
            CREATE TABLE IF NOT EXISTS content_calendar (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                post_date TEXT NOT NULL UNIQUE,
                day TEXT,
                time_ist TEXT DEFAULT '9:00 AM',
                topic TEXT NOT NULL,
                hook TEXT,
                graphic_idea TEXT,
                caption TEXT,
                platforms TEXT DEFAULT '["instagram"]',
                post_type TEXT DEFAULT 'single_image',
                layout TEXT DEFAULT 'portrait_hero',
                palette TEXT DEFAULT 'A',
                needs_input TEXT,
                requires_approval INTEGER DEFAULT 0,
                status TEXT DEFAULT 'PENDING',
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT DEFAULT CURRENT_TIMESTAMP
            );
        """)

        # 2. Posted Log / Idempotency Table
        conn.execute("""
            CREATE TABLE IF NOT EXISTS posted_log (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                post_date TEXT NOT NULL,
                platform TEXT NOT NULL,
                post_id TEXT,
                permalink TEXT,
                layout TEXT,
                posted_at TEXT NOT NULL,
                status TEXT DEFAULT 'POSTED',
                UNIQUE(post_date, platform)
            );
        """)

        # 3. Social Media Analytics & Insights Table
        conn.execute("""
            CREATE TABLE IF NOT EXISTS social_insights (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                recorded_date TEXT NOT NULL,
                platform TEXT NOT NULL,
                followers INTEGER DEFAULT 0,
                impressions INTEGER DEFAULT 0,
                reach INTEGER DEFAULT 0,
                engagements INTEGER DEFAULT 0,
                raw_payload TEXT,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            );
        """)

        # 4. AI Image Generation Cache
        conn.execute("""
            CREATE TABLE IF NOT EXISTS image_cache (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                prompt TEXT NOT NULL,
                seed INTEGER,
                model TEXT,
                image_path TEXT NOT NULL,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            );
        """)

        # Indexes for fast lookups
        conn.execute("CREATE INDEX IF NOT EXISTS idx_calendar_date ON content_calendar(post_date);")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_posted_date_plat ON posted_log(post_date, platform);")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_insights_date ON social_insights(recorded_date);")

    conn.close()
    logger.info("NCode Technologies database initialized successfully at %s", db_path or DB_PATH)


def is_already_posted(date_str: str, platform: str, db_path: Optional[Path] = None) -> bool:
    """Check if a date and platform combination has been successfully posted."""
    conn = get_connection(db_path)
    try:
        cur = conn.cursor()
        cur.execute(
            "SELECT 1 FROM posted_log WHERE post_date = ? AND platform = ? AND status IN ('POSTED', 'SUCCESS', 'success')",
            (date_str.strip(), platform.lower().strip()),
        )
        return cur.fetchone() is not None
    finally:
        conn.close()


def record_posted(
    date_str: str,
    platform: str,
    post_id: str = "",
    permalink: str = "",
    layout: str = "",
    posted_at: Optional[str] = None,
    db_path: Optional[Path] = None,
) -> None:
    """Insert or update a publication record in the database."""
    conn = get_connection(db_path)
    now_ts = posted_at or datetime.now().isoformat()
    plat = platform.lower().strip()
    with conn:
        conn.execute("""
            INSERT INTO posted_log (post_date, platform, post_id, permalink, layout, posted_at, status)
            VALUES (?, ?, ?, ?, ?, ?, 'POSTED')
            ON CONFLICT(post_date, platform) DO UPDATE SET
                post_id = excluded.post_id,
                permalink = excluded.permalink,
                layout = excluded.layout,
                posted_at = excluded.posted_at,
                status = 'POSTED'
        """, (date_str.strip(), plat, post_id, permalink, layout, now_ts))

        # Also update status in content_calendar if exists
        conn.execute("""
            UPDATE content_calendar
            SET status = 'POSTED', updated_at = CURRENT_TIMESTAMP
            WHERE post_date = ?
        """, (date_str.strip(),))
    conn.close()


def upsert_calendar_entry(entry_dict: dict[str, Any], db_path: Optional[Path] = None) -> None:
    """Insert or update a calendar post entry."""
    conn = get_connection(db_path)
    d_str = str(entry_dict.get("date") or entry_dict.get("post_date") or "").strip()
    if not d_str:
        return

    plats = entry_dict.get("platforms", ["instagram"])
    plats_json = json.dumps(plats) if isinstance(plats, list) else str(plats)

    with conn:
        conn.execute("""
            INSERT INTO content_calendar (
                post_date, day, time_ist, topic, hook, graphic_idea, caption,
                platforms, post_type, layout, palette, needs_input, requires_approval, status
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(post_date) DO UPDATE SET
                day = excluded.day,
                time_ist = excluded.time_ist,
                topic = excluded.topic,
                hook = excluded.hook,
                graphic_idea = excluded.graphic_idea,
                caption = excluded.caption,
                platforms = excluded.platforms,
                post_type = excluded.post_type,
                layout = excluded.layout,
                palette = excluded.palette,
                needs_input = excluded.needs_input,
                requires_approval = excluded.requires_approval,
                status = excluded.status,
                updated_at = CURRENT_TIMESTAMP
        """, (
            d_str,
            entry_dict.get("day", ""),
            entry_dict.get("time_ist", entry_dict.get("time", "9:00 AM")),
            entry_dict.get("topic", ""),
            entry_dict.get("hook", entry_dict.get("tagline", "")),
            entry_dict.get("graphic_idea", ""),
            entry_dict.get("caption", ""),
            plats_json,
            entry_dict.get("post_type", "single_image"),
            entry_dict.get("layout", "portrait_hero"),
            entry_dict.get("palette", "A"),
            entry_dict.get("needs_input", ""),
            1 if entry_dict.get("requires_approval") else 0,
            entry_dict.get("status", "PENDING"),
        ))
    conn.close()


def migrate_from_flat_files(db_path: Optional[Path] = None) -> dict[str, int]:
    """Migrate data from data/posted_log.json and Excel/CSV calendars into SQLite."""
    init_db(db_path)
    conn = get_connection(db_path)

    posts_migrated = 0
    calendar_migrated = 0

    # 1. Migrate posted_log.json
    log_file = ROOT / "data" / "posted_log.json"
    if log_file.exists():
        try:
            logs = json.loads(log_file.read_text(encoding="utf-8"))
            with conn:
                for item in logs:
                    d_str = item.get("date", "")
                    if not d_str:
                        continue
                    # Schema 1: {"idempotency_key": "2026-11-29:instagram", ...}
                    if "platform" in item:
                        record_posted(
                            d_str,
                            item["platform"],
                            post_id=item.get("post_id", ""),
                            permalink=item.get("permalink", ""),
                            layout=item.get("layout", ""),
                            posted_at=item.get("timestamp_ist", item.get("posted_at")),
                            db_path=db_path,
                        )
                        posts_migrated += 1
                    # Schema 2: {"date": "...", "platforms": {"instagram": {"status": "success", ...}}}
                    elif isinstance(item.get("platforms"), dict):
                        for plat, p_info in item["platforms"].items():
                            p_status = p_info.get("status") if isinstance(p_info, dict) else str(p_info)
                            if p_status in ("success", "POSTED", "SUCCESS"):
                                pid = p_info.get("media_id", p_info.get("photo_id", "")) if isinstance(p_info, dict) else ""
                                plink = p_info.get("permalink", "") if isinstance(p_info, dict) else ""
                                record_posted(
                                    d_str,
                                    plat,
                                    post_id=pid,
                                    permalink=plink,
                                    posted_at=item.get("posted_at"),
                                    db_path=db_path,
                                )
                                posts_migrated += 1
        except Exception as e:
            logger.error("Failed to migrate posted_log.json: %s", e)

    # 2. Migrate Content Calendars
    try:
        from src.calendar_manager import load_calendar
        entries = load_calendar()
        for e in entries:
            upsert_calendar_entry({
                "date": e.date.isoformat(),
                "day": e.day,
                "time": e.time,
                "topic": e.topic,
                "hook": e.hook or e.tagline,
                "graphic_idea": e.graphic_idea,
                "caption": e.caption,
                "platforms": e.platforms,
                "post_type": e.post_type,
                "layout": e.layout,
                "palette": e.palette,
                "needs_input": e.needs_input,
                "requires_approval": not e.is_posted() and bool("✏️" in e.needs_input or "confirm" in e.needs_input.lower()),
                "status": "POSTED" if e.is_posted() else e.status,
            }, db_path=db_path)
            calendar_migrated += 1
    except Exception as e:
        logger.error("Failed to migrate calendar files: %s", e)

    conn.close()
    return {"posts_migrated": posts_migrated, "calendar_migrated": calendar_migrated}


def get_db_stats(db_path: Optional[Path] = None) -> dict[str, Any]:
    """Return database health summary and row counts."""
    init_db(db_path)
    conn = get_connection(db_path)
    try:
        cur = conn.cursor()
        cur.execute("SELECT COUNT(*) FROM content_calendar;")
        cal_count = cur.fetchone()[0]

        cur.execute("SELECT COUNT(*) FROM posted_log;")
        post_count = cur.fetchone()[0]

        cur.execute("SELECT COUNT(*) FROM social_insights;")
        insight_count = cur.fetchone()[0]

        cur.execute("SELECT MIN(post_date), MAX(post_date) FROM content_calendar;")
        cal_range = cur.fetchone()

        db_file = db_path or DB_PATH
        size_kb = db_file.stat().st_size // 1024 if db_file.exists() else 0

        return {
            "database_file": str(db_file),
            "file_size_kb": size_kb,
            "scheduled_calendar_entries": cal_count,
            "published_posts_logged": post_count,
            "analytics_records": insight_count,
            "date_range": f"{cal_range[0]} to {cal_range[1]}" if cal_range and cal_range[0] else "Empty",
        }
    finally:
        conn.close()


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="NCode Technologies SQLite Database Manager")
    parser.add_argument("--init", action="store_true", help="Initialize database schema and indexes")
    parser.add_argument("--migrate", action="store_true", help="Migrate flat JSON/Excel files into SQLite")
    parser.add_argument("--status", action="store_true", help="Display database summary and statistics")
    args = parser.parse_args()

    if args.init:
        init_db()
        print(f"✅ NCode Technologies SQLite database initialized: {DB_PATH}")

    elif args.migrate:
        res = migrate_from_flat_files()
        print(f"✅ Migration complete: {res['calendar_migrated']} calendar entries and {res['posts_migrated']} posted logs imported into {DB_PATH}")

    elif args.status:
        stats = get_db_stats()
        print("\n" + "=" * 65)
        print("📊 NCODE TECHNOLOGIES SQLITE DATABASE HEALTH & STATUS")
        print("=" * 65)
        print(f"📁 Database Path:     {stats['database_file']} ({stats['file_size_kb']} KB)")
        print(f"📅 Calendar Entries:  {stats['scheduled_calendar_entries']} posts ({stats['date_range']})")
        print(f"🚀 Published Logs:    {stats['published_posts_logged']} records")
        print(f"📈 Analytics Records: {stats['analytics_records']} records")
        print("=" * 65 + "\n")

    else:
        parser.print_help()
