"""Excel & CSV Content Calendar Manager for Social Media Automation.

Provides two-way synchronization with Excel (.xlsx) and CSV files:
- Reads scheduled dates, topics, post types, manual captions, media files, and target platforms.
- Prioritizes manual content plans over algorithmic generation.
- Preserves exact user captions while allowing AI enhancement if desired.
- Updates entry status in-place (e.g. marking as POSTED with timestamp and post IDs).
"""
from __future__ import annotations

import csv
import logging
import os
import re
import shutil
import subprocess
import sys
import zipfile
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any, Optional, Union

logger = logging.getLogger(__name__)

ROOT = Path(__file__).resolve().parent.parent

# Default paths checked for calendar files
DEFAULT_CALENDAR_PATHS = [
    ROOT / "CEO_November2026_Calendar (1).xlsx",
    ROOT / "CEO_November2026_Calendar.xlsx",
    ROOT / "data" / "CEO_November2026_Calendar (1).xlsx",
    ROOT / "data" / "CEO_November2026_Calendar.xlsx",
    ROOT / "data" / "content_calendar.xlsx",
    ROOT / "data" / "content_calendar.csv",
    ROOT / "content_calendar.xlsx",
    ROOT / "content_calendar.csv",
    ROOT / "data" / "schedule.xlsx",
    ROOT / "data" / "schedule.csv",
]


def find_all_calendar_paths(custom_path: Optional[Union[str, Path]] = None) -> list[Path]:
    """Dynamically scan for all calendar files (.xlsx, .csv) in data/ and ROOT."""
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
            if rp not in seen and f.is_file() and not f.name.startswith("~$") and f.suffix.lower() in (".xlsx", ".csv"):
                seen.add(rp)
                found.append(f)
        except Exception:
            pass

    env_p = os.environ.get("CONTENT_CALENDAR_PATH")
    if env_p:
        p = Path(env_p)
        if not p.is_absolute():
            p = ROOT / p
        add_file(p)

    for folder in (ROOT / "data", ROOT):
        if folder.exists():
            for f in sorted(folder.glob("CEO_*Calendar*.xlsx")):
                add_file(f)
            for f in sorted(folder.glob("*Calendar*.xlsx")):
                add_file(f)
            for f in sorted(folder.glob("content_calendar*.xlsx")):
                add_file(f)
            for f in sorted(folder.glob("content_calendar*.csv")):
                add_file(f)

    for cand in DEFAULT_CALENDAR_PATHS:
        add_file(cand)

    return found


@dataclass
class CalendarEntry:
    """Represents a single scheduled social media post from the calendar."""
    date: date
    topic: str
    tagline: str = ""
    caption: str = ""
    post_type: str = "single_image"  # single_image, carousel, reel, story, quote, stat, tip_carousel, festival, service, portfolio, hiring
    layout: str = ""  # executive_quote, stat_spotlight, tech_blueprint, editorial_bold, bento_grid, minimal_luxury, carousel
    kicker: str = ""
    highlight: str = ""
    points: list[str] = field(default_factory=list)
    author: str = ""
    author_role: str = ""
    photo: str = ""
    image_paths: list[Path] = field(default_factory=list)
    hashtags: list[str] = field(default_factory=list)
    platforms: list[str] = field(default_factory=lambda: ["instagram"])
    status: str = "PENDING"  # PENDING, SCHEDULED, POSTED, DRAFT, SKIPPED
    first_comment: str = ""
    notes: str = ""
    post_id: str = ""
    published_at: str = ""
    row_idx: int = 0  # 1-based row index in file
    file_path: Optional[Path] = None
    raw_data: dict[str, Any] = field(default_factory=dict)
    palette: str = "A"
    day: str = ""
    time: str = ""
    hook: str = ""
    graphic_idea: str = ""
    needs_input: str = ""
    platform_captions: dict[str, str] = field(default_factory=dict)
    platform_hashtags: dict[str, str] = field(default_factory=dict)

    def is_posted(self) -> bool:
        stat = str(self.status or "").lower()
        return any(k in stat for k in ("posted", "✅", "published", "done"))

    def is_pending(self) -> bool:
        return not self.is_posted()

    def get_caption_for_platform(self, platform: str) -> str:
        plat = platform.lower().strip()
        if plat in ("twitter", "x"):
            if "twitter" in self.platform_captions and self.platform_captions["twitter"]:
                return self.platform_captions["twitter"]
            if "x" in self.platform_captions and self.platform_captions["x"]:
                return self.platform_captions["x"]
        if plat in self.platform_captions and self.platform_captions[plat]:
            return self.platform_captions[plat]
        return self.caption

    def get_hashtags_for_platform(self, platform: str) -> list[str]:
        plat = platform.lower().strip()
        if plat in self.platform_hashtags and self.platform_hashtags[plat]:
            found = re.findall(r"#\w+", self.platform_hashtags[plat])
            if found:
                return found
        return self.hashtags

    def to_dict(self) -> dict[str, Any]:
        return {
            "date": self.date.isoformat(),
            "topic": self.topic,
            "tagline": self.tagline,
            "caption": self.caption,
            "post_type": self.post_type,
            "layout": self.layout,
            "palette": self.palette,
            "kicker": self.kicker,
            "highlight": self.highlight,
            "points": self.points,
            "author": self.author,
            "author_role": self.author_role,
            "photo": self.photo,
            "image_paths": [str(p) for p in self.image_paths],
            "hashtags": self.hashtags,
            "platforms": self.platforms,
            "status": self.status,
            "first_comment": self.first_comment,
            "notes": self.notes,
            "post_id": self.post_id,
            "published_at": self.published_at,
            "row_idx": self.row_idx,
            "file_path": str(self.file_path) if self.file_path else "",
            "day": self.day,
            "time": self.time,
            "hook": self.hook,
            "graphic_idea": self.graphic_idea,
            "needs_input": self.needs_input,
            "platform_captions": self.platform_captions,
            "platform_hashtags": self.platform_hashtags,
        }


def get_available_assets() -> list[dict[str, Any]]:
    """Scan assets/ and return metadata for brand photos and logos."""
    from PIL import Image

    assets: list[dict[str, Any]] = []
    assets_dir = ROOT / "assets"

    # Portrait photo(s)
    portrait_candidates = [
        ("ashish_shah_portrait.png", "Ashish Shah, Managing Director", "Clean portrait of Managing Director Ashish Shah in office setting.", False),
    ]
    for fname, person, desc, has_text in portrait_candidates:
        p = assets_dir / fname
        if p.exists():
            try:
                with Image.open(p) as im:
                    assets.append({
                        "file": fname,
                        "path": str(p),
                        "type": "portrait",
                        "person": person,
                        "width": im.width,
                        "height": im.height,
                        "has_overlay_text": has_text,
                        "description": desc,
                    })
            except Exception:
                pass

    # Logos
    logo_candidates = [
        ("NCode-logo.png", "logo_light", "Official NCode Technologies full horizontal brand logo for light backgrounds (Palette A)", 252, 65),
        ("NCode-logo-dark.png", "logo_dark", "Official NCode Technologies horizontal brand logo for dark backgrounds (Palette B)", 252, 65),
        ("ncode_technologies_inc_logo.jpeg", "logo_emblem_jpeg", "Official NCode Technologies circular emblem icon posted by user", 200, 200),
        ("logo.png", "logo_emblem", "Official NCode circular emblem icon (transparent PNG)", 200, 200),
    ]
    for fname, ltype, desc, w, h in logo_candidates:
        p = assets_dir / fname
        if p.exists():
            try:
                with Image.open(p) as im:
                    assets.append({
                        "file": fname,
                        "path": str(p),
                        "type": ltype,
                        "width": im.width,
                        "height": im.height,
                        "has_overlay_text": False,
                        "description": desc,
                    })
            except Exception:
                pass

    return assets


# ---------------------------------------------------------------------------
# Date parsing
# ---------------------------------------------------------------------------

def parse_calendar_date(raw_val: Any) -> Optional[date]:
    """Parse a flexible date value from Excel, CSV, or string."""
    if raw_val is None:
        return None

    if isinstance(raw_val, date) and not isinstance(raw_val, datetime):
        return raw_val

    if isinstance(raw_val, datetime):
        return raw_val.date()

    # Excel serial number date (e.g. 45620 = ~Nov 2024)
    if isinstance(raw_val, (int, float)):
        try:
            # Excel base date is 1899-12-30 due to the 1900 leap year bug
            excel_base = datetime(1899, 12, 30)
            return (excel_base + timedelta(days=float(raw_val))).date()
        except Exception:
            pass

    text = str(raw_val).strip()
    if not text:
        return None

    # First line fallback if multiline or formatted with time/day (e.g. "27 Nov 2026\nFriday\n⏰ 9:00 AM")
    first_line = text.splitlines()[0].strip()
    if first_line != text and first_line:
        res = parse_calendar_date(first_line)
        if res:
            return res

    # Regex search for date pattern inside text
    m = re.search(r"\b(\d{1,2}(?:st|nd|rd|th)?[\s/-]+[A-Za-z]+[\s/-]+\d{4})\b", text)
    if m:
        sub = re.sub(r"(\d+)(st|nd|rd|th)\b", r"\1", m.group(1))
        for fmt in ("%d %b %Y", "%d %B %Y", "%d-%b-%Y", "%d-%B-%Y"):
            try:
                return datetime.strptime(sub, fmt).date()
            except ValueError:
                continue

    # Check for Excel serial number formatted as string
    if re.fullmatch(r"\d{5}(\.\d+)?", text):
        try:
            excel_base = datetime(1899, 12, 30)
            return (excel_base + timedelta(days=float(text))).date()
        except Exception:
            pass

    # Common date formats
    date_formats = [
        "%Y-%m-%d",       # 2026-11-26
        "%Y/%m/%d",       # 2026/11/26
        "%d-%m-%Y",       # 26-11-2026
        "%d/%m/%Y",       # 26/11/2026
        "%d.%m.%Y",       # 26.11.2026
        "%m/%d/%Y",       # 11/26/2026
        "%m-%d-%Y",       # 11-26-2026
        "%d %b %Y",       # 26 Nov 2026
        "%d %B %Y",       # 26 November 2026
        "%b %d, %Y",      # Nov 26, 2026
        "%B %d, %Y",      # November 26, 2026
        "%Y-%m-%d %H:%M:%S",
        "%d-%m-%Y %H:%M:%S",
    ]

    for fmt in date_formats:
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            continue

    # Attempt cleaning ordinal suffixes: 26th Nov 2026 -> 26 Nov 2026
    cleaned = re.sub(r"(\d+)(st|nd|rd|th)\b", r"\1", text)
    if cleaned != text:
        for fmt in ("%d %b %Y", "%d %B %Y", "%B %d, %Y", "%b %d, %Y"):
            try:
                return datetime.strptime(cleaned, fmt).date()
            except ValueError:
                continue

    logger.debug("Could not parse date string: %r", raw_val)
    return None


# ---------------------------------------------------------------------------
# Header detection
# ---------------------------------------------------------------------------

COLUMN_SYNONYMS = {
    "date": [
        "date", "posting_date", "post_date", "schedule_date", "day",
        "publish_date", "target_date", "post_day", "posting date", "post date",
        "date / day / time", "date/day/time", "date_day_time", "date_time",
    ],
    "topic": [
        "topic", "title", "headline", "post_title", "subject", "theme",
        "idea", "content_title", "post title", "topic / title", "topic/title",
        "topic & hook", "topic/hook", "topic and hook", "topic_hook",
    ],
    "tagline": [
        "tagline", "tag_line", "tag line", "subheadline", "subtitle", "subtext",
        "sub_headline", "sub headline", "sub_topic", "sub topic", "hook",
        "punchline", "sub_title", "sub title", "hook (first line)", "hook_first_line",
    ],
    "caption": [
        "caption", "post_caption", "text", "content", "copy", "body",
        "description", "post_text", "caption / copy", "post caption",
        "caption — copy & post", "caption - copy & post", "caption_copy_post", "caption copy post",
    ],
    "post_type": [
        "post_type", "type", "format", "media_type", "content_type",
        "post format", "category", "pillar", "post type",
    ],
    "image_paths": [
        "image_path", "image_paths", "image", "images", "media", "media_path",
        "file", "file_path", "media_file", "asset", "assets", "attachment",
        "image path", "media path",
    ],
    "hashtags": [
        "hashtags", "hashtag", "tags", "hash_tags", "tags / hashtags",
    ],
    "platforms": [
        "platforms", "platform", "channel", "channels", "destination",
        "destinations", "social_networks", "social media", "post on", "post_on",
    ],
    "status": [
        "status", "post_status", "state", "publish_status",
    ],
    "first_comment": [
        "first_comment", "comment", "cta_comment", "first comment",
    ],
    "layout": [
        "layout", "style", "template", "card_layout", "card_style", "design", "archetype", "visual_archetype",
        "graphic idea", "graphic_idea", "visual_idea",
    ],
    "kicker": [
        "kicker", "eyebrow", "category", "badge", "overline", "top_kicker",
    ],
    "highlight": [
        "highlight", "highlight_word", "accent_word", "emphasis",
    ],
    "points": [
        "points", "bullets", "bullet_points", "key_points", "list_items", "slides",
    ],
    "author": [
        "author", "speaker", "person", "leader", "name", "quote_by",
    ],
    "author_role": [
        "author_role", "role", "designation", "title", "position", "author_title",
    ],
    "photo": [
        "photo", "headshot", "avatar", "portrait", "speaker_photo", "author_photo",
    ],
    "notes": [
        "notes", "note", "comments", "internal_notes", "remark", "remarks",
        "needs your input", "needs_your_input",
    ],
    "post_id": [
        "post_id", "post_url", "media_id", "id", "link",
    ],
    "published_at": [
        "published_at", "posted_at", "posted_time", "published_time",
    ],
    "palette": [
        "palette", "color_palette", "colour_palette", "theme", "palette_choice",
    ],
    "day": [
        "day", "weekday", "day_of_week",
    ],
    "time": [
        "time", "posting_time", "schedule_time", "post_time",
    ],
    "hook": [
        "hook", "hook_first_line", "hook_line", "first_line", "hook (first line)",
    ],
    "graphic_idea": [
        "graphic_idea", "graphic", "image_idea", "visual_idea", "art_direction", "visual", "graphic idea",
    ],
    "needs_input": [
        "needs_your_input", "needs_input", "input_needed", "action_item", "needs your input",
    ],
    "platform_captions": [
        "platform_captions", "captions_map",
    ],
    "platform_hashtags": [
        "platform_hashtags", "hashtags_map",
    ],
}


def _normalize_header(hdr: str) -> str:
    """Normalize a header string to lowercase snake_case."""
    return re.sub(r"[^\w]+", "_", str(hdr or "").strip().lower()).strip("_")


def _map_headers(headers: list[str]) -> dict[str, int]:
    """Map standard fields to column indices based on header names."""
    mapping: dict[str, int] = {}
    norm_headers = [_normalize_header(h) for h in headers]

    for field_name, synonyms in COLUMN_SYNONYMS.items():
        syn_set = {re.sub(r"[^\w]+", "_", s.lower()).strip("_") for s in synonyms}
        for idx, norm_hdr in enumerate(norm_headers):
            if norm_hdr in syn_set and field_name not in mapping:
                mapping[field_name] = idx
                break

    return mapping


# ---------------------------------------------------------------------------
# Parsing row values to CalendarEntry
# ---------------------------------------------------------------------------

def _row_to_entry(
    row: list[Any],
    col_map: dict[str, int],
    row_idx: int,
    file_path: Path,
) -> Optional[CalendarEntry]:
    """Convert a row of cell values to a CalendarEntry."""
    def get_val(field_name: str) -> str:
        idx = col_map.get(field_name)
        if idx is not None and idx < len(row):
            val = row[idx]
            return str(val).strip() if val is not None else ""
        return ""

    raw_date = None
    date_col = col_map.get("date")
    if date_col is not None and date_col < len(row):
        raw_date = row[date_col]

    parsed_date = parse_calendar_date(raw_date)
    if not parsed_date:
        return None

    topic = get_val("topic")
    caption = get_val("caption")

    # If neither topic nor caption is present, skip row
    if not topic and not caption:
        return None

    # Default topic from first line of caption if topic is missing
    if not topic and caption:
        topic = caption.splitlines()[0][:60]

    # Post type normalization
    raw_type = get_val("post_type").lower()
    post_type = "single_image"
    if any(k in raw_type for k in ("reel", "video", "short")):
        post_type = "reel"
    elif any(k in raw_type for k in ("carousel", "slider", "album")):
        post_type = "carousel"
    elif "story" in raw_type:
        post_type = "story"
    elif "quote" in raw_type:
        post_type = "quote"
    elif "stat" in raw_type:
        post_type = "stat"
    elif "tip" in raw_type:
        post_type = "tip_carousel"
    elif "festival" in raw_type:
        post_type = "festival"
    elif "service" in raw_type:
        post_type = "service"
    elif "portfolio" in raw_type:
        post_type = "portfolio"
    elif "hiring" in raw_type or "hire" in raw_type:
        post_type = "hiring"

    # Image paths
    raw_images = get_val("image_paths")
    image_paths: list[Path] = []
    if raw_images:
        # Split by comma or semicolon
        for part in re.split(r"[,;]\s*", raw_images):
            part = part.strip()
            if not part:
                continue
            p = Path(part)
            if not p.is_absolute():
                # Try relative to file directory, then relative to ROOT
                cand1 = file_path.parent / p
                cand2 = ROOT / p
                p = cand1 if cand1.exists() else cand2
            image_paths.append(p)

    # Hashtags
    raw_tags = get_val("hashtags")
    hashtags: list[str] = []
    if raw_tags:
        for t in re.split(r"[\s,;]+", raw_tags):
            t = t.strip()
            if t:
                hashtags.append(t if t.startswith("#") else f"#{t}")

    # Platforms
    raw_plat = get_val("platforms").lower()
    platforms = ["instagram"]
    if raw_plat:
        parsed_plats = []
        if any(k in raw_plat for k in ("insta", "ig", "instagram")):
            parsed_plats.append("instagram")
        if any(k in raw_plat for k in ("fb", "facebook")):
            parsed_plats.append("facebook")
        if any(k in raw_plat for k in ("linkedin", "linkdin", "li")):
            parsed_plats.append("linkedin")
        if any(k in raw_plat for k in ("twitter", "tweet", " x", "x ", "x only", "/x")):
            parsed_plats.append("twitter")
        if any(k in raw_plat for k in ("yt", "youtube", "shorts")):
            parsed_plats.append("youtube")
        if any(k in raw_plat for k in ("all", "both")):
            parsed_plats = ["instagram", "facebook", "linkedin", "twitter"]
        if parsed_plats:
            platforms = parsed_plats

    status = get_val("status") or "PENDING"
    first_comment = get_val("first_comment")
    notes = get_val("notes")
    tagline = get_val("tagline")
    post_id = get_val("post_id")
    published_at = get_val("published_at")

    layout = get_val("layout")
    kicker = get_val("kicker")
    highlight = get_val("highlight")
    raw_points = get_val("points")
    points = [p.strip() for p in re.split(r"[|;\n]", raw_points) if p.strip()] if raw_points else []
    author = get_val("author")
    author_role = get_val("author_role")
    photo = get_val("photo")
    palette = get_val("palette") or "A"

    day = get_val("day")
    time = get_val("time")
    hook = get_val("hook") or tagline
    graphic_idea = get_val("graphic_idea") or notes
    needs_input = get_val("needs_input")

    raw_p_caps = get_val("platform_captions")
    platform_captions: dict[str, str] = {}
    if raw_p_caps:
        try:
            import json
            platform_captions = json.loads(raw_p_caps)
        except Exception:
            pass

    raw_p_tags = get_val("platform_hashtags")
    platform_hashtags: dict[str, str] = {}
    if raw_p_tags:
        try:
            import json
            platform_hashtags = json.loads(raw_p_tags)
        except Exception:
            pass

    raw_data = {
        col_name: (row[idx] if idx < len(row) else None)
        for col_name, idx in col_map.items()
    }

    return CalendarEntry(
        date=parsed_date,
        topic=topic,
        tagline=tagline,
        caption=caption,
        post_type=post_type,
        layout=layout,
        kicker=kicker,
        highlight=highlight,
        points=points,
        author=author,
        author_role=author_role,
        photo=photo,
        image_paths=image_paths,
        hashtags=hashtags,
        platforms=platforms,
        status=status,
        first_comment=first_comment,
        notes=notes,
        post_id=post_id,
        published_at=published_at,
        row_idx=row_idx,
        file_path=file_path,
        raw_data=raw_data,
        palette=palette,
        day=day,
        time=time,
        hook=hook,
        graphic_idea=graphic_idea,
        needs_input=needs_input,
        platform_captions=platform_captions,
        platform_hashtags=platform_hashtags,
    )


# ---------------------------------------------------------------------------
# Pure-Python fallback reader for .xlsx (no external dependencies needed)
# ---------------------------------------------------------------------------

def _read_xlsx_pure_python(file_path: Path) -> list[list[Any]]:
    """Read cell values from an .xlsx file using built-in zipfile and xml parsing."""
    rows_data: list[list[Any]] = []
    with zipfile.ZipFile(file_path, "r") as z:
        # 1. Read shared strings if present
        shared_strings: list[str] = []
        if "xl/sharedStrings.xml" in z.namelist():
            ss_tree = ET.fromstring(z.read("xl/sharedStrings.xml"))
            ns = {"ns": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
            for si in ss_tree.findall("ns:si", ns):
                # May have <t> or nested <r><t>
                text_parts = [t.text or "" for t in si.findall(".//ns:t", ns)]
                shared_strings.append("".join(text_parts))

        # 2. Read first worksheet
        sheet_names = [n for n in z.namelist() if n.startswith("xl/worksheets/sheet")]
        if not sheet_names:
            return []
        first_sheet = sorted(sheet_names)[0]

        sheet_tree = ET.fromstring(z.read(first_sheet))
        ns = {"ns": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
        sheet_data = sheet_tree.find("ns:sheetData", ns)
        if sheet_data is None:
            return []

        for row_elem in sheet_data.findall("ns:row", ns):
            row_cells: list[Any] = []
            for c_elem in row_elem.findall("ns:c", ns):
                c_type = c_elem.get("t")
                v_elem = c_elem.find("ns:v", ns)
                val_text = v_elem.text if v_elem is not None else ""
                val: Any = val_text

                if c_type == "s" and val_text.isdigit():
                    idx = int(val_text)
                    val = shared_strings[idx] if idx < len(shared_strings) else ""
                elif c_type == "b":
                    val = (val_text == "1")

                row_cells.append(val)
            if any(cell != "" for cell in row_cells):
                rows_data.append(row_cells)

    return rows_data


# ---------------------------------------------------------------------------
# Reading files (.xlsx and .csv)
# ---------------------------------------------------------------------------

def _find_header_row_index(rows: list[Any]) -> int:
    """Find the index of the header row (scanning first 6 rows for date synonyms)."""
    date_syns = {
        "date", "date_day_time", "posting_date", "post_date", "schedule_date",
        "day", "date_time", "publish_date", "target_date"
    }
    content_syns = {"caption", "topic", "hook", "content", "post_on", "status", "hashtags"}

    for idx, r in enumerate(rows[:6]):
        if not r or not any(r):
            continue
        norm_cells = [re.sub(r"[^\w]+", "_", str(c or "").strip().lower()).strip("_") for c in r if c is not None]
        has_date = any(c in date_syns or "date_day_time" in c or c == "date" for c in norm_cells)
        has_content = any(any(cs in c for cs in content_syns) for c in norm_cells)
        if has_date and (has_content or len(norm_cells) >= 3):
            return idx
    return 0


def _read_ceo_workbook(wb: Any, file_path: Path) -> tuple[list[str], list[list[Any]]]:
    """Parse a multi-sheet CEO master calendar workbook (Master Calendar & platform sheets)."""
    import json

    def find_sheet(keywords: list[str]) -> Any:
        for s in wb.sheetnames:
            clean = re.sub(r"[^a-zA-Z0-9]+", "", s).lower()
            if any(k in clean for k in keywords):
                return wb[s]
        return None

    def parse_platform_sheet(ws: Any) -> dict[date, dict[str, str]]:
        data: dict[date, dict[str, str]] = {}
        if not ws:
            return data
        rows = list(ws.iter_rows(values_only=True))
        if not rows:
            return data
        h_idx = _find_header_row_index(rows)
        headers = [str(c or "").strip().lower() for c in rows[h_idx]]
        col_date = 0
        col_cap = 2
        col_tags = None
        for idx, h in enumerate(headers):
            if any(k in h for k in ("post text", "caption", "tweet", "thread", "content", "body", "message")):
                col_cap = idx
            elif "hashtag" in h or "first comment" in h:
                col_tags = idx
        for r in rows[h_idx + 1:]:
            if not r or not r[0]:
                continue
            d = parse_calendar_date(r[0])
            if not d:
                continue
            cap = str(r[col_cap] or "").strip() if col_cap < len(r) else ""
            tags = str(r[col_tags] or "").strip() if col_tags is not None and col_tags < len(r) else ""
            data[d] = {"caption": cap, "hashtags": tags}
        return data

    ig_data = parse_platform_sheet(find_sheet(["instagram", "insta"]))
    li_data = parse_platform_sheet(find_sheet(["linkedin", "linkdin"]))
    fb_data = parse_platform_sheet(find_sheet(["facebook", "fb"]))
    x_data = parse_platform_sheet(find_sheet(["xdailytweets", "xtweets", "daily", "twitter"]))

    # Find master sheet
    ws_m = find_sheet(["master"])
    if not ws_m:
        ws_m = find_sheet(["calendar", "schedule"]) or wb.active

    rows_m = list(ws_m.iter_rows(values_only=True))
    h_idx_m = _find_header_row_index(rows_m)
    raw_headers = [str(c or "").strip() for c in rows_m[h_idx_m]]
    data_rows_raw = rows_m[h_idx_m + 1:]
    col_map = _map_headers(raw_headers)

    standard_headers = [
        "Date", "Topic", "Tagline", "Caption", "Post_Type", "Layout",
        "Kicker", "Highlight", "Points", "Author", "Author_Role", "Photo",
        "Platforms", "Status", "Image_Paths", "Hashtags", "First_Comment", "Notes", "Palette",
        "Day", "Time", "Hook", "Graphic_Idea", "Needs_Input", "Platform_Captions", "Platform_Hashtags"
    ]

    out_rows: list[list[Any]] = []
    for r in data_rows_raw:
        if not r or not any(r):
            continue
        d_val = r[col_map["date"]] if "date" in col_map and col_map["date"] < len(r) else (r[1] if len(r) > 1 else None)
        d_obj = parse_calendar_date(d_val)
        if not d_obj:
            continue

        day_val = str(r[col_map["day"]] if "day" in col_map and col_map["day"] < len(r) and r[col_map["day"]] is not None else (r[2] if len(r) > 2 else "")).strip()
        # Handle both 'Post On' and 'Type' ('Full post' / 'X only') columns across monthly sheets
        c_plat = col_map.get("platforms")
        if c_plat is None:
            for hi, hv in enumerate(raw_headers):
                hl = hv.strip().lower()
                if "post on" in hl or hl == "type":
                    c_plat = hi
                    break
        platforms_raw = str(r[c_plat] if c_plat is not None and c_plat < len(r) and r[c_plat] is not None else "Full post").strip()
        if platforms_raw.lower() in ("full post", "full", "all"):
            platforms_raw = "LinkedIn · Instagram · Facebook · X"

        c_top = col_map.get("topic")
        if c_top is None:
            for hi, hv in enumerate(raw_headers):
                if "category" in hv.strip().lower():
                    c_top = hi
                    break
        topic_val = str(r[c_top] if c_top is not None and c_top < len(r) and r[c_top] is not None else (r[4] if len(r) > 4 else "")).strip()
        hook_val = str(r[col_map["hook"]] if "hook" in col_map and col_map["hook"] < len(r) and r[col_map["hook"]] is not None else (r[col_map.get("tagline", 5)] if "tagline" in col_map and col_map["tagline"] < len(r) else (r[5] if len(r) > 5 else ""))).strip()
        graphic_val = str(r[col_map["graphic_idea"]] if "graphic_idea" in col_map and col_map["graphic_idea"] < len(r) and r[col_map["graphic_idea"]] is not None else (r[col_map.get("layout", 6)] if "layout" in col_map and col_map["layout"] < len(r) else (r[6] if len(r) > 6 else ""))).strip()
        time_val = str(r[col_map["time"]] if "time" in col_map and col_map["time"] < len(r) and r[col_map["time"]] is not None else (r[7] if len(r) > 7 else "9:00 AM")).strip()
        needs_input_val = str(r[col_map["needs_input"]] if "needs_input" in col_map and col_map["needs_input"] < len(r) and r[col_map["needs_input"]] is not None else (r[8] if len(r) > 8 else "")).strip()
        status_raw = str(r[col_map["status"]] if "status" in col_map and col_map["status"] < len(r) and r[col_map["status"]] is not None else (r[9] if len(r) > 9 else "PENDING")).strip()

        # Build platform captions and hashtags map
        p_caps: dict[str, str] = {}
        p_tags: dict[str, str] = {}

        x_entry = x_data.get(d_obj, {})
        ig_entry = ig_data.get(d_obj, {})
        li_entry = li_data.get(d_obj, {})
        fb_entry = fb_data.get(d_obj, {})

        x_cap = x_entry.get("caption", "")
        ig_cap = ig_entry.get("caption", "")
        li_cap = li_entry.get("caption", "")
        fb_cap = fb_entry.get("caption", "")

        # Fallback if placeholder [X-only day...]
        if "[x-only day" in ig_cap.lower():
            ig_cap = x_cap or hook_val
        if "[x-only day" in li_cap.lower():
            li_cap = x_cap or hook_val
        if "[x-only day" in fb_cap.lower():
            fb_cap = x_cap or hook_val

        if ig_cap: p_caps["instagram"] = ig_cap
        if li_cap: p_caps["linkedin"] = li_cap
        if fb_cap: p_caps["facebook"] = fb_cap
        if x_cap: p_caps["twitter"] = x_cap

        li_tags = li_entry.get("hashtags", "")
        if li_tags: p_tags["linkedin"] = li_tags
        ig_tags = ig_entry.get("hashtags", "")
        if ig_tags: p_tags["instagram"] = ig_tags

        # Graphic idea quote extraction
        q_match = re.search(r"[\x27\"]([^\x27\"]+)[\x27\"]", graphic_val)
        quote_text = q_match.group(1).strip() if q_match else ""

        final_topic = hook_val or topic_val
        final_tagline = quote_text if quote_text and quote_text != final_topic else ("Culture & Leadership at NCode Technologies" if "thoughtful" in topic_val.lower() else "")

        g_low = graphic_val.lower()
        t_low = (final_topic + " " + topic_val).lower()
        final_palette = "A"

        if "portrait" in g_low or "cutout" in g_low or "photo" in g_low:
            final_layout = "portrait_hero"
        elif "minimal" in g_low:
            final_layout = "minimal_luxury"
        elif "split" in g_low or "mood:" in g_low:
            final_layout = "bento_grid"
        elif "quote" in g_low or "urgent" in final_topic.lower():
            final_layout = "executive_quote"
        elif "checklist" in g_low or "steps" in g_low or "5-item" in g_low or "4-item" in g_low:
            final_layout = "editorial_bold"
        elif any(char.isdigit() for char in final_topic) and ("%" in final_topic or "x" in final_topic.lower()):
            final_layout = "stat_spotlight"
        else:
            final_layout = "minimal_luxury" if "thoughtful" in topic_val.lower() else "executive_quote"

        caption_text = p_caps.get("instagram") or p_caps.get("linkedin") or p_caps.get("twitter") or final_topic
        status_low = status_raw.lower()
        if any(w in status_low for w in ("posted", "published")):
            status = "POSTED"
        elif "approved" in status_low:
            status = "APPROVED"
        elif "✅" in status_raw:
            status = "POSTED"
        else:
            status = status_raw

        p_low = platforms_raw.lower()
        plat_list = []
        if "instagram" in p_low: plat_list.append("instagram")
        if "facebook" in p_low: plat_list.append("facebook")
        if "linkedin" in p_low or "linkdin" in p_low: plat_list.append("linkedin")
        if "x" in p_low or "twitter" in p_low: plat_list.append("twitter")
        for p_cand in ("linkedin", "instagram", "facebook"):
            if p_cand in p_caps and p_cand not in plat_list and p_caps[p_cand]:
                plat_list.append(p_cand)
        if not plat_list: plat_list = ["instagram"]
        platforms_str = ", ".join(plat_list)

        tags_found = re.findall(r"#\w+", caption_text)
        hashtags_str = " ".join(tags_found) if tags_found else (li_tags or "#NCodeTechnologies")

        photo_cand = "assets/ashish_shah_portrait.png" if final_layout == "portrait_hero" and (ROOT / "assets" / "ashish_shah_portrait.png").exists() else ""

        # Extract points/bullets
        pts_list = []
        for line in caption_text.splitlines():
            line_s = line.strip()
            if not line_s or line_s.startswith("#") or line_s.startswith("http"):
                continue
            if line_s.startswith(("•", "-", "*", "✓", "→", "1.", "2.", "3.", "4.", "5.")):
                clean_pt = re.sub(r"^[\s•\-*✓→\d.]+", "", line_s).strip()
                if clean_pt:
                    pts_list.append(clean_pt)
            elif line_s.lower().startswith("say "):
                pts_list.append(line_s)
        points_str = " | ".join(pts_list[:4]) if pts_list else ""

        row_data = [
            d_obj.isoformat(),
            final_topic,
            final_tagline,
            caption_text,
            "single_image",
            final_layout,
            topic_val,
            quote_text or ("speaking clearly." if "speaking clearly" in final_topic.lower() else ""),
            points_str,
            "Ashish Shah",
            "Managing Director · NCode Technologies",
            photo_cand,
            platforms_str,
            status,
            "",
            hashtags_str,
            "What's your take? Share your thoughts below! 👇",
            graphic_val,
            final_palette,
            day_val,
            time_val,
            hook_val,
            graphic_val,
            needs_input_val,
            json.dumps(p_caps),
            json.dumps(p_tags),
        ]
        out_rows.append(row_data)

    return standard_headers, out_rows

def read_calendar_rows(file_path: Path) -> tuple[list[str], list[list[Any]]]:
    """Read header row and data rows from an Excel or CSV calendar."""
    if not file_path.exists():
        raise FileNotFoundError(f"Calendar file not found: {file_path}")

    suffix = file_path.suffix.lower()

    if suffix in (".xlsx", ".xlsm"):
        # Try openpyxl first if installed
        try:
            import openpyxl  # type: ignore
            wb = openpyxl.load_workbook(file_path, data_only=True)

            # Check for CEO multi-sheet calendar
            if "Master Calendar" in wb.sheetnames or "Instagram" in wb.sheetnames:
                return _read_ceo_workbook(wb, file_path)

            ws = wb.active
            all_rows = list(ws.iter_rows(values_only=True))
            if not all_rows:
                return [], []

            h_idx = _find_header_row_index(all_rows)
            headers = [str(c or "") for c in all_rows[h_idx]]
            data_rows = [list(r) for r in all_rows[h_idx + 1:] if any(r)]
            return headers, data_rows
        except Exception as e:
            logger.debug("openpyxl failed, using pure Python zipfile reader: %s", e)
            raw_rows = _read_xlsx_pure_python(file_path)
            if not raw_rows:
                return [], []
            h_idx = _find_header_row_index(raw_rows)
            headers = [str(c or "") for c in raw_rows[h_idx]]
            data_rows = [list(r) for r in raw_rows[h_idx + 1:] if any(r)]
            return headers, data_rows

    elif suffix in (".csv", ".tsv"):
        delimiter = "\t" if suffix == ".tsv" else ","
        rows: list[list[Any]] = []
        for enc in ("utf-8-sig", "utf-8", "latin-1"):
            try:
                with file_path.open("r", encoding=enc, newline="") as f:
                    reader = csv.reader(f, delimiter=delimiter)
                    rows = list(reader)
                break
            except UnicodeDecodeError:
                continue

        if not rows:
            return [], []
        h_idx = _find_header_row_index(rows)
        headers = [str(c) for c in rows[h_idx]]
        data_rows = [list(r) for r in rows[h_idx + 1:] if any(r)]
        return headers, data_rows

    else:
        raise ValueError(f"Unsupported calendar file extension: {suffix}")


def resolve_calendar_path(custom_path: Optional[Union[str, Path]] = None) -> Optional[Path]:
    """Find the calendar file to use."""
    if custom_path:
        p = Path(custom_path)
        if not p.is_absolute():
            p = ROOT / p
        return p if p.exists() else None

    env_path = os.environ.get("CONTENT_CALENDAR_PATH")
    if env_path:
        p = Path(env_path)
        if not p.is_absolute():
            p = ROOT / p
        if p.exists():
            return p

    for cand in DEFAULT_CALENDAR_PATHS:
        if cand.exists():
            return cand

    return None


def load_calendar(custom_path: Optional[Union[str, Path]] = None) -> list[CalendarEntry]:
    """Load scheduled calendar entries across all active calendar files."""
    paths = find_all_calendar_paths(custom_path)
    if not paths:
        logger.info("No content calendar file found.")
        return []

    entries_by_date: dict[date, CalendarEntry] = {}
    for path in paths:
        try:
            headers, data_rows = read_calendar_rows(path)
            if not headers or not data_rows:
                continue

            col_map = _map_headers(headers)
            if "date" not in col_map:
                logger.warning("Calendar file %s missing a recognizable 'Date' column.", path)
                continue

            for row_idx, row in enumerate(data_rows, start=2):  # 1 is header, 2 is first data row
                entry = _row_to_entry(row, col_map, row_idx=row_idx, file_path=path)
                if entry and entry.date not in entries_by_date:
                    entries_by_date[entry.date] = entry
        except Exception as e:
            logger.error("Failed to load content calendar from %s: %s", path, e)

    entries = list(entries_by_date.values())
    entries.sort(key=lambda e: e.date)
    return entries


def get_entry_for_date(
    target_date: date,
    custom_path: Optional[Union[str, Path]] = None,
) -> Optional[CalendarEntry]:
    """Retrieve the scheduled entry for a specific date (if any)."""
    entries = load_calendar(custom_path)
    for entry in entries:
        if entry.date == target_date:
            return entry
    return None




def get_remaining_entries(
    custom_path: Optional[Union[str, Path]] = None,
    include_past_scheduled: bool = True,
) -> list[CalendarEntry]:
    """Retrieve all remaining scheduled posts from the active Master Calendar."""
    entries = load_calendar(custom_path)
    return [e for e in entries if not e.is_posted()]


def get_upcoming_entries(
    limit: int = 10,
    from_date: Optional[date] = None,
    custom_path: Optional[Union[str, Path]] = None,
) -> list[CalendarEntry]:
    """Get upcoming entries starting from a given date."""
    if from_date is None:
        from_date = date.today()

    entries = load_calendar(custom_path)
    upcoming = [e for e in entries if e.date >= from_date]
    return upcoming[:limit]


# ---------------------------------------------------------------------------
# Updating status back into the sheet
# ---------------------------------------------------------------------------

def update_calendar_status(
    target_date: date,
    status: str = "POSTED",
    post_id: str = "",
    custom_path: Optional[Union[str, Path]] = None,
) -> bool:
    """Update the status, timestamp, and post ID for a date in the calendar file that contains it."""
    if custom_path:
        paths = [Path(custom_path) if Path(custom_path).is_absolute() else ROOT / custom_path]
    else:
        entry = get_entry_for_date(target_date)
        if entry and entry.file_path and entry.file_path.exists():
            paths = [entry.file_path]
        else:
            paths = find_all_calendar_paths()

    if not paths:
        logger.warning("Cannot update calendar status: no calendar file found")
        return False

    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    for path in paths:
        if not path or not path.exists():
            continue
        suffix = path.suffix.lower()

        try:
            if suffix in (".xlsx", ".xlsm"):
                try:
                    import openpyxl  # type: ignore
                    wb = openpyxl.load_workbook(path)
                    
                    # Fuzzy find Master Calendar sheet
                    target_sheet = None
                    for sname in wb.sheetnames:
                        s_clean = re.sub(r"[^a-zA-Z0-9]+", "", sname).lower()
                        if "master" in s_clean:
                            target_sheet = wb[sname]
                            break
                    ws = target_sheet if target_sheet is not None else wb.active

                    rows_list = list(ws.iter_rows(values_only=True))
                    h_idx = _find_header_row_index(rows_list)
                    headers = [str(cell or "") for cell in rows_list[h_idx]]
                    col_map = _map_headers(headers)

                    date_col = col_map.get("date")
                    status_col = col_map.get("status")
                    post_id_col = col_map.get("post_id")
                    pub_col = col_map.get("published_at")

                    # If status or post_id column doesn't exist, append header
                    max_col = ws.max_column
                    if status_col is None:
                        max_col += 1
                        status_col = max_col - 1
                        ws.cell(row=h_idx + 1, column=max_col, value="Status")
                    if post_id_col is None:
                        max_col += 1
                        post_id_col = max_col - 1
                        ws.cell(row=h_idx + 1, column=max_col, value="Post_ID")
                    if pub_col is None:
                        max_col += 1
                        pub_col = max_col - 1
                        ws.cell(row=h_idx + 1, column=max_col, value="Published_At")

                    updated = False
                    for row_idx in range(h_idx + 2, ws.max_row + 1):
                        raw_val = ws.cell(row=row_idx, column=date_col + 1).value
                        parsed_d = parse_calendar_date(raw_val)
                        if parsed_d == target_date:
                            ws.cell(row=row_idx, column=status_col + 1, value=status)
                            if post_id:
                                ws.cell(row=row_idx, column=post_id_col + 1, value=post_id)
                            ws.cell(row=row_idx, column=pub_col + 1, value=now_str)
                            updated = True
                            break

                    if updated:
                        wb.save(path)
                        logger.info("Updated status for %s to %s in %s", target_date, status, path.name)
                        return True
                except Exception as e:
                    logger.error("Failed to update status in .xlsx %s: %s", path, e)

            elif suffix in (".csv", ".tsv"):
                delimiter = "\t" if suffix == ".tsv" else ","
                rows = []
                with path.open("r", encoding="utf-8-sig", newline="") as f:
                    reader = csv.reader(f, delimiter=delimiter)
                    rows = list(reader)

                if not rows:
                    continue

                headers = rows[0]
                col_map = _map_headers(headers)
                date_col = col_map.get("date")
                status_col = col_map.get("status")
                post_id_col = col_map.get("post_id")
                pub_col = col_map.get("published_at")

                if status_col is None:
                    headers.append("Status")
                    status_col = len(headers) - 1
                if post_id_col is None:
                    headers.append("Post_ID")
                    post_id_col = len(headers) - 1
                if pub_col is None:
                    headers.append("Published_At")
                    pub_col = len(headers) - 1

                updated = False
                new_rows = [headers]
                for row in rows[1:]:
                    # Expand row if it has fewer cells than headers
                    while len(row) < len(headers):
                        row.append("")
                    raw_d = row[date_col] if date_col is not None and date_col < len(row) else ""
                    parsed_d = parse_calendar_date(raw_d)
                    if parsed_d == target_date:
                        row[status_col] = status
                        if post_id:
                            row[post_id_col] = post_id
                        row[pub_col] = now_str
                        updated = True
                    new_rows.append(row)

                if updated:
                    with path.open("w", encoding="utf-8", newline="") as f:
                        writer = csv.writer(f, delimiter=delimiter)
                        writer.writerows(new_rows)
                    logger.info("Updated status for %s to %s in %s", target_date, status, path.name)
                    return True

        except Exception as e:
            logger.error("Error updating calendar status in %s: %s", path, e)

    return False


# ---------------------------------------------------------------------------
# Sample calendar generator
# ---------------------------------------------------------------------------

SAMPLE_POSTS = [
    {
        "offset": 0,
        "topic": "Urgent usually means worried.",
        "tagline": "Fix the worry first. The ticket gets easier after that.",
        "caption": "In 20+ years of enterprise software delivery, we've learned that client urgency is rarely about the code—it's about business anxiety.\n\nWhen you calm the worry and provide clarity, solving the technical puzzle becomes straightforward.\n\nAgree or disagree? Share your thoughts below.",
        "post_type": "single_image",
        "layout": "executive_quote",
        "kicker": "INDUSTRY EXPERIENCE · 20+ YEARS IN IT",
        "highlight": "worried.",
        "points": "",
        "author": "Ashish Shah",
        "author_role": "Managing Director · NCode Technologies",
        "photo": "urgent4.png",
        "platforms": "Instagram, Facebook",
        "hashtags": "#Leadership #FounderWisdom #SoftwareEngineering #ClientExperience #NCodeTechnologies",
        "first_comment": "What's your golden rule for handling urgent client tickets? Drop it below! 👇",
        "status": "PENDING",
        "notes": "Executive leadership card matching reference post.",
    },
    {
        "offset": 1,
        "topic": "5 AI Automation Trends Transforming Enterprise Workflows",
        "tagline": "Autonomous agent swarms and multi-modal models running back-office operations.",
        "caption": "AI in 2026 isn't just about prompt engineering. Leading enterprises are orchestrating autonomous agents directly into ERP and CRM systems.\n\nKey shifts:\n1. Multi-agent swarms\n2. Real-time edge inference\n3. Local voice interfaces\n4. Self-healing code pipelines\n5. Predictive business intelligence\n\nWhich shift are you prioritizing?",
        "post_type": "single_image",
        "layout": "stat_spotlight",
        "kicker": "AI & AUTOMATION",
        "highlight": "5 AI Shifts",
        "points": "",
        "author": "",
        "author_role": "",
        "photo": "",
        "platforms": "Instagram, Facebook",
        "hashtags": "#AI #Automation #TechTrends2026 #EnterpriseTech #NCodeTechnologies",
        "first_comment": "Want our full 2026 Enterprise AI Deployment Checklist? DM us 'AI'! 🚀",
        "status": "PENDING",
        "notes": "Spotlight metric focusing on 5 key shifts.",
    },
    {
        "offset": 2,
        "topic": "Why Cloud Architecture Must Be Resilient",
        "tagline": "Zero single points of failure for modern enterprise infrastructure.",
        "caption": "A single point of failure can cost an enterprise millions in downtime.\n\nBuilding resilient multi-region architectures isn't an afterthought — it's insurance for your digital product.\n\nKey pillars:\n- Multi-AZ redundancy\n- Automated failover\n- Real-time observability\n- Zero-trust security\n\nSave this post for your next infrastructure review!",
        "post_type": "single_image",
        "layout": "tech_blueprint",
        "kicker": "CLOUD & DEVOPS",
        "highlight": "Zero Downtime",
        "points": "Multi-AZ redundancy | Automated failover | Real-time observability | Zero-trust security",
        "author": "",
        "author_role": "",
        "photo": "",
        "platforms": "Instagram",
        "hashtags": "#CloudComputing #DevOps #SystemArchitecture #TechTips #CloudEngineering",
        "first_comment": "How does your team handle automated disaster recovery? Let us know below! 👇",
        "status": "PENDING",
        "notes": "Cloud resilience architectural blueprint.",
    },
    {
        "offset": 3,
        "topic": "5 Architectural Rules for High-Performance Web Applications",
        "tagline": "How high-growth engineering teams ship fast without technical debt.",
        "caption": "Swipe through our 5 architectural rules for building scalable web platforms that handle millions of users effortlessly.\n\n1. Edge rendering for sub-50ms TTFB\n2. Strict TypeScript contracts\n3. Decoupled micro-frontends\n4. Immutable database migrations\n5. Automated canary deployments\n\nDM 'STACK' for our complete tech audit checklist!",
        "post_type": "carousel",
        "layout": "carousel",
        "kicker": "FULL-STACK ARCHITECTURE",
        "highlight": "5 Rules",
        "points": "Edge rendering (Sub-50ms TTFB) | Strict TypeScript schemas | Decoupled API layers | Immutable database migrations | Automated canary releases",
        "author": "",
        "author_role": "",
        "photo": "",
        "platforms": "Instagram",
        "hashtags": "#WebDevelopment #SoftwareEngineering #FullStack #TypeScript #React #Nextjs",
        "first_comment": "Which of these 5 rules does your current codebase follow? Drop your score /5! 💻",
        "status": "PENDING",
        "notes": "Multi-slide educational carousel.",
    },
    {
        "offset": 4,
        "topic": "Mobile First: Native Apps vs Web Wrappers",
        "tagline": "Why 120Hz native micro-interactions drive 3x higher retention.",
        "caption": "Users judge mobile apps within 3 seconds of opening. Native performance, 120Hz micro-interactions, and offline capabilities keep your retention metrics high.\n\nThinking of upgrading your app stack? Contact sales@ncodetechnologies.com for a free tech audit.",
        "post_type": "single_image",
        "layout": "bento_grid",
        "kicker": "MOBILE APP DEVELOPMENT",
        "highlight": "3x Retention",
        "points": "",
        "author": "",
        "author_role": "",
        "photo": "",
        "platforms": "Instagram",
        "hashtags": "#AppDevelopment #Flutter #iOSDev #AndroidDev #UIUX #MobileDesign",
        "first_comment": "Flutter, React Native, or Pure Native? What's your go-to mobile stack in 2026? 📱",
        "status": "PENDING",
        "notes": "Mobile architecture card.",
    },
    {
        "offset": 5,
        "topic": "20+ Years of IT Engineering Excellence",
        "tagline": "Over 1,000+ custom software and mobile projects delivered worldwide.",
        "caption": "Two decades in software engineering taught us that longevity comes from one thing: relentless dedication to client success.\n\nFrom our headquarters in Ahmedabad to global clients across the US, UK, Europe, and Australia, we build technology that scales with your ambition.\n\nThank you to our team, clients, and partners for 20+ years of trust!",
        "post_type": "single_image",
        "layout": "stat_spotlight",
        "kicker": "MILESTONE · NCODE",
        "highlight": "20+ Years",
        "points": "",
        "author": "NCode Technologies",
        "author_role": "ISO 9001:2015 Certified IT Company",
        "photo": "",
        "platforms": "Instagram, Facebook",
        "hashtags": "#EngineeringExcellence #Milestone #SoftwareCompany #NCodeTechnologies #ITServices",
        "first_comment": "Celebrate 20+ years with us! Reach out to sales@ncodetechnologies.com for partnerships! 🥂",
        "status": "PENDING",
        "notes": "Verified company milestone and credibility card.",
    },
    {
        "offset": 6,
        "topic": "Scale Your Engineering Team with Dedicated Developers",
        "tagline": "Hire pre-vetted full-stack, mobile, and AI engineers in under 48 hours.",
        "caption": "Need to accelerate your product roadmap without the overhead of long hiring cycles?\n\nNCode provides dedicated developer staffing:\n- Pre-vetted senior engineers\n- Seamless timezone alignment\n- Direct communication on Slack / Jira\n- Flexible agile contracts\n\nBook a discovery call today: sales@ncodetechnologies.com.",
        "post_type": "single_image",
        "layout": "tech_blueprint",
        "kicker": "AGILE STAFF AUGMENTATION",
        "highlight": "Under 48 Hours",
        "points": "Pre-vetted senior developers | Direct Slack/Jira integration | Full IP protection | Zero recruitment overhead",
        "author": "NCode Talent",
        "author_role": "Dedicated Engineering Services",
        "photo": "",
        "platforms": "Instagram",
        "hashtags": "#Hiring #StaffAugmentation #HireDevelopers #PythonDeveloper #ReactJobs #RemoteWork",
        "first_comment": "Looking to hire senior developers? Email sales@ncodetechnologies.com or DM us! 🤝",
        "status": "PENDING",
        "notes": "Developer hiring and staff augmentation announcement.",
    },
    {
        "offset": 7,
        "topic": "High-Performance eCommerce: Headless Commerce at Scale",
        "tagline": "Delivering sub-second page loads and higher checkout conversion rates.",
        "caption": "Slow checkout flows kill online sales. By decoupling your storefront with modern headless commerce APIs, your store can load instantly across mobile devices.\n\nExplore our eCommerce case studies at ncodetechnologies.com.",
        "post_type": "single_image",
        "layout": "minimal_luxury",
        "kicker": "ECOMMERCE SOLUTIONS",
        "highlight": "Sub-Second Speed",
        "points": "",
        "author": "",
        "author_role": "",
        "photo": "",
        "platforms": "Instagram",
        "hashtags": "#eCommerce #ShopifyPlus #HeadlessCommerce #ConversionOptimization #RetailTech",
        "first_comment": "What's your current store's mobile speed score? DM us for a free performance audit! 🛒",
        "status": "PENDING",
        "notes": "eCommerce luxury performance showcase.",
    },
]


def create_sample_calendar(
    target_path: Optional[Union[str, Path]] = None,
    start_date: Optional[date] = None,
    format: str = "xlsx",
) -> Path:
    """Create a sample calendar Excel or CSV file pre-populated with realistic posts (18 columns, 8 posts)."""
    if start_date is None:
        start_date = date.today()

    if target_path is None:
        target_dir = ROOT / "data"
        target_dir.mkdir(parents=True, exist_ok=True)
        target_path = target_dir / f"content_calendar.{format}"
    else:
        target_path = Path(target_path)
        if not target_path.is_absolute():
            target_path = ROOT / target_path
        target_path.parent.mkdir(parents=True, exist_ok=True)

    headers = [
        "Date",
        "Topic",
        "Tagline",
        "Caption",
        "Platforms",
        "Status",
        "Post_Type",
        "Layout",
        "Kicker",
        "Highlight",
        "Points",
        "Author",
        "Author_Role",
        "Photo",
        "Image_Path",
        "Hashtags",
        "First_Comment",
        "Notes",
    ]

    rows = []
    for item in SAMPLE_POSTS:
        post_date = start_date + timedelta(days=item["offset"])
        rows.append([
            post_date.strftime("%Y-%m-%d"),
            item["topic"],
            item.get("tagline", ""),
            item["caption"],
            item.get("platforms", "Instagram"),
            item.get("status", "PENDING"),
            item.get("post_type", "single_image"),
            item.get("layout", "stat_spotlight"),
            item.get("kicker", ""),
            item.get("highlight", ""),
            item.get("points", ""),
            item.get("author", ""),
            item.get("author_role", ""),
            item.get("photo", ""),
            "",  # Image_Path
            item.get("hashtags", ""),
            item.get("first_comment", "Have thoughts on this? Drop a comment below! 👇"),
            item.get("notes", ""),
        ])

    if format == "xlsx":
        try:
            import openpyxl  # type: ignore
            from openpyxl.styles import Font, PatternFill, Alignment, Border, Side

            wb = openpyxl.Workbook()
            ws = wb.active
            ws.title = "Content Plan"

            # Style definitions
            header_fill = PatternFill(start_color="0A0F1F", end_color="0A0F1F", fill_type="solid")
            header_font = Font(name="Calibri", size=11, bold=True, color="00E5FF")
            border = Border(
                left=Side(style="thin", color="D9E2EC"),
                right=Side(style="thin", color="D9E2EC"),
                top=Side(style="thin", color="D9E2EC"),
                bottom=Side(style="thin", color="D9E2EC"),
            )

            # Write header
            ws.append(headers)
            for col_num in range(1, len(headers) + 1):
                cell = ws.cell(row=1, column=col_num)
                cell.fill = header_fill
                cell.font = header_font
                cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)

            # Write rows
            for row in rows:
                ws.append(row)

            # Row styling and column width adjustment
            for row_idx in range(2, len(rows) + 2):
                for col_idx in range(1, len(headers) + 1):
                    cell = ws.cell(row=row_idx, column=col_idx)
                    cell.border = border
                    cell.alignment = Alignment(vertical="top", wrap_text=True)

            # Column widths for 18 columns
            col_widths = {
                1: 14,  # Date
                2: 32,  # Topic
                3: 32,  # Tagline
                4: 50,  # Caption
                5: 16,  # Platforms
                6: 12,  # Status
                7: 15,  # Post_Type
                8: 18,  # Layout
                9: 24,  # Kicker
                10: 18, # Highlight
                11: 35, # Points
                12: 18, # Author
                13: 28, # Author_Role
                14: 16, # Photo
                15: 16, # Image_Path
                16: 30, # Hashtags
                17: 28, # First_Comment
                18: 25, # Notes
            }
            for col_idx, width in col_widths.items():
                col_letter = openpyxl.utils.get_column_letter(col_idx)
                ws.column_dimensions[col_letter].width = width

            ws.row_dimensions[1].height = 28
            wb.save(target_path)
            logger.info("Sample Excel calendar created: %s", target_path)
            return target_path
        except Exception as e:
            logger.warning("Failed to create styled .xlsx with openpyxl (%s), falling back to CSV", e)
            target_path = target_path.with_suffix(".csv")
            format = "csv"

    # CSV output
    with target_path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(headers)
        writer.writerows(rows)

    logger.info("Sample calendar created: %s", target_path)
    return target_path


def import_calendar_file(
    source_file: Union[str, Path],
    target_dir: Optional[Union[str, Path]] = None,
    overwrite: bool = True,
    rebuild_dashboard: bool = True,
) -> dict[str, Any]:
    """Import and validate an external Excel or CSV calendar file into the system.
    
    1. Validates that the file exists and contains valid date headers.
    2. Reads all rows to confirm count and date range.
    3. Copies the file into data/ directory for automatic system discovery.
    4. Automatically updates/rebuilds the web dashboard.
    """
    src = Path(source_file)
    if not src.is_absolute():
        src = ROOT / src
    if not src.exists():
        raise FileNotFoundError(f"Source calendar file not found: {src}")

    headers, rows = read_calendar_rows(src)
    if not headers or not rows:
        raise ValueError(f"Could not read valid headers/rows from calendar: {src.name}")

    col_map = _map_headers(headers)
    if "date" not in col_map:
        raise ValueError(f"Calendar file missing 'Date' column: {src.name}")

    valid_entries = []
    for idx, r in enumerate(rows, start=2):
        entry = _row_to_entry(r, col_map, row_idx=idx, file_path=src)
        if entry:
            valid_entries.append(entry)

    if not valid_entries:
        raise ValueError(f"No valid scheduled date entries found in {src.name}")

    min_date = min(e.date for e in valid_entries)
    max_date = max(e.date for e in valid_entries)

    dest_dir = Path(target_dir) if target_dir else ROOT / "data"
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest = dest_dir / src.name

    if dest.exists() and not overwrite and dest.resolve() != src.resolve():
        stem = src.stem
        dest = dest_dir / f"{stem}_{datetime.now().strftime('%Y%m%d_%H%M%S')}{src.suffix}"

    if src.resolve() != dest.resolve():
        shutil.copyfile(src, dest)
        logger.info("Imported %s to %s", src.name, dest)

    dashboard_updated = False
    if rebuild_dashboard:
        try:
            import subprocess
            subprocess.run(
                [sys.executable, str(ROOT / "tools" / "build_dashboard.py")],
                cwd=str(ROOT),
                capture_output=True,
                check=True,
            )
            dashboard_updated = True
        except Exception as e:
            logger.warning("Could not automatically rebuild dashboard: %s", e)

    return {
        "status": "SUCCESS",
        "imported_file": str(dest),
        "total_entries": len(valid_entries),
        "start_date": min_date.isoformat(),
        "end_date": max_date.isoformat(),
        "dashboard_updated": dashboard_updated,
    }


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="NCode Technologies Content Calendar Manager")
    parser.add_argument("--import", "-i", dest="import_file", type=str, help="Import an upcoming Excel/CSV calendar file")
    parser.add_argument("--list", "-l", action="store_true", help="List all scheduled entries across all months")
    parser.add_argument("--status", "-s", type=str, help="Check scheduled status for date (YYYY-MM-DD)")
    parser.add_argument("--set-status", nargs=2, metavar=("DATE", "STATUS"), help="Set status for date (e.g. 2026-11-29 '✅ Posted')")
    parser.add_argument("--create-sample", action="store_true", help="Generate sample calendar file in data/")
    args = parser.parse_args()

    if args.import_file:
        res = import_calendar_file(args.import_file)
        print(f"✅ Successfully imported {res['total_entries']} entries ({res['start_date']} to {res['end_date']})")
        print(f"📁 Destination: {res['imported_file']}")
        if res["dashboard_updated"]:
            print("📊 Web Dashboard updated: docs/index.html")

    elif args.list:
        entries = load_calendar()
        print(f"\n📅 NCode Technologies Master Calendar — Total Scheduled: {len(entries)} posts")
        print("-" * 75)
        for e in entries:
            stat_icon = "✅" if e.is_posted() else "⏳"
            print(f"{stat_icon} {e.date.isoformat()} | {e.day[:3]:3} | {e.topic[:42]:42} | [{', '.join(e.platforms)}]")

    elif args.status:
        d = parse_calendar_date(args.status)
        if not d:
            print(f"❌ Invalid date format: {args.status}")
            sys.exit(1)
        entry = get_entry_for_date(d)
        if entry:
            print(f"Date: {entry.date} ({entry.day})")
            print(f"Topic: {entry.topic}")
            print(f"Status: {entry.status}")
            print(f"Platforms: {', '.join(entry.platforms)}")
            print(f"File: {entry.file_path}")
        else:
            print(f"No entry found for {args.status}")

    elif args.set_status:
        d = parse_calendar_date(args.set_status[0])
        if not d:
            print(f"❌ Invalid date format: {args.set_status[0]}")
            sys.exit(1)
        ok = update_calendar_status(d, status=args.set_status[1])
        if ok:
            print(f"✅ Updated status for {d} to '{args.set_status[1]}'")
        else:
            print(f"❌ Failed to update status for {d}")

    elif args.create_sample:
        p = create_sample_calendar()
        print(f"✅ Sample calendar created at: {p}")

    else:
        parser.print_help()
