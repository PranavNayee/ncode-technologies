"""Instagram Story template — 9:16 Vertical Companion Card (1080 x 1920).

Engineered to drive follower engagement and direct DM inquiries:
- 1080 x 1920 (9:16) with 2x supersampled rendering (2160 x 3840 downsampled).
- Instagram UI Safe-Zones respected: Top 220px and Bottom 200px kept clear.
- High-contrast Obsidian Navy atmosphere with NCode Coral & Gold glows.
- Interactive Story Prompts: "NEW POST ALERT", "TAP TO READ", "DM 'BUILD' FOR CONSULTATION".
- Hand-drawn vector iconography with zero broken glyphs.
- Official NCode logo on floating white card with tracked tagline.
"""
from __future__ import annotations

from pathlib import Path
from typing import Sequence, Tuple

from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

from src.templates.base import (
    ROOT, _wrap_text, _hex_to_rgb,
    draw_vector_icon, draw_tracked_text,
)
from src.utils import load_brand

LOGO = ROOT / "assets" / "logo.png"
SW, SH = 1080, 1920  # Story dimensions (9:16)
SS = 2  # Supersampling factor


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
        return ImageFont.truetype(str(ROOT / "assets" / "fonts" / "Poppins-Bold.ttf"), size)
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


def render_story(
    headline: str,
    subtext: str,
    category_label: str = "SERVICE SPOTLIGHT",
    features: list[tuple[str, str]] | None = None,
) -> Image.Image:
    """Render a 9:16 vertical Instagram Story card (1080 x 1920 RGB)."""
    brand = load_brand()
    stats = brand.get("stats", {})
    canvas_w, canvas_h = SW * SS, SH * SS

    # 1. Base Gradient Canvas
    canvas = _vgrad(canvas_w, canvas_h, ["#030712", "#060B18", "#0B1528"]).convert("RGBA")

    # 2. Ambient Lighting Blooms
    cyan_glow = _glow_disc(_s(850), "#00E5FF", strength=0.25, power=2.0)
    canvas.alpha_composite(cyan_glow, (_s(SW - 280), _s(120)))

    blue_glow = _glow_disc(_s(1000), "#3B82F6", strength=0.30, power=2.2)
    canvas.alpha_composite(blue_glow, (_s(-300), _s(800)))

    magenta_glow = _glow_disc(_s(700), "#E024C3", strength=0.18, power=2.0)
    canvas.alpha_composite(magenta_glow, (_s(SW // 2 - 350), _s(SH - 450)))

    # Frame Corner Brackets (Respecting Instagram UI safe zones)
    bracket_layer = Image.new("RGBA", (canvas_w, canvas_h), (0, 0, 0, 0))
    bdraw = ImageDraw.Draw(bracket_layer)
    b_col = _rgba("#00E5FF", 180)
    margin_x = _s(48)
    margin_y = _s(230)  # below story header safe zone
    b_len = _s(36)
    b_w = max(1, _s(2.4))
    bdraw.line([(margin_x, margin_y + b_len), (margin_x, margin_y), (margin_x + b_len, margin_y)], fill=b_col, width=b_w)
    bdraw.line([(canvas_w - margin_x - b_len, margin_y), (canvas_w - margin_x, margin_y), (canvas_w - margin_x, margin_y + b_len)], fill=b_col, width=b_w)
    b_bot_y = canvas_h - _s(220)  # above reply bar safe zone
    bdraw.line([(margin_x, b_bot_y - b_len), (margin_x, b_bot_y), (margin_x + b_len, b_bot_y)], fill=b_col, width=b_w)
    bdraw.line([(canvas_w - margin_x - b_len, b_bot_y), (canvas_w - margin_x, b_bot_y), (canvas_w - margin_x, b_bot_y - b_len)], fill=b_col, width=b_w)
    canvas.alpha_composite(bracket_layer)

    draw = ImageDraw.Draw(canvas)

    # Top Brand Accent Strip
    draw.rectangle([0, 0, canvas_w, _s(10)], fill="#00E5FF")

    # -----------------------------------------------------------------------
    # Top Safe Zone Header (y = 240px to 360px)
    # -----------------------------------------------------------------------
    # "NEW POST ALERT" Badge
    badge_font = _load_font_ss("Poppins-Bold.ttf", 20)
    badge_text = "NEW POST ALERT"
    bw = sum(draw.textlength(c, font=badge_font) for c in badge_text) + _s(2.5) * (len(badge_text) - 1)
    pill_w = bw + _s(80)
    bx1 = _s(SW // 2) - pill_w // 2
    bx2 = _s(SW // 2) + pill_w // 2
    by1 = _s(240)
    by2 = by1 + _s(46)

    draw.rounded_rectangle((bx1, by1, bx2, by2), radius=_s(23), fill=(6, 11, 24, 235), outline=_rgba("#00E5FF", 220), width=_s(2))
    draw_vector_icon(draw, bx1 + _s(24), by1 + _s(23), "sparkle", "#00E5FF", size=_s(14))
    draw_vector_icon(draw, bx2 - _s(24), by1 + _s(23), "sparkle", "#00E5FF", size=_s(14))
    draw_tracked_text(draw, _s(SW // 2), by1 + _s(23), badge_text, badge_font, "#00E5FF", tracking=_s(2.5), anchor="mm")

    # Category Eyebrow
    cat_font = _load_font_ss("Poppins-Bold.ttf", 26)
    draw_tracked_text(draw, _s(SW // 2), _s(315), category_label.upper(), cat_font, "#E024C3", tracking=_s(3.2), anchor="mm")

    # -----------------------------------------------------------------------
    # Hero Headline
    # -----------------------------------------------------------------------
    hl_font = _load_font_ss("Poppins-Bold.ttf", 52)
    hl_lines = _wrap_text(draw, headline, hl_font, _s(SW - 120))
    if len(hl_lines) > 3:
        hl_font = _load_font_ss("Poppins-Bold.ttf", 44)
        hl_lines = _wrap_text(draw, headline, hl_font, _s(SW - 120))

    hl_lh = int(hl_font.size * 1.26)
    hl_y = _s(375)
    for i, ln in enumerate(hl_lines[:3]):
        draw.text((_s(SW // 2), hl_y + i * hl_lh), ln, font=hl_font, fill="#FFFFFF", anchor="mm")

    # Decorative Divider with Diamond Vector Pip
    div_y = hl_y + len(hl_lines[:3]) * hl_lh + _s(20)
    cx = _s(SW // 2)
    div_len = _s(180)
    draw.line([(cx - div_len, div_y), (cx - _s(16), div_y)], fill=_rgba("#00E5FF", 200), width=_s(2.2))
    draw.line([(cx + _s(16), div_y), (cx + div_len, div_y)], fill=_rgba("#00E5FF", 200), width=_s(2.2))
    draw_vector_icon(draw, cx, div_y, "diamond", "#00E5FF", size=_s(14))

    # -----------------------------------------------------------------------
    # Main Floating Bento Story Card
    # -----------------------------------------------------------------------
    bento_x1 = _s(54)
    bento_x2 = _s(SW - 54)
    bento_y1 = div_y + _s(32)
    bento_h = _s(620)
    bento_y2 = bento_y1 + bento_h

    # Bento Shadow
    sh_mask = Image.new("L", (canvas_w, canvas_h), 0)
    ImageDraw.Draw(sh_mask).rounded_rectangle(
        (bento_x1, bento_y1 + _s(12), bento_x2, bento_y2 + _s(18)),
        radius=_s(26), fill=140
    )
    sh_mask = sh_mask.filter(ImageFilter.GaussianBlur(_s(18)))
    sh_layer = Image.new("RGBA", (canvas_w, canvas_h), (0, 0, 0, 150))
    sh_layer.putalpha(sh_mask)
    canvas.alpha_composite(sh_layer)

    # Bento Card Body: Solid Navy
    bento_layer = Image.new("RGBA", (canvas_w, canvas_h), (0, 0, 0, 0))
    bdraw = ImageDraw.Draw(bento_layer)
    bdraw.rounded_rectangle((bento_x1, bento_y1, bento_x2, bento_y2), radius=_s(26), fill=(8, 16, 36, 245))
    bdraw.rounded_rectangle((bento_x1, bento_y1, bento_x2, bento_y2), radius=_s(26), outline=(0, 229, 255, 60), width=max(1, _s(1.8)))
    bdraw.line([(bento_x1 + _s(40), bento_y1), (bento_x2 - _s(40), bento_y1)], fill=_rgba("#00E5FF", 220), width=max(1, _s(3)))
    canvas.alpha_composite(bento_layer)
    draw = ImageDraw.Draw(canvas)

    # Subtext hook inside card
    sub_font = _load_font_ss("Poppins-SemiBold.ttf", 28)
    sub_lines = _wrap_text(draw, subtext, sub_font, _s(SW - 160))
    sub_lh = int(sub_font.size * 1.35)
    for i, ln in enumerate(sub_lines[:2]):
        draw.text((_s(SW // 2), bento_y1 + _s(46) + i * sub_lh), ln, font=sub_font, fill="#FFFFFF", anchor="mm")

    # Bento Separator
    b_div_y = bento_y1 + _s(46) + len(sub_lines[:2]) * sub_lh + _s(16)
    draw.line([(bento_x1 + _s(30), b_div_y), (bento_x2 - _s(30), b_div_y)], fill=(255, 255, 255, 30), width=max(1, _s(1)))

    # Feature Rows with vector icons
    story_features = features or [
        ("bolt", "Modern Web & Mobile App Development"),
        ("shield", "Reliable & Secure IT Solutions"),
        ("server", "Workflow Automation & Growth Marketing"),
    ]

    f_start_y = b_div_y + _s(24)
    f_font = _load_font_ss("Poppins-Bold.ttf", 26)

    for idx, (icon_name, text_label) in enumerate(story_features[:3]):
        fy = f_start_y + idx * _s(88)

        # Icon Chip
        icon_x = bento_x1 + _s(36)
        icon_y = fy - _s(4)
        draw.rounded_rectangle((icon_x, icon_y, icon_x + _s(52), icon_y + _s(52)), radius=_s(13), fill=(0, 229, 255, 28), outline=_rgba("#00E5FF", 180), width=max(1, _s(1.4)))
        draw_vector_icon(draw, icon_x + _s(26), icon_y + _s(26), icon_name, color="#00E5FF", size=_s(24))

        # Title
        draw.text((icon_x + _s(70), fy + _s(10)), text_label, font=f_font, fill="#FFFFFF", anchor="lm")

    # Bottom Stat Ribbon inside Bento
    stat_tiles = [
        ("100%", "QUALITY FOCUS", "#00E5FF"),
        ("24/7", "SUPPORT", "#E024C3"),
        ("ON-TIME", "DELIVERY", "#FFFFFF"),
    ]
    tile_w = (bento_x2 - bento_x1 - _s(50)) // 3
    tile_y1 = bento_y2 - _s(130)
    for i, (num_str, lbl_str, col) in enumerate(stat_tiles):
        tx1 = bento_x1 + _s(25) + i * (tile_w + _s(12))
        draw.rounded_rectangle((tx1, tile_y1, tx1 + tile_w, tile_y1 + _s(96)), radius=_s(14), fill=(14, 28, 76, 210), outline=_rgba("#00E5FF", 120), width=max(1, _s(1.2)))
        draw.text((tx1 + tile_w // 2, tile_y1 + _s(34)), num_str, font=_load_font_ss("Poppins-Bold.ttf", 32), fill=col, anchor="mm")
        draw.text((tx1 + tile_w // 2, tile_y1 + _s(72)), lbl_str, font=_load_font_ss("Poppins-Bold.ttf", 13), fill="#FFFFFF", anchor="mm")

    # -----------------------------------------------------------------------
    # Interactive Story Callouts: TAP TO READ & DM FOR CONSULTATION
    # -----------------------------------------------------------------------
    callout_y1 = bento_y2 + _s(36)

    # 1. "TAP TO READ" Guide Badge
    tap_pill_w = _s(320)
    tap_pill_h = _s(48)
    tx1 = (canvas_w - tap_pill_w) // 2
    draw.rounded_rectangle((tx1, callout_y1, tx1 + tap_pill_w, callout_y1 + tap_pill_h), radius=_s(24), fill=(6, 11, 24, 230), outline=_rgba("#00E5FF", 180), width=max(1, _s(1.5)))
    draw_tracked_text(draw, _s(SW // 2), callout_y1 + tap_pill_h // 2, "TAP TO READ FULL POST", _load_font_ss("Poppins-Bold.ttf", 16), "#00E5FF", tracking=_s(2.0), anchor="mm")

    # 2. Glowing Floating CTA Button: "DM 'BUILD' FOR CONSULTATION"
    cta_y = callout_y1 + tap_pill_h + _s(24)
    cta_h = _s(74)
    cta_w = _s(760)
    cx1 = (canvas_w - cta_w) // 2
    cx2 = cx1 + cta_w

    # Cyan Glowing Shadow
    cta_sh = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    ImageDraw.Draw(cta_sh).rounded_rectangle(
        (cx1 - _s(6), cta_y + _s(4), cx2 + _s(6), cta_y + cta_h + _s(10)),
        radius=_s(37), fill=(0, 229, 255, 120)
    )
    cta_sh = cta_sh.filter(ImageFilter.GaussianBlur(_s(14)))
    canvas.alpha_composite(cta_sh)
    draw = ImageDraw.Draw(canvas)

    # Button Fill
    btn_fill = Image.new("RGBA", (cta_w, cta_h), (0, 0, 0, 0))
    btn_grad = _vgrad(cta_w, cta_h, ["#00E5FF", "#E024C3"]).convert("RGBA")
    btn_mask = Image.new("L", (cta_w, cta_h), 0)
    ImageDraw.Draw(btn_mask).rounded_rectangle((0, 0, cta_w, cta_h), radius=_s(37), fill=255)
    btn_fill.paste(btn_grad, (0, 0), btn_mask)
    canvas.alpha_composite(btn_fill, (cx1, cta_y))
    draw = ImageDraw.Draw(canvas)

    draw.rounded_rectangle((cx1, cta_y, cx2, cta_y + cta_h), radius=_s(37), outline=_rgba("#00E5FF", 160), width=max(1, _s(1.6)))
    btn_text = "DM 'GROWTH' For Free Consultation"
    tw = draw.textlength(btn_text, font=_load_font_ss("Poppins-Bold.ttf", 25))
    tot_w = tw + _s(28)
    st_x = (canvas_w - tot_w) // 2
    draw.text((st_x, cta_y + cta_h // 2), btn_text, font=_load_font_ss("Poppins-Bold.ttf", 25), fill="#FFFFFF", anchor="lm")
    draw_vector_icon(draw, st_x + tw + _s(16), cta_y + cta_h // 2, "arrow", color="#FFFFFF", size=_s(17))

    # -----------------------------------------------------------------------
    # Brand Footer: Official Logo Badge & Tracked Slogan (Above safe-zone)
    # -----------------------------------------------------------------------
    footer_y = cta_y + cta_h + _s(32)
    if LOGO.exists():
        logo = Image.open(LOGO).convert("RGBA")
        target_w = _s(260)
        target_h = int(logo.height * target_w / logo.width)
        logo = logo.resize((target_w, target_h), Image.LANCZOS)

        pad_x, pad_y = _s(24), _s(12)
        cw, ch = target_w + pad_x * 2, target_h + pad_y * 2
        card_x = (canvas_w - cw) // 2
        card_y = footer_y

        draw.rounded_rectangle((card_x, card_y, card_x + cw, card_y + ch), radius=_s(16), fill="#060B18", outline=(0, 229, 255, 90), width=max(1, _s(1.5)))
        canvas.paste(logo, (card_x + pad_x, card_y + pad_y), logo)
        draw = ImageDraw.Draw(canvas)

    foot_font = _load_font_ss("Poppins-SemiBold.ttf", 20)
    foot_str = "INNOVATE. TRANSFORM. SCALE.   •   @ncodetechnologiesinc"
    draw_tracked_text(
        draw,
        _s(SW // 2),
        footer_y + _s(96),
        foot_str,
        foot_font,
        "#FFFFFF",
        tracking=_s(2.4),
        anchor="mm",
    )

    return canvas.resize((SW, SH), Image.LANCZOS).convert("RGB")
