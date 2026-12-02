"""Universal, month-agnostic Excel calendar loader for NCode Social Autopilot.

Loads multi-sheet workbooks containing:
- Master Calendar (with Date, Day, Post On, Topic, Hook, Graphic Idea, Time, Needs your input, Status)
- Platform sheets (LinkedIn, Instagram, Facebook, X — Daily Tweets, X — Threads)
Provides structured DayPlan objects with zero hardcoded dates.
"""
from __future__ import annotations

import logging
import os
import re
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any, Optional, Union

logger = logging.getLogger(__name__)

ROOT = Path(__file__).resolve().parent.parent

DEFAULT_WORKBOOK_CANDIDATES = [
    ROOT / "CEO_November2026_Calendar (1).xlsx",
    ROOT / "CEO_November2026_Calendar.xlsx",
    ROOT / "data" / "CEO_November2026_Calendar (1).xlsx",
    ROOT / "data" / "CEO_November2026_Calendar.xlsx",
    ROOT / "data" / "content_calendar.xlsx",
    ROOT / "content_calendar.xlsx",
]


def find_all_calendar_workbooks(custom_path: Optional[Union[str, Path]] = None) -> list[Path]:
    """Dynamically scan data/ and ROOT for any calendar workbooks (.xlsx), returning a list of valid files."""
    if custom_path:
        p = Path(custom_path)
        if not p.is_absolute():
            p = ROOT / p
        return [p] if p.exists() else []

    found: list[Path] = []
    seen: set[Path] = set()

    def add_file(f: Path):
        try:
            rp = f.resolve()
            if rp not in seen and f.is_file() and not f.name.startswith("~$") and f.suffix.lower() == ".xlsx":
                seen.add(rp)
                found.append(f)
        except Exception:
            pass

    # 1. Environment variable if set
    env_p = os.environ.get("CONTENT_CALENDAR_PATH")
    if env_p:
        p = Path(env_p)
        if not p.is_absolute():
            p = ROOT / p
        add_file(p)

    # 2. Dynamic glob in data/ and ROOT for CEO_*_Calendar*.xlsx and *Calendar*.xlsx
    for folder in (ROOT / "data", ROOT):
        if folder.exists():
            for f in sorted(folder.glob("CEO_*Calendar*.xlsx")):
                add_file(f)
            for f in sorted(folder.glob("*Calendar*.xlsx")):
                add_file(f)
            for f in sorted(folder.glob("content_calendar*.xlsx")):
                add_file(f)

    # 3. Known candidates fallback
    for cand in DEFAULT_WORKBOOK_CANDIDATES:
        add_file(cand)

    return found


@dataclass
class DayPlan:
    """Complete, self-contained multi-platform execution package for a single day."""
    date: date
    day: str
    time_ist: str
    platforms: list[str]  # e.g. ["x"] or ["linkedin", "instagram", "facebook", "x"]
    topic: str
    hook: str
    graphic_idea: str
    needs_input: str
    requires_approval: bool
    status: str
    captions: dict[str, str]  # keys: linkedin, instagram, facebook, x
    linkedin_first_comment: str
    tweet: str
    thread: list[str]
    story_prompt: str
    row_idx: int
    raw_data: dict[str, Any] = field(default_factory=dict)

    def is_posted(self) -> bool:
        stat = str(self.status or "").lower()
        return any(k in stat for k in ("posted", "✅", "published", "done"))

    def is_x_only(self) -> bool:
        return self.platforms == ["x"]

    def has_thread(self) -> bool:
        return len(self.thread) > 0

    def get_caption(self, platform: str) -> str:
        plat = platform.lower().strip()
        if plat in ("twitter", "x"):
            return self.captions.get("x", "") or self.tweet
        return self.captions.get(plat, "")


def parse_multiline_date(raw_val: Any) -> Optional[date]:
    """Parse date from multiline text, Excel serial, or formatted date strings."""
    if raw_val is None:
        return None
    if isinstance(raw_val, date) and not isinstance(raw_val, datetime):
        return raw_val
    if isinstance(raw_val, datetime):
        return raw_val.date()

    if isinstance(raw_val, (int, float)):
        try:
            excel_base = datetime(1899, 12, 30)
            return (excel_base + timedelta(days=float(raw_val))).date()
        except Exception:
            pass

    text = str(raw_val).strip()
    if not text:
        return None

    # First line fallback if multiline (e.g. "28 Nov 2026\nSaturday\n⏰ 9:00 AM")
    first_line = text.splitlines()[0].strip()
    for cand in (first_line, text):
        m = re.search(r"\b(\d{1,2}(?:st|nd|rd|th)?[\s/-]+[A-Za-z]+[\s/-]+\d{4})\b", cand)
        if m:
            sub = re.sub(r"(\d+)(st|nd|rd|th)\b", r"\1", m.group(1))
            for fmt in ("%d %b %Y", "%d %B %Y", "%d-%b-%Y", "%d-%B-%Y"):
                try:
                    return datetime.strptime(sub, fmt).date()
                except ValueError:
                    pass

        # ISO format
        m_iso = re.search(r"\b(\d{4}[-/]\d{1,2}[-/]\d{1,2})\b", cand)
        if m_iso:
            for fmt in ("%Y-%m-%d", "%Y/%m/%d"):
                try:
                    return datetime.strptime(m_iso.group(1), fmt).date()
                except ValueError:
                    pass

    return None


def _clean_topic_emojis(topic_str: str) -> str:
    """Remove decorative leading emojis from topic while preserving semantic content."""
    cleaned = re.sub(r"^[\s💡🌐🏆🛒⭐🎉🔥✨✦•\-]+", "", str(topic_str or "").strip()).strip()
    return cleaned or topic_str


def _is_placeholder_caption(cap_text: str) -> bool:
    """Check if caption cell is an instructions placeholder rather than published copy."""
    c = str(cap_text or "").strip().lower()
    return any(c.startswith(prefix) for prefix in (
        "[x-only day",
        "[no thread today",
        "[x only day",
        "[no post",
        "[skip",
    ))


def _split_thread_tweets(thread_text: str) -> list[str]:
    """Split multi-tweet thread block into list of distinct tweets."""
    if not thread_text or _is_placeholder_caption(thread_text):
        return []
    
    # Split by numbered tweets like "\n\n2/", "\n2/", "2/ ", or "---"
    parts = re.split(r"(?:\n\s*(?:\d+[/.)]|---)\s*)", thread_text)
    cleaned_tweets = []
    for p in parts:
        s = p.strip()
        if s and not _is_placeholder_caption(s):
            cleaned_tweets.append(s)
    return cleaned_tweets


def parse_post_on_platforms(post_on_val: str) -> list[str]:
    """Proper token matching for 'Post On' column.
    
    Handles 'X only', 'LinkedIn · Instagram · Facebook · X', and comma/bullet delimiters.
    """
    text = str(post_on_val or "").strip().lower()
    if not text:
        return ["x"]

    # Token-based boundary search (avoids substring false positives)
    tokens = set(re.split(r"[\s,;·•/|]+", text))
    platforms: list[str] = []

    if "linkedin" in tokens or "linkdin" in tokens or "li" in tokens:
        platforms.append("linkedin")
    if "instagram" in tokens or "insta" in tokens or "ig" in tokens:
        platforms.append("instagram")
    if "facebook" in tokens or "fb" in tokens:
        platforms.append("facebook")
    if "x" in tokens or "twitter" in tokens or "tweet" in tokens or "tweets" in tokens or "x only" in text:
        platforms.append("x")

    if not platforms:
        if "x" in text:
            platforms.append("x")
        else:
            platforms = ["linkedin", "instagram", "facebook", "x"]

    return platforms


class CalendarLoader:
    """Universal loader that ingests multi-sheet master workbooks and outputs DayPlan records."""

    def __init__(self, workbook_path: Optional[Union[str, Path]] = None):
        self.workbook_paths = find_all_calendar_workbooks(workbook_path)
        if not self.workbook_paths:
            self.workbook_path = self._resolve_path(workbook_path)
            self.workbook_paths = [self.workbook_path]
        else:
            self.workbook_path = self.workbook_paths[0]

    def _resolve_path(self, custom_path: Optional[Union[str, Path]]) -> Path:
        if custom_path:
            p = Path(custom_path)
            if not p.is_absolute():
                p = ROOT / p
            if p.exists():
                return p

        for cand in DEFAULT_WORKBOOK_CANDIDATES:
            if cand.exists():
                return cand

        # Fallback to any excel file with Calendar in name
        for found in sorted(ROOT.glob("*Calendar*.xlsx")):
            return found

        raise FileNotFoundError("No master calendar workbook found in workspace.")

    def load_all_days(self) -> list[DayPlan]:
        """Parse all discovered master calendars into unified DayPlan records sorted by date."""
        by_date: dict[date, DayPlan] = {}
        for path in self.workbook_paths:
            try:
                plans = self._load_single_workbook(path)
                for p in plans:
                    if p.date not in by_date:
                        by_date[p.date] = p
            except Exception as e:
                logger.warning("Error loading workbook %s: %s", path, e)

        return sorted(by_date.values(), key=lambda p: p.date)

    def _load_single_workbook(self, workbook_path: Path) -> list[DayPlan]:
        """Parse master calendar and all platform sheets into unified DayPlan records."""
        try:
            import openpyxl  # type: ignore
        except ImportError:
            raise RuntimeError("openpyxl required for CalendarLoader.")

        wb = openpyxl.load_workbook(workbook_path, data_only=True)

        def find_sheet(keywords: list[str]):
            for s in wb.sheetnames:
                clean = re.sub(r"[^a-zA-Z0-9]+", "", s).lower()
                if any(k in clean for k in keywords):
                    return wb[s]
            return None

        # 1. Parse Platform Sheets
        def parse_platform_sheet(ws) -> dict[date, dict[str, str]]:
            data: dict[date, dict[str, str]] = {}
            if not ws:
                return data
            rows = list(ws.iter_rows(values_only=True))
            if len(rows) < 3:
                return data

            # Locate header row (Date / Day / Time)
            h_idx = 2
            for idx, r in enumerate(rows[:6]):
                row_text = " ".join(str(c or "").lower() for c in (r[:4] if r else ()))
                first_cell = str(r[0] or "").lower() if r else ""
                if "date" in first_cell and ("day" in row_text or "time" in row_text):
                    h_idx = idx
                    break

            headers_p = [str(c or "").strip().lower() for c in rows[h_idx]]
            c_cap = 2
            c_tags = 3
            for idx, h in enumerate(headers_p):
                if any(k in h for k in ("post text", "caption", "tweet", "thread", "content", "body", "message")):
                    c_cap = idx
                elif "hashtag" in h or "first comment" in h:
                    c_tags = idx

            for r in rows[h_idx + 1:]:
                if not r or not r[0]:
                    continue
                d = parse_multiline_date(r[0])
                if not d:
                    continue
                cap = str(r[c_cap] or "").strip() if c_cap < len(r) and r[c_cap] is not None else ""
                tags = str(r[c_tags] or "").strip() if c_tags < len(r) and r[c_tags] is not None else ""
                data[d] = {"caption": cap, "hashtags": tags}
            return data

        li_data = parse_platform_sheet(find_sheet(["linkedin", "linkdin"]))
        ig_data = parse_platform_sheet(find_sheet(["instagram", "insta"]))
        fb_data = parse_platform_sheet(find_sheet(["facebook", "fb"]))
        x_data = parse_platform_sheet(find_sheet(["xdailytweets", "xtweets", "daily", "twitter"]))
        threads_data = parse_platform_sheet(find_sheet(["xthreads", "threads"]))

        # 2. Parse Master Calendar Sheet
        ws_master = find_sheet(["master"]) or find_sheet(["calendar"]) or wb.active
        master_rows = list(ws_master.iter_rows(values_only=True))
        if len(master_rows) < 2:
            return []

        h_idx_m = 1
        for idx, r in enumerate(master_rows[:6]):
            norm = [str(c or "").strip().lower() for c in r if c is not None]
            if "date" in norm and ("day" in norm or "post on" in norm or "topic" in norm or "category" in norm):
                h_idx_m = idx
                break

        headers = [str(c or "").strip().lower() for c in master_rows[h_idx_m]]

        # Col indices
        c_date = 1
        c_day = 2
        c_post_on = 3
        c_topic = 4
        c_hook = 5
        c_graphic = 6
        c_time = 7
        c_needs_input = 8
        c_status = 9

        for idx, h in enumerate(headers):
            if h == "date": c_date = idx
            elif h == "day": c_day = idx
            elif "post on" in h or h == "type": c_post_on = idx
            elif "topic" in h or "category" in h: c_topic = idx
            elif "hook" in h: c_hook = idx
            elif "graphic" in h: c_graphic = idx
            elif "time" in h: c_time = idx
            elif "needs" in h: c_needs_input = idx
            elif "status" in h: c_status = idx

        day_plans: list[DayPlan] = []

        for row_idx, r in enumerate(master_rows[h_idx_m + 1:], start=h_idx_m + 2):
            if not r or not any(r):
                continue
            
            d_val = r[c_date] if c_date < len(r) else None
            d_obj = parse_multiline_date(d_val)
            if not d_obj:
                continue

            day_name = str(r[c_day] if c_day < len(r) and r[c_day] else d_obj.strftime("%A")).strip()
            post_on_raw = str(r[c_post_on] if c_post_on < len(r) and r[c_post_on] else "").strip()
            topic_raw = str(r[c_topic] if c_topic < len(r) and r[c_topic] else "").strip()
            hook_raw = str(r[c_hook] if c_hook < len(r) and r[c_hook] else "").strip()
            graphic_raw = str(r[c_graphic] if c_graphic < len(r) and r[c_graphic] else "").strip()
            time_raw = str(r[c_time] if c_time < len(r) and r[c_time] else "9:00 AM").strip()
            needs_input_raw = str(r[c_needs_input] if c_needs_input < len(r) and r[c_needs_input] else "").strip()
            status_raw = str(r[c_status] if c_status < len(r) and r[c_status] else "PENDING").strip()

            # Target platforms
            platforms = parse_post_on_platforms(post_on_raw)

            # Platform captions
            li_entry = li_data.get(d_obj, {})
            ig_entry = ig_data.get(d_obj, {})
            fb_entry = fb_data.get(d_obj, {})
            x_entry = x_data.get(d_obj, {})
            thread_entry = threads_data.get(d_obj, {})

            li_cap = li_entry.get("caption", "")
            ig_cap = ig_entry.get("caption", "")
            fb_cap = fb_entry.get("caption", "")
            x_tweet = x_entry.get("caption", "")
            raw_thread = thread_entry.get("caption", "")

            # Filter placeholders
            captions_map: dict[str, str] = {}
            if li_cap and not _is_placeholder_caption(li_cap):
                captions_map["linkedin"] = li_cap
            if ig_cap and not _is_placeholder_caption(ig_cap):
                captions_map["instagram"] = ig_cap
            if fb_cap and not _is_placeholder_caption(fb_cap):
                captions_map["facebook"] = fb_cap
            if x_tweet and not _is_placeholder_caption(x_tweet):
                captions_map["x"] = x_tweet

            # First comment for LinkedIn
            li_first_comment = li_entry.get("hashtags", "").strip()

            # Thread list
            thread_list = _split_thread_tweets(raw_thread)

            # Human-in-the-loop requirement: flag if ✏️, 📅 confirm, or action needed
            requires_approval = bool(
                needs_input_raw and (
                    "✏️" in needs_input_raw or
                    "📅" in needs_input_raw or
                    "confirm" in needs_input_raw.lower() or
                    "optional:" in needs_input_raw.lower()
                )
            )

            # Story prompt for full post days (interactive question / poll)
            story_prompt = ""
            if "instagram" in platforms and not _is_placeholder_caption(ig_cap):
                clean_hook = hook_raw or topic_raw
                story_prompt = f"Poll: Agree or Disagree? '{clean_hook}'"

            plan = DayPlan(
                date=d_obj,
                day=day_name,
                time_ist=time_raw,
                platforms=platforms,
                topic=topic_raw,
                hook=hook_raw,
                graphic_idea=graphic_raw,
                needs_input=needs_input_raw,
                requires_approval=requires_approval,
                status=status_raw,
                captions=captions_map,
                linkedin_first_comment=li_first_comment,
                tweet=x_tweet,
                thread=thread_list,
                story_prompt=story_prompt,
                row_idx=row_idx,
                raw_data={
                    "post_on_raw": post_on_raw,
                    "row_values": r,
                    "_workbook_path": str(workbook_path),
                },
            )
            day_plans.append(plan)

        return day_plans

    def get_day_plan(self, target_date: Union[date, str]) -> Optional[DayPlan]:
        """Fetch the DayPlan for a specific calendar date."""
        if isinstance(target_date, str):
            dt = datetime.strptime(target_date.strip(), "%Y-%m-%d").date()
        else:
            dt = target_date

        for p in self.load_all_days():
            if p.date == dt:
                return p
        return None

    def list_month(self, year_month: Optional[str] = None) -> list[DayPlan]:
        """List all DayPlans for a given year_month ('YYYY-MM'), or all loaded days."""
        all_days = self.load_all_days()
        if not year_month:
            return all_days

        ym = year_month.strip()
        return [p for p in all_days if p.date.strftime("%Y-%m") == ym]


# Top-level helper functions
def get_day_plan(target_date: Union[date, str], workbook_path: Optional[Path] = None) -> Optional[DayPlan]:
    loader = CalendarLoader(workbook_path)
    return loader.get_day_plan(target_date)


def list_month(year_month: Optional[str] = None, workbook_path: Optional[Path] = None) -> list[DayPlan]:
    loader = CalendarLoader(workbook_path)
    return loader.list_month(year_month)
