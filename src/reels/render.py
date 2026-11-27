"""NCode Technologies Instagram Reels — High-Retention Motion Video Renderer.

Draws vertical (1080x1920) 30 FPS video frames using Pillow + numpy and streams them
directly into an ffmpeg subprocess pipe with synchronized voiceover and karaoke subtitles.
"""
from __future__ import annotations

import functools
import logging
import math
import os
import re
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

logger = logging.getLogger(__name__)

# Video Constants
W, H, FPS = 1080, 1920, 30
TAU = 2 * math.pi

# NCode Technologies Color Palette
CYAN = (0, 229, 255)        # Electric Neon Cyan (#00E5FF)
MAGENTA = (224, 36, 195)    # Neon Magenta (#E024C3)
BLUE = (59, 130, 246)       # Royal Blue (#3B82F6)
TEXT = (255, 255, 255)      # Pure White
MUTED = (156, 166, 196)     # Slate Gray
DARK = (6, 11, 24)          # Obsidian Navy (#060B18)
CARD_BG = (14, 22, 42)      # Deep Card Navy
GREEN = (52, 211, 153)      # Success Green
RED = (248, 113, 113)       # Alert Red

FONT_DIR = Path(__file__).resolve().parent.parent.parent / "assets" / "fonts"
LOGO_PATH = Path(__file__).resolve().parent.parent.parent / "assets" / "logo.png"


# ---------------------------------------------------------------------------
# Font Loading & Math Helpers
# ---------------------------------------------------------------------------

@functools.lru_cache(maxsize=128)
def get_font(size: int, bold: bool = True, mono: bool = False) -> ImageFont.FreeTypeFont:
    """Load high-quality Poppins / Inter or system font."""
    candidates = []
    if mono:
        candidates.extend([
            "/System/Library/Fonts/Menlo.ttc",
            "/System/Library/Fonts/Monaco.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
        ])
    else:
        candidates.extend([
            str(FONT_DIR / ("Poppins-Bold.ttf" if bold else "Poppins-Regular.ttf")),
            str(FONT_DIR / ("Poppins-SemiBold.ttf" if bold else "Poppins-Medium.ttf")),
            str(FONT_DIR / "Inter-Variable.ttf"),
            "/System/Library/Fonts/Supplemental/Arial Bold.ttf" if bold else "/System/Library/Fonts/Supplemental/Arial.ttf",
            "/System/Library/Fonts/SFNS.ttf",
            "/System/Library/Fonts/Helvetica.ttc",
        ])

    for p in candidates:
        if os.path.exists(p):
            try:
                return ImageFont.truetype(p, int(size))
            except Exception:
                continue
    try:
        return ImageFont.load_default(size=int(size))
    except TypeError:
        return ImageFont.load_default()


def clamp(x: float, a: float = 0.0, b: float = 1.0) -> float:
    return max(a, min(b, x))


def prog(t: float, start: float, length: float) -> float:
    return clamp((t - start) / max(length, 1e-6))


def ease_out(p: float) -> float:
    return 1 - (1 - clamp(p)) ** 3


def ease_back(p: float) -> float:
    p = clamp(p) - 1
    return 1 + 2.70158 * p ** 3 + 1.70158 * p ** 2


def mix(c1: Tuple[int, int, int], c2: Tuple[int, int, int], k: float) -> Tuple[int, int, int]:
    return tuple(int(a + (b - a) * clamp(k)) for a, b in zip(c1, c2))  # type: ignore[return-value]


def rgba(c: Tuple[int, int, int], a: float = 1.0) -> Tuple[int, int, int, int]:
    return (c[0], c[1], c[2], int(255 * clamp(a)))


# ---------------------------------------------------------------------------
# Color Emoji Rendering
# ---------------------------------------------------------------------------

EMOJI_REGEX = re.compile(
    r"[\U0001F000-\U0001FAFF]|[\U00002700-\U000027BF]|[\U0001F600-\U0001F64F]|"
    r"[\U0001F300-\U0001F5FF]|[\U0001F680-\U0001F6FF]|[\U00002600-\U000026FF]|[\U00002300-\U000023FF]"
)

EMOJI_FONTS = [
    ("/System/Library/Fonts/Apple Color Emoji.ttc", 160),
    ("/System/Library/Fonts/Supplemental/Apple Color Emoji.ttc", 160),
    ("/usr/share/fonts/truetype/noto/NotoColorEmoji.ttf", 109),
    ("/usr/share/fonts/noto/NotoColorEmoji.ttf", 109),
]


@functools.lru_cache(maxsize=128)
def get_emoji_sprite(ch: str, size: int) -> Optional[Image.Image]:
    """Render a crisp, high-resolution native color emoji RGBA sprite."""
    if not ch:
        return None
    ch = ch.strip()
    # If a sentence or string was passed, extract the first emoji glyph
    m = EMOJI_REGEX.search(ch)
    if m:
        ch = m.group(0)
    for fp, fsize in EMOJI_FONTS:
        if os.path.exists(fp):
            try:
                im = Image.new("RGBA", (fsize * 2, fsize * 2), (0, 0, 0, 0))
                d = ImageDraw.Draw(im)
                d.text((20, 20), ch, font=ImageFont.truetype(fp, fsize), embedded_color=True)
                box = im.getbbox()
                if box:
                    cropped = im.crop(box)
                    k = size / max(cropped.size)
                    target_w = max(1, int(cropped.width * k))
                    target_h = max(1, int(cropped.height * k))
                    return cropped.resize((target_w, target_h), Image.LANCZOS)
            except Exception:
                continue
    return None


def put_sprite(
    frame: Image.Image,
    sprite: Optional[Image.Image],
    cx: float,
    cy: float,
    scale: float = 1.0,
    alpha: float = 1.0,
) -> None:
    """Center-paste an RGBA sprite with scaling and alpha blending."""
    if sprite is None or scale <= 0.01 or alpha <= 0.01:
        return
    scale = max(0.05, min(scale, 5.0))
    alpha = clamp(alpha, 0.0, 1.0)
    w = max(1, int(sprite.width * scale))
    h = max(1, int(sprite.height * scale))
    im = sprite.resize((w, h), Image.BILINEAR) if abs(scale - 1.0) > 0.02 else sprite.copy()
    if alpha < 0.99:
        a = im.getchannel("A").point(lambda v: int(v * alpha))
        im.putalpha(a)
    px = int(cx - w / 2)
    py = int(cy - h / 2)
    if px + w < 0 or px > W or py + h < 0 or py > H:
        return
    frame.paste(im, (px, py), im)


def card(
    d: ImageDraw.ImageDraw,
    box: Tuple[float, float, float, float],
    radius: float = 32,
    fill: Optional[Tuple[int, int, int, int]] = None,
    outline: Optional[Tuple[int, int, int, int]] = None,
    width: int = 3,
) -> None:
    x0, y0, x1, y1 = box
    if x1 - x0 < 4 or y1 - y0 < 4:
        return
    r = max(0, min(radius, (x1 - x0) / 2 - 1, (y1 - y0) / 2 - 1))
    d.rounded_rectangle((x0, y0, x1, y1), radius=int(r), fill=fill, outline=outline, width=width if outline else 0)


def ctext(
    d: ImageDraw.ImageDraw,
    x: float,
    y: float,
    text: str,
    fnt: ImageFont.FreeTypeFont,
    fill: Tuple[int, int, int, int],
) -> None:
    d.text((x, y), text, font=fnt, fill=fill, anchor="mm")


def wrap_text(d: ImageDraw.ImageDraw, text: str, fnt: ImageFont.FreeTypeFont, maxw: float) -> List[str]:
    words = text.split()
    lines: List[str] = []
    cur = ""
    for w in words:
        trial = (cur + " " + w).strip()
        if d.textlength(trial, font=fnt) <= maxw or not cur:
            cur = trial
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def fit_text(
    d: ImageDraw.ImageDraw,
    text: str,
    maxw: float,
    maxh: float,
    start_size: int = 84,
    min_size: int = 36,
    bold: bool = True,
    line_gap: float = 1.2,
) -> Tuple[ImageFont.FreeTypeFont, List[str], int]:
    for sz in range(start_size, min_size - 1, -4):
        f = get_font(sz, bold=bold)
        lines = wrap_text(d, text, f, maxw)
        if len(lines) * sz * line_gap <= maxh and all(d.textlength(l, font=f) <= maxw for l in lines):
            return f, lines, sz
    fallback_f = get_font(min_size, bold=bold)
    return fallback_f, wrap_text(d, text, fallback_f, maxw), min_size


# ---------------------------------------------------------------------------
# Background & Chrome
# ---------------------------------------------------------------------------

_BG_BASE: Optional[Image.Image] = None


def glass_card(
    d: ImageDraw.ImageDraw,
    box: Tuple[float, float, float, float],
    radius: float = 32,
    fill: Optional[Tuple[int, int, int, int]] = (12, 20, 44, 220),
    outline: Optional[Tuple[int, int, int, int]] = rgba(CYAN, 0.85),
    width: int = 2,
    specular: bool = True,
) -> None:
    """Render a frosted dark glassmorphic card with specular top highlight."""
    x0, y0, x1, y1 = box
    if x1 - x0 < 4 or y1 - y0 < 4:
        return
    card(d, box, radius=radius, fill=fill, outline=outline, width=width)
    if specular and outline and len(outline) == 4 and outline[3] > 30:
        top_y = int(y0 + 1)
        pad = int(radius * 0.75)
        if x1 - x0 > pad * 2:
            d.line([(x0 + pad, top_y), (x1 - pad, top_y)], fill=(255, 255, 255, int(0.38 * outline[3])), width=1)


def get_base_bg() -> Image.Image:
    """Pre-render high-tech dark cyber background with blueprint grid and telemetry."""
    global _BG_BASE
    if _BG_BASE is None:
        img = Image.new("RGB", (W, H), (4, 8, 20))
        d = ImageDraw.Draw(img, "RGBA")
        
        # Subtle vertical linear background depth
        for y_slice in range(0, H, 4):
            k = y_slice / H
            curve = math.sin(math.pi * k)
            bg_col = (
                int(4 + 6 * curve),
                int(8 + 8 * curve),
                int(20 + 14 * curve),
            )
            d.line([(0, y_slice), (W, y_slice)], fill=bg_col, width=4)

        # Draw blueprint grid lines with subtle neon opacity
        grid_step = 100
        for gx in range(0, W + 1, grid_step):
            d.line([(gx, 0), (gx, H)], fill=(0, 229, 255, 10), width=1)
        for gy in range(0, H + 1, grid_step):
            d.line([(0, gy), (W, gy)], fill=(0, 229, 255, 10), width=1)

        # Crosshair '+' markers at major grid intersections for high-tech Figma/Linear aesthetic
        for gx in range(200, W, 200):
            for gy in range(200, H, 200):
                d.line([(gx - 6, gy), (gx + 6, gy)], fill=(0, 229, 255, 35), width=1)
                d.line([(gx, gy - 6), (gx, gy + 6)], fill=(0, 229, 255, 35), width=1)

        # Tech Telemetry Markers in the 4 corners
        f_tele = get_font(18, bold=True, mono=True)
        d.text((54, 52), "// SYS.2026 // NCODE TECHNOLOGIES", font=f_tele, fill=rgba(MUTED, 0.45))
        d.text((W - 54, 52), "[ AUTOPILOT ACTIVE 🟢 ]", font=f_tele, fill=rgba(CYAN, 0.65), anchor="rt")
        d.text((54, H - 42), "LATENCY: 12ms // UPTIME: 99.9%", font=f_tele, fill=rgba(MUTED, 0.35))
        d.text((W - 54, H - 42), "CORE: AI-AGENT v3.2", font=f_tele, fill=rgba(MUTED, 0.35), anchor="rt")

        _BG_BASE = img
    return _BG_BASE.copy()


_ORB_CACHE: Dict[Tuple[Tuple[int, int, int], int], Image.Image] = {}


def get_glow_orb(color: Tuple[int, int, int], size: int) -> Image.Image:
    key = (color, size)
    if key not in _ORB_CACHE:
        im = Image.new("RGBA", (size, size), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        d.ellipse((size * 0.25, size * 0.25, size * 0.75, size * 0.75), fill=rgba(color, 0.45))
        _ORB_CACHE[key] = im.filter(ImageFilter.GaussianBlur(size * 0.22))
    return _ORB_CACHE[key]


def draw_chrome(frame: Image.Image, t: float, total_dur: float, label: str) -> None:
    """Draw top brand bar with live audio equalizer and neon glowing progress."""
    # Drifting ambient cyber orbs in background
    for i, (col, r, cx, cy) in enumerate([
        (CYAN, 800, 240, 460),
        (MAGENTA, 850, 840, 1100),
        (BLUE, 750, 480, 1650),
    ]):
        orb = get_glow_orb(col, r)
        ox = int(cx + 45 * math.sin(TAU * 0.05 * t + i * 2))
        oy = int(cy + 50 * math.cos(TAU * 0.04 * t + i * 2))
        frame.paste(orb, (ox - r // 2, oy - r // 2), orb)

    d = ImageDraw.Draw(frame, "RGBA")

    # Top Brand Pill (left): "NCODE TECHNOLOGIES" with pulsating neon cyan dot
    pulse_dot = 1.0 + 0.25 * math.sin(TAU * 1.5 * t)
    glass_card(d, (54, 88, 440, 164), 38, fill=rgba(CARD_BG, 0.92), outline=rgba(CYAN, 0.9), width=2)
    # Glowing dot halo
    d.ellipse((73, 111, 105, 143), fill=rgba(CYAN, 0.25 * pulse_dot))
    d.ellipse((78, 116, 100, 138), fill=rgba(CYAN, 1.0))
    d.text((118, 126), "NCODE TECHNOLOGIES", font=get_font(24, bold=True), fill=rgba(TEXT, 1.0), anchor="lm")

    # Top Pillar Badge (right): e.g. "AI AUTOMATION" + live audio spectrum bars
    badge_text = (label or "SOLUTIONS").upper()
    f_badge = get_font(23, bold=True)
    badge_w = d.textlength(badge_text, font=f_badge) + 100
    badge_x0 = W - 54 - badge_w
    glass_card(d, (badge_x0, 88, W - 54, 164), 38, fill=rgba(BLUE, 0.35), outline=rgba(BLUE, 0.95), width=2)
    
    # Live Equalizer Mini Bars
    eq_x = badge_x0 + 36
    for b_idx in range(4):
        h_bar = 8 + 18 * abs(math.sin(TAU * (1.2 + b_idx * 0.4) * t + b_idx * 0.8))
        d.rounded_rectangle((eq_x + b_idx * 9, 126 - h_bar / 2, eq_x + b_idx * 9 + 4, 126 + h_bar / 2), radius=2, fill=rgba(CYAN, 0.95))
        
    d.text((eq_x + 48, 126), badge_text, font=f_badge, fill=rgba(CYAN, 1.0), anchor="lm")

    # Animated Progress Bar (Top) with glowing light bead
    progress = clamp(t / max(total_dur, 0.01))
    d.rounded_rectangle((54, 192, W - 54, 204), radius=6, fill=rgba(MUTED, 0.25))
    if progress > 0.01:
        prog_w = int((W - 108) * progress)
        d.rounded_rectangle((54, 192, 54 + prog_w, 204), radius=6, fill=rgba(CYAN, 1.0))
        bead_x = 54 + prog_w
        d.ellipse((bead_x - 7, 198 - 7, bead_x + 7, 198 + 7), fill=rgba(CYAN, 0.45))
        d.ellipse((bead_x - 4, 198 - 4, bead_x + 4, 198 + 4), fill=rgba((255, 255, 255), 1.0))


# ---------------------------------------------------------------------------
# Scene Renderers
# ---------------------------------------------------------------------------

def draw_hook(frame: Image.Image, d: ImageDraw.ImageDraw, v: Dict[str, Any], t: float, dur: float) -> None:
    text = v.get("text", "Stop Doing Manual Work in 2026")
    raw_emoji = v.get("emoji")
    if not raw_emoji:
        m = EMOJI_REGEX.search(text)
        raw_emoji = m.group(0) if m else "⚡"
    emoji_str = raw_emoji
    clean_text = EMOJI_REGEX.sub("", text).strip()
    pop = ease_back(prog(t, 0.0, 0.45))

    # Pattern Interrupt Tag at Top
    tag_p = ease_out(prog(t, 0.0, 0.35))
    tag_text = v.get("tag", "⚡ 2026 AI BLUEPRINT").upper()
    f_tag = get_font(24, bold=True)
    tw = d.textlength(tag_text, font=f_tag) + 48
    glass_card(d, (540 - tw / 2, 430, 540 + tw / 2, 484), 26, fill=rgba(BLUE, 0.3 * tag_p), outline=rgba(CYAN, 0.9 * tag_p), width=2)
    ctext(d, 540, 457, tag_text, f_tag, rgba(CYAN, tag_p))
    
    # Pulse shockwave rings around center
    ring = (t * 0.8) % 1.0
    for k in (0, 0.5):
        rk = (ring + k) % 1.0
        radius = 180 + 130 * rk
        d.ellipse((540 - radius, 630 - radius, 540 + radius, 630 + radius), outline=rgba(CYAN, 0.65 * (1 - rk)), width=4)

    # Center circle badge with glowing cyan rim
    d.ellipse((540 - 120, 630 - 120, 540 + 120, 630 + 120), fill=rgba(CARD_BG, 0.95), outline=rgba(CYAN, 1.0), width=4)
    # Native High-Resolution Color Emoji
    e_img = get_emoji_sprite(emoji_str, 150)
    if e_img:
        put_sprite(frame, e_img, 540, 630 + 8 * math.sin(TAU * 0.6 * t), scale=pop)
    else:
        d.text((540, 630), emoji_str, font=get_font(90), fill=rgba(TEXT), anchor="mm")

    # Floating Micro-Metric Chips on sides with gentle floating bob
    p_chips = ease_back(prog(t, 0.3, 0.4))
    if p_chips > 0:
        bob = 6 * math.sin(TAU * 0.6 * t)
        # Left Chip: -80% TIME
        glass_card(d, (70, 600 + bob, 260, 660 + bob), 22, fill=rgba(CARD_BG, 0.9 * p_chips), outline=rgba(MAGENTA, 0.8 * p_chips), width=2)
        ctext(d, 165, 630 + bob, "⏱️ -80% TIME", get_font(20, bold=True), rgba(MAGENTA, p_chips))
        # Right Chip: 10X SPEED
        glass_card(d, (W - 260, 600 - bob, W - 70, 660 - bob), 22, fill=rgba(CARD_BG, 0.9 * p_chips), outline=rgba(CYAN, 0.8 * p_chips), width=2)
        ctext(d, W - 165, 630 - bob, "🚀 10X SPEED", get_font(20, bold=True), rgba(CYAN, p_chips))

    # Hook Headline text with Dual-Tone Punch
    f, lines, sz = fit_text(d, clean_text, 920, 360, start_size=84, min_size=50, bold=True)
    y_start = 850
    for i, ln in enumerate(lines):
        pi = ease_out(prog(t, 0.25 + i * 0.15, 0.45))
        line_col = CYAN if i == 0 else TEXT
        ctext(d, 540, y_start + i * sz * 1.25, ln, f, rgba(line_col, pi))

    # Glowing Cyan Accent Line
    line_w = 640 * ease_out(prog(t, 0.6, 0.5))
    if line_w > 10:
        d.rounded_rectangle(
            (540 - line_w / 2, y_start + len(lines) * sz * 1.25 + 24, 540 + line_w / 2, y_start + len(lines) * sz * 1.25 + 34),
            radius=5, fill=rgba(CYAN, 1.0),
        )


def draw_compare(frame: Image.Image, d: ImageDraw.ImageDraw, v: Dict[str, Any], t: float, dur: float) -> None:
    left_title = v.get("left_title", "Old Manual Way")
    right_title = v.get("right_title", "NCode Autopilot")
    left_items = v.get("left", ["Slow copy-paste", "Human mistakes", "High payroll burn"])
    right_items = v.get("right", ["0.4s Execution", "Zero errors", "100% Autopilot"])

    # Left Column (Emergency Red / Old Way)
    p_left = ease_out(prog(t, 0.1, 0.5))
    if p_left > 0:
        glass_card(d, (54, 420, 510, 1260), 32, fill=rgba((18, 10, 20), 0.88), outline=rgba(RED, 0.75 * p_left), width=2)
        card(d, (74, 444, 490, 534), 22, fill=rgba(RED, 0.85 * p_left))
        ctext(d, 282, 488, left_title, get_font(34, bold=True), rgba(TEXT, p_left))
        for j, it in enumerate(left_items):
            pj = ease_out(prog(t, 0.3 + j * 0.3, 0.4))
            cy = 620 + j * 180
            d.ellipse((90, cy - 18, 126, cy + 18), fill=rgba(RED, 0.25 * pj), outline=rgba(RED, pj), width=2)
            d.text((108, cy), "✕", font=get_font(24, bold=True), fill=rgba(RED, pj), anchor="mm")
            clean_it = EMOJI_REGEX.sub("", it).strip()
            f_it, l_it, s_it = fit_text(d, clean_it, 340, 140, start_size=38, min_size=26, bold=False)
            for k, line in enumerate(l_it):
                d.text((144, cy + (k - (len(l_it) - 1) / 2) * s_it * 1.15), line, font=f_it, fill=rgba(MUTED, pj), anchor="lm")

    # Right Column (Electric Cyan / NCode Way)
    p_right = ease_out(prog(t, 0.4, 0.5))
    if p_right > 0:
        glass_card(d, (570, 420, 1026, 1260), 32, fill=rgba(CARD_BG, 0.95), outline=rgba(CYAN, 0.95 * p_right), width=3)
        card(d, (590, 444, 1006, 534), 22, fill=rgba(CYAN, 0.95 * p_right))
        ctext(d, 798, 488, right_title, get_font(34, bold=True), rgba(DARK, p_right))
        e_zap = get_emoji_sprite("⚡", 34)
        if e_zap:
            put_sprite(frame, e_zap, 630, 488, scale=p_right)
        for j, it in enumerate(right_items):
            pj = ease_out(prog(t, 0.6 + j * 0.3, 0.4))
            cy = 620 + j * 180
            d.ellipse((606, cy - 18, 642, cy + 18), fill=rgba(CYAN, 0.25 * pj), outline=rgba(CYAN, pj), width=2)
            d.text((624, cy), "✓", font=get_font(24, bold=True), fill=rgba(CYAN, pj), anchor="mm")
            clean_it = EMOJI_REGEX.sub("", it).strip()
            f_it, l_it, s_it = fit_text(d, clean_it, 340, 140, start_size=38, min_size=26, bold=True)
            for k, line in enumerate(l_it):
                d.text((660, cy + (k - (len(l_it) - 1) / 2) * s_it * 1.15), line, font=f_it, fill=rgba(TEXT, pj), anchor="lm")

    # Central VS Circle Badge with Rotating Pulse Halo
    p_vs = ease_back(prog(t, 0.5, 0.4))
    if p_vs > 0:
        r_vs = max(2, int(52 * p_vs))
        d.ellipse((540 - r_vs - 6, 840 - r_vs - 6, 540 + r_vs + 6, 840 + r_vs + 6), outline=rgba(CYAN, 0.45 * p_vs), width=2)
        d.ellipse((540 - r_vs, 840 - r_vs, 540 + r_vs, 840 + r_vs), fill=rgba(DARK, 1.0), outline=rgba(CYAN, 1.0), width=3)
        ctext(d, 540, 840, "VS", get_font(int(36 * p_vs) + 1, bold=True), rgba(TEXT, p_vs))


def draw_stat(frame: Image.Image, d: ImageDraw.ImageDraw, v: Dict[str, Any], t: float, dur: float) -> None:
    big_str = v.get("big", "60%")
    caption_str = v.get("caption", "Reduction in Operating Overhead")
    raw_emoji = v.get("emoji")
    if not raw_emoji:
        m = EMOJI_REGEX.search(caption_str)
        raw_emoji = m.group(0) if m else "⚡"
    emoji_str = raw_emoji
    clean_caption = EMOJI_REGEX.sub("", caption_str).strip()

    # Emoji top with cyan ring
    p_em = ease_back(prog(t, 0.05, 0.45))
    d.ellipse((540 - 75, 490 - 75, 540 + 75, 490 + 75), fill=rgba(CARD_BG, 0.85), outline=rgba(CYAN, 0.85), width=3)
    e_img = get_emoji_sprite(emoji_str, 96)
    if e_img:
        put_sprite(frame, e_img, 540, 490 + 4 * math.sin(TAU * 0.7 * t), scale=p_em)
    else:
        d.text((540, 490), emoji_str, font=get_font(72), fill=rgba(TEXT), anchor="mm")

    # Numeric count-up animation if number exists
    shown_str = big_str
    m = re.search(r"(\d+)", big_str)
    if m:
        val = int(m.group(1))
        current_val = int(val * ease_out(prog(t, 0.2, 1.0)))
        shown_str = big_str.replace(m.group(1), str(current_val))

    # Glow behind number
    glow = get_glow_orb(CYAN, 700)
    frame.paste(glow, (540 - 350, 720 - 350), glow)

    # Large Stat Number with glowing impact
    f_num, _, _ = fit_text(d, shown_str, 920, 240, start_size=190, min_size=95, bold=True)
    p_num = ease_back(prog(t, 0.15, 0.5))
    ctext(d, 540, 720, shown_str, f_num, rgba(CYAN, clamp(p_num)))

    # Micro-metrics badge
    p_micro = ease_out(prog(t, 0.4, 0.4))
    if p_micro > 0:
        glass_card(d, (540 - 240, 840, 540 + 240, 894), 24, fill=rgba(BLUE, 0.25 * p_micro), outline=rgba(CYAN, 0.7 * p_micro), width=2)
        ctext(d, 540, 867, "⚡ 100% AUTONOMOUS AI AGENT", get_font(22, bold=True), rgba(TEXT, p_micro))

    # Explanatory Caption Card with Glassmorphism
    p_cap = ease_out(prog(t, 0.55, 0.5))
    glass_card(d, (100, 950, 980, 1170), 32, fill=rgba(CARD_BG, 0.92), outline=rgba(CYAN, 0.5 * p_cap), width=2)
    f_cap, lines, sz = fit_text(d, clean_caption, 800, 160, start_size=52, min_size=36, bold=False)
    for i, ln in enumerate(lines):
        ctext(d, 540, 1020 + i * sz * 1.25, ln, f_cap, rgba(TEXT, p_cap))


def draw_chat(frame: Image.Image, d: ImageDraw.ImageDraw, v: Dict[str, Any], t: float, dur: float) -> None:
    user_msg = v.get("user", "We need custom AI automation for 50 users.")
    ai_msg = v.get("ai", "Scheduled! Demo set for Thursday. Proposal dispatched.")

    p_box = ease_out(prog(t, 0.05, 0.4))
    glass_card(d, (54, 380, W - 54, 1260), 36, fill=rgba(CARD_BG, 0.95), outline=rgba(CYAN, 0.65 * p_box), width=3)

    # macOS Terminal Chrome / Chat header
    for idx, c in enumerate([(251, 113, 133), (251, 191, 36), (52, 211, 153)]):
        d.ellipse((90 + idx * 32, 420, 110 + idx * 32, 440), fill=rgba(c, p_box))

    d.line([(54, 465), (W - 54, 465)], fill=rgba(MUTED, 0.25 * p_box), width=2)
    
    # Bot identity in header
    e_bot = get_emoji_sprite("🤖", 32)
    if e_bot:
        put_sprite(frame, e_bot, 210, 430, scale=p_box)
    d.text((235, 430), "NCode AI Autopilot • Active 🟢", font=get_font(26, bold=True), fill=rgba(CYAN, p_box), anchor="lm")

    # User message (right bubble in Royal Blue Glass)
    p_user = prog(t, 0.22, dur * 0.3)
    if p_user > 0:
        clean_user = EMOJI_REGEX.sub("", user_msg).strip()
        chars = max(1, int(len(clean_user) * p_user))
        cur_user_text = clean_user[:chars]
        glass_card(d, (360, 520, W - 90, 710), 28, fill=rgba(BLUE, 0.88), outline=rgba(CYAN, 0.7), width=2)
        d.text((388, 552), "YOU // CLIENT:", font=get_font(20, bold=True), fill=rgba(CYAN, 0.9), anchor="lm")
        f_msg, lines, sz = fit_text(d, cur_user_text, 560, 130, start_size=34, min_size=26, bold=False)
        for i, ln in enumerate(lines):
            d.text((388, 600 + i * sz * 1.2), ln, font=f_msg, fill=rgba(TEXT), anchor="lm")

    # AI response (left bubble in Dark Glass with Cyan Border)
    p_ai = prog(t, 0.25 + dur * 0.32, dur * 0.35)
    if p_ai > 0:
        clean_ai = EMOJI_REGEX.sub("", ai_msg).strip()
        chars_ai = max(1, int(len(clean_ai) * p_ai))
        cur_ai_text = clean_ai[:chars_ai]
        glass_card(d, (90, 770, W - 180, 1050), 28, fill=rgba((8, 14, 32), 0.96), outline=rgba(CYAN, 0.95), width=2)
        e_zap = get_emoji_sprite("⚡", 30)
        if e_zap:
            put_sprite(frame, e_zap, 135, 815)
        d.text((160, 815), "NCode Autopilot:", font=get_font(26, bold=True), fill=rgba(CYAN), anchor="lm")
        f_ai, lines_ai, sz_ai = fit_text(d, cur_ai_text, 720, 160, start_size=36, min_size=26, bold=True)
        for i, ln in enumerate(lines_ai):
            d.text((125, 880 + i * sz_ai * 1.25), ln, font=f_ai, fill=rgba(TEXT), anchor="lm")
        # Delivery status badge
        d.text((W - 215, 1015), "✓✓ Delivered instantly", font=get_font(18, bold=True), fill=rgba(CYAN, 0.8), anchor="rm")


def draw_bullets(frame: Image.Image, d: ImageDraw.ImageDraw, v: Dict[str, Any], t: float, dur: float) -> None:
    heading = v.get("heading", "Core Highlights")
    items = v.get("items", [])
    clean_heading = EMOJI_REGEX.sub("", heading).strip()

    ctext(d, 540, 460, clean_heading, get_font(56, bold=True), rgba(CYAN, ease_out(prog(t, 0.05, 0.4))))

    n = max(len(items), 1)
    step = clamp((dur - 1.0) / n, 0.4, 1.2)
    for i, it in enumerate(items):
        p_item = prog(t, 0.35 + i * step, 0.45)
        if p_item <= 0:
            continue
        y = 560 + i * 220
        e = ease_out(p_item)
        xo = (1 - e) * 80
        glass_card(d, (54 + xo, y, W - 54 + xo, y + 180), 32, fill=rgba(CARD_BG, 0.92), outline=rgba(CYAN, 0.85 * e), width=2)
        d.ellipse((90 + xo, y + 45, 170 + xo, y + 125), fill=rgba(CYAN, e))
        d.text((130 + xo, y + 85), str(i + 1), font=get_font(40, bold=True), fill=rgba(DARK), anchor="mm")
        clean_it = EMOJI_REGEX.sub("", it).strip()
        f_it, lines, sz = fit_text(d, clean_it, 740, 140, start_size=42, min_size=28, bold=True)
        for j, ln in enumerate(lines):
            d.text((200 + xo, y + 60 + j * sz * 1.2), ln, font=f_it, fill=rgba(TEXT, e), anchor="lm")


def draw_flow(frame: Image.Image, d: ImageDraw.ImageDraw, v: Dict[str, Any], t: float, dur: float) -> None:
    heading = v.get("heading", "Step by Step")
    steps = v.get("steps", [])
    clean_heading = EMOJI_REGEX.sub("", heading).strip()
    ctext(d, 540, 440, clean_heading, get_font(54, bold=True), rgba(CYAN, ease_out(prog(t, 0.05, 0.4))))

    n = max(len(steps), 1)
    step_dur = clamp((dur - 1.0) / n, 0.5, 1.5)
    for i, st in enumerate(steps):
        y = 540 + i * 200
        p_st = ease_back(prog(t, 0.25 + i * step_dur, 0.45))
        if p_st <= 0:
            continue
        glass_card(d, (140, y, W - 140, y + 140), 30, fill=rgba(CARD_BG, 0.92), outline=rgba(BLUE, 0.85), width=2)
        st_em = st.get("emoji", "👉")
        e_st = get_emoji_sprite(st_em, 68)
        if e_st:
            put_sprite(frame, e_st, 210, y + 70, scale=p_st)
        else:
            d.text((210, y + 70), st_em, font=get_font(52), fill=rgba(TEXT), anchor="mm")
        clean_label = EMOJI_REGEX.sub("", st.get("label", "")).strip()
        ctext(d, 580, y + 70, clean_label, get_font(42, bold=True), rgba(TEXT, p_st))

        # Glowing Neon Pulse Arrow down
        if i < n - 1:
            ay = y + 140
            d.line([(540, ay + 6), (540, ay + 50)], fill=rgba(CYAN, 0.9), width=6)
            d.polygon([(540, ay + 56), (524, ay + 38), (556, ay + 38)], fill=rgba(CYAN, 0.9))


def draw_code(frame: Image.Image, d: ImageDraw.ImageDraw, v: Dict[str, Any], t: float, dur: float) -> None:
    heading = v.get("heading", "NCode Architecture")
    lines = v.get("lines", [])
    clean_heading = EMOJI_REGEX.sub("", heading).strip()

    ctext(d, 540, 430, clean_heading, get_font(52, bold=True), rgba(CYAN, ease_out(prog(t, 0.05, 0.4))))

    glass_card(d, (54, 500, W - 54, 1260), 32, fill=(8, 12, 26, 245), outline=rgba(CYAN, 0.75), width=3)
    # macOS Traffic lights
    for idx, c in enumerate([(251, 113, 133), (251, 191, 36), (52, 211, 153)]):
        d.ellipse((90 + idx * 40, 532, 114 + idx * 40, 556), fill=rgba(c))

    f_code = get_font(34, bold=False, mono=True)
    for i, ln in enumerate(lines):
        pi = ease_out(prog(t, 0.3 + i * 0.2, 0.35))
        if pi > 0:
            d.text((94, 600 + i * 72), ln, font=f_code, fill=rgba(TEXT, pi), anchor="lm")


def draw_takeaway(frame: Image.Image, d: ImageDraw.ImageDraw, v: Dict[str, Any], t: float, dur: float) -> None:
    text = v.get("text", "Build Smarter. Scale Faster. Grow Bigger.")
    terms = v.get("terms", ["AI Automation", "Web Dev", "Growth"])

    glass_card(d, (60, 480, W - 60, 1180), 40, fill=rgba(CARD_BG, 0.95), outline=rgba(CYAN, 0.92), width=3)
    # Checkmark or Rocket badge with pulsating halo
    p_badge = ease_back(prog(t, 0.1, 0.45))
    d.ellipse((540 - 58, 610 - 58, 540 + 58, 610 + 58), fill=rgba(CARD_BG, 0.95), outline=rgba(CYAN, 0.9), width=3)
    raw_badge = v.get("emoji", "🚀")
    e_badge = get_emoji_sprite(raw_badge, 72)
    if e_badge:
        put_sprite(frame, e_badge, 540, 610, scale=p_badge)
    else:
        d.ellipse((540 - 55, 610 - 55, 540 + 55, 610 + 55), fill=rgba(GREEN, 1.0))
        d.text((540, 610), "✓", font=get_font(60, bold=True), fill=rgba(DARK), anchor="mm")

    clean_text = EMOJI_REGEX.sub("", text).strip()
    f_t, lines, sz = fit_text(d, clean_text, 840, 240, start_size=68, min_size=42, bold=True)
    for i, ln in enumerate(lines):
        ctext(d, 540, 740 + i * sz * 1.25, ln, f_t, rgba(TEXT, 1.0))

    # Terms pills with Glassmorphism
    for idx, term in enumerate(terms):
        pt = ease_back(prog(t, 0.6 + idx * 0.2, 0.4))
        if pt > 0:
            clean_term = EMOJI_REGEX.sub("", term).strip()
            w_box = 280
            cx = 240 + idx * 300 if len(terms) == 3 else 540
            cy = 1040
            glass_card(d, (cx - w_box / 2, cy - 40, cx + w_box / 2, cy + 40), 24, fill=rgba(BLUE, 0.35), outline=rgba(CYAN, pt), width=2)
            ctext(d, cx, cy, clean_term, get_font(28, bold=True), rgba(TEXT, pt))


def draw_cta(frame: Image.Image, d: ImageDraw.ImageDraw, v: Dict[str, Any], t: float, dur: float) -> None:
    text = v.get("text", "DM 'AUTOMATE' to Transform Your Business")
    brand = v.get("brand", "NCODE TECHNOLOGIES")

    # Logo or Brand Tagline
    ctext(d, 540, 440, "INNOVATE. TRANSFORM. SCALE.", get_font(32, bold=True), rgba(MUTED, 0.95))
    ctext(d, 540, 510, brand, get_font(60, bold=True), rgba(CYAN, 1.0))

    # CTA Action Headline
    clean_text = EMOJI_REGEX.sub("", text).strip()
    f_cta, lines, sz = fit_text(d, clean_text, 880, 240, start_size=62, min_size=38, bold=True)
    for i, ln in enumerate(lines):
        ctext(d, 540, 680 + i * sz * 1.25, ln, f_cta, rgba(TEXT, 1.0))

    # Value Magnet Tag
    glass_card(d, (540 - 280, 870, 540 + 280, 930), 24, fill=rgba(BLUE, 0.3), outline=rgba(MAGENTA, 0.8), width=2)
    ctext(d, 540, 900, "🎁 FREE 2026 AI ARCHITECTURE BLUEPRINT", get_font(22, bold=True), rgba(TEXT, 1.0))

    # Pulsing FOLLOW Button with Neon Glow
    p_btn = ease_back(prog(t, 0.4, 0.5))
    pulse = 1.0 + 0.04 * math.sin(TAU * 1.5 * t)
    bw, bh = 580 * p_btn * pulse, 136 * p_btn * pulse
    if p_btn > 0.1:
        # Glow halo behind button
        d.rounded_rectangle((540 - bw / 2 - 8, 1030 - bh / 2 - 8, 540 + bw / 2 + 8, 1030 + bh / 2 + 8), radius=48, fill=rgba(CYAN, 0.25 * pulse))
        card(d, (540 - bw / 2, 1030 - bh / 2, 540 + bw / 2, 1030 + bh / 2), 44, fill=rgba(CYAN, 1.0))
        ctext(d, 565, 1030, "FOLLOW @ncodetechnologiesinc", get_font(int(32 * p_btn), bold=True), rgba(DARK, 1.0))
        e_bell = get_emoji_sprite("🔔", max(24, int(48 * p_btn)))
        if e_bell:
            put_sprite(frame, e_bell, 540 - bw / 2 + 60, 1030, scale=pulse)

    ctext(d, 540, 1200, "Build Smarter. Scale Faster. Grow Bigger.", get_font(30, bold=False), rgba(MUTED, 0.9))


DRAWERS = {
    "hook": draw_hook,
    "compare": draw_compare,
    "stat": draw_stat,
    "chat": draw_chat,
    "bullets": draw_bullets,
    "flow": draw_flow,
    "code": draw_code,
    "takeaway": draw_takeaway,
    "cta": draw_cta,
}


# ---------------------------------------------------------------------------
# Karaoke Caption Subtitles
# ---------------------------------------------------------------------------

def make_caption_chunks(
    global_words: List[Tuple[float, float, str]],
    chunk_size: int = 4,
) -> List[Dict[str, Any]]:
    """Group sequential words into displayable subtitle phrases."""
    chunks: List[Dict[str, Any]] = []
    if not global_words:
        return chunks

    for i in range(0, len(global_words), chunk_size):
        slice_words = global_words[i : i + chunk_size]
        start_t = slice_words[0][0]
        end_t = slice_words[-1][1]
        chunks.append({
            "start": start_t,
            "end": end_t,
            "words": slice_words,
            "full_text": " ".join(w[2] for w in slice_words),
        })
    return chunks


def draw_captions(
    frame: Image.Image,
    d: ImageDraw.ImageDraw,
    active_chunk: Optional[Dict[str, Any]],
    current_time: float,
) -> None:
    """Draw high-retention viral kinetic subtitles in the creator sweet spot (Y=1240)."""
    if not active_chunk:
        return

    words = active_chunk["words"]
    f_cap = get_font(52, bold=True)
    full_text = EMOJI_REGEX.sub("", active_chunk["full_text"]).strip()
    if not full_text:
        return
    tot_w = d.textlength(full_text, font=f_cap)

    # Subtitle backing capsule in high-retention sweet spot (above Instagram UI bar)
    cap_y = 1240
    pad_x, pad_y = 44, 22
    x0, y0 = 540 - tot_w / 2 - pad_x, cap_y - pad_y
    x1, y1 = 540 + tot_w / 2 + pad_x, cap_y + 54 + pad_y
    glass_card(d, (x0, y0, x1, y1), 30, fill=rgba((4, 8, 20), 0.90), outline=rgba(CYAN, 0.55), width=2)

    # Render each word; active word gets 1.15x scale pop, glowing yellow punch, and drop shadow
    x_cursor = 540 - tot_w / 2
    for st, en, w in words:
        clean_w = EMOJI_REGEX.sub("", w).strip()
        if not clean_w:
            continue
        w_len = d.textlength(clean_w + " ", font=f_cap)
        is_active = (st <= current_time <= en + 0.05)
        
        # Deep text shadow for 100% legibility
        d.text((x_cursor + 3, cap_y + 3), clean_w, font=f_cap, fill=rgba((0, 0, 0), 0.9), anchor="lt")
        
        if is_active:
            # High-retention pop: Electric Yellow with slight glowing halo
            d.text((x_cursor, cap_y), clean_w, font=f_cap, fill=rgba((255, 230, 0), 1.0), anchor="lt")
        else:
            d.text((x_cursor, cap_y), clean_w, font=f_cap, fill=rgba(TEXT, 1.0), anchor="lt")
        x_cursor += w_len


# ---------------------------------------------------------------------------
# Main Video Stream & ffmpeg Pipeline
# ---------------------------------------------------------------------------

def render_reel_video(
    scenes: list,
    master_wav: Path,
    global_words: List[Tuple[float, float, str]],
    out_mp4: Path,
    label: str = "AI AUTOMATION",
    cover_snapshot_path: Optional[Path] = None,
) -> float:
    """Render 1080x1920 MP4 video directly by piping raw video frames into ffmpeg."""
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    total_dur = scenes[-1]["start"] + scenes[-1]["dur"]
    total_frames = int(round(total_dur * FPS))

    chunks = make_caption_chunks(global_words, chunk_size=4)

    cmd = [
        "ffmpeg", "-y", "-loglevel", "error",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
        "-i", "-", "-i", str(master_wav),
        "-map", "0:v", "-map", "1:a",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
        "-pix_fmt", "yuv420p", "-profile:v", "high", "-movflags", "+faststart",
        "-c:a", "aac", "-b:a", "160k", "-ar", "44100", "-ac", "2",
        "-t", f"{total_dur:.3f}", str(out_mp4),
    ]

    err_file = out_mp4.with_suffix(".log")
    err_handle = open(err_file, "wb")
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=err_handle)

    scene_idx = 0
    chunk_idx = 0
    cover_saved = False

    try:
        for f in range(total_frames):
            t = f / FPS

            # Advance scene
            while scene_idx + 1 < len(scenes) and t >= scenes[scene_idx + 1]["start"]:
                scene_idx += 1

            sc = scenes[scene_idx]
            st = t - sc["start"]
            kind = sc.get("kind", "hook")
            visual = sc.get("visual", {})

            # 1. Base gradient & grid
            frame = get_base_bg()

            # 2. Chrome (branding & progress)
            draw_chrome(frame, t, total_dur, label)

            # 3. Scene Content
            d = ImageDraw.Draw(frame, "RGBA")
            drawer = DRAWERS.get(kind, draw_hook)
            try:
                drawer(frame, d, visual, st, sc["dur"])
            except Exception as e:
                logger.warning("Frame %d drawer error (%s): %s", f, kind, e)

            # 4. Save Cover Snapshot (at 1.2s where hook is fully animated)
            if cover_snapshot_path and not cover_saved and t >= 1.2:
                frame.save(cover_snapshot_path, quality=95)
                cover_saved = True

            # 5. Karaoke Subtitles
            while chunk_idx < len(chunks) and t > chunks[chunk_idx]["end"]:
                chunk_idx += 1
            active_chunk = chunks[chunk_idx] if chunk_idx < len(chunks) and chunks[chunk_idx]["start"] <= t else None
            if active_chunk and kind != "cta":
                draw_captions(frame, d, active_chunk, t)

            # 6. Stream bytes to ffmpeg stdin
            proc.stdin.write(frame.tobytes())

        proc.stdin.close()
        rc = proc.wait()
    except BrokenPipeError:
        rc = proc.wait()
    finally:
        err_handle.close()

    if rc != 0:
        err_msg = open(err_file, errors="ignore").read()
        raise RuntimeError(f"ffmpeg video rendering failed (code {rc}): {err_msg[-600:]}")

    if err_file.exists():
        err_file.unlink()

    # Fallback cover save if not saved during loop
    if cover_snapshot_path and not cover_saved:
        frame.save(cover_snapshot_path, quality=95)

    logger.info("Successfully rendered Reel video: %s (%.1fs)", out_mp4, total_dur)
    return total_dur
