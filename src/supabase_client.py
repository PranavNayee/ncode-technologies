"""Production-grade Supabase REST client and synchronization engine for NCode Technologies.

Features:
- Zero third-party dependencies (Built purely with Python's standard `urllib.request`).
- Two-way sync: push local calendars and logs to Supabase, or fetch live cloud schedules.
- Automatic header configuration (apikey + Bearer authorization).
- Error handling with detailed diagnostics and permission guidance.
"""
from __future__ import annotations

import json
import logging
import os
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, datetime
from pathlib import Path
from typing import Any, Optional

logger = logging.getLogger(__name__)

ROOT = Path(__file__).resolve().parent.parent


def _load_env_vars() -> dict[str, str]:
    """Parse .env file to extract Supabase configuration."""
    env = {}
    env_file = ROOT / ".env"
    if env_file.exists():
        for line in env_file.read_text(encoding="utf-8").splitlines():
            clean = line.strip()
            if clean and not clean.startswith("#") and "=" in clean:
                k, v = clean.split("=", 1)
                env[k.strip()] = v.strip().strip("'\"")
    return env


def get_supabase_config() -> tuple[str, str, str]:
    """Return (base_url, secret_key, anon_key) from environment or .env."""
    env = _load_env_vars()
    url = os.environ.get("SUPABASE_URL") or env.get("SUPABASE_URL", "")
    key = os.environ.get("SUPABASE_KEY") or env.get("SUPABASE_KEY", "")
    anon = os.environ.get("SUPABASE_ANON_KEY") or env.get("SUPABASE_ANON_KEY", "")

    # Clean base url (remove trailing /rest/v1 if included)
    if url.endswith("/rest/v1/"):
        url = url[:-9]
    elif url.endswith("/rest/v1"):
        url = url[:-8]
    elif url.endswith("/"):
        url = url[:-1]

    return url, key, anon


class SupabaseClient:
    """Lightweight PostgREST client for Supabase."""

    def __init__(
        self,
        base_url: Optional[str] = None,
        api_key: Optional[str] = None,
    ) -> None:
        cfg_url, cfg_key, _ = get_supabase_config()
        self.base_url = base_url or cfg_url
        self.api_key = api_key or cfg_key

        if not self.base_url or not self.api_key:
            logger.warning("Supabase credentials missing. Check SUPABASE_URL and SUPABASE_KEY in .env.")

    def _headers(self, prefer: Optional[str] = None) -> dict[str, str]:
        headers = {
            "apikey": self.api_key,
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        }
        if prefer:
            headers["Prefer"] = prefer
        return headers

    def _request(
        self,
        endpoint: str,
        method: str = "GET",
        data: Optional[Any] = None,
        prefer: Optional[str] = None,
    ) -> Any:
        url = f"{self.base_url}/rest/v1/{endpoint.lstrip('/')}"
        body_bytes = json.dumps(data, default=str).encode("utf-8") if data is not None else None

        req = urllib.request.Request(
            url=url,
            data=body_bytes,
            headers=self._headers(prefer),
            method=method,
        )

        try:
            with urllib.request.urlopen(req, timeout=15) as resp:
                content = resp.read().decode("utf-8")
                return json.loads(content) if content else {}
        except urllib.error.HTTPError as e:
            err_msg = e.read().decode("utf-8", errors="ignore")
            logger.error("Supabase API HTTP %d error on %s: %s", e.code, endpoint, err_msg)
            raise RuntimeError(f"Supabase HTTP {e.code}: {err_msg}") from e
        except Exception as e:
            logger.error("Supabase request failed: %s", e)
            raise

    # -----------------------------------------------------------------------
    # Table Operations
    # -----------------------------------------------------------------------

    def select(self, table: str, query: str = "*", limit: int = 100) -> list[dict[str, Any]]:
        """Fetch rows from a table."""
        endpoint = f"{table}?select={urllib.parse.quote(query)}&limit={limit}"
        res = self._request(endpoint, method="GET")
        return res if isinstance(res, list) else []

    def upsert(self, table: str, records: list[dict[str, Any]], on_conflict: str = "") -> Any:
        """Upsert records into a table (insert or update)."""
        prefer = "resolution=merge-duplicates"
        endpoint = table
        if on_conflict:
            endpoint = f"{table}?on_conflict={on_conflict}"
        return self._request(endpoint, method="POST", data=records, prefer=prefer)

    def delete(self, table: str, filters: str = "") -> Any:
        """Delete records from a table matching filters."""
        endpoint = f"{table}?{filters}" if filters else table
        return self._request(endpoint, method="DELETE")

    def is_already_posted(self, date_str: str, platform: str) -> bool:
        """Query Supabase to see if a post has already been published."""
        plat = platform.lower().strip()
        endpoint = f"posted_log?select=id,status&post_date=eq.{date_str}&platform=eq.{plat}&limit=1"
        try:
            rows = self._request(endpoint, method="GET")
            if isinstance(rows, list) and len(rows) > 0:
                return rows[0].get("status", "").upper() in ("POSTED", "SUCCESS")
        except Exception as e:
            logger.warning("Supabase idempotency check failed: %s", e)
        return False

    def record_posted(
        self,
        date_str: str,
        platform: str,
        post_id: str = "",
        permalink: str = "",
        layout: str = "",
    ) -> bool:
        """Record a successful publication in Supabase."""
        record = [{
            "post_date": date_str,
            "platform": platform.lower().strip(),
            "post_id": post_id,
            "permalink": permalink,
            "layout": layout,
            "posted_at": datetime.now().isoformat(),
            "status": "POSTED",
        }]
        try:
            self.upsert("posted_log", record, on_conflict="post_date,platform")
            return True
        except Exception as e:
            logger.error("Failed to record post in Supabase: %s", e)
            return False


# ---------------------------------------------------------------------------
# High-Level Sync Engines
# ---------------------------------------------------------------------------

def test_supabase_connection() -> dict[str, Any]:
    """Test connection and return health report for Supabase."""
    url, key, _ = get_supabase_config()
    if not url or not key:
        return {"ok": False, "error": "Missing SUPABASE_URL or SUPABASE_KEY in .env"}

    client = SupabaseClient()
    results = {"ok": True, "url": url, "tables": {}}

    for table in ("content_calendar", "posted_log", "social_insights"):
        try:
            rows = client.select(table, limit=1)
            results["tables"][table] = {"accessible": True, "sample_count": len(rows)}
        except Exception as e:
            results["ok"] = False
            results["tables"][table] = {"accessible": False, "error": str(e)}

    return results


def sync_all_to_supabase() -> dict[str, int]:
    """Push local calendar entries and posted logs to Supabase."""
    client = SupabaseClient()
    synced_cal = 0
    synced_logs = 0

    # Collect published dates from posted_log.json first so calendar statuses match reality
    log_file = ROOT / "data" / "posted_log.json"
    posted_dates: set[str] = set()
    raw_logs: list[dict[str, Any]] = []
    if log_file.exists():
        try:
            raw_logs = json.loads(log_file.read_text(encoding="utf-8"))
            for item in raw_logs:
                if item.get("date"):
                    posted_dates.add(item["date"])
        except Exception as e:
            logger.error("Failed to read posted logs: %s", e)

    # 1. Sync Calendar
    from src.calendar_manager import load_calendar
    entries = load_calendar()
    cal_payload = []
    for e in entries:
        d_iso = e.date.isoformat()
        is_pub = e.is_posted() or (d_iso in posted_dates)
        cal_payload.append({
            "post_date": d_iso,
            "day": e.day,
            "time_ist": e.time,
            "topic": e.topic,
            "hook": e.hook or e.tagline,
            "graphic_idea": e.graphic_idea,
            "caption": e.caption,
            "platforms": e.platforms,
            "post_type": e.post_type,
            "layout": e.layout,
            "palette": e.palette,
            "needs_input": e.needs_input,
            "requires_approval": not is_pub and bool("✏️" in e.needs_input or "confirm" in e.needs_input.lower()),
            "status": "POSTED" if is_pub else e.status,
        })

    if cal_payload:
        # Upsert in chunks of 50
        chunk_size = 50
        for i in range(0, len(cal_payload), chunk_size):
            chunk = cal_payload[i : i + chunk_size]
            client.upsert("content_calendar", chunk, on_conflict="post_date")
            synced_cal += len(chunk)

    # 2. Sync Posted Log
    if raw_logs:
        try:
            log_payload = []
            for item in raw_logs:
                d_str = item.get("date", "")
                if not d_str:
                    continue
                if "platform" in item:
                    log_payload.append({
                        "post_date": d_str,
                        "platform": item["platform"].lower(),
                        "post_id": item.get("post_id", ""),
                        "permalink": item.get("permalink", ""),
                        "layout": item.get("layout", ""),
                        "posted_at": item.get("timestamp_ist", item.get("posted_at", datetime.now().isoformat())),
                        "status": "POSTED",
                    })
                elif isinstance(item.get("platforms"), dict):
                    for plat, p_info in item["platforms"].items():
                        stat = p_info.get("status") if isinstance(p_info, dict) else str(p_info)
                        if stat in ("success", "POSTED", "SUCCESS"):
                            log_payload.append({
                                "post_date": d_str,
                                "platform": plat.lower(),
                                "post_id": p_info.get("media_id", p_info.get("photo_id", "")) if isinstance(p_info, dict) else "",
                                "permalink": p_info.get("permalink", "") if isinstance(p_info, dict) else "",
                                "posted_at": item.get("posted_at", datetime.now().isoformat()),
                                "status": "POSTED",
                            })

            if log_payload:
                client.upsert("posted_log", log_payload, on_conflict="post_date,platform")
                synced_logs = len(log_payload)
        except Exception as e:
            logger.error("Failed to sync posted logs: %s", e)

    return {"calendar_synced": synced_cal, "logs_synced": synced_logs}


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="NCode Technologies Supabase Synchronization Client")
    parser.add_argument("--test", action="store_true", help="Test Supabase connection and table permissions")
    parser.add_argument("--sync", action="store_true", help="Push all local calendar entries & logs to Supabase")
    parser.add_argument("--list", action="store_true", help="Fetch and list calendar entries from Supabase")
    args = parser.parse_args()

    if args.test:
        print("\n" + "=" * 65)
        print("🌐 TESTING SUPABASE CONNECTION...")
        print("=" * 65)
        res = test_supabase_connection()
        print(f"URL: {res.get('url')}")
        if res.get("ok"):
            print("✅ All tables are accessible and ready for sync!")
        else:
            print("⚠️ Some tables need PostgreSQL role permissions:")
            for tbl, info in res.get("tables", {}).items():
                status = "✅ Accessible" if info.get("accessible") else f"❌ Denied ({info.get('error')})"
                print(f"  • {tbl:18} : {status}")
        print("=" * 65 + "\n")

    elif args.sync:
        print("\n" + "=" * 65)
        print("🚀 SYNCING LOCAL CALENDAR & LOGS TO SUPABASE...")
        print("=" * 65)
        res = sync_all_to_supabase()
        print(f"✅ Synced {res['calendar_synced']} calendar entries and {res['logs_synced']} logs to Supabase!")
        print("=" * 65 + "\n")

    elif args.list:
        client = SupabaseClient()
        rows = client.select("content_calendar", limit=20)
        print(f"\n📅 Fetched {len(rows)} posts from Supabase cloud:")
        for r in rows:
            print(f"  [{r.get('post_date')}] {r.get('day')} | {r.get('topic')[:40]} | Status: {r.get('status')}")
        print()

    else:
        parser.print_help()
