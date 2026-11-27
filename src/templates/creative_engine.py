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

    # 1. Executive quote check (Ashish Shah, founder quotes, or author specified)
    combined = f"{topic} {tagline} {author}".lower()
    if author or any(k in combined for k in ("urgent usually means", "ashish shah", "managing director", "quote", "founder wisdom")):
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

    # 7. Day-based rotation
    if target_date:
        rot = [
            Layout.EXECUTIVE_QUOTE,
            Layout.STAT_SPOTLIGHT,
            Layout.TECH_BLUEPRINT,
            Layout.BENTO_GRID,
            Layout.EDITORIAL_BOLD,
            Layout.MINIMAL_LUXURY,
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
) -> Image.Image:
    """Layout 1: Executive Thought Leadership (urgent4.png aesthetic).

    Features DM Serif Display, highlighted italic text with amber underline,
    optional speaker photo, and circular NCode emblem.
    """
    sw, sh = W * SS, H * SS
    canvas = Image.new("RGBA", (sw, sh), (10, 15, 31, 255))  # Deep NCode Obsidian #0A0F1F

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
        glow = _glow_disc(_s(1100), "#FF5440", alpha=35, power=2.4)
        canvas.alpha_composite(glow, (sw - _s(800), _s(-200)))
        glow_blue = _glow_disc(_s(1000), "#2B6CB0", alpha=30, power=2.2)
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
    draw_tracked_text(draw, dot_cx + _s(18), dot_cy, kicker_str, f_kicker, "#CBD5E1", tracking=_s(2.5), anchor="lm")

    # 3. Golden Amber Quotation Mark
    quote_y = int(sh * 0.54) if photo_placed else _s(340)
    f_quote = _load_font_ss("DMSerifDisplay-Regular.ttf", 76)
    draw.text((margin_x, quote_y), "“", font=f_quote, fill="#FFB020", anchor="lt")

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
        col_use = "#FF5440" if is_hl else "#FFFFFF"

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
            draw.text((margin_x, hl_y), t_ln, font=f_tag, fill="#E2E8F0")
            hl_y += _s(34)

    # 6. Bottom Author & Logo Section
    bot_y = sh - _s(160)
    # Hairline divider
    draw.line([(margin_x, bot_y - _s(24)), (sw - margin_x, bot_y - _s(24))], fill=_rgba("#1E293B", 180), width=_s(1.5))

    # Author Name & Role
    author_name = author or "Ashish Shah"
    author_title = author_role or "Managing Director · NCode Technologies"

    f_auth = _load_font_ss("DMSans-Variable.ttf", 24)
    f_role = _load_font_ss("DMSans-Variable.ttf", 16)
    draw.text((margin_x, bot_y + _s(6)), author_name, font=f_auth, fill="#FFFFFF")
    draw.text((margin_x, bot_y + _s(42)), author_title, font=f_role, fill="#94A3B8")

    # Right: Circular NCode Emblem Logo
    logo_w = _s(96)
    logo_x = sw - margin_x - logo_w
    logo_y = bot_y - _s(4)
    _paste_logo(canvas, logo_x, logo_y, logo_w)

    return canvas.resize((W, H), Image.Resampling.LANCZOS).convert("RGB")


def _render_bento_grid(
    topic: str,
    tagline: str,
    badge: str = "TECH INSIGHTS",
    category: str = "DIGITAL INNOVATION",
) -> Image.Image:
    """Layout 2: Glassmorphism Bento Card with Cyber Glows."""
    sw, sh = W * SS, H * SS
    canvas = _vgrad(sw, sh, ["#0A0F1F", "#0E152D", "#070B18"]).convert("RGBA")

    # Ambient Ethereal Glow Blooms
    glow_cyan = _glow_disc(_s(800), "#00E5FF", alpha=55)
    canvas.alpha_composite(glow_cyan, (_s(-200), _s(-200)))

    glow_coral = _glow_disc(_s(900), "#FF5440", alpha=45)
    canvas.alpha_composite(glow_coral, (sw - _s(750), sh - _s(800)))

    glow_blue = _glow_disc(_s(650), "#2B6CB0", alpha=35)
    canvas.alpha_composite(glow_blue, (_s(240), sh - _s(550)))

    _draw_dot_matrix(canvas, step=46, dot_r=1.5, alpha=15)

    draw = ImageDraw.Draw(canvas)
    margin_x = _s(64)
    top_y = _s(72)

    # Logo
    logo_w = _s(170)
    if not _paste_logo(canvas, margin_x, top_y, logo_w):
        f_brand = _load_font_ss("Poppins-Bold.ttf", 26)
        draw.text((margin_x, top_y + _s(6)), "NCODE", font=f_brand, fill="#00E5FF")

    # Header Badge
    f_badge = _load_font_ss("Poppins-Bold.ttf", 13)
    b_text = badge.upper()
    b_tw = draw.textlength(b_text, font=f_badge)
    b_w = int(b_tw + _s(36))
    b_h = _s(34)
    bx = sw - margin_x - b_w
    by = top_y + _s(4)

    draw.rounded_rectangle([bx, by, bx + b_w, by + b_h], radius=_s(17), fill=_rgba("#0E1A38", 220), outline=_rgba("#00E5FF", 130), width=_s(1.5))
    draw.text((bx + b_w / 2, by + b_h / 2), b_text, font=f_badge, fill="#00E5FF", anchor="mm")

    # Frosted Hero Bento Card
    card_margin = _s(56)
    card_x1 = card_margin
    card_y1 = _s(180)
    card_x2 = sw - card_margin
    card_y2 = sh - _s(160)
    card_w = card_x2 - card_x1

    # Multi-layer drop shadow
    shadow = Image.new("RGBA", (sw, sh), (0, 0, 0, 0))
    sdraw = ImageDraw.Draw(shadow)
    sdraw.rounded_rectangle([card_x1 + _s(6), card_y1 + _s(16), card_x2 - _s(6), card_y2 + _s(20)], radius=_s(32), fill=(0, 0, 0, 170))
    shadow = shadow.filter(ImageFilter.GaussianBlur(_s(24)))
    canvas.alpha_composite(shadow)

    # Card background
    card = Image.new("RGBA", (sw, sh), (0, 0, 0, 0))
    cdraw = ImageDraw.Draw(card)
    cdraw.rounded_rectangle([card_x1, card_y1, card_x2, card_y2], radius=_s(30), fill=_rgba("#0B132B", 238), outline=_rgba("#1E2D54", 180), width=_s(2))
    canvas.alpha_composite(card)
    draw = ImageDraw.Draw(canvas)

    # Card Content
    content_x = card_x1 + _s(56)
    content_w = card_w - _s(112)
    cy = card_y1 + _s(64)

    # Kicker
    f_kicker = _load_font_ss("Poppins-SemiBold.ttf", 15)
    draw.text((content_x, cy), (category or "DAILY TECH BRIEFING").upper(), font=f_kicker, fill="#FF5440")
    cy += _s(44)

    # Dynamic auto-sizing topic headline
    words = topic.strip().split()
    headline_text = " ".join(words)
    f_size = 46 if len(headline_text) <= 50 else (40 if len(headline_text) <= 85 else 34)
    f_headline = _load_font_ss("Poppins-Bold.ttf", f_size)
    lines = _wrap_text(draw, headline_text, f_headline, content_w)
    line_h = _s(f_size * 1.28)
    for line in lines[:4]:
        draw.text((content_x, cy), line, font=f_headline, fill="#FFFFFF")
        cy += line_h

    cy += _s(26)

    # Gradient divider bar (Coral -> Amber)
    div_w = _s(140)
    div_h = _s(5)
    for i in range(div_w):
        t = i / div_w
        r = int(255 * (1 - t) + 255 * t)
        g = int(84 * (1 - t) + 176 * t)
        b = int(64 * (1 - t) + 32 * t)
        draw.rectangle([content_x + i, cy, content_x + i + 1, cy + div_h], fill=(r, g, b, 255))
    cy += div_h + _s(40)

    # Tagline
    if tagline and tagline.strip():
        f_tagline = _load_font_ss("Poppins-Medium.ttf", 24)
        t_lines = _wrap_text(draw, tagline.strip(), f_tagline, content_w)
        for line in t_lines[:5]:
            draw.text((content_x, cy), line, font=f_tagline, fill="#D8E2F0")
            cy += _s(34)

    # Swipe CTA Pill
    pill_y = card_y2 - _s(90)
    pill_h = _s(54)
    draw.rounded_rectangle([content_x, pill_y, content_x + content_w, pill_y + pill_h], radius=_s(14), fill=_rgba("#060C1B", 240), outline=_rgba("#00E5FF", 90), width=_s(1.5))
    f_pill = _load_font_ss("Poppins-SemiBold.ttf", 15)
    draw.text((content_x + _s(24), pill_y + pill_h / 2), "⚡ SWIPE & READ CAPTION FOR FULL BREAKDOWN", font=f_pill, fill="#00E5FF", anchor="lm")

    # Footer
    footer_y = sh - _s(80)
    f_foot = _load_font_ss("Poppins-Medium.ttf", 14)
    draw.text((margin_x, footer_y), "NCode Technologies  •  Innovate. Transform. Scale.", font=f_foot, fill="#64748B", anchor="lm")
    draw.text((sw - margin_x, footer_y), "@ncodetechnologiesinc", font=_load_font_ss("Poppins-SemiBold.ttf", 14), fill="#94A3B8", anchor="rm")

    return canvas.resize((W, H), Image.Resampling.LANCZOS).convert("RGB")


def _render_tech_blueprint(
    topic: str,
    tagline: str,
    badge: str = "CLOUD & DEVOPS",
    category: str = "INFRASTRUCTURE",
    points: Sequence[str] = (),
) -> Image.Image:
    """Layout 3: Architectural HUD Grid & Engineering Blueprint."""
    sw, sh = W * SS, H * SS
    canvas = _vgrad(sw, sh, ["#050A18", "#070E22", "#030611"]).convert("RGBA")

    # Ambient royal blue / cyan lighting
    glow_blue = _glow_disc(_s(900), "#2B6CB0", alpha=45)
    canvas.alpha_composite(glow_blue, (_s(-200), _s(400)))
    glow_cyan = _glow_disc(_s(700), "#00E5FF", alpha=40)
    canvas.alpha_composite(glow_cyan, (sw - _s(600), _s(-100)))

    # Blueprint Coordinate Grid
    grid = Image.new("RGBA", (sw, sh), (0, 0, 0, 0))
    gdraw = ImageDraw.Draw(grid)
    grid_col = (0, 229, 255, 14)
    step = _s(54)
    for x in range(0, sw, step):
        gdraw.line([(x, 0), (x, sh)], fill=grid_col, width=1)
    for y in range(0, sh, step):
        gdraw.line([(0, y), (sw, y)], fill=grid_col, width=1)
    canvas.alpha_composite(grid)

    draw = ImageDraw.Draw(canvas)
    margin_x = _s(64)
    top_y = _s(72)

    # Crosshairs & Corner HUD Brackets
    _draw_crosshair(draw, margin_x // 2, top_y, _s(8), "#00E5FF")
    _draw_crosshair(draw, sw - margin_x // 2, top_y, _s(8), "#00E5FF")
    _draw_hud_brackets(draw, _s(40), _s(40), sw - _s(40), sh - _s(40), _s(24), "#00E5FF", width=_s(2))

    # Top Status Bar
    f_mono = _load_font_ss("Inter-Variable.ttf", 12)
    draw.text((margin_x, top_y - _s(16)), "[ SYS_ZONE: ARCH-07 // PROD-STABLE ]", font=f_mono, fill="#64748B")

    # Logo
    logo_w = _s(165)
    if not _paste_logo(canvas, margin_x, top_y + _s(14), logo_w):
        f_brand = _load_font_ss("Poppins-Bold.ttf", 26)
        draw.text((margin_x, top_y + _s(14)), "NCODE", font=f_brand, fill="#00E5FF")

    # Status Beacon badge (Green pulse)
    status_x = sw - margin_x - _s(150)
    status_y = top_y + _s(18)
    draw.rounded_rectangle([status_x, status_y, status_x + _s(150), status_y + _s(32)], radius=_s(6), fill=_rgba("#061A24", 240), outline=_rgba("#10B981", 160), width=_s(1.5))
    draw.ellipse([status_x + _s(14), status_y + _s(11), status_x + _s(24), status_y + _s(21)], fill="#10B981")
    draw.text((status_x + _s(34), status_y + _s(16)), "SYS_ACTIVE", font=_load_font_ss("Inter-Variable.ttf", 11), fill="#10B981", anchor="lm")

    # Blueprint Hero Frame
    card_x1 = _s(56)
    card_y1 = _s(190)
    card_x2 = sw - _s(56)
    card_y2 = sh - _s(160)
    card_w = card_x2 - card_x1

    card = Image.new("RGBA", (sw, sh), (0, 0, 0, 0))
    cdraw = ImageDraw.Draw(card)
    cdraw.rounded_rectangle([card_x1, card_y1, card_x2, card_y2], radius=_s(20), fill=_rgba("#060D1E", 242), outline=_rgba("#00E5FF", 140), width=_s(2))
    canvas.alpha_composite(card)
    draw = ImageDraw.Draw(canvas)

    _draw_hud_brackets(draw, card_x1 + _s(14), card_y1 + _s(14), card_x2 - _s(14), card_y2 - _s(14), _s(16), "#00E5FF", width=_s(1.5))

    cx = card_x1 + _s(56)
    content_w = card_w - _s(112)
    cy = card_y1 + _s(56)

    # Technical Category Kicker
    draw.text((cx, cy), f"/// ARCHITECTURAL BRIEF: {(category or 'INFRASTRUCTURE').upper()}", font=_load_font_ss("Inter-Variable.ttf", 14), fill="#00E5FF")
    cy += _s(46)

    # Bold Headline
    words = topic.strip().split()
    headline_text = " ".join(words)
    f_size = 46 if len(headline_text) <= 50 else (40 if len(headline_text) <= 85 else 34)
    f_headline = _load_font_ss("Poppins-Bold.ttf", f_size)
    lines = _wrap_text(draw, headline_text, f_headline, content_w)
    for line in lines[:4]:
        draw.text((cx, cy), line, font=f_headline, fill="#FFFFFF")
        cy += _s(f_size * 1.28)

    cy += _s(30)

    # Vertical cyan marker bar along tagline
    if tagline and tagline.strip():
        tag_x = cx + _s(24)
        tag_w = content_w - _s(32)
        f_tagline = _load_font_ss("Inter-Variable.ttf", 22)
        t_lines = _wrap_text(draw, tagline.strip(), f_tagline, tag_w)
        total_tag_h = len(t_lines[:4]) * _s(32)

        draw.rectangle([cx, cy + _s(2), cx + _s(4), cy + total_tag_h + _s(4)], fill="#00E5FF")

        for line in t_lines[:4]:
            draw.text((tag_x, cy), line, font=f_tagline, fill="#CBD5E1")
            cy += _s(32)

    # Tech Architecture Pills
    pills = list(points)[:3] if points else ["ENTERPRISE", "FAULT TOLERANT", "ZERO DOWNTIME"]
    px = cx
    py = card_y2 - _s(140)
    f_pill = _load_font_ss("Inter-Variable.ttf", 12)
    for p in pills:
        pw = int(draw.textlength(p, font=f_pill) + _s(24))
        draw.rounded_rectangle([px, py, px + pw, py + _s(28)], radius=_s(4), fill=_rgba("#0B1832", 220), outline=_rgba("#3B82F6", 120), width=_s(1))
        draw.text((px + pw / 2, py + _s(14)), p, font=f_pill, fill="#93C5FD", anchor="mm")
        px += pw + _s(12)

    # Action footer prompt
    act_y = card_y2 - _s(80)
    draw.rectangle([cx, act_y, card_x2 - _s(56), act_y + _s(48)], fill=_rgba("#0A1428", 220), outline=_rgba("#00E5FF", 60), width=_s(1))
    draw.text((cx + _s(20), act_y + _s(24)), "> SYSTEM AUDIT: DM 'INFRA' OR EMAIL SALES@NCODETECHNOLOGIES.COM", font=_load_font_ss("Inter-Variable.ttf", 13), fill="#00E5FF", anchor="lm")

    # Bottom Branding Footer
    footer_y = sh - _s(80)
    draw.text((margin_x, footer_y), "NCODE ENGINEERING  •  HIGH-RELIABILITY SYSTEMS", font=_load_font_ss("Inter-Variable.ttf", 13), fill="#64748B", anchor="lm")
    draw.text((sw - margin_x, footer_y), "@ncodetechnologiesinc", font=_load_font_ss("Inter-Variable.ttf", 13), fill="#94A3B8", anchor="rm")

    return canvas.resize((W, H), Image.Resampling.LANCZOS).convert("RGB")


def _render_editorial_bold(
    topic: str,
    tagline: str,
    badge: str = "STRATEGIC BRIEF",
    category: str = "EXECUTIVE LEADERSHIP",
) -> Image.Image:
    """Layout 4: Swiss/Vercel High-Contrast Editorial Punch."""
    sw, sh = W * SS, H * SS
    canvas = _vgrad(sw, sh, ["#050811", "#080E1C", "#03050C"]).convert("RGBA")

    # Focus glow behind headline
    glow_center = _glow_disc(_s(1100), "#00E5FF", alpha=32, power=2.4)
    canvas.alpha_composite(glow_center, ((sw - _s(1100)) // 2, _s(350)))

    draw = ImageDraw.Draw(canvas)
    margin_x = _s(68)
    top_y = _s(72)

    # Logo
    logo_w = _s(170)
    if not _paste_logo(canvas, margin_x, top_y, logo_w):
        f_brand = _load_font_ss("Poppins-Bold.ttf", 26)
        draw.text((margin_x, top_y + _s(6)), "NCODE", font=f_brand, fill="#00E5FF")

    # Index Number
    f_idx = _load_font_ss("Poppins-Bold.ttf", 14)
    idx_text = "№ 01 // STRATEGIC BRIEF"
    draw.text((sw - margin_x, top_y + _s(14)), idx_text, font=f_idx, fill="#94A3B8", anchor="rm")

    draw.line([(margin_x, top_y + _s(60)), (sw - margin_x, top_y + _s(60))], fill=_rgba("#1E293B", 180), width=_s(1.5))

    cy = top_y + _s(110)

    # Category Tag
    f_kicker = _load_font_ss("Poppins-SemiBold.ttf", 16)
    kicker_text = (category or "EXECUTIVE LEADERSHIP").upper()
    draw.text((margin_x, cy), kicker_text, font=f_kicker, fill="#00E5FF")
    cy += _s(54)

    # Headline
    words = topic.strip().split()
    headline_text = " ".join(words)
    f_size = 52 if len(headline_text) <= 45 else (44 if len(headline_text) <= 75 else 36)
    f_headline = _load_font_ss("Poppins-Bold.ttf", f_size)
    content_w = sw - margin_x * 2

    lines = _wrap_text(draw, headline_text, f_headline, content_w)
    line_h = _s(f_size * 1.25)
    for line in lines[:5]:
        draw.text((margin_x, cy), line, font=f_headline, fill="#FFFFFF")
        cy += line_h

    cy += _s(36)

    # Accent Bar
    draw.rectangle([margin_x, cy, margin_x + _s(80), cy + _s(6)], fill="#FF5440")
    cy += _s(46)

    # Tagline
    if tagline and tagline.strip():
        f_tagline = _load_font_ss("Poppins-Medium.ttf", 25)
        t_lines = _wrap_text(draw, f'"{tagline.strip()}"', f_tagline, content_w)
        for line in t_lines[:4]:
            draw.text((margin_x, cy), line, font=f_tagline, fill="#CBD5E1")
            cy += _s(36)

    # Editorial Signature Block
    sig_y = sh - _s(190)
    draw.line([(margin_x, sig_y), (sw - margin_x, sig_y)], fill=_rgba("#1E293B", 180), width=_s(1.5))

    draw_vector_icon(draw, margin_x + _s(16), sig_y + _s(48), "shield", "#00E5FF", size=_s(24))
    draw.text((margin_x + _s(42), sig_y + _s(48)), "VERIFIED FOUNDER PLAYBOOK", font=_load_font_ss("Poppins-SemiBold.ttf", 14), fill="#F8FAFC", anchor="lm")
    draw.text((sw - margin_x, sig_y + _s(48)), "SAVE FOR LATER", font=_load_font_ss("Poppins-Bold.ttf", 13), fill="#00E5FF", anchor="rm")

    footer_y = sh - _s(64)
    draw.text((margin_x, footer_y), "NCode Technologies  •  Strategy & Growth", font=_load_font_ss("Poppins-Regular.ttf", 13), fill="#64748B", anchor="lm")
    draw.text((sw - margin_x, footer_y), "@ncodetechnologiesinc", font=_load_font_ss("Poppins-SemiBold.ttf", 13), fill="#94A3B8", anchor="rm")

    return canvas.resize((W, H), Image.Resampling.LANCZOS).convert("RGB")


def _render_stat_spotlight(
    topic: str,
    tagline: str,
    badge: str = "BENCHMARK",
    category: str = "ENTERPRISE METRIC",
    highlight: str = "",
) -> Image.Image:
    """Layout 5: High-Impact Data Metric & Statistic Spotlight."""
    sw, sh = W * SS, H * SS
    canvas = _vgrad(sw, sh, ["#050A18", "#08122A", "#030713"]).convert("RGBA")

    # Metric extraction
    metric_val = highlight.strip() if highlight else ""
    metric_label = "KEY BENCHMARK"
    if not metric_val:
        metric_info = _extract_metric(topic) or _extract_metric(tagline) or ("20+", "YEARS EXCELLENCE")
        metric_val, metric_label = metric_info

    glow_stat = _glow_disc(_s(1000), "#00E5FF", alpha=65, power=2.0)
    canvas.alpha_composite(glow_stat, (_s(80), _s(140)))

    glow_coral = _glow_disc(_s(700), "#FF5440", alpha=40)
    canvas.alpha_composite(glow_coral, (sw - _s(600), sh - _s(600)))

    _draw_dot_matrix(canvas, step=48, dot_r=1.5, alpha=14)

    draw = ImageDraw.Draw(canvas)
    margin_x = _s(64)
    top_y = _s(72)

    # Logo
    logo_w = _s(170)
    if not _paste_logo(canvas, margin_x, top_y, logo_w):
        f_brand = _load_font_ss("Poppins-Bold.ttf", 26)
        draw.text((margin_x, top_y + _s(6)), "NCODE", font=f_brand, fill="#00E5FF")

    # Metric Badge
    m_badge_w = _s(160)
    draw.rounded_rectangle([sw - margin_x - m_badge_w, top_y + _s(4), sw - margin_x, top_y + _s(38)], radius=_s(17), fill=_rgba("#0C1A36", 240), outline=_rgba("#00E5FF", 140), width=_s(1.5))
    draw.text((sw - margin_x - m_badge_w / 2, top_y + _s(21)), "DATA PROOF", font=_load_font_ss("Poppins-Bold.ttf", 13), fill="#00E5FF", anchor="mm")

    # Hero Stat Container Card (Top Half)
    stat_y1 = _s(180)
    stat_y2 = _s(540)
    card_w = sw - margin_x * 2

    draw.rounded_rectangle([margin_x, stat_y1, margin_x + card_w, stat_y2], radius=_s(24), fill=_rgba("#09142C", 230), outline=_rgba("#00E5FF", 100), width=_s(2))

    stat_font_size = 94 if len(metric_val) <= 4 else (76 if len(metric_val) <= 7 else 56)
    f_stat = _load_font_ss("Poppins-Bold.ttf", stat_font_size)
    draw.text((margin_x + _s(48), stat_y1 + _s(38)), metric_val, font=f_stat, fill="#00E5FF")

    f_lbl = _load_font_ss("Poppins-SemiBold.ttf", 16)
    draw.text((margin_x + _s(48), stat_y2 - _s(52)), f"⚡ {metric_label}", font=f_lbl, fill="#FF5440")

    # Lower Bento Narrative Card (Bottom Half)
    bot_y1 = _s(570)
    bot_y2 = sh - _s(160)
    draw.rounded_rectangle([margin_x, bot_y1, margin_x + card_w, bot_y2], radius=_s(24), fill=_rgba("#0B132A", 240), outline=_rgba("#1E2D54", 180), width=_s(2))

    cy = bot_y1 + _s(48)
    content_x = margin_x + _s(48)
    content_w = card_w - _s(96)

    draw.text((content_x, cy), (category or "ENTERPRISE BENCHMARK").upper(), font=_load_font_ss("Poppins-SemiBold.ttf", 14), fill="#38BDF8")
    cy += _s(38)

    words = topic.strip().split()
    headline_text = " ".join(words)
    f_size = 38 if len(headline_text) <= 60 else 32
    f_headline = _load_font_ss("Poppins-Bold.ttf", f_size)
    lines = _wrap_text(draw, headline_text, f_headline, content_w)
    for line in lines[:3]:
        draw.text((content_x, cy), line, font=f_headline, fill="#FFFFFF")
        cy += _s(f_size * 1.25)

    cy += _s(20)

    if tagline and tagline.strip():
        f_tagline = _load_font_ss("Poppins-Regular.ttf", 22)
        t_lines = _wrap_text(draw, tagline.strip(), f_tagline, content_w)
        for line in t_lines[:4]:
            draw.text((content_x, cy), line, font=f_tagline, fill="#CBD5E1")
            cy += _s(32)

    draw.rounded_rectangle([content_x, bot_y2 - _s(70), content_x + content_w, bot_y2 - _s(26)], radius=_s(10), fill=_rgba("#060C1B", 240), outline=_rgba("#00E5FF", 70), width=_s(1))
    draw.text((content_x + _s(20), bot_y2 - _s(48)), "⚡ SWIPE FOR CASE STUDY DETAILS & CODE", font=_load_font_ss("Poppins-SemiBold.ttf", 13), fill="#00E5FF", anchor="lm")

    footer_y = sh - _s(80)
    draw.text((margin_x, footer_y), "NCode Technologies  •  Results Driven Technology", font=_load_font_ss("Poppins-Regular.ttf", 13), fill="#64748B", anchor="lm")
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
) -> Image.Image:
    """Layout 6: Midnight Dark Luxury with Amber/Cyan Diffusion."""
    sw, sh = W * SS, H * SS
    canvas = _vgrad(sw, sh, ["#030611", "#060E22", "#02040A"]).convert("RGBA")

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

    draw.rounded_rectangle([card_x1, card_y1, card_x2, card_y2], radius=_s(28), fill=_rgba("#081024", 235), outline=_rgba("#FFB020", 95), width=_s(1.5))

    cx = card_x1 + _s(64)
    cy = card_y1 + _s(64)
    content_w = card_w - _s(128)

    raw_cat = category or "LEADERSHIP & CULTURE"
    cat_str = re.sub(r"[^\w\s·•\-—/&,]", "", raw_cat).strip().upper() or "LEADERSHIP & CULTURE"
    draw_tracked_text(draw, cx, cy, cat_str, _load_font_ss("Poppins-SemiBold.ttf", 14), "#FFB020", tracking=_s(2.5), anchor="lm")
    cy += _s(54)

    words = topic.strip().split()
    headline_text = " ".join(words)
    f_size = 50 if len(headline_text) <= 60 else (42 if len(headline_text) <= 90 else 34)
    f_headline = _load_font_ss("DMSerifDisplay-Regular.ttf", f_size)
    lines = _wrap_text(draw, headline_text, f_headline, content_w)
    for line in lines[:3]:
        draw.text((cx, cy), line, font=f_headline, fill="#FFFFFF")
        cy += _s(f_size * 1.28)

    cy += _s(20)

    # Amber Accent Line
    draw.rectangle([cx, cy, cx + _s(140), cy + _s(5)], fill="#FFB020")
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

        draw.rounded_rectangle([cx, box_y1, cx + content_w, box_y2], radius=_s(16), fill=_rgba("#0D1A38", 210), outline=_rgba("#FFB020", 110), width=_s(1.5))
        ty = box_y1 + _s(20)
        for tln in tag_lines:
            draw.text((cx + _s(32), ty), tln, font=f_tag, fill="#FFB020")
            ty += _s(50)
        cy = box_y2 + _s(44)

    # Takeaway reflection pillars
    if points:
        f_pt_lbl = _load_font_ss("Poppins-SemiBold.ttf", 13)
        draw_tracked_text(draw, cx, cy, "CORE REFLECTIONS", f_pt_lbl, "#94A3B8", tracking=_s(2), anchor="lm")
        cy += _s(36)

        f_pt = _load_font_ss("DMSans-Variable.ttf", 24)
        for pt in list(points)[:3]:
            pill_h = _s(54)
            draw.rounded_rectangle([cx, cy, cx + content_w, cy + pill_h], radius=_s(12), fill=_rgba("#0A142C", 180), outline=_rgba("#1E2E54", 140), width=_s(1))
            dot_cx = cx + _s(24)
            dot_cy = cy + pill_h // 2
            draw.ellipse([dot_cx - _s(5), dot_cy - _s(5), dot_cx + _s(5), dot_cy + _s(5)], fill="#FFB020")
            draw.text((cx + _s(44), dot_cy), str(pt).strip(), font=f_pt, fill="#F1F5F9", anchor="lm")
            cy += pill_h + _s(16)

    # Bottom Signature Block
    sig_y = card_y2 - _s(104)
    draw.line([(cx, sig_y), (card_x2 - _s(64), sig_y)], fill=_rgba("#1E293B", 180), width=_s(1.5))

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
) -> Image.Image:
    """Layout: Portrait Hero (Palette A - Website Light).
    Big two-line headline on top, uncropped photo in rounded frame at lower right,
    short supporting block at lower left, navy website button.
    """
    sw, sh = W * SS, H * SS
    # Palette A: Peach #FFE8DE → white soft gradient background
    canvas = _vgrad(sw, sh, ["#FFE8DE", "#FFF7F2", "#FFFFFF"]).convert("RGBA")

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

    if resolved_photo and resolved_photo.exists():
        photo_w = int(sw * 0.44)
        photo_h = avail_h
        photo_x = sw - margin_x - photo_w
        photo_y = lower_top

        # Soft drop shadow behind photo
        shadow = Image.new("RGBA", (sw, sh), (0, 0, 0, 0))
        sdraw = ImageDraw.Draw(shadow)
        sdraw.rounded_rectangle(
            [photo_x + _s(6), photo_y + _s(10), photo_x + photo_w + _s(6), photo_y + photo_h + _s(10)],
            radius=_s(32),
            fill=(12, 25, 98, 45),
        )
        shadow = shadow.filter(ImageFilter.GaussianBlur(_s(24)))
        canvas.alpha_composite(shadow)

        try:
            with Image.open(resolved_photo) as pimg:
                pim = pimg.convert("RGBA")
                pim_fit = ImageOps.fit(pim, (photo_w, photo_h), centering=(0.5, 0.25))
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
        left_w = photo_x - margin_x - _s(40)
        l_cy = lower_top + _s(10)

        # Supporting line
        sup_line = supporting_line.strip() if supporting_line else (tagline.strip() if tagline and tagline != headline_text else "When every voice is loud, the clear one stands out.")
        if sup_line:
            f_sup = _load_font_ss("Poppins-Medium.ttf", 22)
            sup_lines = _wrap_text(draw, sup_line, f_sup, left_w)
            for sln in sup_lines[:3]:
                draw.text((margin_x, l_cy), sln, font=f_sup, fill="#1E293B")
                l_cy += _s(34)
            l_cy += _s(20)

        # Supporting points
        if supporting_points:
            f_pt = _load_font_ss("Poppins-Regular.ttf", 18)
            for pt in list(supporting_points)[:3]:
                dot_cy = l_cy + _s(10)
                draw.ellipse([margin_x, dot_cy - _s(4), margin_x + _s(8), dot_cy + _s(4)], fill="#FF5B2E")
                draw.text((margin_x + _s(20), l_cy), str(pt).strip(), font=f_pt, fill="#334155")
                l_cy += _s(32)
            l_cy += _s(16)

        auth_y = lower_bot - _s(130)
        draw.text((margin_x, auth_y), author_name, font=_load_font_ss("Poppins-Bold.ttf", 20), fill="#0C1962")
        draw.text((margin_x, auth_y + _s(26)), author_title, font=_load_font_ss("Poppins-Regular.ttf", 14), fill="#64748B")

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
            draw.text((q_text_x, q_y + _s(40)), "The executive rule for durable software and market authority.", font=_load_font_ss("Poppins-Medium.ttf", 15), fill="#64748B")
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
        takeaway_text = "Clarity beats volume. In marketing, in leadership, in life."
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
        canvas = _vgrad(sw, sh, ["#FFE8DE", "#FFF8F4", "#FFFFFF"]).convert("RGBA")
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
        def_photo = ROOT / "assets" / "ashish_shah_portrait.png"
        if def_photo.exists():
            resolved_photo = def_photo

    if resolved_photo and resolved_photo.exists():
        try:
            with Image.open(resolved_photo) as pimg:
                pim = pimg.convert("RGBA")
                pim_fit = ImageOps.fit(pim, (photo_w, photo_h), centering=(0.5, 0.25))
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
        )
    elif use_layout == Layout.TECH_BLUEPRINT:
        return _render_tech_blueprint(topic, tagline, badge=badge, category=category, points=points)
    elif use_layout == Layout.EDITORIAL_BOLD:
        return _render_editorial_bold(topic, tagline, badge=badge, category=category)
    elif use_layout == Layout.STAT_SPOTLIGHT:
        return _render_stat_spotlight(topic, tagline, badge=badge, category=category, highlight=highlight)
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
        )
    else:  # BENTO_GRID / BENTO_CYBER default
        return _render_bento_grid(topic, tagline, badge=badge, category=category)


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
        draw.text((cx, cy), line, font=f_headline, fill="#FFFFFF")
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
