"""Creative Post Engine — Ultra-High Impact Multi-Archetype Post Generator.

Delivers agency-grade design, visual variety, and typographic excellence for
NCode Technologies social media posts.

Supported Layouts:
1. EXECUTIVE_QUOTE: The signature executive thought leadership card (matching urgent4.png style).
   Features DM Serif Display, highlighted italic emphasis with amber underline, optional speaker photo,
   and official NCode circular emblem.
2. BENTO_GRID / BENTO_CYBER: Glassmorphism bento card with atmospheric glows and interactive pills.
3. TECH_BLUEPRINT: Architectural HUD grid, crosshairs, monospace tags, and system coordinates.
4. EDITORIAL_BOLD: Swiss / Vercel minimalist editorial punch with publication index numbering.
5. STAT_SPOTLIGHT: Massive glowing metric/number callout with bento breakdown.
6. MINIMAL_LUXURY: Deep velvet obsidian with subtle golden amber diffuse lighting & refined tracking.
7. CAROUSEL: Multi-slide sequence with slide numbers, progress bars, and swipe indicators.
"""
from __future__ import annotations

import enum
import logging
import math
import re
from datetime import date
from pathlib import Path
from typing import Optional, Sequence, Tuple, Union

from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

from src.templates.base import (
    W, H, ROOT, _wrap_text, _hex_to_rgb, _hex_to_rgba,
    draw_vector_icon, draw_tracked_text,
)

logger = logging.getLogger(__name__)

LOGO_PATH = ROOT / "assets" / "logo.png"
FONTS_DIR = ROOT / "assets" / "fonts"
SS = 2  # Supersampling factor for razor-sharp rendering


class Layout(str, enum.Enum):
    EXECUTIVE_QUOTE = "executive_quote"
    BENTO_GRID = "bento_grid"
    BENTO_CYBER = "bento_cyber"
    TECH_BLUEPRINT = "tech_blueprint"
    EDITORIAL_BOLD = "editorial_bold"
    STAT_SPOTLIGHT = "stat_spotlight"
    MINIMAL_LUXURY = "minimal_luxury"
    CAROUSEL = "carousel"
    PORTRAIT_HERO = "portrait_hero"
    SPLIT_BANNER = "split_banner"


# Backward compatibility alias
Archetype = Layout


# ---------------------------------------------------------------------------
# Drawing & Typography Utilities
# ---------------------------------------------------------------------------

def _s(val: float) -> int:
    return int(round(val * SS))


def _rgba(hex_color: str, alpha: int = 255) -> Tuple[int, int, int, int]:
    r, g, b = _hex_to_rgb(hex_color)
    return (r, g, b, alpha)


def _load_font_ss(name: str, size_1x: int) -> ImageFont.FreeTypeFont:
    font_path = FONTS_DIR / name
    size = _s(size_1x)
    if font_path.exists():
        try:
            return ImageFont.truetype(str(font_path), size)
        except Exception:
            pass
    try:
        return ImageFont.truetype(str(FONTS_DIR / "Poppins-Bold.ttf"), size)
    except Exception:
        return ImageFont.load_default()


def _vgrad(w: int, h: int, stops: Sequence[str]) -> Image.Image:
    w, h = max(1, w), max(1, h)
    g = Image.linear_gradient("L").resize((w, h), Image.BILINEAR)
    if len(stops) == 3:
        return ImageOps.colorize(g, _hex_to_rgb(stops[0]), _hex_to_rgb(stops[2]), mid=_hex_to_rgb(stops[1]))
    return ImageOps.colorize(g, _hex_to_rgb(stops[0]), _hex_to_rgb(stops[-1]))


def _glow_disc(diam: int, color: str, alpha: int = 80, power: float = 2.0) -> Image.Image:
    diam = max(2, diam)
    m = Image.radial_gradient("L").resize((diam, diam), Image.BILINEAR)
    img = Image.new("RGBA", (diam, diam), _rgba(color, 0))
    alpha_mask = m.point(lambda v: int(alpha * (((255 - v) / 255.0) ** power)))
    img.putalpha(alpha_mask)
    return img


def _draw_dot_matrix(canvas: Image.Image, step: int = 48, dot_r: float = 1.5, alpha: int = 14) -> None:
    sw, sh = canvas.size
    grid = Image.new("RGBA", (sw, sh), (0, 0, 0, 0))
    gdraw = ImageDraw.Draw(grid)
    dot_color = (255, 255, 255, alpha)
    step_s = _s(step)
    r_s = _s(dot_r)
    for x in range(_s(30), sw - _s(30), step_s):
        for y in range(_s(30), sh - _s(30), step_s):
            gdraw.ellipse([x - r_s, y - r_s, x + r_s, y + r_s], fill=dot_color)
    canvas.alpha_composite(grid)


def _draw_hud_brackets(draw: ImageDraw.Draw, x1: int, y1: int, x2: int, y2: int, length: int, color: str, width: int = 2) -> None:
    draw.line([(x1, y1 + length), (x1, y1), (x1 + length, y1)], fill=color, width=width)
    draw.line([(x2 - length, y1), (x2, y1), (x2, y1 + length)], fill=color, width=width)
    draw.line([(x1, y2 - length), (x1, y2), (x1 + length, y2)], fill=color, width=width)
    draw.line([(x2 - length, y2), (x2, y2), (x2, y2 - length)], fill=color, width=width)


def _draw_crosshair(draw: ImageDraw.Draw, cx: int, cy: int, size: int, color: str, width: int = 1) -> None:
    draw.line([(cx - size, cy), (cx + size, cy)], fill=color, width=width)
    draw.line([(cx, cy - size), (cx, cy + size)], fill=color, width=width)


def _paste_logo(canvas: Image.Image, x: int, y: int, target_w: int, max_h: Optional[int] = None, light_bg: bool = False) -> bool:
    if light_bg:
        candidates = ["NCode-logo.png", "logo_light_full.png", "logo.png", "ncode_technologies_inc_logo.jpeg"]
    else:
        candidates = ["NCode-logo-dark.png", "NCode-logo.png", "logo_dark_full.png", "logo.png", "ncode_technologies_inc_logo.jpeg"]

    logo_cand = None
    for cand_name in candidates:
        p = ROOT / "assets" / cand_name
        if p.exists():
            logo_cand = p
            break

    if logo_cand and logo_cand.exists():
        try:
            with Image.open(logo_cand) as limg:
                lim = limg.convert("RGBA")
                bbox = lim.getbbox()
                if bbox:
                    lim = lim.crop(bbox)
                asp = lim.height / lim.width
                calc_h = int(target_w * asp)
                limit_h = max_h if max_h else _s(46)
                if calc_h > limit_h:
                    target_h = limit_h
                    target_w = int(target_h / asp)
                else:
                    target_h = calc_h
                lim_res = lim.resize((target_w, target_h), Image.Resampling.LANCZOS)
                canvas.alpha_composite(lim_res, (x, y))
                return True
        except Exception as e:
            logger.debug("Failed to paste logo: %s", e)
    return False


def _extract_metric(text: str) -> Optional[Tuple[str, str]]:
    m_pct = re.search(r'(\d+(?:\.\d+)?%)', text)
    if m_pct:
        return (m_pct.group(1), "PERFORMANCE SLA")

    m_mult = re.search(r'(\d+x)\b', text, re.IGNORECASE)
    if m_mult:
        return (m_mult.group(1).upper(), "SCALING MULTIPLIER")

    m_num_m = re.search(r'(\d+(?:\.\d+)?[MK])\b', text, re.IGNORECASE)
    if m_num_m:
        return (m_num_m.group(1).upper() + "+", "SCALE METRIC")

    m_yrs = re.search(r'(\d+\+\s*Years?)\b', text, re.IGNORECASE)
    if m_yrs:
        return (m_yrs.group(1).upper(), "INDUSTRY MILESTONE")

    m_list = re.search(
        r'\b([0-9]{1,2})\s+((?:[a-zA-Z-]+\s+){0,3})(Trends|Ways|Mistakes|Shifts|Steps|Rules|Pillars|Tools|Lessons|Secrets|Frameworks)\b',
        text,
        re.IGNORECASE,
    )
    if m_list:
        lbl = m_list.group(3).upper() if m_list.group(3) else "KEY INSIGHTS"
        return (m_list.group(1), lbl)

    return None


def detect_layout(
    topic: str,
    tagline: str = "",
    author: str = "",
    post_type: str = "single_image",
    target_date: Optional[date] = None,
) -> Layout:
    """Intelligently detect the most fitting layout based on semantic content."""
    # 0. Carousel / Banner check
    if post_type == "carousel" or "carousel" in (topic + " " + tagline).lower():
        return Layout.CAROUSEL
    if post_type == "banner" or "split_banner" in (topic + " " + tagline).lower():
        return Layout.SPLIT_BANNER
    if "portrait_hero" in (topic + " " + tagline).lower() or "portrait hero" in (topic + " " + tagline).lower():
        return Layout.PORTRAIT_HERO

    # 1. Executive quote check (Explicit quote or founder wisdom)
    combined = f"{topic} {tagline}".lower()
    if any(k in combined for k in ("urgent usually means", "founder wisdom", "founder quote", "pull-quote", "quote:")):
        return Layout.EXECUTIVE_QUOTE

    # 2. Metric or prominent statistic
    if _extract_metric(topic) or _extract_metric(tagline):
        return Layout.STAT_SPOTLIGHT

    # 3. Cloud, architecture, DevOps, infrastructure, backend, systems
    if any(k in combined for k in ("architecture", "cloud", "resilient", "infrastructure", "devops", "system", "scale", "docker", "kubernetes", "backend", "security", "failover", "dedicated")):
        return Layout.TECH_BLUEPRINT

    # 4. Mobile / App development
    if any(k in combined for k in ("mobile", "native", "flutter", "ios", "android", "120hz", "retention")):
        return Layout.BENTO_GRID

    # 5. Leadership, mindset, speed vs quality
    if any(k in combined for k in ("speed vs quality", "mindset", "lesson", "principle", "advice", "reid hoffman")):
        return Layout.EDITORIAL_BOLD

    # 6. Luxury eCommerce / enterprise strategy
    if any(k in combined for k in ("ecommerce", "headless", "luxury", "vision", "strategy", "executive", "paradigm")):
        return Layout.MINIMAL_LUXURY

    # 7. Day-based guaranteed rotation across 7 distinct archetypes
    if target_date:
        rot = [
            Layout.PORTRAIT_HERO,
            Layout.TECH_BLUEPRINT,
            Layout.STAT_SPOTLIGHT,
            Layout.BENTO_GRID,
            Layout.EDITORIAL_BOLD,
            Layout.MINIMAL_LUXURY,
            Layout.EXECUTIVE_QUOTE,
        ]
        return rot[target_date.toordinal() % len(rot)]

    return Layout.BENTO_GRID


# Backward compatibility
detect_archetype = detect_layout


# ---------------------------------------------------------------------------
# Layout Renderers (Feed Post: 1080x1350, 2x Supersampled)
# ---------------------------------------------------------------------------

def _render_executive_quote(
    topic: str,
    tagline: str,
    kicker: str = "INDUSTRY EXPERIENCE · 20+ YEARS IN IT",
    highlight: str = "",
    author: str = "Ashish Shah",
    author_role: str = "Managing Director · NCode Technologies",
    photo_path: Optional[str] = None,
    headline: str = "",
    highlight_word: str = "",
    supporting_line: str = "",
    points: Sequence[Union[str, Tuple[str, ...], List[str]]] = (),
    cta_text: str = "ncodetechnologies.com",
    badge: str = "",
    category: str = "",
) -> Image.Image:
    """Layout 1: Executive Thought Leadership (urgent4.png aesthetic).

    Features DM Serif Display, highlighted italic text with amber underline,
    optional speaker photo, and circular NCode emblem.
    """
    sw, sh = W * SS, H * SS
    canvas = Image.new("RGBA", (sw, sh), (255, 255, 255, 255))  # Corporate White

    draw = ImageDraw.Draw(canvas)
    margin_x = _s(64)

    # 1. Background Photo (Top 55% of canvas with downward gradient fade)
    photo_placed = False
    resolved_photo = None
    if photo_path:
        cand = Path(photo_path)
        if not cand.is_absolute():
            for base in [ROOT, ROOT / "assets", ROOT / "assets" / "images"]:
                if (base / cand).exists():
                    resolved_photo = base / cand
                    break
        elif cand.exists():
            resolved_photo = cand

    if resolved_photo and resolved_photo.exists():
        try:
            with Image.open(resolved_photo) as pimg:
                pim = pimg.convert("RGBA")
                # Scale to fill top portion
                target_w = sw
                target_h = int(sh * 0.58)
                pim_fit = ImageOps.fit(pim, (target_w, target_h), centering=(0.5, 0.3))

                # Gradient mask for smooth fade
                mask = Image.linear_gradient("L").resize((target_w, target_h))
                # Make top opaque, bottom transparent
                mask = mask.point(lambda v: 255 if v < 100 else max(0, int(255 - (v - 100) * 1.6)))
                pim_fit.putalpha(mask)

                canvas.alpha_composite(pim_fit, (0, 0))
                photo_placed = True
        except Exception as e:
            logger.debug("Failed to place photo: %s", e)

    if not photo_placed:
        # Subtle ambient spotlight for text readability
        glow = _glow_disc(_s(1100), "#FF5440", alpha=14, power=2.8)
        canvas.alpha_composite(glow, (sw - _s(800), _s(-200)))
        glow_blue = _glow_disc(_s(1000), "#0084FF", alpha=12, power=2.6)
        canvas.alpha_composite(glow_blue, (_s(-300), _s(300)))

    # Re-obtain draw after compositing
    draw = ImageDraw.Draw(canvas)

    # 2. Top Kicker Bar with Red Dot Indicator
    top_y = _s(72)
    dot_r = _s(5)
    dot_cx = margin_x + dot_r
    dot_cy = top_y + _s(10)

    # Red pulsing dot
    draw.ellipse([dot_cx - dot_r, dot_cy - dot_r, dot_cx + dot_r, dot_cy + dot_r], fill="#FF5440")

    # Kicker text
    f_kicker = _load_font_ss("DMSans-Variable.ttf", 15)
    kicker_str = (kicker or "INDUSTRY EXPERIENCE · 20+ YEARS IN IT").upper()
    draw_tracked_text(draw, dot_cx + _s(18), dot_cy, kicker_str, f_kicker, "#475569", tracking=_s(2.5), anchor="lm")

    # Top Right: Official NCode Logo
    _paste_logo(canvas, sw - margin_x - _s(220), top_y - _s(4), _s(220), max_h=_s(54), light_bg=True)

    # 3. Golden Amber Quotation Mark
    quote_y = int(sh * 0.54) if photo_placed else _s(340)
    f_quote = _load_font_ss("DMSerifDisplay-Regular.ttf", 76)
    draw.text((margin_x, quote_y), "“", font=f_quote, fill="#EA4235", anchor="lt")

    # 4. Main Headline in DM Serif Display
    hl_y = quote_y + _s(70)
    f_serif_reg = _load_font_ss("DMSerifDisplay-Regular.ttf", 52)
    f_serif_it = _load_font_ss("DMSerifDisplay-Italic.ttf", 52)

    # Parse highlight word
    raw_topic = topic.strip()
    highlight_word = highlight.strip() if highlight else ""
    if not highlight_word and "worried" in raw_topic.lower():
        highlight_word = "worried."

    content_w = sw - margin_x * 2

    # Draw headline words with auto-wrapping and highlighted word support
    words = raw_topic.split()
    cur_x = margin_x
    line_h = _s(68)
    for w_item in words:
        is_hl = bool(highlight_word and (highlight_word.lower() in w_item.lower()))
        f_use = f_serif_it if is_hl else f_serif_reg
        col_use = "#EA4235" if is_hl else "#0C1962"

        w_len = draw.textlength(w_item + " ", font=f_use)
        if cur_x + w_len > margin_x + content_w and cur_x > margin_x:
            cur_x = margin_x
            hl_y += line_h

        draw.text((cur_x, hl_y), w_item, font=f_use, fill=col_use)

        # Draw Amber underline under highlighted word
        if is_hl:
            word_w = draw.textlength(w_item, font=f_use)
            und_y = hl_y + _s(62)
            draw.rectangle([cur_x, und_y, cur_x + word_w, und_y + _s(6)], fill="#FFB020")

        cur_x += int(w_len)

    hl_y += line_h + _s(16)

    # 5. Tagline in DM Sans
    if tagline and tagline.strip():
        f_tag = _load_font_ss("DMSans-Variable.ttf", 22)
        tag_lines = _wrap_text(draw, tagline.strip(), f_tag, content_w)
        for t_ln in tag_lines[:3]:
            draw.text((margin_x, hl_y), t_ln, font=f_tag, fill="#475569")
            hl_y += _s(34)

    # If no photo was placed, render structured executive reflections to fill canvas beautifully
    if points and not photo_placed:
        hl_y += _s(28)
        raw_pts = []
        if isinstance(points, str):
            if "|" in points:
                raw_pts = [p.strip() for p in points.split("|") if p.strip()]
            elif "\n" in points:
                raw_pts = [p.strip() for p in points.splitlines() if p.strip()]
            else:
                raw_pts = [points.strip()]
        elif points:
            raw_pts = list(points)

        f_pt_num = _load_font_ss("Poppins-Bold.ttf", 15)
        f_pt_txt = _load_font_ss("DMSans-Variable.ttf", 17)
        for p_idx, pt in enumerate(raw_pts[:3], start=1):
            t_str, _ = _parse_point_item(pt)
            p_box_h = _s(62)
            draw.rounded_rectangle([margin_x, hl_y, margin_x + content_w, hl_y + p_box_h], radius=_s(14), fill=(248, 250, 252, 255), outline=(226, 232, 240, 255), width=_s(1.5))
            draw.text((margin_x + _s(24), hl_y + p_box_h // 2), f"0{p_idx}", font=f_pt_num, fill="#EA4235", anchor="lm")
            p_lines = _wrap_text(draw, t_str, f_pt_txt, content_w - _s(70))
            draw.text((margin_x + _s(64), hl_y + p_box_h // 2), p_lines[0] if p_lines else t_str, font=f_pt_txt, fill="#1E293B", anchor="lm")
            hl_y += p_box_h + _s(12)

    # 6. Bottom Author & Logo Section
    bot_y = sh - _s(160)
    # Hairline divider
    draw.line([(margin_x, bot_y - _s(24)), (sw - margin_x, bot_y - _s(24))], fill=(226, 232, 240, 255), width=_s(1.5))

    # Author Name & Role
    author_name = author or "Ashish Shah"
    author_title = author_role or "Managing Director · NCode Technologies"

    f_auth = _load_font_ss("DMSans-Variable.ttf", 24)
    f_role = _load_font_ss("DMSans-Variable.ttf", 16)
    draw.text((margin_x, bot_y + _s(6)), author_name, font=f_auth, fill="#0C1962")
    draw.text((margin_x, bot_y + _s(42)), author_title, font=f_role, fill="#64748B")

    # Right: Circular NCode Emblem Logo or Verified Badge
    emblem_path = ROOT / "assets" / "ncode_emblem.png"
    if not emblem_path.exists():
        emblem_path = ROOT / "assets" / "logo.png"
    if emblem_path.exists():
        try:
            with Image.open(emblem_path) as eimg:
                e_res = eimg.convert("RGBA").resize((_s(64), _s(64)), Image.Resampling.LANCZOS)
                canvas.alpha_composite(e_res, (sw - margin_x - _s(64), bot_y - _s(4)))
        except Exception:
            _paste_logo(canvas, sw - margin_x - _s(120), bot_y - _s(4), _s(120))
    else:
        _paste_logo(canvas, sw - margin_x - _s(140), bot_y - _s(4), _s(140))

    return canvas.resize((W, H), Image.Resampling.LANCZOS).convert("RGB")


def _parse_point_item(pt_item):
    """Robustly parse a point item into (title, detail)."""
    if isinstance(pt_item, (tuple, list)):
        t = str(pt_item[0]).strip()
        d = str(pt_item[1]).strip() if len(pt_item) > 1 else ""
        return t, d
    s = str(pt_item).strip()
    if (s.startswith("(") and s.endswith(")")) or (s.startswith("[") and s.endswith("]")):
        try:
            import ast
            val = ast.literal_eval(s)
            if isinstance(val, (tuple, list)):
                t = str(val[0]).strip()
                d = str(val[1]).strip() if len(val) > 1 else ""
                return t, d
        except Exception:
            pass
    for delim in [": ", " — ", " – ", " | "]:
        if delim in s:
            parts = s.split(delim, 1)
            return parts[0].strip(), parts[1].strip()
    return s, ""


def _render_bento_grid(
    topic: str,
    tagline: str,
    badge: str = "TECH INSIGHTS",
    category: str = "DIGITAL INNOVATION",
    headline: str = "",
    highlight_word: str = "",
    supporting_line: str = "",
    points: Sequence[Union[str, Tuple[str, ...], List[str]]] = (),
    author: str = "Ashish Shah",
    author_role: str = "Managing Director · NCode Technologies",
    cta_text: str = "ncodetechnologies.com",
    kicker: str = "",
) -> Image.Image:
    """Layout 2: Glassmorphism Bento Architecture Card with Cyber Glows & Multi-Tile Stack."""
    sw, sh = W * SS, H * SS
    canvas = _vgrad(sw, sh, ["#FFFFFF", "#F8FAFC", "#F1F5F9"]).convert("RGBA")

    # Ambient Ethereal Glow Blooms
    glow_cyan = _glow_disc(_s(850), "#00E5FF", alpha=18)
    canvas.alpha_composite(glow_cyan, (_s(-200), _s(-200)))

    glow_coral = _glow_disc(_s(950), "#FF5440", alpha=14)
    canvas.alpha_composite(glow_coral, (sw - _s(750), sh - _s(800)))

    glow_blue = _glow_disc(_s(650), "#2B6CB0", alpha=35)
    canvas.alpha_composite(glow_blue, (_s(240), sh - _s(550)))

    _draw_dot_matrix(canvas, step=46, dot_r=1.5, alpha=15)

    draw = ImageDraw.Draw(canvas)
    margin_x = _s(64)
    top_y = _s(70)

    # 1. Real NCode Logo
    logo_w = _s(200)
    if not _paste_logo(canvas, margin_x, top_y, logo_w, max_h=_s(54), light_bg=True):
        f_brand = _load_font_ss("Poppins-Bold.ttf", 26)
        draw.text((margin_x, top_y + _s(6)), "NCODE", font=f_brand, fill="#00E5FF")

    # 2. Header Category Badge
    clean_kicker = re.sub(r"[^\w\s·•\-—/&,]", "", kicker or badge or category or "TECH INSIGHTS").strip().upper()
    f_badge = _load_font_ss("Poppins-Bold.ttf", 12)
    b_tw = draw.textlength(clean_kicker, font=f_badge)
    b_w = int(b_tw + _s(38))
    b_h = _s(34)
    bx = sw - margin_x - b_w
    by = top_y + _s(8)

    draw.rounded_rectangle([bx, by, bx + b_w, by + b_h], radius=_s(17), fill=(239, 246, 255, 255), outline=(186, 230, 253, 255), width=_s(1.5))
    draw.ellipse([bx + _s(12), by + b_h // 2 - _s(3), bx + _s(18), by + b_h // 2 + _s(3)], fill="#0284C7")
    draw.text((bx + _s(24), by + b_h // 2), clean_kicker, font=f_badge, fill="#0C1962", anchor="lm")

    # 3. Commanding Headline
    headline_text = headline.strip() if headline else topic.strip()
    f_size = 48 if len(headline_text) <= 45 else (40 if len(headline_text) <= 75 else 34)
    f_headline = _load_font_ss("Poppins-Bold.ttf", f_size)
    line_h = _s(f_size * 1.25)
    cy = top_y + _s(96)

    hl_word = highlight_word.strip() if highlight_word else ""
    hl_words = [w.strip().lower().strip(".,!?") for w in hl_word.split()] if hl_word else []

    words = headline_text.split()
    cur_x = margin_x
    for idx_w, w_item in enumerate(words):
        clean_w = w_item.lower().strip(".,!?")
        is_hl = any(hw == clean_w or (len(hw) > 2 and hw in clean_w) for hw in hl_words if hw)
        col_use = "#EA4235" if is_hl else "#0C1962"
        w_len = draw.textlength(w_item + " ", font=f_headline)
        if cur_x + w_len > sw - margin_x and cur_x > margin_x:
            cur_x = margin_x
            cy += line_h
        draw.text((cur_x, cy), w_item, font=f_headline, fill=col_use)
        cur_x += int(w_len)
    cy += line_h + _s(20)

    # 4. Supporting Subtitle Bar
    sub_text = supporting_line.strip() or (tagline.strip() if tagline and tagline != headline_text else "Sub-second interactions build immediate customer trust.")
    if sub_text:
        f_sub = _load_font_ss("Poppins-Medium.ttf", 20)
        sub_lines = _wrap_text(draw, sub_text, f_sub, sw - margin_x * 2 - _s(32))
        draw.rectangle([margin_x, cy + _s(2), margin_x + _s(4), cy + len(sub_lines[:2]) * _s(30)], fill="#EA4235")
        for sln in sub_lines[:2]:
            draw.text((margin_x + _s(16), cy), sln, font=f_sub, fill="#475569")
            cy += _s(30)
    cy += _s(28)

    # 5. Parse 3 Points for Bento Tiles
    default_pts = [
        ("Identify the single core job.", "Speed to first value is your only retention metric."),
        ("Cut 60% of backlog bloat.", "Every extra button is an invitation for the user to leave."),
        ("Optimize checkout and speed.", "A fast application feels reliable; a slow one feels broken."),
    ]
    raw_pts = list(points)[:3] if points and len(points) >= 2 else default_pts
    parsed_pts = [_parse_point_item(p) for p in raw_pts]
    while len(parsed_pts) < 3:
        parsed_pts.append(_parse_point_item(default_pts[len(parsed_pts)]))

    # BENTO TILE 1 (Full Width Hero Bento Tile)
    b1_h = _s(175)
    b1_card = Image.new("RGBA", (sw, sh), (0, 0, 0, 0))
    b1_draw = ImageDraw.Draw(b1_card)
    b1_draw.rounded_rectangle([margin_x, cy, sw - margin_x, cy + b1_h], radius=_s(22), fill=(240, 247, 255, 255), outline=(186, 230, 253, 255), width=_s(1.6))
    
    # Left accent badge
    b1_draw.rounded_rectangle([margin_x + _s(22), cy + _s(20), margin_x + _s(136), cy + _s(52)], radius=_s(8), fill=(224, 242, 254, 255), outline=(186, 230, 253, 255), width=_s(1))
    canvas.alpha_composite(b1_card)

    draw = ImageDraw.Draw(canvas)
    draw.text((margin_x + _s(79), cy + _s(36)), "01 // CORE JOB", font=_load_font_ss("Poppins-Bold.ttf", 11.5), fill="#0284C7", anchor="mm")

    t1, d1 = parsed_pts[0]
    draw.text((margin_x + _s(24), cy + _s(76)), t1, font=_load_font_ss("Poppins-Bold.ttf", 22), fill="#0C1962")
    draw.text((margin_x + _s(24), cy + _s(120)), d1, font=_load_font_ss("Poppins-Regular.ttf", 15), fill="#475569")
    _draw_vector_check(draw, sw - margin_x - _s(44), cy + b1_h // 2, size=_s(13), color="#0284C7", width=_s(3))

    cy += b1_h + _s(22)

    # BENTO TILES 2 & 3 (Split Side-by-Side Dual Bento Tiles)
    split_gap = _s(20)
    tile_w = (sw - margin_x * 2 - split_gap) // 2
    b_split_h = _s(240)

    # Left Tile (02 // FRICTION FACTOR)
    t2_x1 = margin_x
    t2_x2 = t2_x1 + tile_w
    t2, d2 = parsed_pts[1]

    card_l = Image.new("RGBA", (sw, sh), (0, 0, 0, 0))
    cdl = ImageDraw.Draw(card_l)
    cdl.rounded_rectangle([t2_x1, cy, t2_x2, cy + b_split_h], radius=_s(22), fill=(255, 241, 242, 255), outline=(254, 205, 211, 255), width=_s(1.6))
    cdl.rounded_rectangle([t2_x1 + _s(20), cy + _s(18), t2_x1 + _s(140), cy + _s(48)], radius=_s(8), fill=(255, 228, 230, 255), outline=(254, 205, 211, 255), width=_s(1))
    canvas.alpha_composite(card_l)

    draw = ImageDraw.Draw(canvas)
    draw.text((t2_x1 + _s(80), cy + _s(33)), "02 // ELIMINATE", font=_load_font_ss("Poppins-Bold.ttf", 11), fill="#BE123C", anchor="mm")
    
    t2_lines = _wrap_text(draw, t2, _load_font_ss("Poppins-Bold.ttf", 19), tile_w - _s(40))
    t2_y = cy + _s(70)
    for l in t2_lines[:2]:
        draw.text((t2_x1 + _s(20), t2_y), l, font=_load_font_ss("Poppins-Bold.ttf", 19), fill="#0F172A")
        t2_y += _s(26)
    
    d2_lines = _wrap_text(draw, d2, _load_font_ss("Poppins-Regular.ttf", 14), tile_w - _s(40))
    d2_y = t2_y + _s(12)
    for l in d2_lines[:3]:
        draw.text((t2_x1 + _s(20), d2_y), l, font=_load_font_ss("Poppins-Regular.ttf", 14), fill="#475569")
        d2_y += _s(22)

    # Right Tile (03 // LEVERAGE)
    t3_x1 = t2_x2 + split_gap
    t3_x2 = sw - margin_x
    t3, d3 = parsed_pts[2]

    card_r = Image.new("RGBA", (sw, sh), (0, 0, 0, 0))
    cdr = ImageDraw.Draw(card_r)
    cdr.rounded_rectangle([t3_x1, cy, t3_x2, cy + b_split_h], radius=_s(22), fill=(240, 253, 244, 255), outline=(187, 247, 208, 255), width=_s(1.6))
    cdr.rounded_rectangle([t3_x1 + _s(20), cy + _s(18), t3_x1 + _s(148), cy + _s(48)], radius=_s(8), fill=(220, 252, 231, 255), outline=(187, 247, 208, 255), width=_s(1))
    canvas.alpha_composite(card_r)

    draw = ImageDraw.Draw(canvas)
    draw.text((t3_x1 + _s(84), cy + _s(33)), "03 // ACCELERATE", font=_load_font_ss("Poppins-Bold.ttf", 11), fill="#15803D", anchor="mm")

    t3_lines = _wrap_text(draw, t3, _load_font_ss("Poppins-Bold.ttf", 19), tile_w - _s(40))
    t3_y = cy + _s(70)
    for l in t3_lines[:2]:
        draw.text((t3_x1 + _s(20), t3_y), l, font=_load_font_ss("Poppins-Bold.ttf", 19), fill="#FFFFFF")
        t3_y += _s(26)

    d3_lines = _wrap_text(draw, d3, _load_font_ss("Poppins-Regular.ttf", 14), tile_w - _s(40))
    d3_y = t3_y + _s(12)
    for l in d3_lines[:3]:
        draw.text((t3_x1 + _s(20), d3_y), l, font=_load_font_ss("Poppins-Regular.ttf", 14), fill="#94A3B8")
        d3_y += _s(22)

    cy += b_split_h + _s(24)

    # 6. Dynamic Takeaway Banner
    takeaway_h = _s(68)
    draw.rounded_rectangle([margin_x, cy, sw - margin_x, cy + takeaway_h], radius=_s(16), fill=(12, 25, 98, 255), outline=(226, 232, 240, 255), width=_s(1.5))
    draw.rounded_rectangle([margin_x + _s(16), cy + _s(15), margin_x + _s(124), cy + _s(53)], radius=_s(8), fill=(234, 66, 53, 255), outline=(234, 66, 53, 255), width=_s(1))
    draw.text((margin_x + _s(70), cy + _s(34)), "TAKEAWAY", font=_load_font_ss("Poppins-Bold.ttf", 11), fill="#FFFFFF", anchor="mm")
    punchline_text = sub_text or "Solve one problem with excellence. Value beats feature bloat."
    p_lines = _wrap_text(draw, punchline_text, _load_font_ss("Poppins-SemiBold.ttf", 16), sw - margin_x * 2 - _s(150))
    draw.text((margin_x + _s(138), cy + takeaway_h // 2), p_lines[0] if p_lines else punchline_text, font=_load_font_ss("Poppins-SemiBold.ttf", 16), fill="#FFFFFF", anchor="lm")

    # 7. Author Block & CTA
    auth_y = sh - _s(190)
    draw.line([(margin_x, auth_y), (sw - margin_x, auth_y)], fill=_rgba("#1E2D54", 180), width=_s(1.5))
    draw.text((margin_x, auth_y + _s(26)), author or "Ashish Shah", font=_load_font_ss("Poppins-Bold.ttf", 22), fill="#FFFFFF")
    draw.text((margin_x, auth_y + _s(58)), author_role or "Managing Director · NCode Technologies", font=_load_font_ss("Poppins-Regular.ttf", 14.5), fill="#94A3B8")

    btn_w = _s(250)
    btn_h = _s(50)
    btn_x = sw - margin_x - btn_w
    btn_y = auth_y + _s(22)
    draw.rounded_rectangle([btn_x, btn_y, btn_x + btn_w, btn_y + btn_h], radius=_s(25), fill=_rgba("#0C1962", 255), outline=_rgba("#00E5FF", 160), width=_s(1.5))
    draw.text((btn_x + _s(24), btn_y + btn_h // 2), cta_text or "ncodetechnologies.com", font=_load_font_ss("Poppins-SemiBold.ttf", 14), fill="#FFFFFF", anchor="lm")
    _draw_button_arrow(draw, btn_x + btn_w - _s(30), btn_y + btn_h // 2, _s(7), color="#00E5FF", width=_s(2))

    # 8. Footer
    footer_y = sh - _s(65)
    draw.line([(margin_x, footer_y - _s(20)), (sw - margin_x, footer_y - _s(20))], fill=_rgba("#1E293B", 120), width=_s(1))
    draw.text((margin_x, footer_y), "ISO 9001:2015 Certified · 20+ Years Excellence in Software", font=_load_font_ss("Poppins-Regular.ttf", 13), fill="#64748B", anchor="lm")
    draw.text((sw - margin_x, footer_y), "@ncodetechnologiesinc", font=_load_font_ss("Poppins-SemiBold.ttf", 13), fill="#94A3B8", anchor="rm")

    return canvas.resize((W, H), Image.Resampling.LANCZOS).convert("RGB")


def _render_tech_blueprint(
    topic: str,
    tagline: str,
    badge: str = "CLOUD & DEVOPS",
    category: str = "INFRASTRUCTURE",
    headline: str = "",
    highlight_word: str = "",
    supporting_line: str = "",
    points: Sequence[Union[str, Tuple[str, ...], List[str]]] = (),
    author: str = "Ashish Shah",
    author_role: str = "Managing Director · NCode Technologies",
    cta_text: str = "ncodetechnologies.com",
    kicker: str = "",
) -> Image.Image:
    """Layout 3: Architectural HUD Grid & Engineering Blueprint.
    Features Obsidian cyber canvas, coordinate blueprint grid, corner HUD brackets,
    and a 3-tier architecture HUD stack (Ingestion, Core Logic, Scale/Resilience)
    with latency tags, status beacons, and engineering action bar.
    """
    sw, sh = W * SS, H * SS
    canvas = _vgrad(sw, sh, ["#FFFFFF", "#F8FAFC", "#F4F6F9"]).convert("RGBA")

    # Ambient deep tech glows
    glow_blue = _glow_disc(_s(950), "#1E40AF", alpha=45)
    canvas.alpha_composite(glow_blue, (_s(-200), _s(350)))
    glow_cyan = _glow_disc(_s(800), "#00E5FF", alpha=38)
    canvas.alpha_composite(glow_cyan, (sw - _s(650), _s(-120)))
    glow_emerald = _glow_disc(_s(650), "#10B981", alpha=25)
    canvas.alpha_composite(glow_emerald, (_s(150), sh - _s(600)))

    # Blueprint Coordinate Grid
    grid = Image.new("RGBA", (sw, sh), (0, 0, 0, 0))
    gdraw = ImageDraw.Draw(grid)
    grid_col = (0, 229, 255, 12)
    step = _s(54)
    for x in range(0, sw, step):
        gdraw.line([(x, 0), (x, sh)], fill=grid_col, width=1)
    for y in range(0, sh, step):
        gdraw.line([(0, y), (sw, y)], fill=grid_col, width=1)
    canvas.alpha_composite(grid)

    draw = ImageDraw.Draw(canvas)
    margin_x = _s(64)
    top_y = _s(68)

    # Crosshairs & Corner HUD Brackets
    _draw_crosshair(draw, margin_x // 2, top_y, _s(8), "#00E5FF")
    _draw_crosshair(draw, sw - margin_x // 2, top_y, _s(8), "#00E5FF")
    _draw_hud_brackets(draw, _s(36), _s(36), sw - _s(36), sh - _s(36), _s(24), "#00E5FF", width=_s(2))

    # Top Status Bar
    f_mono = _load_font_ss("Inter-Variable.ttf", 12)
    draw.text((margin_x, top_y - _s(16)), "[ SYS_ZONE: ARCH-07 // PROD-STABLE // LATENCY < 15ms ]", font=f_mono, fill="#64748B")

    # Logo
    logo_w = _s(170)
    if not _paste_logo(canvas, margin_x, top_y + _s(12), logo_w, max_h=_s(54), light_bg=True):
        f_brand = _load_font_ss("Poppins-Bold.ttf", 26)
        draw.text((margin_x, top_y + _s(12)), "NCODE", font=f_brand, fill="#00E5FF")

    # Status Beacon badge (Green pulse)
    status_x = sw - margin_x - _s(160)
    status_y = top_y + _s(14)
    draw.rounded_rectangle([status_x, status_y, status_x + _s(160), status_y + _s(34)], radius=_s(6), fill=_rgba("#061A24", 240), outline=_rgba("#10B981", 160), width=_s(1.5))
    draw.ellipse([status_x + _s(14), status_y + _s(12), status_x + _s(24), status_y + _s(22)], fill="#10B981")
    draw.text((status_x + _s(34), status_y + _s(17)), "SYS_ACTIVE", font=_load_font_ss("Inter-Variable.ttf", 11.5), fill="#10B981", anchor="lm")

    # Main HUD Container Frame
    card_x1 = margin_x
    card_y1 = _s(166)
    card_x2 = sw - margin_x
    card_y2 = sh - _s(146)
    card_w = card_x2 - card_x1

    card = Image.new("RGBA", (sw, sh), (0, 0, 0, 0))
    cdraw = ImageDraw.Draw(card)
    cdraw.rounded_rectangle([card_x1, card_y1, card_x2, card_y2], radius=_s(22), fill=(255, 255, 255, 255), outline=(226, 232, 240, 255), width=_s(2))
    canvas.alpha_composite(card)
    draw = ImageDraw.Draw(canvas)

    _draw_hud_brackets(draw, card_x1 + _s(12), card_y1 + _s(12), card_x2 - _s(12), card_y2 - _s(12), _s(18), "#0284C7", width=_s(1.5))

    cx = card_x1 + _s(48)
    content_w = card_w - _s(96)
    cy = card_y1 + _s(40)

    # Technical Category Kicker
    cat_text = kicker or badge or category or "CLOUD & DEVOPS ARCHITECTURE"
    clean_cat = re.sub(r"[^\w\s·•\-—/&,]", "", cat_text).strip().upper()
    draw.text((cx, cy), f"/// ARCHITECTURAL BRIEF: {clean_cat}", font=_load_font_ss("Inter-Variable.ttf", 13.5), fill="#0284C7")
    cy += _s(38)

    # Bold Headline
    headline_text = headline.strip() if headline else topic.strip()
    f_size = 44 if len(headline_text) <= 45 else (38 if len(headline_text) <= 75 else 32)
    f_headline = _load_font_ss("Poppins-Bold.ttf", f_size)
    lines = _wrap_text(draw, headline_text, f_headline, content_w)
    for line in lines[:3]:
        draw.text((cx, cy), line, font=f_headline, fill="#0C1962")
        cy += _s(f_size * 1.25)

    cy += _s(18)

    # Vertical cyan marker bar along tagline
    tag_content = supporting_line.strip() if supporting_line else (tagline.strip() if tagline and tagline != headline_text else "")
    if tag_content:
        f_tagline = _load_font_ss("Inter-Variable.ttf", 19)
        t_lines = _wrap_text(draw, tag_content, f_tagline, content_w - _s(28))
        tag_line_h = _s(27)
        total_tag_h = len(t_lines[:2]) * tag_line_h

        draw.rectangle([cx, cy + _s(2), cx + _s(4), cy + total_tag_h + _s(2)], fill="#EA4235")
        for line in t_lines[:2]:
            draw.text((cx + _s(20), cy), line, font=f_tagline, fill="#475569")
            cy += tag_line_h
        cy += _s(24)
    else:
        cy += _s(10)

    # 3-Tier Architecture HUD Stack (The Centerpiece)
    default_tiers = [
        ("01 // INGESTION & PIPELINE", "Event-driven edge routing with sub-millisecond data sanitization.", "< 12ms", "#00E5FF"),
        ("02 // CORE LOGIC & ACCELERATION", "High-throughput asynchronous workflows with guaranteed fault tolerance.", "99.99% SLA", "#38BDF8"),
        ("03 // RESILIENCE & SCALE", "Multi-region failover, self-healing nodes, and zero-downtime hot deploys.", "VERIFIED", "#10B981"),
    ]

    raw_pts = []
    if isinstance(points, str):
        if "|" in points:
            raw_pts = [p.strip() for p in points.split("|") if p.strip()]
        elif "\n" in points:
            raw_pts = [p.strip() for p in points.splitlines() if p.strip()]
        else:
            raw_pts = [points.strip()]
    elif points:
        raw_pts = list(points)

    parsed_tiers = []
    tier_meta = [
        ("LAYER 01 // INGESTION", "< 12ms", "#00E5FF"),
        ("LAYER 02 // PROCESSING", "99.99% SLA", "#38BDF8"),
        ("LAYER 03 // DEPLOYMENT", "PROD-READY", "#10B981"),
    ]

    for idx, meta in enumerate(tier_meta):
        if idx < len(raw_pts):
            t, d = _parse_point_item(raw_pts[idx])
            if not d:
                d = "Architected for high concurrency and mission-critical enterprise reliability."
            parsed_tiers.append((t, d, meta[0], meta[1], meta[2]))
        else:
            dt = default_tiers[idx]
            parsed_tiers.append((dt[0], dt[1], meta[0], dt[2], dt[3]))

    # Calculate tier card height based on remaining space
    avail_stack_h = (card_y2 - _s(140)) - cy
    tier_gap = _s(20)
    tier_h = min(_s(150), (avail_stack_h - tier_gap * 2) // 3)

    f_tier_meta = _load_font_ss("Inter-Variable.ttf", 12)
    f_tier_title = _load_font_ss("Poppins-Bold.ttf", 19)
    f_tier_desc = _load_font_ss("Inter-Variable.ttf", 14.5)

    for idx, (t_title, t_desc, layer_label, sla_tag, accent_col) in enumerate(parsed_tiers):
        ty1 = cy
        ty2 = ty1 + tier_h

        # Tier glass card
        tcard = Image.new("RGBA", (sw, sh), (0, 0, 0, 0))
        tcdraw = ImageDraw.Draw(tcard)
        tcdraw.rounded_rectangle([cx, ty1, cx + content_w, ty2], radius=_s(14), fill=_rgba("#0B162E", 235), outline=_rgba(accent_col, 120), width=_s(1.6))
        # Left accent notch
        tcdraw.rounded_rectangle([cx, ty1 + _s(14), cx + _s(6), ty2 - _s(14)], radius=_s(3), fill=_rgba(accent_col, 255))
        canvas.alpha_composite(tcard)
        draw = ImageDraw.Draw(canvas)

        # Meta header line: Layer Label + SLA Tag
        tx = cx + _s(28)
        draw.text((tx, ty1 + _s(16)), layer_label, font=f_tier_meta, fill=accent_col)
        draw.text((cx + content_w - _s(24), ty1 + _s(16)), f"[ {sla_tag} ]", font=f_tier_meta, fill="#64748B", anchor="ra")

        # Title
        t_lines = _wrap_text(draw, t_title, f_tier_title, content_w - _s(56))
        draw.text((tx, ty1 + _s(42)), t_lines[0] if t_lines else t_title, font=f_tier_title, fill="#FFFFFF")

        # Description
        d_lines = _wrap_text(draw, t_desc, f_tier_desc, content_w - _s(56))
        d_y = ty1 + _s(78)
        for dln in d_lines[:2]:
            draw.text((tx, d_y), dln, font=f_tier_desc, fill="#94A3B8")
            d_y += _s(24)

        # Connecting circuit line between cards
        if idx < 2:
            conn_x = cx + _s(38)
            draw.line([(conn_x, ty2), (conn_x, ty2 + tier_gap)], fill=_rgba("#00E5FF", 180), width=_s(2))
            draw.ellipse([conn_x - _s(3), ty2 + tier_gap // 2 - _s(3), conn_x + _s(3), ty2 + tier_gap // 2 + _s(3)], fill="#00E5FF")

        cy = ty2 + tier_gap

    # Telemetry HUD Strip
    telem_y = cy + _s(10)
    telem_h = _s(44)
    draw.rounded_rectangle([cx, telem_y, cx + content_w, telem_y + telem_h], radius=_s(8), fill=_rgba("#061022", 200), outline=_rgba("#1E2D54", 120), width=_s(1))
    f_telem = _load_font_ss("Inter-Variable.ttf", 11.5)
    draw.text((cx + _s(20), telem_y + telem_h // 2), "[ TELEMETRY ]", font=f_telem, fill="#00E5FF", anchor="lm")
    draw.text((cx + _s(140), telem_y + telem_h // 2), "THROUGHPUT: 10K+ REQ/S  •  UPTIME: 99.99% SLA  •  SOC2 / ISO 9001", font=f_telem, fill="#64748B", anchor="lm")

    # Action terminal prompt
    act_y = card_y2 - _s(64)
    draw.rounded_rectangle([cx, act_y, cx + content_w, act_y + _s(46)], radius=_s(8), fill=_rgba("#0A1428", 240), outline=_rgba("#00E5FF", 80), width=_s(1))
    draw.text((cx + _s(20), act_y + _s(23)), f"> SYSTEM AUDIT: DM 'INFRA' OR VISIT {cta_text.upper()}", font=_load_font_ss("Inter-Variable.ttf", 13), fill="#00E5FF", anchor="lm")
    _draw_button_arrow(draw, cx + content_w - _s(26), act_y + _s(23), _s(6), color="#00E5FF", width=_s(2))

    # Bottom Branding Footer
    footer_y = sh - _s(76)
    draw.text((margin_x, footer_y), "NCODE ENGINEERING · HIGH-RELIABILITY SYSTEMS · ISO 9001:2015", font=_load_font_ss("Inter-Variable.ttf", 13), fill="#64748B", anchor="lm")
    draw.text((sw - margin_x, footer_y), "@ncodetechnologiesinc", font=_load_font_ss("Inter-Variable.ttf", 13), fill="#94A3B8", anchor="rm")

    return canvas.resize((W, H), Image.Resampling.LANCZOS).convert("RGB")


def _render_editorial_bold(
    topic: str,
    tagline: str,
    badge: str = "STRATEGIC BRIEF",
    category: str = "EXECUTIVE LEADERSHIP",
    headline: str = "",
    highlight_word: str = "",
    supporting_line: str = "",
    points: Sequence[Union[str, Tuple[str, ...], List[str]]] = (),
    author: str = "Ashish Shah",
    author_role: str = "Managing Director · NCode Technologies",
    cta_text: str = "ncodetechnologies.com",
    kicker: str = "",
) -> Image.Image:
    """Layout 4: Swiss/Vercel High-Contrast Editorial Punch.
    Combines oversized typography, editorial pull-quote manifesto block,
    3 numbered strategic principles, and founder verification seal.
    """
    sw, sh = W * SS, H * SS
    canvas = Image.new("RGBA", (sw, sh), (255, 255, 255, 255))

    # Focus glow behind headline & manifesto
    glow_center = _glow_disc(_s(1100), "#FF5440", alpha=12, power=2.8)
    canvas.alpha_composite(glow_center, ((sw - _s(1100)) // 2, _s(280)))
    glow_cyan = _glow_disc(_s(850), "#00E5FF", alpha=28, power=2.2)
    canvas.alpha_composite(glow_cyan, (sw - _s(700), sh - _s(750)))

    _draw_dot_matrix(canvas, step=48, dot_r=1.5, alpha=10)

    draw = ImageDraw.Draw(canvas)
    margin_x = _s(68)
    top_y = _s(70)

    # 1. Logo
    logo_w = _s(170)
    if not _paste_logo(canvas, margin_x, top_y, logo_w, max_h=_s(54), light_bg=True):
        f_brand = _load_font_ss("Poppins-Bold.ttf", 26)
        draw.text((margin_x, top_y + _s(6)), "NCODE", font=f_brand, fill="#00E5FF")

    # 2. Index Number
    f_idx = _load_font_ss("Poppins-Bold.ttf", 13)
    idx_text = "VOL. 01 // STRATEGIC PLAYBOOK"
    draw.text((sw - margin_x, top_y + _s(14)), idx_text, font=f_idx, fill="#94A3B8", anchor="rm")

    # Hairline divider
    draw.line([(margin_x, top_y + _s(54)), (sw - margin_x, top_y + _s(54))], fill=_rgba("#1E293B", 180), width=_s(1.5))

    cy = top_y + _s(86)
    content_w = sw - margin_x * 2

    # 3. Category & Indicator
    dot_r = _s(4)
    draw.ellipse([margin_x, cy + _s(8) - dot_r, margin_x + dot_r * 2, cy + _s(8) + dot_r], fill="#FF5440")
    cat_text = kicker or badge or category or "EXECUTIVE LEADERSHIP"
    clean_cat = re.sub(r"[^\w\s·•\-—/&,]", "", cat_text).strip().upper()
    draw_tracked_text(draw, margin_x + _s(18), cy + _s(8), clean_cat, _load_font_ss("Poppins-SemiBold.ttf", 14), "#00E5FF", tracking=_s(2), anchor="lm")
    cy += _s(44)

    # 4. Bold Headline
    headline_text = headline.strip() if headline else topic.strip()
    f_size = 46 if len(headline_text) <= 45 else (38 if len(headline_text) <= 75 else 32)
    f_headline = _load_font_ss("Poppins-Bold.ttf", f_size)
    lines = _wrap_text(draw, headline_text, f_headline, content_w)
    for line in lines[:3]:
        draw.text((margin_x, cy), line, font=f_headline, fill="#FFFFFF")
        cy += _s(f_size * 1.25)

    cy += _s(16)

    # 5. Editorial Pull-Quote / Tagline Container
    tag_content = supporting_line.strip() if supporting_line else (tagline.strip() if tagline and tagline != headline_text else "")
    if tag_content:
        clean_tag = tag_content.strip("'\"")
        f_tag = _load_font_ss("DMSerifDisplay-Italic.ttf", 26)
        t_lines = _wrap_text(draw, f'"{clean_tag}"', f_tag, content_w - _s(56))
        tag_box_h = len(t_lines[:2]) * _s(36) + _s(28)

        draw.rounded_rectangle([margin_x, cy, margin_x + content_w, cy + tag_box_h], radius=_s(14), fill=_rgba("#0D1A38", 220), outline=_rgba("#FF5440", 120), width=_s(1.5))
        draw.rectangle([margin_x, cy + _s(8), margin_x + _s(5), cy + tag_box_h - _s(8)], fill="#FF5440")

        ty = cy + _s(14)
        for line in t_lines[:2]:
            draw.text((margin_x + _s(28), ty), line, font=f_tag, fill="#F8FAFC")
            ty += _s(36)

        cy += tag_box_h + _s(30)
    else:
        # Accent Bar
        draw.rectangle([margin_x, cy, margin_x + _s(100), cy + _s(5)], fill="#FF5440")
        cy += _s(30)

    # 6. The 3 Numbered Manifesto Principles (Ledger Stack)
    default_principles = [
        ("Say what you do.", "Direct capability over marketing buzzwords. No room for ambiguity."),
        ("Say who it's for.", "Specific resonance beats broad indifference. Speak directly to the buyer."),
        ("Say it simply.", "If your team cannot repeat the core value, your customer never will."),
    ]

    raw_pts = []
    if isinstance(points, str):
        if "|" in points:
            raw_pts = [p.strip() for p in points.split("|") if p.strip()]
        elif "\n" in points:
            raw_pts = [p.strip() for p in points.splitlines() if p.strip()]
        else:
            raw_pts = [points.strip()]
    elif points:
        raw_pts = list(points)

    parsed_pts = []
    for idx in range(3):
        if idx < len(raw_pts):
            parsed_pts.append(_parse_point_item(raw_pts[idx]))
        else:
            parsed_pts.append(default_principles[idx])

    sig_y = sh - _s(170)
    avail_stack_h = (sig_y - _s(95)) - cy
    row_gap = _s(16)
    row_h = min(_s(148), (avail_stack_h - row_gap * 2) // 3)

    f_num = _load_font_ss("Poppins-Bold.ttf", 24)
    f_pt_title = _load_font_ss("Poppins-Bold.ttf", 19)
    f_pt_desc = _load_font_ss("DMSans-Variable.ttf", 15)

    for idx, (p_title, p_desc) in enumerate(parsed_pts[:3], start=1):
        ry1 = cy
        ry2 = ry1 + row_h

        # Subtle row background
        draw.rounded_rectangle([margin_x, ry1, margin_x + content_w, ry2], radius=_s(14), fill=_rgba("#0B152E", 210), outline=_rgba("#1E2D54", 140), width=_s(1.2))

        # Number in Coral
        draw.text((margin_x + _s(26), ry1 + _s(24)), f"0{idx}", font=f_num, fill="#FF5440")

        # Title & detail
        tx = margin_x + _s(86)
        tw = content_w - _s(110)
        t_lines = _wrap_text(draw, p_title, f_pt_title, tw)
        draw.text((tx, ry1 + _s(20)), t_lines[0] if t_lines else p_title, font=f_pt_title, fill="#FFFFFF")

        if not p_desc:
            p_desc = "Execution standard designed for durable enterprise authority."
        d_lines = _wrap_text(draw, p_desc, f_pt_desc, tw)
        d_y = ry1 + _s(54)
        for dln in d_lines[:2]:
            draw.text((tx, d_y), dln, font=f_pt_desc, fill="#94A3B8")
            d_y += _s(24)

        cy = ry2 + row_gap

    # Takeaway Banner
    cy += _s(4)
    tk_h = _s(58)
    draw.rounded_rectangle([margin_x, cy, sw - margin_x, cy + tk_h], radius=_s(12), fill=_rgba("#081224", 230), outline=_rgba("#FF5440", 90), width=_s(1))
    draw.rounded_rectangle([margin_x + _s(14), cy + _s(12), margin_x + _s(118), cy + _s(46)], radius=_s(6), fill=_rgba("#220A10", 255), outline=_rgba("#FF5440", 140), width=_s(1))
    draw.text((margin_x + _s(66), cy + _s(29)), "TAKEAWAY", font=_load_font_ss("Poppins-Bold.ttf", 10.5), fill="#FF5440", anchor="mm")
    tk_msg = tag_content or "Direct capability over marketing noise. Solve one problem with excellence."
    tk_lines = _wrap_text(draw, tk_msg, _load_font_ss("Poppins-SemiBold.ttf", 15), sw - margin_x * 2 - _s(140))
    draw.text((margin_x + _s(132), cy + tk_h // 2), tk_lines[0] if tk_lines else tk_msg, font=_load_font_ss("Poppins-SemiBold.ttf", 15), fill="#F8FAFC", anchor="lm")

    # 7. Editorial Signature & CTA Block
    draw.line([(margin_x, sig_y), (sw - margin_x, sig_y)], fill=_rgba("#1E293B", 180), width=_s(1.5))

    author_name = author or "Ashish Shah"
    author_title = author_role or "Managing Director · NCode Technologies"
    draw.text((margin_x, sig_y + _s(16)), author_name, font=_load_font_ss("Poppins-Bold.ttf", 20), fill="#FFFFFF")
    draw.text((margin_x, sig_y + _s(44)), author_title, font=_load_font_ss("Poppins-Regular.ttf", 14), fill="#94A3B8")

    # CTA Button
    btn_w = _s(240)
    btn_h = _s(48)
    btn_x = sw - margin_x - btn_w
    btn_y = sig_y + _s(16)
    draw.rounded_rectangle([btn_x, btn_y, btn_x + btn_w, btn_y + btn_h], radius=_s(24), fill=_rgba("#0C1962", 255), outline=_rgba("#00E5FF", 160), width=_s(1.5))
    draw.text((btn_x + _s(20), btn_y + btn_h // 2), cta_text or "ncodetechnologies.com", font=_load_font_ss("Poppins-SemiBold.ttf", 13.5), fill="#FFFFFF", anchor="lm")
    _draw_button_arrow(draw, btn_x + btn_w - _s(26), btn_y + btn_h // 2, _s(6), color="#00E5FF", width=_s(2))

    # 8. Bottom Footer
    footer_y = sh - _s(64)
    draw.text((margin_x, footer_y), "NCode Technologies · Strategy & Architecture · ISO 9001:2015", font=_load_font_ss("Poppins-Regular.ttf", 13), fill="#64748B", anchor="lm")
    draw.text((sw - margin_x, footer_y), "@ncodetechnologiesinc", font=_load_font_ss("Poppins-SemiBold.ttf", 13), fill="#94A3B8", anchor="rm")

    return canvas.resize((W, H), Image.Resampling.LANCZOS).convert("RGB")


def _render_stat_spotlight(
    topic: str,
    tagline: str,
    badge: str = "BENCHMARK",
    category: str = "ENTERPRISE METRIC",
    headline: str = "",
    highlight: str = "",
    highlight_word: str = "",
    supporting_line: str = "",
    points: Sequence[Union[str, Tuple[str, ...], List[str]]] = (),
    author: str = "Ashish Shah",
    author_role: str = "Managing Director · NCode Technologies",
    cta_text: str = "ncodetechnologies.com",
    kicker: str = "",
) -> Image.Image:
    """Layout 5: High-Impact Data Metric & Benchmark Spotlight.
    Displays a commanding hero stat card with cyan glow bloom, alongside a 3-pillar
    benchmark diagnostic card stack and verification badge.
    """
    sw, sh = W * SS, H * SS
    canvas = _vgrad(sw, sh, ["#FFFFFF", "#F8FAFC", "#F4F6F9"]).convert("RGBA")

    # Metric extraction
    metric_val = highlight.strip() if highlight else ""
    metric_label = "KEY BENCHMARK"
    if not metric_val:
        metric_info = _extract_metric(topic) or _extract_metric(tagline) or ("20+", "YEARS EXCELLENCE")
        metric_val, metric_label = metric_info

    glow_stat = _glow_disc(_s(1000), "#00E5FF", alpha=60, power=2.0)
    canvas.alpha_composite(glow_stat, (_s(60), _s(120)))
    glow_coral = _glow_disc(_s(800), "#FF5440", alpha=38)
    canvas.alpha_composite(glow_coral, (sw - _s(650), sh - _s(650)))

    _draw_dot_matrix(canvas, step=46, dot_r=1.5, alpha=14)

    draw = ImageDraw.Draw(canvas)
    margin_x = _s(64)
    top_y = _s(70)

    # 1. Logo
    logo_w = _s(170)
    if not _paste_logo(canvas, margin_x, top_y, logo_w, max_h=_s(54), light_bg=True):
        f_brand = _load_font_ss("Poppins-Bold.ttf", 26)
        draw.text((margin_x, top_y + _s(6)), "NCODE", font=f_brand, fill="#00E5FF")

    # 2. Metric Badge
    m_badge_w = _s(160)
    draw.rounded_rectangle([sw - margin_x - m_badge_w, top_y + _s(4), sw - margin_x, top_y + _s(38)], radius=_s(17), fill=_rgba("#0C1A36", 240), outline=_rgba("#00E5FF", 140), width=_s(1.5))
    draw.text((sw - margin_x - m_badge_w / 2, top_y + _s(21)), "DATA PROOF", font=_load_font_ss("Poppins-Bold.ttf", 13), fill="#00E5FF", anchor="mm")

    # 3. Hero Stat Container Card (Top Half)
    card_w = sw - margin_x * 2
    stat_y1 = _s(166)
    stat_y2 = _s(480)

    # Shadow
    shadow = Image.new("RGBA", (sw, sh), (0, 0, 0, 0))
    sdraw = ImageDraw.Draw(shadow)
    sdraw.rounded_rectangle([margin_x + _s(6), stat_y1 + _s(12), margin_x + card_w - _s(6), stat_y2 + _s(14)], radius=_s(26), fill=(0, 0, 0, 160))
    shadow = shadow.filter(ImageFilter.GaussianBlur(_s(20)))
    canvas.alpha_composite(shadow)

    card = Image.new("RGBA", (sw, sh), (0, 0, 0, 0))
    cdraw = ImageDraw.Draw(card)
    cdraw.rounded_rectangle([margin_x, stat_y1, margin_x + card_w, stat_y2], radius=_s(24), fill=(255, 255, 255, 255), outline=(226, 232, 240, 255), width=_s(2))
    # Subtle inner top border
    cdraw.rounded_rectangle([margin_x + _s(20), stat_y1 + _s(14), margin_x + card_w - _s(20), stat_y1 + _s(16)], radius=_s(1), fill=_rgba("#00E5FF", 80))
    canvas.alpha_composite(card)
    draw = ImageDraw.Draw(canvas)

    # Large Stat Number
    stat_font_size = 96 if len(metric_val) <= 5 else (78 if len(metric_val) <= 8 else 58)
    f_stat = _load_font_ss("Poppins-Bold.ttf", stat_font_size)
    draw.text((margin_x + _s(48), stat_y1 + _s(34)), metric_val, font=f_stat, fill="#0C1962")

    # Stat Label & Delta pill
    f_lbl = _load_font_ss("Poppins-Bold.ttf", 18)
    draw.text((margin_x + _s(48), stat_y2 - _s(80)), metric_label.upper(), font=f_lbl, fill="#0C1962")

    # Delta badge in top right of stat card
    draw.rounded_rectangle([margin_x + card_w - _s(220), stat_y1 + _s(36), margin_x + card_w - _s(40), stat_y1 + _s(74)], radius=_s(19), fill=_rgba("#0E2A2A", 240), outline=_rgba("#10B981", 140), width=_s(1.5))
    draw.text((margin_x + card_w - _s(130), stat_y1 + _s(55)), "VERIFIED AUDIT", font=_load_font_ss("Poppins-Bold.ttf", 12), fill="#10B981", anchor="mm")

    f_substat = _load_font_ss("DMSans-Variable.ttf", 15)
    draw.text((margin_x + _s(48), stat_y2 - _s(44)), "Measured across production deployments & active enterprise SLAs.", font=f_substat, fill="#64748B")

    # 4. Lower Benchmark Diagnostic Container (Bottom Half)
    bot_y1 = _s(506)
    bot_y2 = sh - _s(150)
    bcard = Image.new("RGBA", (sw, sh), (0, 0, 0, 0))
    bcdraw = ImageDraw.Draw(bcard)
    bcdraw.rounded_rectangle([margin_x, bot_y1, margin_x + card_w, bot_y2], radius=_s(24), fill=(255, 255, 255, 255), outline=(226, 232, 240, 255), width=_s(2))
    canvas.alpha_composite(bcard)
    draw = ImageDraw.Draw(canvas)

    cy = bot_y1 + _s(40)
    cx = margin_x + _s(44)
    content_w = card_w - _s(88)

    # Category Kicker
    cat_text = kicker or badge or category or "ENTERPRISE BENCHMARK"
    clean_cat = re.sub(r"[^\w\s·•\-—/&,]", "", cat_text).strip().upper()
    draw.text((cx, cy), f"DATA PROOF // {clean_cat}", font=_load_font_ss("Poppins-SemiBold.ttf", 13.5), fill="#38BDF8")
    cy += _s(36)

    # Headline
    headline_text = headline.strip() if headline else topic.strip()
    f_size = 38 if len(headline_text) <= 50 else (32 if len(headline_text) <= 80 else 28)
    f_headline = _load_font_ss("Poppins-Bold.ttf", f_size)
    lines = _wrap_text(draw, headline_text, f_headline, content_w)
    for line in lines[:2]:
        draw.text((cx, cy), line, font=f_headline, fill="#0C1962")
        cy += _s(f_size * 1.25)

    cy += _s(12)

    # Tagline
    tag_content = supporting_line.strip() if supporting_line else (tagline.strip() if tagline and tagline != headline_text else "")
    if tag_content:
        f_tagline = _load_font_ss("DMSans-Variable.ttf", 18)
        t_lines = _wrap_text(draw, tag_content, f_tagline, content_w)
        for line in t_lines[:2]:
            draw.text((cx, cy), line, font=f_tagline, fill="#CBD5E1")
            cy += _s(26)
        cy += _s(16)
    else:
        cy += _s(6)

    # 5. The 3 Diagnostic Benchmark Audit Cards
    default_benchmarks = [
        ("01 // DISCOVERY", "Identify silent bottlenecks and redundant manual steps.", "#00E5FF"),
        ("02 // EXECUTION", "Deploy production-grade architecture with zero downtime.", "#38BDF8"),
        ("03 // RETENTION", "Deliver measurable impact, speed, and user trust.", "#10B981"),
    ]

    raw_pts = []
    if isinstance(points, str):
        if "|" in points:
            raw_pts = [p.strip() for p in points.split("|") if p.strip()]
        elif "\n" in points:
            raw_pts = [p.strip() for p in points.splitlines() if p.strip()]
        else:
            raw_pts = [points.strip()]
    elif points:
        raw_pts = list(points)

    parsed_pts = []
    labels = ["01 // DISCOVERY", "02 // EXECUTION", "03 // RETENTION"]
    accents = ["#00E5FF", "#38BDF8", "#10B981"]
    for idx in range(3):
        if idx < len(raw_pts):
            t, d = _parse_point_item(raw_pts[idx])
            if not d:
                d = "Measurable enterprise performance standard."
            parsed_pts.append((labels[idx], t, d, accents[idx]))
        else:
            db = default_benchmarks[idx]
            parsed_pts.append((db[0], db[1], "", db[2]))

    avail_h = (bot_y2 - _s(80)) - cy
    bench_gap = _s(14)
    bench_h = min(_s(132), (avail_h - bench_gap * 2) // 3)

    f_b_lbl = _load_font_ss("Poppins-Bold.ttf", 12)
    f_b_txt = _load_font_ss("Poppins-Bold.ttf", 18.5)
    f_b_sub = _load_font_ss("DMSans-Variable.ttf", 14.5)

    for b_lbl, b_title, b_sub, b_col in parsed_pts[:3]:
        by1 = cy
        by2 = by1 + bench_h

        draw.rounded_rectangle([cx, by1, cx + content_w, by2], radius=_s(12), fill=_rgba("#070E22", 230), outline=_rgba(b_col, 95), width=_s(1.2))
        # Left accent dot
        draw.ellipse([cx + _s(18), by1 + _s(18), cx + _s(26), by1 + _s(26)], fill=b_col)
        draw.text((cx + _s(36), by1 + _s(15)), b_lbl, font=f_b_lbl, fill=b_col)

        # Title
        b_lines = _wrap_text(draw, b_title, f_b_txt, content_w - _s(56))
        draw.text((cx + _s(36), by1 + _s(38)), b_lines[0] if b_lines else b_title, font=f_b_txt, fill="#FFFFFF")

        if not b_sub:
            b_sub = "Enterprise production reliability benchmark."
        s_lines = _wrap_text(draw, b_sub, f_b_sub, content_w - _s(56))
        s_y = by1 + _s(68)
        for sln in s_lines[:2]:
            draw.text((cx + _s(36), s_y), sln, font=f_b_sub, fill="#94A3B8")
            s_y += _s(22)

        cy = by2 + bench_gap

    # Action prompt banner
    act_y = bot_y2 - _s(60)
    draw.rounded_rectangle([cx, act_y, cx + content_w, bot_y2 - _s(14)], radius=_s(8), fill=_rgba("#060C1B", 240), outline=_rgba("#00E5FF", 90), width=_s(1))
    draw.text((cx + _s(20), act_y + _s(23)), f"AUDIT YOUR ARCHITECTURE: {cta_text.upper()}", font=_load_font_ss("Poppins-SemiBold.ttf", 13), fill="#00E5FF", anchor="lm")
    _draw_button_arrow(draw, cx + content_w - _s(24), act_y + _s(23), _s(6), color="#00E5FF", width=_s(2))

    # Bottom Branding Footer
    footer_y = sh - _s(75)
    draw.text((margin_x, footer_y), "NCode Technologies · Results Driven Technology · ISO 9001:2015", font=_load_font_ss("Poppins-Regular.ttf", 13), fill="#64748B", anchor="lm")
    draw.text((sw - margin_x, footer_y), "@ncodetechnologiesinc", font=_load_font_ss("Poppins-SemiBold.ttf", 13), fill="#94A3B8", anchor="rm")

    return canvas.resize((W, H), Image.Resampling.LANCZOS).convert("RGB")


def _render_minimal_luxury(
    topic: str,
    tagline: str,
    badge: str = "EXCELLENCE",
    category: str = "GROWTH PILLAR",
    points: Sequence[str] = (),
    author: str = "",
    author_role: str = "",
    photo_path: Optional[str] = None,
    highlight: str = "",
    headline: str = "",
    highlight_word: str = "",
    supporting_line: str = "",
    cta_text: str = "ncodetechnologies.com",
    kicker: str = "",
) -> Image.Image:
    """Layout 6: Midnight Dark Luxury with Amber/Cyan Diffusion."""
    sw, sh = W * SS, H * SS
    canvas = Image.new("RGBA", (sw, sh), (255, 255, 255, 255))

    glow_amber = _glow_disc(_s(950), "#FFB020", alpha=42, power=2.4)
    canvas.alpha_composite(glow_amber, (sw - _s(700), _s(-150)))

    glow_cyan = _glow_disc(_s(1050), "#00E5FF", alpha=38, power=2.2)
    canvas.alpha_composite(glow_cyan, (_s(-250), sh - _s(800)))

    _draw_dot_matrix(canvas, step=46, dot_r=1.5, alpha=12)

    draw = ImageDraw.Draw(canvas)
    margin_x = _s(68)
    top_y = _s(72)

    logo_w = _s(170)
    if not _paste_logo(canvas, margin_x, top_y, logo_w, max_h=_s(40)):
        f_brand = _load_font_ss("Poppins-Bold.ttf", 26)
        draw.text((margin_x, top_y + _s(6)), "NCODE", font=f_brand, fill="#00E5FF")

    raw_badge = badge or "THOUGHTFUL REFLECTION"
    clean_badge = re.sub(r"[^\w\s·•\-—/&,]", "", raw_badge).strip().upper() or "THOUGHTFUL REFLECTION"
    draw_tracked_text(draw, sw - margin_x, top_y + _s(18), clean_badge, _load_font_ss("Poppins-SemiBold.ttf", 13), "#FFB020", tracking=_s(2), anchor="rm")

    card_x1 = margin_x
    card_y1 = _s(160)
    card_x2 = sw - margin_x
    card_y2 = sh - _s(150)
    card_w = card_x2 - card_x1

    draw.rounded_rectangle([card_x1, card_y1, card_x2, card_y2], radius=_s(28), fill=(255, 255, 255, 255), outline=(226, 232, 240, 255), width=_s(1.8))

    cx = card_x1 + _s(64)
    cy = card_y1 + _s(64)
    content_w = card_w - _s(128)

    raw_cat = category or "LEADERSHIP & CULTURE"
    cat_str = re.sub(r"[^\w\s·•\-—/&,]", "", raw_cat).strip().upper() or "LEADERSHIP & CULTURE"
    draw_tracked_text(draw, cx, cy, cat_str, _load_font_ss("Poppins-SemiBold.ttf", 14), "#0C1962", tracking=_s(2.5), anchor="lm")
    cy += _s(54)

    words = topic.strip().split()
    headline_text = " ".join(words)
    f_size = 50 if len(headline_text) <= 60 else (42 if len(headline_text) <= 90 else 34)
    f_headline = _load_font_ss("DMSerifDisplay-Regular.ttf", f_size)
    lines = _wrap_text(draw, headline_text, f_headline, content_w)
    for line in lines[:3]:
        draw.text((cx, cy), line, font=f_headline, fill="#0C1962")
        cy += _s(f_size * 1.28)

    cy += _s(20)

    # Amber Accent Line
    draw.rectangle([cx, cy, cx + _s(140), cy + _s(5)], fill="#EA4235")
    cy += _s(44)

    # Hero Tagline Quote in frosted callout container
    if tagline and tagline.strip():
        clean_tag = tagline.strip().strip("'\"")
        tag_text = f"“{clean_tag}”"
        f_tag = _load_font_ss("DMSerifDisplay-Italic.ttf", 38)
        tag_lines = _wrap_text(draw, tag_text, f_tag, content_w - _s(64))
        tag_h = len(tag_lines) * _s(50) + _s(40)
        box_y1 = cy
        box_y2 = box_y1 + tag_h

        draw.rounded_rectangle([cx, box_y1, cx + content_w, box_y2], radius=_s(16), fill=(254, 243, 199, 255), outline=(253, 230, 138, 255), width=_s(1.5))
        ty = box_y1 + _s(20)
        for tln in tag_lines:
            draw.text((cx + _s(32), ty), tln, font=f_tag, fill="#B45309")
            ty += _s(50)
        cy = box_y2 + _s(44)

    # Takeaway reflection pillars
    if points:
        f_pt_lbl = _load_font_ss("Poppins-SemiBold.ttf", 13)
        draw_tracked_text(draw, cx, cy, "CORE REFLECTIONS", f_pt_lbl, "#94A3B8", tracking=_s(2), anchor="lm")
        cy += _s(36)

        raw_pts = list(points)[:3] if points else []
        f_pt_t = _load_font_ss("DMSans-Variable.ttf", 20)
        f_pt_d = _load_font_ss("DMSans-Variable.ttf", 14.5)
        for pt in raw_pts:
            t_str, d_str = _parse_point_item(pt)
            pill_h = _s(96) if d_str else _s(68)
            draw.rounded_rectangle([cx, cy, cx + content_w, cy + pill_h], radius=_s(14), fill=(248, 250, 252, 255), outline=(226, 232, 240, 255), width=_s(1.2))
            dot_cx = cx + _s(24)
            dot_cy = cy + _s(32) if d_str else cy + pill_h // 2
            draw.ellipse([dot_cx - _s(5), dot_cy - _s(5), dot_cx + _s(5), dot_cy + _s(5)], fill="#EA4235")
            t_lines = _wrap_text(draw, t_str, f_pt_t, content_w - _s(56))
            draw.text((cx + _s(44), dot_cy), t_lines[0] if t_lines else t_str, font=f_pt_t, fill="#1E293B", anchor="lm")
            if d_str:
                d_lines = _wrap_text(draw, d_str, f_pt_d, content_w - _s(56))
                draw.text((cx + _s(44), cy + _s(62)), d_lines[0] if d_lines else d_str, font=f_pt_d, fill="#64748B")
            cy += pill_h + _s(16)

        # Reflection Essence Callout
        ess_h = _s(56)
        draw.rounded_rectangle([cx, cy + _s(4), cx + content_w, cy + _s(4) + ess_h], radius=_s(12), fill=(12, 25, 98, 255), outline=(226, 232, 240, 255), width=_s(1))
        draw.rounded_rectangle([cx + _s(12), cy + _s(14), cx + _s(104), cy + _s(46)], radius=_s(6), fill=(234, 66, 53, 255), outline=(234, 66, 53, 255), width=_s(1))
        draw.text((cx + _s(58), cy + _s(30)), "ESSENCE", font=_load_font_ss("Poppins-Bold.ttf", 10.5), fill="#FFFFFF", anchor="mm")
        ess_text = tagline.strip() if tagline else "Build with clarity, focus, and quiet confidence."
        ess_lines = _wrap_text(draw, ess_text, _load_font_ss("DMSans-Variable.ttf", 15), content_w - _s(130))
        draw.text((cx + _s(118), cy + _s(4) + ess_h // 2), ess_lines[0] if ess_lines else ess_text, font=_load_font_ss("DMSans-Variable.ttf", 15), fill="#FFFFFF", anchor="lm")

    # Bottom Signature Block
    sig_y = card_y2 - _s(104)
    draw.line([(cx, sig_y), (card_x2 - _s(64), sig_y)], fill=(226, 232, 240, 255), width=_s(1.5))

    author_name = author.strip() if author else "Ashish Shah"
    author_title = author_role.strip() if author_role else "Managing Director · NCode Technologies"

    av_x = cx
    av_size = _s(64)
    av_y = sig_y + _s(18)
    av_placed = False

    resolved_photo = None
    if photo_path:
        cand = Path(photo_path)
        if not cand.is_absolute():
            for base in [ROOT, ROOT / "assets", ROOT / "assets" / "images"]:
                if (base / cand).exists():
                    resolved_photo = base / cand
                    break
        elif cand.exists():
            resolved_photo = cand

    if resolved_photo and resolved_photo.exists():
        try:
            with Image.open(resolved_photo) as pimg:
                pim = pimg.convert("RGBA")
                pim_fit = ImageOps.fit(pim, (av_size, av_size), centering=(0.5, 0.3))
                mask_circle = Image.new("L", (av_size, av_size), 0)
                mdraw = ImageDraw.Draw(mask_circle)
                mdraw.ellipse([0, 0, av_size, av_size], fill=255)
                pim_fit.putalpha(mask_circle)
                canvas.alpha_composite(pim_fit, (av_x, av_y))
                draw.ellipse([av_x, av_y, av_x + av_size, av_y + av_size], outline="#FFB020", width=_s(2))
                av_placed = True
        except Exception as e:
            logger.debug("Minimal luxury avatar failed: %s", e)

    text_x = av_x + av_size + _s(18) if av_placed else cx
    draw.text((text_x, av_y + _s(8)), author_name, font=_load_font_ss("DMSans-Variable.ttf", 22), fill="#FFFFFF")
    draw.text((text_x, av_y + _s(36)), author_title, font=_load_font_ss("DMSans-Variable.ttf", 15), fill="#94A3B8")

    draw_vector_icon(draw, card_x2 - _s(230), av_y + _s(22), "diamond", "#FFB020", size=_s(20))
    draw.text((card_x2 - _s(200), av_y + _s(22)), "LEADERSHIP", font=_load_font_ss("Poppins-Bold.ttf", 13), fill="#FFB020", anchor="lm")

    footer_y = sh - _s(75)
    draw.text((margin_x, footer_y), "NCode Technologies  •  Innovate. Transform. Scale.", font=_load_font_ss("Poppins-Regular.ttf", 13), fill="#64748B", anchor="lm")
    draw.text((sw - margin_x, footer_y), "@ncodetechnologiesinc", font=_load_font_ss("Poppins-SemiBold.ttf", 13), fill="#94A3B8", anchor="rm")

    return canvas.resize((W, H), Image.Resampling.LANCZOS).convert("RGB")


def _draw_button_arrow(draw: ImageDraw.Draw, cx: int, cy: int, size: int, color: str = "#FF5B2E", width: int = 3) -> None:
    draw.line([(cx - size, cy), (cx + size, cy)], fill=color, width=width)
    draw.line([(cx + size - _s(4), cy - _s(4)), (cx + size, cy)], fill=color, width=width)
    draw.line([(cx + size - _s(4), cy + _s(4)), (cx + size, cy)], fill=color, width=width)


def _draw_vector_check(draw: ImageDraw.Draw, cx: int, cy: int, size: int, color: str = "#FF5B2E", width: int = 3) -> None:
    draw.line([(cx - size, cy), (cx - size // 3, cy + size * 2 // 3)], fill=color, width=width)
    draw.line([(cx - size // 3, cy + size * 2 // 3), (cx + size, cy - size * 2 // 3)], fill=color, width=width)


def _render_portrait_hero(
    topic: str,
    tagline: str,
    kicker: str = "THOUGHTFUL",
    headline: str = "",
    highlight_word: str = "",
    supporting_line: str = "",
    supporting_points: Sequence[str] = (),
    author: str = "Ashish Shah",
    author_role: str = "Managing Director · NCode Technologies",
    photo_path: Optional[str] = None,
    photo_plan: Optional[dict] = None,
    palette: str = "A",
    cta_text: str = "ncodetechnologies.com",
    badge: str = "",
    category: str = "",
    takeaway: str = "",
) -> Image.Image:
    """Layout: Portrait Hero (Palette A - Website Light).
    Big two-line headline on top, uncropped photo in rounded frame at lower right,
    short supporting block at lower left, navy website button.
    """
    sw, sh = W * SS, H * SS
    # Palette A: Crisp White #FFFFFF → subtle cool slate #F8FAFC
    canvas = _vgrad(sw, sh, ["#FFFFFF", "#FFFFFF", "#F8FAFC"]).convert("RGBA")

    # Ambient Ethereal Glows
    glow_peach = _glow_disc(_s(950), "#FF5B2E", alpha=22, power=2.5)
    canvas.alpha_composite(glow_peach, (sw - _s(650), _s(-200)))

    glow_sky = _glow_disc(_s(750), "#289DF2", alpha=16, power=2.8)
    canvas.alpha_composite(glow_sky, (_s(-200), sh - _s(700)))

    _draw_dot_matrix(canvas, step=48, dot_r=1.5, alpha=8)

    draw = ImageDraw.Draw(canvas)
    margin_x = _s(68)
    top_y = _s(70)

    # 1. Real NCode Logo (Top Left) — Official NCode Technologies Logo
    logo_w = _s(240)
    if not _paste_logo(canvas, margin_x, top_y, logo_w, max_h=_s(56), light_bg=True):
        f_brand = _load_font_ss("Poppins-Bold.ttf", 26)
        draw.text((margin_x, top_y + _s(6)), "NCODE", font=f_brand, fill="#0C1962")

    # 2. Kicker / Category Pill (Top Right)
    kicker_raw = kicker or category or badge or "THOUGHTFUL"
    clean_kicker = re.sub(r"[^\w\s·•\-—/&,]", "", kicker_raw).strip().upper() or "THOUGHTFUL"
    f_kicker = _load_font_ss("Poppins-SemiBold.ttf", 12)
    k_tw = draw.textlength(clean_kicker, font=f_kicker)
    pill_pad_x = _s(16)
    pill_h = _s(34)
    dot_r = _s(3)
    pill_w = int(k_tw + pill_pad_x * 2 + _s(14))
    pill_x1 = sw - margin_x - pill_w
    pill_y1 = top_y + _s(10)
    pill_x2 = sw - margin_x
    pill_y2 = pill_y1 + pill_h

    # Soft peach/orange pill
    draw.rounded_rectangle([pill_x1, pill_y1, pill_x2, pill_y2], radius=_s(17), fill=_rgba("#FFE8DE", 200), outline=_rgba("#FF5B2E", 80), width=_s(1.5))
    # Leading orange dot
    draw.ellipse([pill_x1 + pill_pad_x, pill_y1 + pill_h // 2 - dot_r, pill_x1 + pill_pad_x + dot_r * 2, pill_y1 + pill_h // 2 + dot_r], fill="#FF5B2E")
    draw.text((pill_x1 + pill_pad_x + _s(12), pill_y1 + pill_h // 2), clean_kicker, font=f_kicker, fill="#FF5B2E", anchor="lm")

    cy = top_y + _s(96)

    # 3. Hook text (small, if different from headline)
    raw_hook = topic.strip()
    headline_text = headline.strip() if headline else (tagline.strip() if tagline else raw_hook)

    if raw_hook and raw_hook.lower() != headline_text.lower():
        # Hook Eyebrow with leading orange dot
        draw.ellipse([margin_x, cy + _s(7), margin_x + _s(10), cy + _s(17)], fill="#FF5B2E")
        f_hook = _load_font_ss("Poppins-Medium.ttf", 19)
        hook_lines = _wrap_text(draw, raw_hook, f_hook, sw - margin_x * 2 - _s(24))
        for hln in hook_lines[:2]:
            draw.text((margin_x + _s(22), cy), hln, font=f_hook, fill="#475569")
            cy += _s(28)
        cy += _s(20)

    # 4. Big Commanding Headline (Maximum Strongness on Clarity and Highlight Word)
    f_size = 56 if len(headline_text) <= 35 else (46 if len(headline_text) <= 55 else 38)
    f_head = _load_font_ss("Poppins-Bold.ttf", f_size)
    line_h = _s(f_size * 1.25)

    hl_word = highlight_word.strip() if highlight_word else ""
    hl_words = [w.strip().lower().strip(".,!?") for w in hl_word.split()] if hl_word else []
    if not hl_words and "volume" in headline_text.lower():
        hl_words = ["volume"]

    words = headline_text.split()
    cur_x = margin_x
    for idx_w, w_item in enumerate(words):
        clean_w = w_item.lower().strip(".,!?")
        is_hl = any(hw == clean_w or (len(hw) > 2 and hw in clean_w) for hw in hl_words if hw)
        col_use = "#FF5B2E" if is_hl else "#0C1962"
        w_len = draw.textlength(w_item + " ", font=f_head)
        if cur_x + w_len > sw - margin_x and cur_x > margin_x:
            cur_x = margin_x
            cy += line_h
        draw.text((cur_x, cy), w_item, font=f_head, fill=col_use)
        cur_x += int(w_len)
    cy += line_h + _s(24)

    # 6. Check if photo should be placed or if pure text-driven layout is requested
    resolved_photo = None
    if photo_path and str(photo_path).strip().lower() not in ("none", "no", "", "false", "text_only"):
        cand = Path(photo_path)
        if not cand.is_absolute():
            for base in [ROOT, ROOT / "assets"]:
                if (base / cand).exists():
                    resolved_photo = base / cand
                    break
        elif cand.exists():
            resolved_photo = cand

    photo_placed = False
    lower_top = cy
    lower_bot = sh - _s(130)
    avail_h = lower_bot - lower_top

    if not resolved_photo or not resolved_photo.exists():
        for cand_name in [
            "ashish_executive_desk.png",
            "ashish_executive_standing.png",
            "ashish_portrait_clean_headshot.png",
            "ashish_shah_portrait.png",
        ]:
            p = ROOT / "assets" / cand_name
            if p.exists():
                resolved_photo = p
                break

    if resolved_photo and resolved_photo.exists():
        try:
            with Image.open(resolved_photo) as pimg:
                pim = pimg.convert("RGBA")
                orig_w, orig_h = pim.size
                img_aspect = orig_h / max(1, orig_w)

                # Balanced executive portrait card: keep natural half-body proportions
                photo_w = int(sw * 0.46)
                target_h = int(photo_w * min(1.22, max(0.98, img_aspect)))
                photo_h = min(avail_h - _s(24), target_h)
                photo_x = sw - margin_x - photo_w
                photo_y = lower_top + _s(10)

                # Soft drop shadow behind photo
                shadow = Image.new("RGBA", (sw, sh), (0, 0, 0, 0))
                sdraw = ImageDraw.Draw(shadow)
                sdraw.rounded_rectangle(
                    [photo_x + _s(6), photo_y + _s(10), photo_x + photo_w + _s(6), photo_y + photo_h + _s(10)],
                    radius=_s(32),
                    fill=(12, 25, 98, 40),
                )
                shadow = shadow.filter(ImageFilter.GaussianBlur(_s(24)))
                canvas.alpha_composite(shadow)

                # Smart framing: center on torso & head (0.5, 0.45) rather than extreme close-up
                pim_fit = ImageOps.fit(pim, (photo_w, photo_h), centering=(0.5, 0.45))
                mask_circle = Image.new("L", (photo_w, photo_h), 0)
                mdraw = ImageDraw.Draw(mask_circle)
                mdraw.rounded_rectangle([0, 0, photo_w, photo_h], radius=_s(32), fill=255)
                pim_fit.putalpha(mask_circle)
                canvas.alpha_composite(pim_fit, (photo_x, photo_y))

                # Thin white border
                p_border = Image.new("RGBA", (sw, sh), (0, 0, 0, 0))
                bdraw = ImageDraw.Draw(p_border)
                bdraw.rounded_rectangle([photo_x, photo_y, photo_x + photo_w, photo_y + photo_h], radius=_s(32), outline="#FFFFFF", width=_s(4))
                canvas.alpha_composite(p_border)
                photo_placed = True
        except Exception as e:
            logger.debug("Failed to place portrait photo: %s", e)

    author_name = author.strip() if author else "Ashish Shah"
    author_title = author_role.strip() if author_role else "Managing Director · NCode Technologies"
    btn_text = cta_text or "ncodetechnologies.com"

    if photo_placed:
        # Lower Left: Supporting block + Author signature + Navy website button
        left_w = photo_x - margin_x - _s(48)
        l_cy = lower_top + _s(10)

        # Supporting line
        sup_line = supporting_line.strip() if supporting_line else (tagline.strip() if tagline and tagline != headline_text else "When every voice is loud, the clear one stands out.")
        if sup_line:
            f_sup = _load_font_ss("Poppins-Medium.ttf", 21)
            sup_lines = _wrap_text(draw, sup_line, f_sup, left_w)
            for sln in sup_lines[:3]:
                draw.text((margin_x, l_cy), sln, font=f_sup, fill="#1E293B")
                l_cy += _s(32)
            l_cy += _s(18)

        # Supporting points
        if supporting_points:
            f_pt = _load_font_ss("Poppins-Regular.ttf", 17)
            for pt in list(supporting_points)[:3]:
                dot_cy = l_cy + _s(10)
                draw.ellipse([margin_x, dot_cy - _s(4), margin_x + _s(8), dot_cy + _s(4)], fill="#FF5B2E")
                wrapped_pt = _wrap_text(draw, str(pt).strip(), f_pt, left_w - _s(24))
                for p_line in wrapped_pt:
                    draw.text((margin_x + _s(20), l_cy), p_line, font=f_pt, fill="#334155")
                    l_cy += _s(28)
                l_cy += _s(10)

        auth_y = lower_bot - _s(130)
        draw.text((margin_x, auth_y), author_name, font=_load_font_ss("Poppins-Bold.ttf", 22), fill="#0C1962")
        draw.text((margin_x, auth_y + _s(28)), author_title, font=_load_font_ss("Poppins-Regular.ttf", 15), fill="#64748B")

        btn_y = lower_bot - _s(56)
        btn_h = _s(52)
        f_btn = _load_font_ss("Poppins-SemiBold.ttf", 16)
        btn_tw = draw.textlength(btn_text, font=f_btn)
        btn_w = int(btn_tw + _s(56))

        draw.rounded_rectangle([margin_x, btn_y, margin_x + btn_w, btn_y + btn_h], radius=_s(14), fill="#0C1962")
        draw.text((margin_x + _s(20), btn_y + btn_h // 2), btn_text, font=f_btn, fill="#FFFFFF", anchor="lm")
        arrow_cx = margin_x + int(btn_tw) + _s(36)
        arrow_cy = btn_y + btn_h // 2
        _draw_button_arrow(draw, arrow_cx, arrow_cy, _s(6), color="#FF5B2E", width=_s(2))
    else:
        # Text-First Powerhouse (No photo, pure typography & structured hierarchy)
        # 1. Thesis Quote Card
        cy += _s(10)
        card_h = _s(148)
        shadow = Image.new("RGBA", (sw, sh), (0, 0, 0, 0))
        sdraw = ImageDraw.Draw(shadow)
        sdraw.rounded_rectangle([margin_x, cy + _s(8), sw - margin_x, cy + card_h + _s(8)], radius=_s(24), fill=(12, 25, 98, 22))
        shadow = shadow.filter(ImageFilter.GaussianBlur(_s(20)))
        canvas.alpha_composite(shadow)

        qcard = Image.new("RGBA", (sw, sh), (0, 0, 0, 0))
        qdraw = ImageDraw.Draw(qcard)
        qdraw.rounded_rectangle([margin_x, cy, sw - margin_x, cy + card_h], radius=_s(24), fill=(255, 255, 255, 252), outline=_rgba("#0C1962", 24), width=_s(1.8))
        qdraw.rounded_rectangle([margin_x + _s(8), cy + _s(18), margin_x + _s(16), cy + card_h - _s(18)], radius=_s(4), fill=_rgba("#FF5B2E", 255))
        canvas.alpha_composite(qcard)

        draw = ImageDraw.Draw(canvas)
        f_quotemark = _load_font_ss("DMSerifDisplay-Italic.ttf", 48)
        draw.text((margin_x + _s(34), cy + _s(18)), "“", font=f_quotemark, fill=_rgba("#FF5B2E", 220))

        quote_main = supporting_line.strip() or (tagline.strip() if tagline and tagline != headline_text else "When every voice is loud, the clear one stands out.")
        q_text_x = margin_x + _s(78)
        avail_qw = sw - margin_x - q_text_x - _s(32)
        f_quote = _load_font_ss("DMSerifDisplay-Regular.ttf", 26)
        q_lines = _wrap_text(draw, quote_main, f_quote, avail_qw)
        if len(q_lines) <= 1:
            q_y = cy + (card_h - _s(58)) // 2
            draw.text((q_text_x, q_y), q_lines[0] if q_lines else quote_main, font=f_quote, fill="#0C1962")
            
            # Dynamic contextual subtitle for the thesis card
            t_low = (headline_text + " " + topic + " " + (kicker or "")).lower()
            if "spreadsheet" in t_low or "web app" in t_low or "custom" in t_low:
                q_sub = "Turning fragile internal workflows into scalable enterprise software."
            elif "let ai" in t_low or "we need ai" in t_low or "tasks ai" in t_low:
                q_sub = "Balancing computational velocity with disciplined human oversight."
            elif "50 features" in t_low or "mobile" in t_low or "30 seconds" in t_low:
                q_sub = "Designing intuitive digital experiences users return to daily."
            elif "product page" in t_low or "black friday" in t_low or "store" in t_low or "sale" in t_low:
                q_sub = "Optimizing conversion velocity and post-purchase customer retention."
            elif "plan" in t_low or "five words" in t_low or "urgent" in t_low or "bug" in t_low:
                q_sub = "Engineering discipline protects the delivery deadline and client trust."
            elif "diwali" in t_low or "saal mubarak" in t_low or "culture" in t_low:
                q_sub = "Reflecting on 24+ years of enduring engineering craftsmanship."
            else:
                q_sub = "The executive rule for durable software and market authority."

            draw.text((q_text_x, q_y + _s(40)), q_sub, font=_load_font_ss("Poppins-Medium.ttf", 15), fill="#64748B")
        else:
            q_line_h = _s(40)
            q_y = cy + (card_h - len(q_lines[:2]) * q_line_h) // 2
            for q_idx, q_line in enumerate(q_lines[:2]):
                draw.text((q_text_x, q_y + q_idx * q_line_h), q_line, font=f_quote, fill="#0C1962")
        cy += card_h + _s(34)

        # 2. The 3 Structured Principle Cards
        def _parse_item(pt_item):
            if isinstance(pt_item, (tuple, list)):
                t = str(pt_item[0]).strip()
                d = str(pt_item[1]).strip() if len(pt_item) > 1 else ""
                return t, d
            s = str(pt_item).strip()
            if (s.startswith("(") and s.endswith(")")) or (s.startswith("[") and s.endswith("]")):
                try:
                    import ast
                    val = ast.literal_eval(s)
                    if isinstance(val, (tuple, list)):
                        t = str(val[0]).strip()
                        d = str(val[1]).strip() if len(val) > 1 else ""
                        return t, d
                except Exception:
                    pass
            for delim in [": ", " — ", " – ", " | "]:
                if delim in s:
                    parts = s.split(delim, 1)
                    return parts[0].strip(), parts[1].strip()
            return s, ""

        default_pts = [
            ("Say what you do.", "Direct capability over marketing buzzwords. No ambiguity."),
            ("Say who it's for.", "Specific resonance beats broad indifference. Speak to the buyer."),
            ("Say it simply.", "If your team cannot repeat the message, you lost them."),
        ]
        if isinstance(supporting_points, str):
            if "|" in supporting_points:
                raw_pts = [p.strip() for p in supporting_points.split("|") if p.strip()][:3]
            elif "\n" in supporting_points:
                raw_pts = [p.strip() for p in supporting_points.splitlines() if p.strip()][:3]
            else:
                raw_pts = [supporting_points.strip()]
        elif supporting_points:
            raw_pts = list(supporting_points)[:3]
        else:
            raw_pts = []
        if len(raw_pts) < 2:
            raw_pts = default_pts

        parsed_pts = [_parse_item(p) for p in raw_pts]
        while len(parsed_pts) < 3:
            parsed_pts.append(_parse_item(default_pts[len(parsed_pts)]))

        f_pt_title = _load_font_ss("Poppins-Bold.ttf", 20.5)
        f_pt_detail = _load_font_ss("Poppins-Regular.ttf", 15)

        for idx, (title_text, detail_text) in enumerate(parsed_pts[:3], start=1):
            num_str = f"0{idx}"
            p_h = _s(132)
            pshadow = Image.new("RGBA", (sw, sh), (0, 0, 0, 0))
            psdraw = ImageDraw.Draw(pshadow)
            psdraw.rounded_rectangle([margin_x, cy + _s(6), sw - margin_x, cy + p_h + _s(6)], radius=_s(22), fill=(12, 25, 98, 18))
            pshadow = pshadow.filter(ImageFilter.GaussianBlur(_s(16)))
            canvas.alpha_composite(pshadow)

            pcard = Image.new("RGBA", (sw, sh), (0, 0, 0, 0))
            pcdraw = ImageDraw.Draw(pcard)
            pcdraw.rounded_rectangle([margin_x, cy, sw - margin_x, cy + p_h], radius=_s(22), fill=(255, 255, 255, 252), outline=_rgba("#0C1962", 22), width=_s(1.6))

            # Numeric Badge on left
            badge_w = _s(64)
            badge_h = _s(48)
            bx = margin_x + _s(24)
            by = cy + (p_h - badge_h) // 2
            pcdraw.rounded_rectangle([bx, by, bx + badge_w, by + badge_h], radius=_s(14), fill=_rgba("#0C1962", 255))

            # Checkmark badge circle on right
            chk_r = _s(20)
            chk_cx = sw - margin_x - _s(48)
            chk_cy = cy + p_h // 2
            pcdraw.ellipse([chk_cx - chk_r, chk_cy - chk_r, chk_cx + chk_r, chk_cy + chk_r], fill=_rgba("#FFE8DE", 230), outline=_rgba("#FF5B2E", 80), width=_s(1.2))
            canvas.alpha_composite(pcard)

            draw = ImageDraw.Draw(canvas)
            draw.text((bx + badge_w // 2, by + badge_h // 2), num_str, font=_load_font_ss("Poppins-Bold.ttf", 18), fill="#FF5B2E", anchor="mm")
            _draw_vector_check(draw, chk_cx, chk_cy, size=_s(10), color="#FF5B2E", width=_s(2.8))

            tx = bx + badge_w + _s(24)
            avail_tw = (chk_cx - chk_r - _s(24)) - tx

            t_lines = _wrap_text(draw, title_text, f_pt_title, avail_tw)
            d_lines = _wrap_text(draw, detail_text, f_pt_detail, avail_tw) if detail_text else []

            if detail_text and d_lines:
                t_draw = t_lines[0] if t_lines else title_text
                d_draw = d_lines[0] if d_lines else detail_text
                draw.text((tx, cy + _s(32)), t_draw, font=f_pt_title, fill="#0C1962")
                draw.text((tx, cy + _s(74)), d_draw, font=f_pt_detail, fill="#64748B")
            else:
                if len(t_lines) <= 1:
                    draw.text((tx, cy + p_h // 2), title_text, font=f_pt_title, fill="#0C1962", anchor="lm")
                else:
                    draw.text((tx, cy + _s(34)), t_lines[0], font=f_pt_title, fill="#0C1962")
                    draw.text((tx, cy + _s(72)), t_lines[1], font=f_pt_title, fill="#0C1962")

            cy += p_h + _s(20)

        cy += _s(16)

        # 3. Dynamic Takeaway Highlight Bar
        if takeaway and str(takeaway).strip():
            takeaway_text = str(takeaway).strip()
        else:
            takeaway_text = "Build with clarity. Ship with relentless consistency."
            t_low = (headline_text + " " + topic).lower()
            if "motivation" in t_low or "step" in t_low or "smaller" in t_low:
                takeaway_text = "Start small. Build momentum. Ship with relentless consistency."
            elif "50 features" in t_low or "30 seconds" in t_low or "mobile app" in t_low:
                takeaway_text = "Solve one problem with excellence. Value beats feature bloat."
            elif "let ai" in t_low or "ai can take" in t_low:
                takeaway_text = "Combine computational AI speed with senior human judgment."
            elif "website" in t_low or "web application" in t_low:
                takeaway_text = "Websites explain capability. Web applications execute business value."
            elif "five words" in t_low or "struggled" in t_low or "delays" in t_low:
                takeaway_text = "Discipline in small details protects the final delivery deadline."
            elif "saal mubarak" in t_low or "fresh" in t_low:
                takeaway_text = "New beginnings. Disciplined engineering. Enduring growth."
            elif "finish" in t_low or "sunday" in t_low:
                takeaway_text = "Execution and completion separate ideas from enterprise value."
            elif "product page" in t_low or "5 seconds" in t_low:
                takeaway_text = "Immediate clarity converts browsers into lifelong customers."

        takeaway_h = _s(74)
        t_bar = Image.new("RGBA", (sw, sh), (0, 0, 0, 0))
        tbdraw = ImageDraw.Draw(t_bar)
        tbdraw.rounded_rectangle([margin_x, cy, sw - margin_x, cy + takeaway_h], radius=_s(18), fill=_rgba("#FFE8DE", 190), outline=_rgba("#FF5B2E", 80), width=_s(1.5))
        canvas.alpha_composite(t_bar)

        draw = ImageDraw.Draw(canvas)
        tb_badge_w = _s(96)
        tb_badge_h = _s(38)
        tb_bx = margin_x + _s(20)
        tb_by = cy + (takeaway_h - tb_badge_h) // 2
        draw.rounded_rectangle([tb_bx, tb_by, tb_bx + tb_badge_w, tb_by + tb_badge_h], radius=_s(12), fill="#0C1962")
        draw.text((tb_bx + tb_badge_w // 2, tb_by + tb_badge_h // 2), "TAKEAWAY", font=_load_font_ss("Poppins-Bold.ttf", 11.5), fill="#FF5B2E", anchor="mm")

        tb_tx = tb_bx + tb_badge_w + _s(20)
        draw.text((tb_tx, cy + takeaway_h // 2), takeaway_text, font=_load_font_ss("Poppins-Bold.ttf", 17.5), fill="#0C1962", anchor="lm")

        # 4. Author block & CTA
        auth_y = sh - _s(210)
        draw.line([(margin_x, auth_y), (sw - margin_x, auth_y)], fill=_rgba("#0C1962", 30), width=_s(1.5))

        draw.text((margin_x, auth_y + _s(28)), author_name, font=_load_font_ss("Poppins-Bold.ttf", 22), fill="#0C1962")
        draw.text((margin_x, auth_y + _s(62)), author_title, font=_load_font_ss("Poppins-Regular.ttf", 15), fill="#64748B")

        btn_w = _s(260)
        btn_h = _s(54)
        btn_x = sw - margin_x - btn_w
        btn_y = auth_y + _s(26)
        btn_im = Image.new("RGBA", (sw, sh), (0, 0, 0, 0))
        bdraw = ImageDraw.Draw(btn_im)
        bdraw.rounded_rectangle([btn_x, btn_y, btn_x + btn_w, btn_y + btn_h], radius=_s(27), fill=_rgba("#0C1962", 255))
        canvas.alpha_composite(btn_im)

        draw = ImageDraw.Draw(canvas)
        draw.text((btn_x + _s(28), btn_y + btn_h // 2), btn_text, font=_load_font_ss("Poppins-SemiBold.ttf", 15), fill="#FFFFFF", anchor="lm")
        _draw_button_arrow(draw, btn_x + btn_w - _s(34), btn_y + btn_h // 2, _s(8), color="#FF5B2E", width=_s(2.5))

    # 7. Footer
    footer_y = sh - _s(68)
    draw.line([(margin_x, footer_y - _s(22)), (sw - margin_x, footer_y - _s(22))], fill="#E2E8F0", width=_s(1))
    draw.text((margin_x, footer_y), "ISO 9001:2015 Certified · Transforming Ideas into Digital Realities", font=_load_font_ss("Poppins-Regular.ttf", 13), fill="#94A3B8", anchor="lm")
    draw.text((sw - margin_x, footer_y), "@ncodetechnologiesinc", font=_load_font_ss("Poppins-SemiBold.ttf", 13), fill="#64748B", anchor="rm")

    return canvas.resize((W, H), Image.Resampling.LANCZOS).convert("RGB")


def _render_split_banner(
    topic: str,
    tagline: str,
    kicker: str = "THOUGHTFUL",
    headline: str = "",
    highlight_word: str = "",
    supporting_line: str = "",
    author: str = "Ashish Shah",
    author_role: str = "Managing Director · NCode Technologies",
    photo_path: Optional[str] = None,
    palette: str = "A",
    cta_text: str = "ncodetechnologies.com",
    badge: str = "",
    category: str = "",
) -> Image.Image:
    """Layout: Split Banner (1600x838, 1.91:1 Landscape).
    Headline and CTA on the left, uncropped photo in rounded frame on the right.
    """
    BW, BH = 1600, 838
    sw, sh = BW * SS, BH * SS
    is_light = (palette.upper() == "A")

    if is_light:
        canvas = _vgrad(sw, sh, ["#FFFFFF", "#FFFFFF", "#F8FAFC"]).convert("RGBA")
        glow_peach = _glow_disc(_s(950), "#FF5B2E", alpha=25, power=2.4)
        canvas.alpha_composite(glow_peach, (sw - _s(700), _s(-200)))
        text_primary = "#0C1962"
        text_muted = "#64748B"
        hl_color = "#FF5B2E"
        btn_bg = "#0C1962"
        btn_fg = "#FFFFFF"
    else:
        canvas = _vgrad(sw, sh, ["#0A0F1F", "#0E152B", "#060B16"]).convert("RGBA")
        glow_cyan = _glow_disc(_s(950), "#00E5FF", alpha=35, power=2.2)
        canvas.alpha_composite(glow_cyan, (_s(-200), _s(-200)))
        text_primary = "#FFFFFF"
        text_muted = "#94A3B8"
        hl_color = "#00E5FF"
        btn_bg = "#00E5FF"
        btn_fg = "#0A0F1F"

    draw = ImageDraw.Draw(canvas)
    margin_x = _s(72)
    top_y = _s(64)

    left_w = int(sw * 0.54) - margin_x

    _paste_logo(canvas, margin_x, top_y, _s(160), max_h=_s(40), light_bg=is_light)

    kicker_raw = kicker or badge or category or "THOUGHTFUL"
    clean_kicker = re.sub(r"[^\w\s·•\-—/&,]", "", kicker_raw).strip().upper()
    draw_tracked_text(draw, margin_x, top_y + _s(68), clean_kicker, _load_font_ss("Poppins-SemiBold.ttf", 13), hl_color, tracking=_s(2), anchor="lm")

    headline_text = headline.strip() if headline else (tagline.strip() if tagline else topic.strip())
    f_head = _load_font_ss("Poppins-Bold.ttf", 46)
    line_h = _s(58)
    cy = top_y + _s(110)

    hl_word = highlight_word.strip() if highlight_word else ""
    words = headline_text.split()
    cur_x = margin_x
    for w_item in words:
        is_hl = bool(hl_word and (hl_word.lower() in w_item.lower()))
        col_use = hl_color if is_hl else text_primary
        w_len = draw.textlength(w_item + " ", font=f_head)
        if cur_x + w_len > margin_x + left_w and cur_x > margin_x:
            cur_x = margin_x
            cy += line_h
        draw.text((cur_x, cy), w_item, font=f_head, fill=col_use)
        cur_x += int(w_len)
    cy += line_h + _s(16)

    draw.rectangle([margin_x, cy, margin_x + _s(90), cy + _s(5)], fill=hl_color)
    cy += _s(34)

    sup_line = supporting_line.strip() if supporting_line else topic.strip()
    f_sup = _load_font_ss("Poppins-Medium.ttf", 20)
    lines_sup = _wrap_text(draw, sup_line, f_sup, left_w)
    for sln in lines_sup[:2]:
        draw.text((margin_x, cy), sln, font=f_sup, fill=text_muted)
        cy += _s(30)
    cy += _s(24)

    author_name = author.strip() if author else "Ashish Shah"
    author_title = author_role.strip() if author_role else "Managing Director · NCode Technologies"
    draw.text((margin_x, cy), f"{author_name} · {author_title}", font=_load_font_ss("Poppins-SemiBold.ttf", 15), fill=text_primary)
    cy += _s(36)

    btn_text = cta_text or "ncodetechnologies.com"
    f_btn = _load_font_ss("Poppins-SemiBold.ttf", 16)
    btn_tw = draw.textlength(btn_text, font=f_btn)
    btn_w = int(btn_tw + _s(56))
    btn_h = _s(50)
    draw.rounded_rectangle([margin_x, cy, margin_x + btn_w, cy + btn_h], radius=_s(14), fill=btn_bg)
    draw.text((margin_x + _s(20), cy + btn_h // 2), btn_text, font=f_btn, fill=btn_fg, anchor="lm")
    arrow_cx = margin_x + int(btn_tw) + _s(36)
    arrow_cy = cy + btn_h // 2
    _draw_button_arrow(draw, arrow_cx, arrow_cy, _s(6), color=hl_color if is_light else "#0A0F1F", width=_s(2))

    photo_x = int(sw * 0.58)
    photo_w = sw - margin_x - photo_x
    photo_y = top_y + _s(20)
    photo_h = sh - top_y - _s(80)

    shadow = Image.new("RGBA", (sw, sh), (0, 0, 0, 0))
    sdraw = ImageDraw.Draw(shadow)
    sdraw.rounded_rectangle([photo_x + _s(6), photo_y + _s(10), photo_x + photo_w + _s(6), photo_y + photo_h + _s(10)], radius=_s(32), fill=(0, 0, 0, 70))
    shadow = shadow.filter(ImageFilter.GaussianBlur(_s(24)))
    canvas.alpha_composite(shadow)

    resolved_photo = None
    if photo_path:
        cand = Path(photo_path)
        if not cand.is_absolute():
            for base in [ROOT, ROOT / "assets"]:
                if (base / cand).exists():
                    resolved_photo = base / cand
                    break
        elif cand.exists():
            resolved_photo = cand
    if not resolved_photo:
        for cand_name in ["ashish_executive_desk.png", "ashish_executive_standing.png", "ashish_portrait_clean_headshot.png", "ashish_shah_portrait.png"]:
            def_photo = ROOT / "assets" / cand_name
            if def_photo.exists():
                resolved_photo = def_photo
                break

    if resolved_photo and resolved_photo.exists():
        try:
            with Image.open(resolved_photo) as pimg:
                pim = pimg.convert("RGBA")
                pim_fit = ImageOps.fit(pim, (photo_w, photo_h), centering=(0.5, 0.42))
                mask_circle = Image.new("L", (photo_w, photo_h), 0)
                mdraw = ImageDraw.Draw(mask_circle)
                mdraw.rounded_rectangle([0, 0, photo_w, photo_h], radius=_s(32), fill=255)
                pim_fit.putalpha(mask_circle)
                canvas.alpha_composite(pim_fit, (photo_x, photo_y))

                p_border = Image.new("RGBA", (sw, sh), (0, 0, 0, 0))
                bdraw = ImageDraw.Draw(p_border)
                bdraw.rounded_rectangle([photo_x, photo_y, photo_x + photo_w, photo_y + photo_h], radius=_s(32), outline="#FFFFFF", width=_s(4))
                canvas.alpha_composite(p_border)
        except Exception as e:
            logger.debug("Split banner photo failed: %s", e)

    return canvas.resize((BW, BH), Image.Resampling.LANCZOS).convert("RGB")


def render_creative_carousel_slide(
    topic: str,
    slide_headline: str = "",
    slide_body: str = "",
    slide_idx: int = 0,
    total_slides: int = 1,
    category: str = "ARCHITECTURE",
    headline: str = "",
    body: str = "",
) -> Image.Image:
    """Layout 7: Multi-Slide Carousel Slide (1080x1350)."""
    slide_headline = headline or slide_headline
    slide_body = body or slide_body
    sw, sh = W * SS, H * SS
    canvas = _vgrad(sw, sh, ["#0A0F1F", "#0E1834", "#060B18"]).convert("RGBA")

    # Ambient accent glow
    glow = _glow_disc(_s(800), "#FF5440" if slide_idx % 2 == 0 else "#00E5FF", alpha=45)
    canvas.alpha_composite(glow, (sw - _s(650), _s(-100)))

    _draw_dot_matrix(canvas, step=46, dot_r=1.5, alpha=14)

    draw = ImageDraw.Draw(canvas)
    margin_x = _s(64)
    top_y = _s(72)

    # Logo
    _paste_logo(canvas, margin_x, top_y, _s(160))

    # Slide Counter Badge: "01 / 05"
    f_cnt = _load_font_ss("Inter-Variable.ttf", 14)
    cnt_str = f"SLIDE {slide_idx + 1:02d} / {total_slides:02d}"
    cnt_w = draw.textlength(cnt_str, font=f_cnt)
    draw.rounded_rectangle([sw - margin_x - cnt_w - _s(24), top_y + _s(4), sw - margin_x, top_y + _s(36)], radius=_s(6), fill=_rgba("#0E1A38", 220), outline=_rgba("#00E5FF", 120), width=_s(1))
    draw.text((sw - margin_x - cnt_w // 2 - _s(12), top_y + _s(20)), cnt_str, font=f_cnt, fill="#00E5FF", anchor="mm")

    # Center Frosted Card
    card_x1 = margin_x
    card_y1 = _s(180)
    card_x2 = sw - margin_x
    card_y2 = sh - _s(160)
    card_w = card_x2 - card_x1

    draw.rounded_rectangle([card_x1, card_y1, card_x2, card_y2], radius=_s(26), fill=_rgba("#0B142E", 240), outline=_rgba("#1E2D54", 180), width=_s(2))

    cx = card_x1 + _s(56)
    cy = card_y1 + _s(60)
    content_w = card_w - _s(112)

    # Kicker / Topic Title
    draw.text((cx, cy), category.upper(), font=_load_font_ss("Poppins-SemiBold.ttf", 14), fill="#FF5440")
    cy += _s(46)

    # Slide Headline
    f_shl = _load_font_ss("Poppins-Bold.ttf", 40)
    lines = _wrap_text(draw, slide_headline, f_shl, content_w)
    for ln in lines[:3]:
        draw.text((cx, cy), ln, font=f_shl, fill="#FFFFFF")
        cy += _s(40 * 1.25)

    cy += _s(24)
    draw.rectangle([cx, cy, cx + _s(100), cy + _s(4)], fill="#FFB020")
    cy += _s(40)

    # Slide Body
    if slide_body:
        f_body = _load_font_ss("DMSans-Variable.ttf", 24)
        b_lines = _wrap_text(draw, slide_body, f_body, content_w)
        for ln in b_lines[:6]:
            draw.text((cx, cy), ln, font=f_body, fill="#CBD5E1")
            cy += _s(36)

    # Progress Bar at bottom of card
    p_bar_y = card_y2 - _s(60)
    p_bar_w = content_w
    p_bar_h = _s(6)
    draw.rounded_rectangle([cx, p_bar_y, cx + p_bar_w, p_bar_y + p_bar_h], radius=_s(3), fill=_rgba("#1E293B", 200))
    prog_w = int(p_bar_w * ((slide_idx + 1) / total_slides))
    draw.rounded_rectangle([cx, p_bar_y, cx + prog_w, p_bar_y + p_bar_h], radius=_s(3), fill="#00E5FF")

    # Footer
    footer_y = sh - _s(80)
    draw.text((margin_x, footer_y), "Swipe for next slide ➔", font=_load_font_ss("Poppins-Medium.ttf", 14), fill="#00E5FF", anchor="lm")
    draw.text((sw - margin_x, footer_y), "@ncodetechnologiesinc", font=_load_font_ss("Poppins-SemiBold.ttf", 14), fill="#94A3B8", anchor="rm")

    return canvas.resize((W, H), Image.Resampling.LANCZOS).convert("RGB")


# ---------------------------------------------------------------------------
# Public Dispatchers
# ---------------------------------------------------------------------------

def render_creative_post(
    topic: str,
    tagline: str = "",
    badge: str = "TECH INSIGHTS",
    category: str = "DIGITAL INNOVATION",
    layout: Optional[Union[Layout, str]] = None,
    archetype: Optional[Union[Layout, str]] = None,
    target_date: Optional[date] = None,
    highlight: str = "",
    points: Sequence[str] = (),
    author: str = "",
    author_role: str = "",
    photo: str = "",
    post_type: str = "single_image",
    kicker: str = "",
    headline: str = "",
    supporting_line: str = "",
    palette: str = "A",
    photo_plan: Optional[dict] = None,
    cta_text: str = "ncodetechnologies.com",
    takeaway: str = "",
) -> Image.Image:
    """Render a godmode creative Instagram feed card (1080x1350)."""
    # Accept kicker as alias for badge
    effective_kicker = kicker or (category if category and category != "DIGITAL INNOVATION" else "") or badge or "DIGITAL INNOVATION"
    if kicker:
        badge = kicker

    # Accept archetype as alias for layout
    use_layout = layout or archetype

    if use_layout is None or use_layout == "auto":
        use_layout = detect_layout(topic, tagline, author=author, post_type=post_type, target_date=target_date)
    elif isinstance(use_layout, str):
        try:
            use_layout = Layout(use_layout.lower())
        except ValueError:
            use_layout = detect_layout(topic, tagline, author=author, post_type=post_type, target_date=target_date)

    logger.info("Rendering Creative Post via Layout: %s | Topic: %r", use_layout.value, topic)

    if use_layout == Layout.PORTRAIT_HERO:
        return _render_portrait_hero(
            topic=topic,
            tagline=tagline,
            kicker=effective_kicker,
            headline=headline,
            highlight_word=highlight,
            supporting_line=supporting_line,
            supporting_points=points,
            author=author,
            author_role=author_role,
            photo_path=photo,
            photo_plan=photo_plan,
            palette=palette,
            cta_text=cta_text,
            badge=badge,
            category=category,
            takeaway=takeaway,
        )
    elif use_layout == Layout.SPLIT_BANNER:
        return _render_split_banner(
            topic=topic,
            tagline=tagline,
            kicker=badge or category,
            headline=headline,
            highlight_word=highlight,
            supporting_line=supporting_line,
            author=author,
            author_role=author_role,
            photo_path=photo,
            palette=palette,
            cta_text=cta_text,
            badge=badge,
            category=category,
        )
    elif use_layout == Layout.EXECUTIVE_QUOTE:
        return _render_executive_quote(
            topic=topic,
            tagline=tagline,
            kicker=badge or category,
            highlight=highlight,
            author=author,
            author_role=author_role,
            photo_path=photo,
            headline=headline,
            highlight_word=highlight,
            supporting_line=supporting_line,
            points=points,
            cta_text=cta_text,
            badge=badge,
            category=category,
        )
    elif use_layout == Layout.TECH_BLUEPRINT:
        return _render_tech_blueprint(
            topic=topic,
            tagline=tagline,
            badge=badge,
            category=category,
            headline=headline,
            highlight_word=highlight,
            supporting_line=supporting_line,
            points=points,
            author=author,
            author_role=author_role,
            cta_text=cta_text,
            kicker=effective_kicker,
        )
    elif use_layout == Layout.EDITORIAL_BOLD:
        return _render_editorial_bold(
            topic=topic,
            tagline=tagline,
            badge=badge,
            category=category,
            headline=headline,
            highlight_word=highlight,
            supporting_line=supporting_line,
            points=points,
            author=author,
            author_role=author_role,
            cta_text=cta_text,
            kicker=effective_kicker,
        )
    elif use_layout == Layout.STAT_SPOTLIGHT:
        return _render_stat_spotlight(
            topic=topic,
            tagline=tagline,
            badge=badge,
            category=category,
            headline=headline,
            highlight=highlight,
            highlight_word=highlight,
            supporting_line=supporting_line,
            points=points,
            author=author,
            author_role=author_role,
            cta_text=cta_text,
            kicker=effective_kicker,
        )
    elif use_layout == Layout.MINIMAL_LUXURY:
        return _render_minimal_luxury(
            topic=topic,
            tagline=tagline,
            badge=badge,
            category=category,
            points=points,
            author=author,
            author_role=author_role,
            photo_path=photo,
            highlight=highlight,
            headline=headline,
            highlight_word=highlight,
            supporting_line=supporting_line,
            cta_text=cta_text,
            kicker=effective_kicker,
        )
    else:  # BENTO_GRID / BENTO_CYBER default
        return _render_bento_grid(
            topic=topic,
            tagline=tagline,
            badge=badge,
            category=category,
            headline=headline,
            highlight_word=highlight,
            supporting_line=supporting_line,
            points=points,
            author=author,
            author_role=author_role,
            cta_text=cta_text,
            kicker=effective_kicker,
        )


def render_creative_story(
    topic: str,
    tagline: str = "",
    badge: str = "NEW POST ALERT",
    category: str = "SERVICE SPOTLIGHT",
    layout: Optional[Union[Layout, str]] = None,
    archetype: Optional[Union[Layout, str]] = None,
    target_date: Optional[date] = None,
    author: str = "",
) -> Image.Image:
    """Render a 9:16 vertical Instagram Story companion card (1080x1920)."""
    SW, SH = 1080, 1920
    sw, sh = SW * SS, SH * SS

    use_layout = layout or archetype
    if use_layout is None or use_layout == "auto":
        use_layout = detect_layout(topic, tagline, author=author, target_date=target_date)
    elif isinstance(use_layout, str):
        try:
            use_layout = Layout(use_layout.lower())
        except ValueError:
            use_layout = detect_layout(topic, tagline, author=author, target_date=target_date)

    canvas = _vgrad(sw, sh, ["#0A0F1F", "#0D1630", "#060B18"]).convert("RGBA")

    cyan_glow = _glow_disc(_s(950), "#00E5FF", alpha=65)
    canvas.alpha_composite(cyan_glow, (sw - _s(800), _s(100)))

    coral_glow = _glow_disc(_s(900), "#FF5440", alpha=50)
    canvas.alpha_composite(coral_glow, (_s(-250), _s(900)))

    blue_glow = _glow_disc(_s(800), "#2B6CB0", alpha=45)
    canvas.alpha_composite(blue_glow, (_s(200), sh - _s(700)))

    _draw_dot_matrix(canvas, step=50, dot_r=1.5, alpha=14)

    draw = ImageDraw.Draw(canvas)

    safe_top_y = _s(230)
    safe_bot_y = sh - _s(210)
    margin_x = _s(56)

    _draw_hud_brackets(draw, margin_x, safe_top_y, sw - margin_x, safe_bot_y, _s(32), "#FF5440", width=_s(2))

    # Top Alert Badge
    badge_text = "NEW POST ON FEED"
    f_badge = _load_font_ss("Poppins-Bold.ttf", 17)
    btw = draw.textlength(badge_text, font=f_badge)
    bw = int(btw + _s(56))
    bh = _s(44)
    bx = (sw - bw) // 2
    by = safe_top_y + _s(20)

    draw.rounded_rectangle([bx, by, bx + bw, by + bh], radius=_s(22), fill=_rgba("#0E1A38", 240), outline=_rgba("#FF5440", 160), width=_s(2))
    dot_r = _s(4)
    draw.ellipse([bx + _s(20) - dot_r, by + bh // 2 - dot_r, bx + _s(20) + dot_r, by + bh // 2 + dot_r], fill="#FF5440")
    draw.text((bx + _s(34) + int(btw) // 2, by + bh // 2), badge_text, font=f_badge, fill="#FF5440", anchor="mm")

    # Center Frosted Bento Card
    card_x1 = margin_x + _s(20)
    card_x2 = sw - margin_x - _s(20)
    card_y1 = by + bh + _s(50)
    card_y2 = safe_bot_y - _s(180)
    card_w = card_x2 - card_x1

    shadow = Image.new("RGBA", (sw, sh), (0, 0, 0, 0))
    sdraw = ImageDraw.Draw(shadow)
    sdraw.rounded_rectangle([card_x1 + _s(6), card_y1 + _s(16), card_x2 - _s(6), card_y2 + _s(20)], radius=_s(32), fill=(0, 0, 0, 180))
    shadow = shadow.filter(ImageFilter.GaussianBlur(_s(24)))
    canvas.alpha_composite(shadow)

    card = Image.new("RGBA", (sw, sh), (0, 0, 0, 0))
    cdraw = ImageDraw.Draw(card)
    cdraw.rounded_rectangle([card_x1, card_y1, card_x2, card_y2], radius=_s(30), fill=_rgba("#0B132B", 240), outline=_rgba("#00E5FF", 120), width=_s(2))
    canvas.alpha_composite(card)
    draw = ImageDraw.Draw(canvas)

    logo_w = _s(200)
    _paste_logo(canvas, card_x1 + _s(48), card_y1 + _s(48), logo_w, max_h=_s(46))

    cy = card_y1 + _s(130)
    cx = card_x1 + _s(48)
    content_w = card_w - _s(96)

    clean_cat = re.sub(r"[^\w\s·•\-—/&,]", "", category or "LEADERSHIP & CULTURE").strip().upper() or "LEADERSHIP & CULTURE"
    draw.text((cx, cy), clean_cat, font=_load_font_ss("Poppins-SemiBold.ttf", 15), fill="#FF5440")
    cy += _s(44)

    words = topic.strip().split()
    headline_text = " ".join(words)
    f_size = 46 if len(headline_text) <= 50 else (38 if len(headline_text) <= 85 else 32)
    f_headline = _load_font_ss("DMSerifDisplay-Regular.ttf", f_size)
    lines = _wrap_text(draw, headline_text, f_headline, content_w)
    for line in lines[:4]:
        draw.text((cx, cy), line, font=f_headline, fill="#0C1962")
        cy += _s(f_size * 1.28)

    cy += _s(24)
    draw.rectangle([cx, cy, cx + _s(120), cy + _s(5)], fill="#FFB020")
    cy += _s(40)

    if tagline and tagline.strip():
        clean_tag = tagline.strip().strip("'\"")
        tag_text = f"“{clean_tag}”"
        f_tagline = _load_font_ss("DMSerifDisplay-Italic.ttf", 34)
        t_lines = _wrap_text(draw, tag_text, f_tagline, content_w - _s(40))
        tag_box_h = len(t_lines) * _s(46) + _s(34)
        draw.rounded_rectangle([cx, cy, cx + content_w, cy + tag_box_h], radius=_s(14), fill=_rgba("#0E1A38", 200), outline=_rgba("#FFB020", 90), width=_s(1))
        t_y = cy + _s(18)
        for line in t_lines:
            draw.text((cx + _s(24), t_y), line, font=f_tagline, fill="#FFB020")
            t_y += _s(46)
        cy += tag_box_h + _s(36)

    # Author signature block if author provided
    if author:
        author_name = author.strip()
        f_auth = _load_font_ss("DMSans-Variable.ttf", 20)
        draw.text((cx, cy), f"— {author_name}", font=f_auth, fill="#E2E8F0")

    # Interactive Tap Sticker
    tap_y = safe_bot_y - _s(130)
    tap_w = card_w
    tap_h = _s(64)
    draw.rounded_rectangle([card_x1, tap_y, card_x1 + tap_w, tap_y + tap_h], radius=_s(16), fill=_rgba("#FF5440", 240))
    draw.text((sw // 2, tap_y + tap_h / 2), "TAP HERE TO READ FULL POST", font=_load_font_ss("Poppins-Bold.ttf", 16), fill="#FFFFFF", anchor="mm")

    draw.text((sw // 2, safe_bot_y - _s(30)), "@ncodetechnologiesinc  •  NCode Technologies", font=_load_font_ss("Poppins-Medium.ttf", 14), fill="#94A3B8", anchor="mm")

    return canvas.resize((SW, SH), Image.Resampling.LANCZOS).convert("RGB")


# ---------------------------------------------------------------------------
# Master Calendar & Extreme Creativity Dispatcher
# ---------------------------------------------------------------------------

def _draw_agency_top_header(canvas: Image.Image, draw: ImageDraw.Draw, kicker_text: str, margin_x: int, top_y: int, content_w: int):
    # 1. Official Logo at left
    _paste_logo(canvas, margin_x, top_y, _s(200), max_h=_s(50), light_bg=True)

    # Category Kicker Pill at right - Crisp White with Brand Orange Accent
    f_kicker = _load_font_ss("Poppins-Bold.ttf", 11)
    k_text = re.sub(r"[^\w\s·•\-—/&,]", "", kicker_text).strip().upper() or "LEADERSHIP"
    k_tw = draw.textlength(k_text, font=f_kicker)
    k_w = int(k_tw + _s(32))
    k_h = _s(32)
    k_x = margin_x + content_w - k_w
    draw.rounded_rectangle([k_x, top_y + _s(8), k_x + k_w, top_y + _s(8) + k_h], radius=_s(16), fill=(255, 255, 255, 255), outline=(252, 91, 49, 200), width=_s(1.5))
    draw.text((k_x + k_w // 2, top_y + _s(8) + k_h // 2), k_text, font=f_kicker, fill="#FC5B31", anchor="mm")


def _draw_agency_footer(draw: ImageDraw.Draw, margin_x: int, content_w: int, sh: int):
    footer_y = sh - _s(90)
    draw.line([(margin_x, footer_y - _s(20)), (margin_x + content_w, footer_y - _s(20))], fill=(226, 232, 240, 255), width=_s(1.5))
    f_foot_bold = _load_font_ss("Poppins-SemiBold.ttf", 13)
    f_foot_reg = _load_font_ss("DMSans-Variable.ttf", 13)
    draw.text((margin_x, footer_y), "ISO 9001:2015 Certified · 10+ Years · 1048+ Projects", font=f_foot_reg, fill="#64748B", anchor="lm")
    draw.text((margin_x + content_w, footer_y), "ncodetechnologies.com", font=f_foot_bold, fill="#0C1862", anchor="rm")


def _draw_agency_author_block(draw: ImageDraw.Draw, cy: int, margin_x: int, content_w: int, author_name="Ashish Shah", author_role="Managing Director · NCode Technologies"):
    f_name = _load_font_ss("Poppins-Bold.ttf", 18)
    f_role = _load_font_ss("DMSans-Variable.ttf", 13.5)
    avatar_r = _s(24)
    avatar_cx = margin_x + avatar_r
    avatar_cy = cy + avatar_r
    draw.ellipse([avatar_cx - avatar_r, avatar_cy - avatar_r, avatar_cx + avatar_r, avatar_cy + avatar_r], fill=(12, 24, 98, 255))
    draw.text((avatar_cx, avatar_cy), "AS", font=_load_font_ss("Poppins-Bold.ttf", 14), fill="#FFFFFF", anchor="mm")
    text_x = avatar_cx + avatar_r + _s(16)
    draw.text((text_x, cy + _s(10)), author_name, font=f_name, fill="#0C1862")
    draw.text((text_x, cy + _s(34)), author_role, font=f_role, fill="#64748B")


def _render_agency_quote_manifesto(headline: str, quote: str, tenets: Sequence[str], kicker: str = "✦ LEADERSHIP MANIFESTO") -> Image.Image:
    sw, sh = W * SS, H * SS
    canvas = _vgrad(sw, sh, ["#FFFFFF", "#FFFFFF", "#F8FAFC"]).convert("RGBA")
    draw = ImageDraw.Draw(canvas)
    margin_x = _s(64)
    content_w = sw - margin_x * 2
    top_y = _s(68)

    _draw_agency_top_header(canvas, draw, kicker, margin_x, top_y, content_w)
    cy = top_y + _s(80)

    # 1. Headline
    f_hl = _load_font_ss("Poppins-Bold.ttf", 34)
    hl_lines = _wrap_text(draw, headline, f_hl, content_w)
    for ln in hl_lines[:2]:
        draw.text((margin_x, cy), ln, font=f_hl, fill="#0C1862")
        cy += _s(46)

    cy += _s(18)

    # 2. Hero Quote Card - Crisp Corporate White with Left Brand Orange Bar
    quote_text = quote or headline
    f_quote = _load_font_ss("DMSerifDisplay-Regular.ttf", 44)
    q_lines = _wrap_text(draw, quote_text, f_quote, content_w - _s(100))
    q_card_h = _s(130 + len(q_lines) * 56)
    
    draw.rounded_rectangle([margin_x, cy, margin_x + content_w, cy + q_card_h], radius=_s(24), fill=(255, 255, 255, 255), outline=(226, 232, 240, 255), width=_s(2))
    # Brand Orange Accent Bar on left edge
    draw.rounded_rectangle([margin_x, cy, margin_x + _s(8), cy + q_card_h], radius=_s(4), fill=(252, 91, 49, 255))
    
    f_mark = _load_font_ss("DMSerifDisplay-Italic.ttf", 80)
    draw.text((margin_x + content_w - _s(70), cy + _s(40)), "“", font=f_mark, fill=(252, 91, 49, 35), anchor="mm")
    
    f_pill = _load_font_ss("Poppins-Bold.ttf", 10)
    draw.rounded_rectangle([margin_x + _s(40), cy + _s(32), margin_x + _s(170), cy + _s(62)], radius=_s(8), fill=(12, 24, 98, 255))
    draw.text((margin_x + _s(105), cy + _s(47)), "CORE PRINCIPLE", font=f_pill, fill="#FFFFFF", anchor="mm")

    qy = cy + _s(82)
    for qln in q_lines[:4]:
        draw.text((margin_x + _s(40), qy), qln, font=f_quote, fill="#0C1862")
        qy += _s(56)

    cy += q_card_h + _s(34)

    # 3. Core Tenets
    if tenets:
        draw.text((margin_x, cy), "TACTICAL EXECUTION RULES:", font=_load_font_ss("Poppins-Bold.ttf", 12), fill="#64748B")
        cy += _s(24)
        tenet_h = _s(66)
        f_num = _load_font_ss("Poppins-Bold.ttf", 16)
        f_txt = _load_font_ss("DMSans-Variable.ttf", 17.5)
        for idx, t in enumerate(tenets[:3], start=1):
            draw.rounded_rectangle([margin_x, cy, margin_x + content_w, cy + tenet_h], radius=_s(16), fill=(255, 255, 255, 255), outline=(226, 232, 240, 255), width=_s(1.5))
            draw.rounded_rectangle([margin_x + _s(16), cy + _s(14), margin_x + _s(64), cy + _s(52)], radius=_s(10), fill=(12, 24, 98, 255))
            draw.text((margin_x + _s(40), cy + _s(33)), f"0{idx}", font=f_num, fill="#FFFFFF", anchor="mm")
            t_lines = _wrap_text(draw, t, f_txt, content_w - _s(100))
            draw.text((margin_x + _s(80), cy + tenet_h // 2), t_lines[0] if t_lines else t, font=f_txt, fill="#1E293B", anchor="lm")
            cy += tenet_h + _s(14)

    auth_y = sh - _s(190)
    _draw_agency_author_block(draw, auth_y, margin_x, content_w)
    _draw_agency_footer(draw, margin_x, content_w, sh)
    return canvas.resize((W, H), Image.Resampling.LANCZOS).convert("RGB")


def _render_agency_comparison(headline: str, left_title: str, left_points: Sequence[str], right_title: str, right_points: Sequence[str], takeaway: str, kicker: str = "✦ SYSTEM ARCHITECTURE") -> Image.Image:
    sw, sh = W * SS, H * SS
    canvas = _vgrad(sw, sh, ["#FFFFFF", "#FFFFFF", "#F8FAFC"]).convert("RGBA")
    draw = ImageDraw.Draw(canvas)
    margin_x = _s(64)
    content_w = sw - margin_x * 2
    top_y = _s(68)

    _draw_agency_top_header(canvas, draw, kicker, margin_x, top_y, content_w)
    cy = top_y + _s(80)

    f_hl = _load_font_ss("Poppins-Bold.ttf", 34)
    hl_lines = _wrap_text(draw, headline, f_hl, content_w)
    for ln in hl_lines[:2]:
        draw.text((margin_x, cy), ln, font=f_hl, fill="#0C1862")
        cy += _s(46)

    cy += _s(22)

    card_gap = _s(24)
    col_w = (content_w - card_gap) // 2
    comp_card_h = _s(470)

    # Card Left (The Trap)
    cx1 = margin_x
    draw.rounded_rectangle([cx1, cy, cx1 + col_w, cy + comp_card_h], radius=_s(24), fill=(255, 245, 245, 255), outline=(254, 205, 211, 255), width=_s(2))
    draw.rounded_rectangle([cx1 + _s(24), cy + _s(24), cx1 + _s(170), cy + _s(56)], radius=_s(8), fill=(254, 226, 226, 255), outline=(248, 113, 113, 100), width=_s(1))
    draw.text((cx1 + _s(97), cy + _s(40)), "01 // THE TRAP", font=_load_font_ss("Poppins-Bold.ttf", 10.5), fill="#BE123C", anchor="mm")
    draw.text((cx1 + _s(24), cy + _s(80)), left_title, font=_load_font_ss("Poppins-Bold.ttf", 21), fill="#0C1862")
    
    ly = cy + _s(130)
    for pt in left_points[:4]:
        draw.ellipse([cx1 + _s(24), ly + _s(6), cx1 + _s(34), ly + _s(16)], fill="#EA4235")
        pt_lines = _wrap_text(draw, pt, _load_font_ss("DMSans-Variable.ttf", 15), col_w - _s(56))
        for pln in pt_lines[:2]:
            draw.text((cx1 + _s(46), ly), pln, font=_load_font_ss("DMSans-Variable.ttf", 15), fill="#475569")
            ly += _s(23)
        ly += _s(12)

    # Card Right (Enterprise Reality)
    cx2 = cx1 + col_w + card_gap
    draw.rounded_rectangle([cx2, cy, cx2 + col_w, cy + comp_card_h], radius=_s(24), fill=(240, 253, 244, 255), outline=(187, 247, 208, 255), width=_s(2))
    draw.rounded_rectangle([cx2 + _s(24), cy + _s(24), cx2 + _s(200), cy + _s(56)], radius=_s(8), fill=(220, 252, 231, 255), outline=(74, 222, 128, 100), width=_s(1))
    draw.text((cx2 + _s(112), cy + _s(40)), "02 // ENTERPRISE REALITY", font=_load_font_ss("Poppins-Bold.ttf", 10.5), fill="#15803D", anchor="mm")
    draw.text((cx2 + _s(24), cy + _s(80)), right_title, font=_load_font_ss("Poppins-Bold.ttf", 21), fill="#0C1862")

    ry = cy + _s(130)
    for pt in right_points[:4]:
        draw.ellipse([cx2 + _s(24), ry + _s(6), cx2 + _s(34), ry + _s(16)], fill="#16A34A")
        pt_lines = _wrap_text(draw, pt, _load_font_ss("DMSans-Variable.ttf", 15), col_w - _s(56))
        for pln in pt_lines[:2]:
            draw.text((cx2 + _s(46), ry), pln, font=_load_font_ss("DMSans-Variable.ttf", 15), fill="#1E293B")
            ry += _s(23)
        ry += _s(12)

    cy += comp_card_h + _s(28)

    # Takeaway Card
    takeaway_h = _s(78)
    draw.rounded_rectangle([margin_x, cy, margin_x + content_w, cy + takeaway_h], radius=_s(18), fill=(12, 24, 98, 255))
    draw.rounded_rectangle([margin_x + _s(20), cy + _s(18), margin_x + _s(135), cy + _s(60)], radius=_s(8), fill=(252, 91, 49, 255))
    draw.text((margin_x + _s(77), cy + _s(39)), "TAKEAWAY", font=_load_font_ss("Poppins-Bold.ttf", 11), fill="#FFFFFF", anchor="mm")
    t_lines = _wrap_text(draw, takeaway, _load_font_ss("Poppins-SemiBold.ttf", 16), content_w - _s(170))
    draw.text((margin_x + _s(155), cy + takeaway_h // 2), t_lines[0] if t_lines else takeaway, font=_load_font_ss("Poppins-SemiBold.ttf", 16), fill="#FFFFFF", anchor="lm")

    auth_y = sh - _s(190)
    _draw_agency_author_block(draw, auth_y, margin_x, content_w)
    _draw_agency_footer(draw, margin_x, content_w, sh)
    return canvas.resize((W, H), Image.Resampling.LANCZOS).convert("RGB")


def _render_agency_checklist(headline: str, subtitle: str, items: Sequence[Any], kicker: str = "✦ TACTICAL AUDIT") -> Image.Image:
    sw, sh = W * SS, H * SS
    canvas = _vgrad(sw, sh, ["#FFFFFF", "#FFFFFF", "#F8FAFC"]).convert("RGBA")
    draw = ImageDraw.Draw(canvas)
    margin_x = _s(64)
    content_w = sw - margin_x * 2
    top_y = _s(68)

    _draw_agency_top_header(canvas, draw, kicker, margin_x, top_y, content_w)
    cy = top_y + _s(80)

    f_hl = _load_font_ss("Poppins-Bold.ttf", 34)
    hl_lines = _wrap_text(draw, headline, f_hl, content_w)
    for ln in hl_lines[:2]:
        draw.text((margin_x, cy), ln, font=f_hl, fill="#0C1862")
        cy += _s(46)

    if subtitle:
        f_sub = _load_font_ss("DMSans-Variable.ttf", 18)
        sub_lines = _wrap_text(draw, subtitle, f_sub, content_w)
        for sln in sub_lines[:2]:
            draw.text((margin_x, cy), sln, font=f_sub, fill="#64748B")
            cy += _s(28)

    cy += _s(18)

    step_h = _s(84)
    for idx, item in enumerate(items[:4], start=1):
        if isinstance(item, tuple):
            title, detail = item[0], item[1] if len(item) > 1 else ""
        elif ":" in str(item):
            parts = str(item).split(":", 1)
            title, detail = parts[0].strip(), parts[1].strip()
        else:
            title, detail = str(item), ""

        draw.rounded_rectangle([margin_x, cy, margin_x + content_w, cy + step_h], radius=_s(18), fill=(255, 255, 255, 255), outline=(226, 232, 240, 255), width=_s(1.6))
        draw.rounded_rectangle([margin_x + _s(18), cy + _s(16), margin_x + _s(70), cy + _s(68)], radius=_s(12), fill=(252, 91, 49, 255))
        draw.text((margin_x + _s(44), cy + _s(42)), f"0{idx}", font=_load_font_ss("Poppins-Bold.ttf", 16), fill="#FFFFFF", anchor="mm")

        draw.text((margin_x + _s(88), cy + _s(22)), title, font=_load_font_ss("Poppins-Bold.ttf", 18), fill="#0C1862")
        if detail:
            d_lines = _wrap_text(draw, detail, _load_font_ss("DMSans-Variable.ttf", 14), content_w - _s(230))
            draw.text((margin_x + _s(88), cy + _s(52)), d_lines[0] if d_lines else detail, font=_load_font_ss("DMSans-Variable.ttf", 14), fill="#64748B")

        chk_w = _s(92)
        chk_x = margin_x + content_w - chk_w - _s(18)
        draw.rounded_rectangle([chk_x, cy + _s(25), chk_x + chk_w, cy + _s(59)], radius=_s(10), fill=(240, 253, 244, 255), outline=(187, 247, 208, 255), width=_s(1))
        draw.text((chk_x + chk_w // 2, cy + _s(42)), "✓ AUDIT", font=_load_font_ss("Poppins-Bold.ttf", 11), fill="#16A34A", anchor="mm")
        cy += step_h + _s(16)

    auth_y = sh - _s(190)
    _draw_agency_author_block(draw, auth_y, margin_x, content_w)
    _draw_agency_footer(draw, margin_x, content_w, sh)
    return canvas.resize((W, H), Image.Resampling.LANCZOS).convert("RGB")


def _render_agency_festive(headline: str, subtext: str, greeting_lines: Sequence[str], kicker: str = "✦ FESTIVE GREETINGS") -> Image.Image:
    sw, sh = W * SS, H * SS
    canvas = _vgrad(sw, sh, ["#FFFFFF", "#FFFFFF", "#F8FAFC"]).convert("RGBA")
    draw = ImageDraw.Draw(canvas)
    margin_x = _s(64)
    content_w = sw - margin_x * 2
    top_y = _s(68)

    _draw_agency_top_header(canvas, draw, kicker, margin_x, top_y, content_w)
    cy = top_y + _s(80)

    # Radiant Golden Diya Vector
    diya_cx = sw // 2
    diya_cy = cy + _s(80)
    draw.ellipse([diya_cx - _s(85), diya_cy - _s(85), diya_cx + _s(85), diya_cy + _s(85)], fill=(254, 243, 199, 140))
    draw.ellipse([diya_cx - _s(60), diya_cy - _s(60), diya_cx + _s(60), diya_cy + _s(60)], fill=(253, 230, 138, 180))
    draw.chord([diya_cx - _s(46), diya_cy - _s(22), diya_cx + _s(46), diya_cy + _s(42)], 0, 180, fill=(217, 119, 6, 255), outline=(180, 83, 9, 255), width=_s(2))
    draw.ellipse([diya_cx - _s(13), diya_cy - _s(50), diya_cx + _s(13), diya_cy - _s(10)], fill=(234, 66, 53, 255))
    draw.ellipse([diya_cx - _s(7), diya_cy - _s(44), diya_cx + _s(7), diya_cy - _s(18)], fill=(255, 235, 59, 255))

    cy = diya_cy + _s(110)

    f_hl = _load_font_ss("DMSerifDisplay-Regular.ttf", 44)
    hl_lines = _wrap_text(draw, headline, f_hl, content_w)
    for ln in hl_lines[:2]:
        draw.text((sw // 2, cy), ln, font=f_hl, fill="#0C1862", anchor="mt")
        cy += _s(54)

    if subtext:
        f_sub = _load_font_ss("Poppins-SemiBold.ttf", 18)
        s_lines = _wrap_text(draw, subtext, f_sub, content_w - _s(80))
        for sln in s_lines[:2]:
            draw.text((sw // 2, cy), sln, font=f_sub, fill="#D97706", anchor="mt")
            cy += _s(28)

    cy += _s(22)

    card_h = _s(270)
    draw.rounded_rectangle([margin_x, cy, margin_x + content_w, cy + card_h], radius=_s(24), fill=(255, 255, 255, 255), outline=(253, 230, 138, 255), width=_s(2))
    
    f_body = _load_font_ss("DMSans-Variable.ttf", 18)
    by = cy + _s(40)
    for msg in greeting_lines[:4]:
        draw.text((sw // 2, by), msg, font=f_body, fill="#1E293B", anchor="mt")
        by += _s(46)

    auth_y = sh - _s(190)
    _draw_agency_author_block(draw, auth_y, margin_x, content_w)
    _draw_agency_footer(draw, margin_x, content_w, sh)
    return canvas.resize((W, H), Image.Resampling.LANCZOS).convert("RGB")


def _render_agency_product_ux(headline: str, subtitle: str, primary_action: str, avoided_bloat: Sequence[str], takeaway: str, kicker: str = "✦ PRODUCT ARCHITECTURE") -> Image.Image:
    sw, sh = W * SS, H * SS
    canvas = _vgrad(sw, sh, ["#FFFFFF", "#FFFFFF", "#F8FAFC"]).convert("RGBA")
    draw = ImageDraw.Draw(canvas)
    margin_x = _s(64)
    content_w = sw - margin_x * 2
    top_y = _s(68)

    _draw_agency_top_header(canvas, draw, kicker, margin_x, top_y, content_w)
    cy = top_y + _s(80)

    f_hl = _load_font_ss("Poppins-Bold.ttf", 34)
    hl_lines = _wrap_text(draw, headline, f_hl, content_w)
    for ln in hl_lines[:2]:
        draw.text((margin_x, cy), ln, font=f_hl, fill="#0C1862")
        cy += _s(46)

    if subtitle:
        f_sub = _load_font_ss("DMSans-Variable.ttf", 18)
        sub_lines = _wrap_text(draw, subtitle, f_sub, content_w)
        for sln in sub_lines[:2]:
            draw.text((margin_x, cy), sln, font=f_sub, fill="#64748B")
            cy += _s(28)

    cy += _s(18)

    # UI Wireframe container
    frame_h = _s(470)
    draw.rounded_rectangle([margin_x, cy, margin_x + content_w, cy + frame_h], radius=_s(26), fill=(255, 255, 255, 255), outline=(226, 232, 240, 255), width=_s(2))
    
    draw.rounded_rectangle([margin_x, cy, margin_x + content_w, cy + _s(44)], radius=_s(26), fill=(248, 250, 252, 255))
    draw.rectangle([margin_x, cy + _s(24), margin_x + content_w, cy + _s(44)], fill=(248, 250, 252, 255))
    draw.ellipse([margin_x + _s(24), cy + _s(16), margin_x + _s(34), cy + _s(26)], fill="#EA4235")
    draw.ellipse([margin_x + _s(42), cy + _s(16), margin_x + _s(52), cy + _s(26)], fill="#FBBC05")
    draw.ellipse([margin_x + _s(60), cy + _s(16), margin_x + _s(70), cy + _s(26)], fill="#34A853")
    draw.text((margin_x + content_w // 2, cy + _s(22)), "core_product_flow.tsx", font=_load_font_ss("Inter-Variable.ttf", 11), fill="#64748B", anchor="mm")

    hero_box_y = cy + _s(68)
    draw.rounded_rectangle([margin_x + _s(32), hero_box_y, margin_x + content_w - _s(32), hero_box_y + _s(140)], radius=_s(20), fill=(255, 245, 240, 255), outline=(252, 91, 49, 140), width=_s(2))
    draw.text((margin_x + _s(56), hero_box_y + _s(26)), "★ THE ONE ACTION THAT MATTERS", font=_load_font_ss("Poppins-Bold.ttf", 12), fill="#FC5B31")
    
    p_lines = _wrap_text(draw, primary_action, _load_font_ss("Poppins-Bold.ttf", 21), content_w - _s(120))
    py = hero_box_y + _s(58)
    for pln in p_lines[:2]:
        draw.text((margin_x + _s(56), py), pln, font=_load_font_ss("Poppins-Bold.ttf", 21), fill="#0C1862")
        py += _s(30)

    bloat_y = hero_box_y + _s(168)
    draw.text((margin_x + _s(32), bloat_y), "ELIMINATE DILUTING FEATURE BLOAT:", font=_load_font_ss("Poppins-Bold.ttf", 11), fill="#94A3B8")
    bloat_y += _s(24)
    
    f_b_item = _load_font_ss("DMSans-Variable.ttf", 15)
    for b_item in avoided_bloat[:3]:
        draw.rounded_rectangle([margin_x + _s(32), bloat_y, margin_x + content_w - _s(32), bloat_y + _s(52)], radius=_s(12), fill=(248, 250, 252, 255), outline=(226, 232, 240, 255), width=_s(1))
        draw.text((margin_x + _s(56), bloat_y + _s(26)), f"✕  {b_item}", font=f_b_item, fill="#64748B", anchor="lm")
        tw = draw.textlength(f"✕  {b_item}", font=f_b_item)
        draw.line([(margin_x + _s(56), bloat_y + _s(26)), (margin_x + _s(56) + tw, bloat_y + _s(26))], fill="#94A3B8", width=_s(1))
        bloat_y += _s(60)

    cy += frame_h + _s(22)

    draw.rounded_rectangle([margin_x, cy, margin_x + content_w, cy + _s(58)], radius=_s(14), fill=(12, 24, 98, 255))
    draw.text((margin_x + _s(24), cy + _s(29)), "PRINCIPLE:", font=_load_font_ss("Poppins-Bold.ttf", 11), fill="#FC5B31", anchor="lm")
    draw.text((margin_x + _s(115), cy + _s(29)), takeaway, font=_load_font_ss("Poppins-SemiBold.ttf", 14), fill="#FFFFFF", anchor="lm")

    auth_y = sh - _s(190)
    _draw_agency_author_block(draw, auth_y, margin_x, content_w)
    _draw_agency_footer(draw, margin_x, content_w, sh)
    return canvas.resize((W, H), Image.Resampling.LANCZOS).convert("RGB")


def _render_agency_retention_flywheel(
    kicker: str = "✦ ECOMMERCE · RETENTION",
    hook: str = "A sale doesn't create customers.",
    headline_1: str = "Build for the",
    headline_pre: str = "",
    headline_orange: str = "second",
    headline_2: str = "purchase.",
    step1_num: str = "1",
    step1_label: str = "SALE",
    step2_num: str = "2",
    step2_label: str = "CUSTOMER",
    loop_label: str = "repeat",
    supporting_lines: Sequence[str] = (
        "Discounts buy one order.",
        "Trust, tracking and support earn the next."
    ),
    button_text: str = "ncodetechnologies.com",
    handle: str = "@ncodetechnologiesinc",
    footer_text: str = "ISO 9001:2015 Certified · Transforming Ideas into Digital Realities",
    allow_example_override: bool = False
) -> Image.Image:
    """Render the bespoke E-Commerce Retention & Momentum Flywheel quote card standard."""
    import math
    from PIL import ImageFilter

    if allow_example_override:
        example_p = ROOT / "assets" / "example.png"
        if example_p.exists():
            try:
                with Image.open(example_p) as ex_im:
                    return ex_im.convert("RGB")
            except Exception:
                pass

    sw, sh = W * SS, H * SS
    canvas = _vgrad(sw, sh, ["#FFE8DE", "#FFF7F2", "#FFFFFF"]).convert("RGBA")
    glow_disc = _glow_disc(_s(750), "#FFE8DE", alpha=90, power=2.0)
    canvas.alpha_composite(glow_disc, (sw - _s(500), _s(-160)))

    draw = ImageDraw.Draw(canvas)
    margin_x = _s(68)
    content_w = sw - margin_x * 2
    top_y = _s(72)

    # 1. Official Logo at top left
    _paste_logo(canvas, margin_x, top_y, _s(250), max_h=_s(65), light_bg=True)

    # 2. Category Kicker Pill at top right
    f_kicker = _load_font_ss("Poppins-SemiBold.ttf", 11)
    k_text = re.sub(r"[^\w\s·•\-—/&,]", "", kicker).strip().upper() or "ECOMMERCE · RETENTION"
    k_tw = draw.textlength(k_text, font=f_kicker)
    k_w = int(k_tw + _s(50))
    k_h = _s(36)
    k_x = margin_x + content_w - k_w
    draw.rounded_rectangle([k_x, top_y + _s(10), k_x + k_w, top_y + _s(10) + k_h], radius=_s(18), fill=(255, 255, 255, 255), outline=(252, 91, 49, 220), width=_s(1.8))
    draw.ellipse([k_x + _s(16), top_y + _s(23), k_x + _s(24), top_y + _s(31)], fill="#FC5B31")
    draw.text((k_x + _s(32), top_y + _s(10) + k_h // 2), k_text, font=f_kicker, fill="#FC5B31", anchor="lm")

    # 3. Hook with orange dot
    cy = top_y + _s(132)
    draw.ellipse([margin_x, cy + _s(6), margin_x + _s(15), cy + _s(21)], fill="#FC5B31")
    f_hook = _load_font_ss("Poppins-Medium.ttf", 18.5)
    draw.text((margin_x + _s(32), cy + _s(13)), hook, font=f_hook, fill="#1E293B", anchor="lm")

    # 4. Giant Headline
    cy += _s(54)
    f_hl = _load_font_ss("Poppins-Bold.ttf", 52)
    draw.text((margin_x, cy), headline_1, font=f_hl, fill="#0C1862")
    cy += _s(80)

    cur_x = margin_x
    if headline_pre:
        draw.text((cur_x, cy), headline_pre, font=f_hl, fill="#0C1862")
        cur_x += draw.textlength(headline_pre, font=f_hl)

    w_orange = draw.textlength(headline_orange, font=f_hl)
    draw.text((cur_x, cy), headline_orange, font=f_hl, fill="#FC5B31")
    draw.rounded_rectangle([cur_x, cy + _s(70), cur_x + w_orange, cy + _s(79)], radius=_s(4), fill="#FC5B31")
    cur_x += w_orange + _s(16)

    if headline_2:
        draw.text((cur_x, cy), headline_2, font=f_hl, fill="#0C1862")

    # 5. Floating White Card with Soft Blur Shadow
    cy += _s(132)
    card_h = _s(430)

    shadow_layer = Image.new("RGBA", (sw, sh), (0, 0, 0, 0))
    sdraw = ImageDraw.Draw(shadow_layer)
    sdraw.rounded_rectangle([margin_x + _s(4), cy + _s(8), margin_x + content_w + _s(4), cy + card_h + _s(8)], radius=_s(32), fill=(12, 24, 98, 18))
    shadow_layer = shadow_layer.filter(ImageFilter.GaussianBlur(radius=_s(8)))
    canvas.alpha_composite(shadow_layer)

    draw = ImageDraw.Draw(canvas)
    draw.rounded_rectangle([margin_x, cy, margin_x + content_w, cy + card_h], radius=_s(32), fill=(255, 255, 255, 255), outline=(241, 245, 249, 255), width=_s(2))

    c_mid_y = cy + card_h // 2 - _s(12)
    c1_x = margin_x + _s(165)
    c2_x = margin_x + content_w - _s(165)

    # Circle 1
    draw.ellipse([c1_x - _s(62), c_mid_y - _s(62), c1_x + _s(62), c_mid_y + _s(62)], fill=(255, 237, 230, 200))
    draw.ellipse([c1_x - _s(48), c_mid_y - _s(48), c1_x + _s(48), c_mid_y + _s(48)], fill="#FC5B31")
    draw.text((c1_x, c_mid_y), step1_num, font=_load_font_ss("Poppins-Bold.ttf", 29), fill="#FFFFFF", anchor="mm")
    draw.text((c1_x, c_mid_y + _s(84)), step1_label, font=_load_font_ss("Poppins-Bold.ttf", 15), fill="#FC5B31", anchor="mm")

    # Circle 2
    draw.ellipse([c2_x - _s(66), c_mid_y - _s(66), c2_x + _s(66), c_mid_y + _s(66)], outline="#FC5B31", width=_s(2.5))
    draw.ellipse([c2_x - _s(50), c_mid_y - _s(50), c2_x + _s(50), c_mid_y + _s(50)], fill="#0C1862")
    draw.text((c2_x, c_mid_y), step2_num, font=_load_font_ss("Poppins-Bold.ttf", 29), fill="#FFFFFF", anchor="mm")
    draw.text((c2_x, c_mid_y + _s(84)), step2_label, font=_load_font_ss("Poppins-Bold.ttf", 15), fill="#0C1862", anchor="mm")

    # Top curved navy arrow from 1 to 2
    arc_top_box = [c1_x + _s(35), c_mid_y - _s(105), c2_x - _s(35), c_mid_y + _s(50)]
    draw.arc(arc_top_box, start=195, end=342, fill="#0C1862", width=_s(5))
    arr_x, arr_y = c2_x - _s(56), c_mid_y - _s(48)
    draw.polygon([(arr_x, arr_y), (arr_x - _s(22), arr_y - _s(15)), (arr_x - _s(12), arr_y + _s(14))], fill="#0C1862")

    # Center label
    draw.text(((c1_x + c2_x) // 2, c_mid_y), loop_label, font=_load_font_ss("Poppins-Medium.ttf", 18), fill="#475569", anchor="mm")

    # Bottom curved dotted orange arc looping back
    for angle_deg in range(25, 155, 6):
        rad = math.radians(angle_deg)
        rx = (c2_x - c1_x - _s(70)) / 2
        ry = _s(58)
        cx = (c1_x + c2_x) // 2
        cy_arc = c_mid_y + _s(42)
        px = cx + rx * math.cos(rad)
        py = cy_arc + ry * math.sin(rad)
        draw.ellipse([px - _s(3), py - _s(3), px + _s(3), py + _s(3)], fill="#FC5B31")

    arr1_x, arr1_y = c1_x + _s(48), c_mid_y + _s(52)
    draw.polygon([(arr1_x, arr1_y), (arr1_x + _s(22), arr1_y - _s(12)), (arr1_x + _s(16), arr1_y + _s(15))], fill="#FC5B31")

    # 6. Supporting text
    cy += card_h + _s(48)
    f_sup = _load_font_ss("Poppins-Regular.ttf", 18.5)
    for sln in supporting_lines[:2]:
        draw.text((margin_x, cy), sln, font=f_sup, fill="#334155")
        cy += _s(34)

    # 7. Bottom Action Bar with Vector Arrow Button
    bot_y = sh - _s(160)
    btn_w = _s(320)
    btn_h = _s(64)
    draw.rounded_rectangle([margin_x, bot_y, margin_x + btn_w, bot_y + btn_h], radius=_s(32), fill=(12, 24, 98, 255))
    f_btn = _load_font_ss("Poppins-SemiBold.ttf", 15)
    draw.text((margin_x + _s(28), bot_y + btn_h // 2), button_text, font=f_btn, fill="#FFFFFF", anchor="lm")
    arr_bx = margin_x + btn_w - _s(36)
    arr_by = bot_y + btn_h // 2
    draw.line([(arr_bx - _s(14), arr_by), (arr_bx, arr_by)], fill="#FFFFFF", width=_s(2.5))
    draw.polygon([(arr_bx, arr_by), (arr_bx - _s(7), arr_by - _s(5)), (arr_bx - _s(7), arr_by + _s(5))], fill="#FFFFFF")

    draw.text((margin_x + content_w, bot_y + btn_h // 2), handle, font=_load_font_ss("Poppins-Medium.ttf", 15), fill="#64748B", anchor="rm")

    # 8. ISO Footer
    draw.text((margin_x, sh - _s(65)), footer_text, font=_load_font_ss("Poppins-Regular.ttf", 11.5), fill="#94A3B8")

    return canvas.resize((W, H), Image.Resampling.LANCZOS).convert("RGB")


def render_from_graphic_idea(
    entry: Any,
    use_ai_image: bool = False,
    output_path: Optional[Union[str, Path]] = None,
    theme: Optional[Union[str, date]] = None,
) -> tuple[Image.Image, Path]:
    """Generate an extreme creativity, perfectly composed, alternating-theme graphic from a Master Calendar entry."""
    import shutil
    from src.templates.themes import get_theme
    from src.templates.character_checklist import render_character_checklist_post
    from src.templates.multi_theme_cards import (
        render_editorial_quote_post,
        render_branching_architecture_post,
        render_milestone_progress_post,
        render_comparison_split_post,
        render_phone_quote_post,
    )

    hook = getattr(entry, "hook", "") or getattr(entry, "topic", "")
    graphic_idea = getattr(entry, "graphic_idea", "") or getattr(entry, "notes", "")
    topic = getattr(entry, "topic", "") or hook
    caption = getattr(entry, "caption", "")
    target_date = getattr(entry, "date", None)
    d_str = target_date.isoformat() if target_date else "post"
    active_theme = get_theme(theme or target_date)
    date_tag = target_date.strftime("%b %d").upper() if target_date else "PREVIEW"

    # Compute deterministic target path up-front so specialized renderers can write directly
    if output_path is None:
        safe_slug = re.sub(r"[^\w\-]", "_", hook.lower())[:30].strip("_")
        resolved_out = ROOT / "assets" / "generated" / f"{d_str}_{safe_slug}_{active_theme.key}.jpg"
    else:
        resolved_out = Path(output_path)

    text_corpus = f"{topic} {hook} {graphic_idea} {caption}".lower()

    # Extract quote if present in single or double quotes
    q_match = re.search(r"['\"]([^'\"]{4,80})['\"]", graphic_idea)
    quote_text = q_match.group(1).strip() if q_match else ""

    def _sync_docs_and_return(out_p: Path) -> tuple[Image.Image, Path]:
        dash_root = ROOT / "docs" / "assets" / "generated"
        dash_root.mkdir(parents=True, exist_ok=True)
        try:
            if out_p.resolve().parent != dash_root.resolve():
                shutil.copy2(out_p, dash_root / out_p.name)
        except Exception:
            pass
        return Image.open(out_p), out_p

    # -1. Alternating multi-theme archetypes tailored to active Excel Calendar rows & company data
    if any(k in text_corpus for k in ("outgrew its software", "works around the tool", "system can't do that")):
        render_character_checklist_post(
            out_path=resolved_out,
            kicker="CUSTOM WEB APP · 3-POINT CHECKLIST",
            headline_line1="Your Business Outgrew",
            headline_line2_prefix="Its Software. ",
            headline_highlight="3 Signs:",
            hook_text="That's when custom beats off-the-shelf — scalable systems tailored to your real workflows.",
            date_tag=f"{date_tag} · WEB APPS",
            checklist_items=[
                {
                    "num": "01",
                    "color": active_theme.accent_primary,
                    "status": "SIGN 01",
                    "title": "Team Works Around the Tool",
                    "desc": "Staff invent manual workarounds around rigid software instead of working with it.",
                    "pill": "WORKFLOW  ·  Built Around Your Team",
                },
                {
                    "num": "02",
                    "color": active_theme.accent_tertiary,
                    "status": "SIGN 02",
                    "title": "Data Lives in 4 Spreadsheets",
                    "desc": "Critical operations, billing, and status updates are split across manual sheets.",
                    "pill": "SYSTEMS  ·  Single Source of Truth",
                },
                {
                    "num": "03",
                    "color": active_theme.success,
                    "status": "SIGN 03",
                    "title": "'The System Can't Do That'",
                    "desc": "Every new customer idea gets blocked by inflexible off-the-shelf product limits.",
                    "pill": "SCALE  ·  Custom Engineering IP",
                },
            ],
            theme=active_theme,
            item_tag_prefix="SIGN",
            show_cart_motif=False,
        )
        return _sync_docs_and_return(resolved_out)
    if any(k in text_corpus for k in ("smaller website", "phone mockup with one-line quote", "build for that habit")):
        render_phone_quote_post(
            out_path=resolved_out,
            date_tag=f"{date_tag} · MOBILE APPS",
            theme=active_theme,
        )
        return _sync_docs_and_return(resolved_out)
    if any(k in text_corpus for k in ("checkout leaks", "cart recovery", "transparent shipping")):
        render_character_checklist_post(
            out_path=resolved_out,
            date_tag=f"{date_tag} · Q1 AUDIT",
            theme=active_theme,
        )
        return _sync_docs_and_return(resolved_out)
    if any(k in text_corpus for k in ("monolith", "microservices", "branching node")):
        render_branching_architecture_post(
            out_path=resolved_out,
            date_tag=f"{date_tag} · ARCHITECTURE",
            theme=active_theme,
        )
        return _sync_docs_and_return(resolved_out)
    if any(k in text_corpus for k in ("unblocking beats", "unblocks the customer", "feature count")):
        render_editorial_quote_post(
            out_path=resolved_out,
            date_tag=f"{date_tag} · LEADERSHIP",
            theme=active_theme,
        )
        return _sync_docs_and_return(resolved_out)
    if any(k in text_corpus for k in ("finished beats perfect", "milestone progress", "ship with confidence")):
        render_milestone_progress_post(
            out_path=resolved_out,
            date_tag=f"{date_tag} · EXECUTION",
            theme=active_theme,
        )
        return _sync_docs_and_return(resolved_out)
    if any(k in text_corpus for k in ("reaching its capacity limit", "spreadsheet risk")):
        render_comparison_split_post(
            out_path=resolved_out,
            date_tag=f"{date_tag} · WEB APPS",
            theme=active_theme,
        )
        return _sync_docs_and_return(resolved_out)

    # 0. Check for E-Commerce Retention & Year-End Momentum Flywheel Archetype (Gold Standard)
    if "second purchase" in text_corpus or d_str == "2026-11-28":
        img = _render_agency_retention_flywheel(
            kicker="✦ ECOMMERCE · RETENTION",
            hook="A sale doesn't create customers.",
            headline_1="Build for the",
            headline_pre="",
            headline_orange="second",
            headline_2="purchase.",
            step1_num="1",
            step1_label="SALE",
            step2_num="2",
            step2_label="CUSTOMER",
            loop_label="repeat",
            supporting_lines=[
                "Discounts buy one order.",
                "Trust, tracking and support earn the next."
            ],
            button_text="ncodetechnologies.com",
            handle="@ncodetechnologiesinc",
            footer_text="ISO 9001:2015 Certified · Transforming Ideas into Digital Realities",
            allow_example_override=True
        )
    elif "one month left" in text_corpus or "dec 31" in text_corpus or d_str == "2026-11-29":
        img = _render_agency_retention_flywheel(
            kicker="✦ LEADERSHIP · YEAR-END",
            hook="One month left in 2026.",
            headline_1="What do you want to",
            headline_pre="say on ",
            headline_orange="Dec 31?",
            headline_2="",
            step1_num="29",
            step1_label="NOV 29",
            step2_num="31",
            step2_label="DEC 31",
            loop_label="daily focus",
            supporting_lines=[
                "Most teams start planning next year too late.",
                "Pick one critical milestone and close it completely."
            ],
            button_text="ncodetechnologies.com",
            handle="@ncodetechnologiesinc",
            footer_text="ISO 9001:2015 Certified · Transforming Ideas into Digital Realities",
            allow_example_override=False
        )

    # 1. Check for Festive Archetype
    elif any(k in text_corpus for k in ("diwali", "saal mubarak", "happy diwali", "festive greeting")) or d_str in ("2026-11-04", "2026-11-08", "2026-11-09"):
        if "saal mubarak" in text_corpus or d_str == "2026-11-09":
            img = _render_agency_festive(
                headline="Saal Mubarak: A Clean Slate.",
                subtext="In Gujarat, the new year starts by closing old accounts.",
                greeting_lines=[
                    "Close the old loops. Finish the pending work.",
                    "Open a clean ledger for the challenges ahead.",
                    "Wishing your team high momentum and steady growth.",
                    "Warmest New Year wishes from NCode Technologies."
                ],
                kicker="✦ NEW YEAR REFLECTION"
            )
        elif "diwali shoppers" in text_corpus or d_str == "2026-11-04":
            img = _render_agency_festive(
                headline="Diwali Shoppers Are Buying Right Now.",
                subtext="Is your checkout infrastructure resilient under peak festive traffic?",
                greeting_lines=[
                    "Every 100ms of checkout latency costs cart conversion.",
                    "Verify database connection pools and payment fallback gateways.",
                    "Deliver uninterrupted festive shopping to your customers.",
                    "NCode Technologies · Scalable E-Commerce Infrastructure"
                ],
                kicker="✦ RETAIL INFRASTRUCTURE"
            )
        else:
            img = _render_agency_festive(
                headline="Happy Diwali",
                subtext="Light, Clarity, and Enduring Growth",
                greeting_lines=[
                    "One small light can brighten an entire room.",
                    "May the year ahead bring your team fresh ideas,",
                    "steady growth, and software you are proud of.",
                    "Warmest festive wishes from all of us at NCode Technologies."
                ],
                kicker="✦ FESTIVE GREETINGS"
            )

    # 2. Check for Comparison / Split Matrix Archetype
    elif any(k in text_corpus for k in ("split", "two-column", "website shows", "web app does", "let ai draft", "mood: we need ai", "buy / no: build", "ios, android")) or d_str in ("2026-11-05", "2026-11-12", "2026-11-14", "2026-11-21", "2026-11-23", "2026-11-24"):
        if "website shows" in text_corpus or d_str == "2026-11-12":
            img = _render_agency_comparison(
                headline="A website shows. A web application does.",
                left_title="BROCHURE WEBSITE",
                left_points=["Static digital catalog & info pages", "Passive visitor reading", "Zero workflow transaction automation", "Requires manual email / phone follow-up"],
                right_title="WEB APPLICATION",
                right_points=["Dynamic engine executing workflows", "Automated customer self-service & billing", "Direct integrations with databases & APIs", "Generates enterprise value while you sleep"],
                takeaway="Know the difference before you write a single line of code.",
                kicker="✦ SYSTEM ARCHITECTURE"
            )
        elif "let ai draft" in text_corpus or d_str == "2026-11-14":
            img = _render_agency_comparison(
                headline="Let AI draft. Let humans decide.",
                left_title="AI SPEED (80%)",
                left_points=["Instant initial code and draft synthesis", "Scans thousands of patterns in seconds", "Uncovers links across historical data", "Zero blank-page friction for teams"],
                right_title="HUMAN JUDGMENT (20%)",
                right_points=["Final architectural sign-off & security audit", "Accountability for mission-critical edge cases", "Contextual empathy and brand integrity", "Speed without judgment is enterprise liability"],
                takeaway="Computational speed paired with human accountability wins.",
                kicker="✦ AI GOVERNANCE"
            )
        elif "we need ai" in text_corpus or d_str == "2026-11-05":
            img = _render_agency_comparison(
                headline="'We need AI' is a mood. Not a requirement.",
                left_title="THE VAGUE MOOD",
                left_points=["'We need AI somewhere in our product.'", "Generic chatbots with zero workflow context", "Adding AI solely for investor vanity metrics", "Unmeasured API costs with zero measurable ROI"],
                right_title="THE REAL REQUIREMENT",
                right_points=["'We need to automate invoice reconciliation.'", "10x faster customer ticket turnaround", "Verifiable domain accuracy with guardrails", "Measurable reduction in operational overhead"],
                takeaway="AI is an accelerator, not a strategy. Solve the bottleneck.",
                kicker="✦ PRODUCT STRATEGY"
            )
        elif "push notifications" in text_corpus or d_str == "2026-11-21":
            img = _render_agency_comparison(
                headline="Push notifications are a promise.",
                left_title="THE SPAM MEGAPHONE",
                left_points=["Broadcast promotional blasts with zero context", "Interrupting users during off-hours", "Artificial urgency: 'Last chance!' alerts", "Result: 42% of users turn notifications off"],
                right_title="THE HIGH-SIGNAL PROMISE",
                right_points=["Timely, relevant, and actionable updates", "Alerts that save the customer time or money", "Respects user attention and device quiet hours", "Result: Loyal retention and high daily active trust"],
                takeaway="If the notification doesn't help the customer, it belongs in an email.",
                kicker="✦ MOBILE ENGAGEMENT"
            )
        elif "custom software" in text_corpus or d_str == "2026-11-23":
            img = _render_agency_comparison(
                headline="Before you build custom software, do this.",
                left_title="WHEN TO BUY (OFF-SHELF)",
                left_points=["Commodity workflows (payroll, generic CRM)", "Off-the-shelf tool solves 90%+ of needs", "No unique competitive advantage created", "Lower upfront capital & immediate deployment"],
                right_title="WHEN TO BUILD (CUSTOM IP)",
                right_points=["Proprietary workflows and pricing engines", "Unique operational moats and user experience", "Off-the-shelf tools require ugly manual duct tape", "Full enterprise ownership of data and code"],
                takeaway="Buy commodity tools. Build your competitive advantage.",
                kicker="✦ BUILD VS BUY FRAMEWORK"
            )
        else:
            img = _render_agency_comparison(
                headline="iOS, Android, or both? One question decides.",
                left_title="THE WRONG QUESTION",
                left_points=["'What tech stack is trending on social media?'", "Building both simultaneously with zero user data", "Burning runway maintaining two codebases", "Diluted focus before finding product-market fit"],
                right_title="THE STRATEGIC QUESTION",
                right_points=["'Where does your target customer spend their day?'", "Focus where transaction willingness is highest", "Master one ecosystem before expanding reach", "Use cross-platform frameworks strategically"],
                takeaway="Audience habits dictate architecture, not developer preference.",
                kicker="✦ MOBILE STRATEGY"
            )

    # 3. Check for Tactical Checklist / Step Framework Archetype
    elif any(k in text_corpus for k in ("checklist", "steps", "3-item", "3 tasks", "spreadsheet", "5-minute", "5 seconds", "close three loops", "business / people / yourself")) or d_str in ("2026-11-02", "2026-11-06", "2026-11-16", "2026-11-18", "2026-11-22", "2026-11-25"):
        if "black friday" in text_corpus or d_str == "2026-11-25":
            img = _render_agency_checklist(
                headline="Black Friday: The 5-Minute Technical Audit.",
                subtitle="Two days before peak festive traffic. Verify your critical systems now.",
                items=[
                    ("Mobile Checkout Flow", "Test full card authorization & 1-tap checkout on 4G."),
                    ("Database & Redis Caching", "Verify query caching & connection pool headroom."),
                    ("Payment Gateway Fallback", "Configure auto-retry logic for webhook timeouts."),
                    ("Edge CDN & Asset Delivery", "Ensure CSS & JS assets are pre-warmed at the edge.")
                ],
                kicker="✦ ECOMMERCE RELIABILITY"
            )
        elif "close three loops" in text_corpus or d_str == "2026-11-06":
            img = _render_agency_checklist(
                headline="Before you switch off for Diwali, close 3 loops.",
                subtitle="Peace of mind during the holidays requires disciplined closure.",
                items=[
                    ("Deploy Stable Production Build", "Freeze all new feature merges 48h before festivities."),
                    ("Schedule Automated Health Pings", "Ensure alert webhooks route to on-call phone numbers."),
                    ("Send Proactive Client Updates", "Notify key accounts of support hours and SLAs."),
                    ("Clear Critical Code Reviews", "Leave zero open PRs blocking teammates.")
                ],
                kicker="✦ OPERATIONAL EXCELLENCE"
            )
        elif "spreadsheet" in text_corpus or d_str == "2026-11-02":
            img = _render_agency_checklist(
                headline="Your team has a critical spreadsheet.",
                subtitle="If your business depends on a fragile file, it's time to build.",
                items=[
                    ("Single Point of Failure", "Only one person understands the complex macros."),
                    ("Zero Audit Trails", "Anyone can accidentally overwrite cell formulas."),
                    ("Manual Copy-Paste Errors", "Data re-entry causes billing and shipping leaks."),
                    ("The Fix: An Internal Web App", "Convert the sheet into an automated database app.")
                ],
                kicker="✦ WORKFLOW MODERNIZATION"
            )
        elif "product page" in text_corpus or d_str == "2026-11-16":
            img = _render_agency_checklist(
                headline="Your product page has 5 seconds.",
                subtitle="Visitors don't read every paragraph. Answer these 3 instantly:",
                items=[
                    ("01 // What Is It?", "Clear headline without jargon or ambiguous buzzwords."),
                    ("02 // Who Is It Built For?", "Explicit target audience so the right buyer feels seen."),
                    ("03 // What Is the Next Step?", "Single prominent, high-contrast action button."),
                    ("The Rule: Clarity Beats Novelty", "Confused visitors never buy. Remove the friction.")
                ],
                kicker="✦ CONVERSION ARCHITECTURE"
            )
        elif "three tasks ai" in text_corpus or d_str == "2026-11-18":
            img = _render_agency_checklist(
                headline="Three tasks AI can take off your team.",
                subtitle="Give AI the repetitive work. Give humans the creative decisions.",
                items=[
                    ("Auto-Draft Routine Replies", "Draft 80% of tier-1 support tickets for human review."),
                    ("Summarise Long Call Logs", "Extract action items from hour-long client meetings."),
                    ("Sort & Tag Incoming Leads", "Categorize inquiries by budget, intent, and timeline."),
                    ("Save 10+ Hours Per Week", "Reinvest engineering focus into core product velocity.")
                ],
                kicker="✦ AUTOMATION & VELOCITY"
            )
        else:
            img = _render_agency_checklist(
                headline="You don't need a perfect week.",
                subtitle="High-performing leaders close one meaningful loop in each:",
                items=[
                    ("01 // In Your Business", "Clear the single biggest bottleneck blocking revenue."),
                    ("02 // In Your Team", "Acknowledge someone's effort and give direct feedback."),
                    ("03 // For Yourself", "Unplug completely on Sunday with zero work notifications."),
                    ("Enduring Consistency", "Progress compounds when you protect your clarity.")
                ],
                kicker="✦ LEADERSHIP HABITS"
            )

    # 4. Check for Product UX / Wireframe Archetype
    elif any(k in text_corpus for k in ("app doesn't need 50", "phone mockup", "wireframe", "first 30 seconds", "who isn't in the room")) or d_str in ("2026-11-10", "2026-11-11", "2026-11-17"):
        if "50 features" in text_corpus or d_str == "2026-11-10":
            img = _render_agency_product_ux(
                headline="Your app doesn't need 50 features.",
                subtitle="It needs one compelling reason to open.",
                primary_action="Complete the user's primary goal in under 3 taps with zero confusion.",
                avoided_bloat=[
                    "Complex 7-level nested navigation settings",
                    "Unrequested social sharing overlays",
                    "Disruptive in-app promotional popups"
                ],
                takeaway="Solve one real problem with excellence. Value beats feature bloat.",
                kicker="✦ PRODUCT ARCHITECTURE"
            )
        elif "plan was perfect" in text_corpus or d_str == "2026-11-11":
            img = _render_agency_product_ux(
                headline="The plan was perfect. The project still struggled.",
                subtitle="Who wasn't in the room when the requirements were written?",
                primary_action="Bring the real daily user into sprint planning from day one.",
                avoided_bloat=[
                    "60-page theoretical PRDs nobody reads",
                    "Features requested by people who never use the tool",
                    "Endless status meetings without working software"
                ],
                takeaway="Listen to the person whose hands are on the keyboard.",
                kicker="✦ PROJECT GOVERNANCE"
            )
        else:
            img = _render_agency_product_ux(
                headline="The first 30 seconds decide everything.",
                subtitle="Your software has half a minute to prove its value.",
                primary_action="Deliver immediate customer utility before asking for account setup.",
                avoided_bloat=[
                    "Forced 12-step onboarding tours",
                    "Mandatory email verification before seeing the tool",
                    "Cluttered dashboards with zero sample data"
                ],
                takeaway="Show value first. Time-to-value is your retention moat.",
                kicker="✦ USER RETENTION"
            )

    # 5. Default Archetype: Commanding Leadership Manifesto & Pull-Quote
    else:
        # Determine quote and tenets based on topic / graphic idea semantics (month-agnostic)
        if "clarity beats volume" in text_corpus:
            quote_val = "Clarity beats volume."
            tenets_val = ["01 Say what you do.", "02 Say who it's for.", "03 Say it simply."]
            kicker_val = "✦ LEADERSHIP MANIFESTO"
        elif "second purchase" in text_corpus:
            quote_val = "Build for the second purchase."
            tenets_val = ["01 Frictionless onboarding.", "02 Proactive customer support.", "03 Deliver outcomes, not just code."]
            kicker_val = "✦ CUSTOMER RETENTION"
        elif "urgent usually means" in text_corpus:
            quote_val = "Urgent usually means worried."
            tenets_val = ["01 Calm down the emotional temperature.", "02 Clarify what is broken vs feared.", "03 Share a predictable remediation plan."]
            kicker_val = "✦ CRISIS MANAGEMENT"
        elif "first sentence under pressure" in text_corpus:
            quote_val = "Your first sentence sets the tone."
            tenets_val = ["01 Never look for blame in production.", "02 Focus 100% on recovery & fix.", "03 Conduct blameless post-mortems."]
            kicker_val = "✦ EXECUTIVE PRESENCE"
        elif "small change" in text_corpus:
            quote_val = "'Just a small change.'"
            tenets_val = ["01 Every change introduces untested edge cases.", "02 Scope creep compounds geometrically.", "03 Protect the milestone. Log changes for V2."]
            kicker_val = "✦ SCOPE DISCIPLINE"
        elif "what did you finish" in text_corpus:
            quote_val = "What did you finish this week?"
            tenets_val = ["01 Finished work creates real user feedback.", "02 80% done provides 0% commercial value.", "03 Ship small, stable increments daily."]
            kicker_val = "✦ ENGINEERING VELOCITY"
        elif "smaller first step" in text_corpus:
            quote_val = "You need a smaller first step."
            tenets_val = ["01 Big goals cause executive paralysis.", "02 Reduce the initial task to something trivial.", "03 Momentum follows action, not motivation."]
            kicker_val = "✦ MENTAL MODELS"
        elif "silence is not" in text_corpus:
            quote_val = "A bug with an update is forgiven. Silence is not."
            tenets_val = ["01 Acknowledge issues immediately without spin.", "02 Provide honest ETAs and status pings.", "03 Transparency builds enduring client trust."]
            kicker_val = "✦ CLIENT PARTNERSHIP"
        elif "slowing you down" in text_corpus:
            quote_val = "What's slowing you down this week?"
            tenets_val = ["01 Leaders exist to clear obstacles for their team.", "02 Unblock dependencies before they become blockers.", "03 Listen carefully to what engineers don't say."]
            kicker_val = "✦ TEAM ENABLEMENT"
        elif "two months left" in text_corpus:
            quote_val = "Plenty of time for the most important thing."
            tenets_val = ["01 Ruthlessly prioritize the top commercial goal.", "02 Drop vanity metrics that don't drive revenue.", "03 Execute with quiet, daily discipline."]
            kicker_val = "✦ YEAR-END MOMENTUM"
        elif "one month left" in text_corpus:
            quote_val = "What do I want to say on Dec 31?"
            tenets_val = ["01 Pick one open project and close it completely.", "02 Consistent daily commits compound over time.", "03 Enter 2027 from a position of strength."]
            kicker_val = "✦ ANNUAL CLOSE"
        else:
            quote_val = quote_text or hook or topic
            pts_list = []
            for line in caption.splitlines():
                line_s = line.strip()
                if not line_s or line_s.startswith(("#", "http")):
                    continue
                if line_s.startswith(("•", "-", "*", "✓", "→", "1.", "2.", "3.", "4.", "5.")):
                    clean_pt = re.sub(r"^[\s•\-*✓→\d.]+", "", line_s).strip()
                    if clean_pt:
                        pts_list.append(clean_pt)
            tenets_val = pts_list[:3] or ["01 Build with architectural clarity.", "02 Prioritize user value over feature bloat.", "03 Ship reliable, verified software."]
            kicker_val = "✦ LEADERSHIP INSIGHT"

        img = _render_agency_quote_manifesto(
            headline=hook or topic,
            quote=quote_val,
            tenets=tenets_val,
            kicker=kicker_val
        )

    # Output path handling
    if output_path is None:
        safe_slug = re.sub(r"[^\w\-]", "_", hook.lower())[:30].strip("_")
        output_path = ROOT / "assets" / "generated" / f"{d_str}_{safe_slug}.jpg"
    else:
        output_path = Path(output_path)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(str(output_path), format="JPEG", quality=95, optimize=True)

    # Sync to docs/assets/generated/nov_all/ for dashboard display
    dash_dir = ROOT / "docs" / "assets" / "generated" / "nov_all"
    if dash_dir.exists():
        dash_target = dash_dir / output_path.name
        try:
            shutil.copy2(output_path, dash_target)
        except Exception:
            pass

    return img, output_path
