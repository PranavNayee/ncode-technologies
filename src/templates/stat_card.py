"""Stat / Trust card template — Modern agency credibility bento card design.

High-end graphic design principles:
- 2x Supersampled rendering for razor-sharp anti-aliased geometry and typography.
- Deep Navy atmosphere with ambient light blooms in Coral and Gold.
- Floating glassmorphism Bento tiles for company stats with large vibrant numerals.
- ISO 9001:2015 quality badge with glowing indicator.
- Floating interactive consultation CTA button.
- Clean logo badge and tracked footer.
"""
from __future__ import annotations

from pathlib import Path
from typing import Sequence, Tuple

from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

from src.templates.base import (
    W, H, ROOT, _wrap_text, _hex_to_rgb,
    draw_vector_icon, draw_tracked_text,
)
from src.utils import load_brand

LOGO = ROOT / "assets" / "logo.png"
SS = 2

DEFAULT_STATS = [
    ("10+", "Years of Experience", "#00E5FF"),
    ("55+", "Expert Engineers", "#E024C3"),
    ("600+", "Global Happy Clients", "#3B82F6"),
    ("1000+", "Delivered Projects", "#00FF9D"),
]


def _s(v: float) -> int:
    return int(round(v * SS))


def _rgba(hex_color: str, alpha: int = 255) -> Tuple[int, int, int, int]:
    r, g, b = _hex_to_rgb(hex_color)
    return (r, g, b, alpha)


def _load_font_ss(name: str, size_1x: int) -> ImageFont.FreeTypeFont:
    font_path = ROOT / "assets" / "fonts" / name
    size = _s(size_1x)
    if font_path.exists():
        try:
            return ImageFont.truetype(str(font_path), size)
        except Exception:
            pass
    try:
        return ImageFont.truetype(str(ROOT / "assets" / "fonts" / "Poppins-Regular.ttf"), size)
    except Exception:
        return ImageFont.load_default()


def _vgrad(w: int, h: int, stops: Sequence[str]) -> Image.Image:
    w, h = max(1, w), max(1, h)
    g = Image.linear_gradient("L").resize((w, h), Image.BILINEAR)
    if len(stops) == 3:
        return ImageOps.colorize(g, _hex_to_rgb(stops[0]), _hex_to_rgb(stops[2]), mid=_hex_to_rgb(stops[1]))
    return ImageOps.colorize(g, _hex_to_rgb(stops[0]), _hex_to_rgb(stops[-1]))


def _glow_disc(diam: int, color: str, strength: float = 0.35, power: float = 2.0) -> Image.Image:
    m = Image.radial_gradient("L").resize((diam, diam), Image.BILINEAR)
    m = m.point(lambda v: min(255, int(v * 255 / 180.0)))
    m = ImageOps.invert(m).point(lambda v: int(255 * strength * ((v / 255.0) ** power)))
    disc = Image.new("RGBA", (diam, diam), _rgba(color, 255))
    disc.putalpha(m)
    return disc


def _draw_tracked_text(
    draw: ImageDraw.ImageDraw,
    cx: float,
    cy: float,
    text: str,
    font: ImageFont.FreeTypeFont,
    fill,
    tracking_1x: float = 2.0,
    anchor: str = "mm",
) -> float:
    tracking = _s(tracking_1x)
    total_w = sum(draw.textlength(ch, font=font) for ch in text) + tracking * max(0, len(text) - 1)
    x = cx - total_w / 2 if "m" in anchor else cx
    for ch in text:
        draw.text((x, cy), ch, font=font, fill=fill, anchor="lm")
        x += draw.textlength(ch, font=font) + tracking
    return total_w


def _get_display_stats() -> list[tuple[str, str, str]]:
    try:
        b = load_brand()
        s = b.get("stats", {})
        if s:
            return [
                (str(s.get("experience_years", "10+")), "Years Experience", "#00E5FF"),
                (str(s.get("team_size", "55+")), "In-House Experts", "#E024C3"),
                (str(s.get("clients", "600+")), "Worldwide Clients", "#3B82F6"),
                (str(s.get("projects", "1000+")), "Delivered Solutions", "#00FF9D"),
            ]
    except Exception:
        pass
    return DEFAULT_STATS


def render(
    headline: str,
    subtext: str,
    show_stats: bool = True,
) -> Image.Image:
    """Render a trust/stat credibility card in premium agency design."""
    sw, sh = W * SS, H * SS

    # 1. Base gradient
    canvas = _vgrad(sw, sh, ["#030712", "#060B18", "#0B1528"]).convert("RGBA")

    # 2. Ambient lighting orbs
    cyan_disc = _glow_disc(_s(700), "#00E5FF", strength=0.22, power=2.0)
    canvas.alpha_composite(cyan_disc, (_s(W - 240), _s(-150)))
    blue_disc = _glow_disc(_s(800), "#3B82F6", strength=0.28, power=2.2)
    canvas.alpha_composite(blue_disc, (_s(-200), _s(400)))
    magenta_disc = _glow_disc(_s(500), "#E024C3", strength=0.18, power=2.0)
    canvas.alpha_composite(magenta_disc, (_s(W // 2 - 250), _s(H - 280)))

    # Tech grid & corner brackets
    grid = Image.new("RGBA", (sw, sh), (0, 0, 0, 0))
    gdraw = ImageDraw.Draw(grid)
    dot_color = (0, 229, 255, 18)
    step = _s(48)
    dot_r = _s(1.5)
    for x in range(_s(40), sw - _s(40), step):
        for y in range(_s(40), sh - _s(40), step):
            gdraw.ellipse([x - dot_r, y - dot_r, x + dot_r, y + dot_r], fill=dot_color)

    # Brackets
    b_col = _rgba("#00E5FF", 160)
    m = _s(38)
    b_len = _s(26)
    b_w = max(1, _s(2))
    gdraw.line([(m, m + b_len), (m, m), (m + b_len, m)], fill=b_col, width=b_w)
    gdraw.line([(sw - m - b_len, m), (sw - m, m), (sw - m, m + b_len)], fill=b_col, width=b_w)
    gdraw.line([(m, sh - m - b_len), (m, sh - m), (m + b_len, sh - m)], fill=b_col, width=b_w)
    gdraw.line([(sw - m - b_len, sh - m), (sw - m, sh - m), (sw - m, sh - m - b_len)], fill=b_col, width=b_w)

    canvas.alpha_composite(grid)
    draw = ImageDraw.Draw(canvas)

    # Top accent line
    draw.rectangle([0, 0, sw, _s(8)], fill="#00E5FF")

    # Top Bar: Trust Badge & ISO pill
    iso_font = _load_font_ss("Poppins-SemiBold.ttf", 15)
    draw.rounded_rectangle((_s(54), _s(48), _s(290), _s(92)), radius=_s(14), fill=(0, 229, 255, 25), outline=_rgba("#00E5FF", 160), width=_s(1.5))
    draw.ellipse([_s(74), _s(65), _s(84), _s(75)], fill="#00E5FF")
    draw.text((_s(96), _s(70)), "ISO 9001:2015 CERTIFIED", font=iso_font, fill="#FFFFFF", anchor="lm")

    # Center floating Category Badge with Vector Diamond Stars
    badge_font = _load_font_ss("Poppins-Bold.ttf", 17)
    badge_str = "TRACK RECORD OF EXCELLENCE"
    bw = sum(draw.textlength(c, font=badge_font) for c in badge_str) + _s(2.5) * (len(badge_str) - 1)
    bx = _s(W // 2)
    draw_vector_icon(draw, bx - bw // 2 - _s(22), _s(130), "sparkle", "#00E5FF", size=_s(12))
    draw_vector_icon(draw, bx + bw // 2 + _s(22), _s(130), "sparkle", "#00E5FF", size=_s(12))
    draw_tracked_text(draw, bx, _s(130), badge_str, badge_font, "#00E5FF", tracking=_s(2.5), anchor="mm")

    # Headline
    hl_font = _load_font_ss("Poppins-Bold.ttf", 46)
    lines = _wrap_text(draw, headline, hl_font, _s(W - 120))
    hl_lh = int(hl_font.size * 1.24)
    hl_y = _s(176)
    for i, ln in enumerate(lines[:3]):
        draw.text((_s(W // 2), hl_y + i * hl_lh), ln, font=hl_font, fill="#FFFFFF", anchor="mm")

    # Subtext
    sub_y = hl_y + len(lines[:3]) * hl_lh + _s(20)
    sub_font = _load_font_ss("Poppins-Regular.ttf", 25)
    sub_lines = _wrap_text(draw, subtext, sub_font, _s(W - 180))
    sub_lh = int(sub_font.size * 1.36)
    for i, ln in enumerate(sub_lines[:2]):
        draw.text((_s(W // 2), sub_y + i * sub_lh), ln, font=sub_font, fill="#D8E5F8", anchor="mm")

    # 4 Large Bento Stat Cards (2x2 Grid)
    if show_stats:
        stats_data = _get_display_stats()
        grid_top = sub_y + len(sub_lines[:2]) * sub_lh + _s(36)
        cell_w = (sw - _s(108) - _s(24)) // 2
        cell_h = _s(190)

        num_font = _load_font_ss("Poppins-Bold.ttf", 68)
        lbl_font = _load_font_ss("Poppins-SemiBold.ttf", 19)

        for idx, (num_str, label, num_col) in enumerate(stats_data):
            col = idx % 2
            row = idx // 2
            cx1 = _s(54) + col * (cell_w + _s(24))
            cx2 = cx1 + cell_w
            cy1 = grid_top + row * (cell_h + _s(24))
            cy2 = cy1 + cell_h

            # Bento Stat Cell with Glassmorphic styling
            draw.rounded_rectangle(
                (cx1, cy1, cx2, cy2),
                radius=_s(22),
                fill=(9, 18, 54, 215),
                outline=(255, 255, 255, 42),
                width=max(1, _s(1.6)),
            )

            # Left micro indicator bar
            draw.rounded_rectangle((cx1 + _s(20), cy1 + _s(26), cx1 + _s(26), cy1 + _s(70)), radius=_s(3), fill=num_col)

            # Number
            draw.text((cx1 + _s(46), cy1 + _s(58)), num_str, font=num_font, fill=num_col, anchor="lm")
            # Label
            draw.text((cx1 + _s(46), cy1 + _s(136)), label, font=lbl_font, fill="#D8E2F2", anchor="lm")

    # Floating CTA Button
    cta_y = grid_top + 2 * (cell_h + _s(24)) + _s(20)
    cta_h = _s(64)
    cta_w = _s(660)
    cx1 = (sw - cta_w) // 2
    cx2 = cx1 + cta_w

    cta_sh = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    ImageDraw.Draw(cta_sh).rounded_rectangle(
        (cx1 - _s(6), cta_y + _s(4), cx2 + _s(6), cta_y + cta_h + _s(10)),
        radius=_s(30), fill=(0, 229, 255, 110)
    )
    cta_sh = cta_sh.filter(ImageFilter.GaussianBlur(_s(14)))
    canvas.alpha_composite(cta_sh)

    cta_btn = Image.new("RGBA", (cta_w, cta_h), (0, 0, 0, 0))
    cta_grad = _vgrad(cta_w, cta_h, ["#00E5FF", "#3B82F6"]).convert("RGBA")
    cta_mask = Image.new("L", (cta_w, cta_h), 0)
    ImageDraw.Draw(cta_mask).rounded_rectangle((0, 0, cta_w, cta_h), radius=_s(30), fill=255)
    cta_btn.paste(cta_grad, (0, 0), cta_mask)
    canvas.alpha_composite(cta_btn, (cx1, cta_y))
    draw = ImageDraw.Draw(canvas)

    cta_font = _load_font_ss("Poppins-SemiBold.ttf", 23)
    btn_text = "Partner With NCode Technologies"
    tw = draw.textlength(btn_text, font=cta_font)
    tot_w = tw + _s(28)
    st_x = (sw - tot_w) // 2
    draw.text((st_x, cta_y + cta_h // 2), btn_text, font=cta_font, fill="#FFFFFF", anchor="lm")
    draw_vector_icon(draw, st_x + tw + _s(16), cta_y + cta_h // 2, "arrow", color="#FFFFFF", size=_s(16))

    # Footer
    footer_y = cta_y + cta_h + _s(24)
    if LOGO.exists():
        logo = Image.open(LOGO).convert("RGBA")
        target_w = _s(230)
        target_h = int(logo.height * target_w / logo.width)
        logo = logo.resize((target_w, target_h), Image.LANCZOS)

        pad_x, pad_y = _s(20), _s(10)
        cw, ch = target_w + pad_x * 2, target_h + pad_y * 2
        card_x = (sw - cw) // 2
        card_y = footer_y

        draw.rounded_rectangle((card_x, card_y, card_x + cw, card_y + ch), radius=_s(14), fill="#060B18", outline=(0, 229, 255, 90), width=max(1, _s(1.5)))
        canvas.paste(logo, (card_x + pad_x, card_y + pad_y), logo)
        draw = ImageDraw.Draw(canvas)

    foot_font = _load_font_ss("Poppins-SemiBold.ttf", 17)
    draw_tracked_text(
        draw,
        _s(W // 2),
        _s(H - 28),
        "INNOVATE. TRANSFORM. SCALE.   •   @ncodetechnologiesinc",
        foot_font,
        "#FFFFFF",
        tracking=_s(2.4),
        anchor="mm",
    )

    return canvas.resize((W, H), Image.LANCZOS).convert("RGB")
