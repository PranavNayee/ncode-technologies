"""Quote / Thought Leadership card template — Executive 2x supersampled agency design.

Focuses on high-contrast, crystal-clear readability for executive & developer feeds:
- 2x Supersampled rendering for razor-sharp typography and anti-aliased geometry.
- Deep Obsidian Navy background with ambient blooms in NCode Coral & Gold.
- Floating Glassmorphic Bento card with elegant stylized quotation accents.
- 100% WCAG AAA contrast: pure white (#FFFFFF) on dark navy (#081034).
- Floating CTA button with vector direction arrow.
- Official NCode logo badge and high-contrast tracked footer.
"""
from __future__ import annotations

from pathlib import Path
from typing import Sequence, Tuple

from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

from src.templates.base import (
    W, H, ROOT, _wrap_text, _hex_to_rgb,
    draw_vector_icon, draw_tracked_text,
)

LOGO = ROOT / "assets" / "logo.png"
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


def render(
    headline: str,
    subtext: str,
    quote_text: str = "",
) -> Image.Image:
    """Render a thought-leadership quote card in executive agency design (1080 x 1350 RGB)."""
    sw, sh = W * SS, H * SS

    # 1. Base Gradient Canvas
    canvas = _vgrad(sw, sh, ["#030712", "#060B18", "#0B1528"]).convert("RGBA")

    # 2. Ambient Lighting Blooms
    cyan_glow = _glow_disc(_s(700), "#00E5FF", strength=0.24, power=2.0)
    canvas.alpha_composite(cyan_glow, (_s(W - 240), _s(-150)))

    blue_glow = _glow_disc(_s(800), "#3B82F6", strength=0.30, power=2.2)
    canvas.alpha_composite(blue_glow, (_s(-200), _s(450)))

    magenta_glow = _glow_disc(_s(500), "#E024C3", strength=0.18, power=2.0)
    canvas.alpha_composite(magenta_glow, (_s(W // 2 - 250), _s(H - 260)))

    # Frame Corner Brackets
    bracket_layer = Image.new("RGBA", (sw, sh), (0, 0, 0, 0))
    bdraw = ImageDraw.Draw(bracket_layer)
    b_col = _rgba("#00E5FF", 180)
    margin = _s(36)
    b_len = _s(30)
    b_w = max(1, _s(2.2))
    bdraw.line([(margin, margin + b_len), (margin, margin), (margin + b_len, margin)], fill=b_col, width=b_w)
    bdraw.line([(sw - margin - b_len, margin), (sw - margin, margin), (sw - margin, margin + b_len)], fill=b_col, width=b_w)
    bdraw.line([(margin, sh - margin - b_len), (margin, sh - margin), (margin + b_len, sh - margin)], fill=b_col, width=b_w)
    bdraw.line([(sw - margin - b_len, sh - margin), (sw - margin, sh - margin), (sw - margin, sh - margin - b_len)], fill=b_col, width=b_w)
    canvas.alpha_composite(bracket_layer)

    draw = ImageDraw.Draw(canvas)

    # Top Brand Accent Bar
    draw.rectangle([0, 0, sw, _s(8)], fill="#00E5FF")

    # -----------------------------------------------------------------------
    # Top Header: Category & ISO Status
    # -----------------------------------------------------------------------
    top_meta_font = _load_font_ss("Poppins-Bold.ttf", 16)
    draw_tracked_text(draw, _s(54), _s(66), "// TECH LEADERSHIP", top_meta_font, "#00E5FF", tracking=_s(2.2), anchor="lm")

    # Status Pill
    draw.rounded_rectangle((sw - _s(290), _s(46), sw - _s(54), _s(86)), radius=_s(14), fill=(0, 229, 255, 25), outline=_rgba("#00E5FF", 160), width=_s(1.6))
    draw.ellipse([sw - _s(270), _s(61), sw - _s(260), _s(71)], fill="#00E5FF")
    draw.text((sw - _s(250), _s(66)), "ISO 9001:2015 CERTIFIED", font=_load_font_ss("Poppins-Bold.ttf", 14), fill="#FFFFFF", anchor="lm")

    # Center floating Category Badge with Vector Diamond Stars
    badge_font = _load_font_ss("Poppins-Bold.ttf", 18)
    badge_text = "THOUGHT LEADERSHIP"
    bw = sum(draw.textlength(c, font=badge_font) for c in badge_text) + _s(2.4) * (len(badge_text) - 1)
    pill_w = bw + _s(84)
    bx1 = _s(W // 2) - pill_w // 2
    bx2 = _s(W // 2) + pill_w // 2
    by1 = _s(110)
    by2 = by1 + _s(42)

    draw.rounded_rectangle((bx1, by1, bx2, by2), radius=_s(21), fill=(6, 11, 24, 230), outline=_rgba("#00E5FF", 220), width=_s(1.8))
    draw_vector_icon(draw, bx1 + _s(24), by1 + _s(21), "sparkle", "#00E5FF", size=_s(12))
    draw_vector_icon(draw, bx2 - _s(24), by1 + _s(21), "sparkle", "#00E5FF", size=_s(12))
    draw_tracked_text(draw, _s(W // 2), by1 + _s(21), badge_text, badge_font, "#00E5FF", tracking=_s(2.4), anchor="mm")

    # -----------------------------------------------------------------------
    # Main Floating Quote Bento Card
    # -----------------------------------------------------------------------
    card_x1 = _s(54)
    card_x2 = _s(W - 54)
    card_y1 = _s(185)
    card_h = _s(800)
    card_y2 = card_y1 + card_h

    # Card Shadow
    sh_mask = Image.new("L", (sw, sh), 0)
    ImageDraw.Draw(sh_mask).rounded_rectangle(
        (card_x1, card_y1 + _s(12), card_x2, card_y2 + _s(18)),
        radius=_s(28), fill=140
    )
    sh_mask = sh_mask.filter(ImageFilter.GaussianBlur(_s(18)))
    sh_layer = Image.new("RGBA", (sw, sh), (0, 0, 0, 150))
    sh_layer.putalpha(sh_mask)
    canvas.alpha_composite(sh_layer)

    # Card Background: Solid Deep Navy
    card_layer = Image.new("RGBA", (sw, sh), (0, 0, 0, 0))
    cdraw = ImageDraw.Draw(card_layer)
    cdraw.rounded_rectangle((card_x1, card_y1, card_x2, card_y2), radius=_s(28), fill=(8, 16, 36, 245))
    cdraw.rounded_rectangle((card_x1, card_y1, card_x2, card_y2), radius=_s(28), outline=(0, 229, 255, 60), width=max(1, _s(1.8)))
    cdraw.line([(card_x1 + _s(40), card_y1), (card_x2 - _s(40), card_y1)], fill=_rgba("#00E5FF", 220), width=max(1, _s(3)))
    canvas.alpha_composite(card_layer)
    draw = ImageDraw.Draw(canvas)

    # Giant Stylized Opening Quotation Mark
    quote_mark_font = _load_font_ss("Poppins-Bold.ttf", 160)
    draw.text((card_x1 + _s(50), card_y1 + _s(30)), "\u201c", font=quote_mark_font, fill=(0, 229, 255, 55), anchor="lt")

    # Main Quote Text: Bold, Crisp White, Perfectly Wrapped
    quote_body = (quote_text or headline).strip().strip('"').strip("'")
    q_font = _load_font_ss("Poppins-Bold.ttf", 46)
    q_lines = _wrap_text(draw, f'"{quote_body}"', q_font, _s(W - 220))
    if len(q_lines) > 5:
        q_font = _load_font_ss("Poppins-Bold.ttf", 38)
        q_lines = _wrap_text(draw, f'"{quote_body}"', q_font, _s(W - 220))

    q_lh = int(q_font.size * 1.34)
    q_start_y = card_y1 + _s(140)
    for i, ln in enumerate(q_lines[:6]):
        draw.text((_s(W // 2), q_start_y + i * q_lh), ln, font=q_font, fill="#FFFFFF", anchor="mm")

    # Divider with Diamond Pip
    div_y = q_start_y + len(q_lines[:6]) * q_lh + _s(30)
    cx = _s(W // 2)
    div_len = _s(160)
    draw.line([(cx - div_len, div_y), (cx - _s(16), div_y)], fill=_rgba("#00E5FF", 200), width=_s(2.2))
    draw.line([(cx + _s(16), div_y), (cx + div_len, div_y)], fill=_rgba("#00E5FF", 200), width=_s(2.2))
    draw_vector_icon(draw, cx, div_y, "diamond", "#00E5FF", size=_s(14))

    # Attribution / Takeaway Subtext
    sub_clean = subtext.strip()
    if not sub_clean or len(sub_clean) < 10:
        sub_clean = "Engineering scalable products with transparent communication and relentless technical quality."
    sub_font = _load_font_ss("Poppins-Regular.ttf", 25)
    sub_lines = _wrap_text(draw, sub_clean, sub_font, _s(W - 220))
    sub_lh = int(sub_font.size * 1.38)
    sub_start_y = div_y + _s(34)
    for i, ln in enumerate(sub_lines[:3]):
        draw.text((_s(W // 2), sub_start_y + i * sub_lh), ln, font=sub_font, fill="#D8E5F8", anchor="mm")

    # -----------------------------------------------------------------------
    # Floating CTA Button with Vector Arrow
    # -----------------------------------------------------------------------
    cta_y = card_y2 + _s(30)
    cta_h = _s(68)
    cta_w = _s(660)
    cx1 = (sw - cta_w) // 2
    cx2 = cx1 + cta_w

    # Cyan Glowing Shadow
    cta_sh = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    ImageDraw.Draw(cta_sh).rounded_rectangle(
        (cx1 - _s(6), cta_y + _s(4), cx2 + _s(6), cta_y + cta_h + _s(10)),
        radius=_s(34), fill=(0, 229, 255, 120)
    )
    cta_sh = cta_sh.filter(ImageFilter.GaussianBlur(_s(14)))
    canvas.alpha_composite(cta_sh)
    draw = ImageDraw.Draw(canvas)

    # Button Fill
    btn_fill = Image.new("RGBA", (cta_w, cta_h), (0, 0, 0, 0))
    btn_grad = _vgrad(cta_w, cta_h, ["#00E5FF", "#3B82F6"]).convert("RGBA")
    btn_mask = Image.new("L", (cta_w, cta_h), 0)
    ImageDraw.Draw(btn_mask).rounded_rectangle((0, 0, cta_w, cta_h), radius=_s(34), fill=255)
    btn_fill.paste(btn_grad, (0, 0), btn_mask)
    canvas.alpha_composite(btn_fill, (cx1, cta_y))
    draw = ImageDraw.Draw(canvas)

    draw.rounded_rectangle((cx1, cta_y, cx2, cta_y + cta_h), radius=_s(34), outline=_rgba("#00E5FF", 160), width=max(1, _s(1.6)))
    cta_font = _load_font_ss("Poppins-SemiBold.ttf", 25)
    btn_text = "Save & Share With Your Team"
    tw = draw.textlength(btn_text, font=cta_font)
    tot_w = tw + _s(28)
    st_x = (sw - tot_w) // 2
    draw.text((st_x, cta_y + cta_h // 2), btn_text, font=cta_font, fill="#FFFFFF", anchor="lm")
    draw_vector_icon(draw, st_x + tw + _s(16), cta_y + cta_h // 2, "arrow", color="#FFFFFF", size=_s(16))

    # -----------------------------------------------------------------------
    # Brand Footer: Official Logo Badge & High-Contrast Tagline
    # -----------------------------------------------------------------------
    footer_y = cta_y + cta_h + _s(24)
    if LOGO.exists():
        logo = Image.open(LOGO).convert("RGBA")
        target_w = _s(240)
        target_h = int(logo.height * target_w / logo.width)
        logo = logo.resize((target_w, target_h), Image.LANCZOS)

        pad_x, pad_y = _s(22), _s(11)
        cw, ch = target_w + pad_x * 2, target_h + pad_y * 2
        card_x = (sw - cw) // 2
        card_y = footer_y

        draw.rounded_rectangle((card_x, card_y, card_x + cw, card_y + ch), radius=_s(15), fill="#060B18", outline=(0, 229, 255, 90), width=max(1, _s(1.5)))
        canvas.paste(logo, (card_x + pad_x, card_y + pad_y), logo)
        draw = ImageDraw.Draw(canvas)

    foot_font = _load_font_ss("Poppins-SemiBold.ttf", 18)
    foot_str = "INNOVATE. TRANSFORM. SCALE.   •   @ncodetechnologiesinc"
    draw_tracked_text(
        draw,
        _s(W // 2) + _s(1),
        _s(H - 24) + _s(1),
        foot_str,
        foot_font,
        "#000000",
        tracking=_s(2.4),
        anchor="mm",
    )
    draw_tracked_text(
        draw,
        _s(W // 2),
        _s(H - 24),
        foot_str,
        foot_font,
        "#FFFFFF",
        tracking=_s(2.4),
        anchor="mm",
    )

    return canvas.resize((W, H), Image.LANCZOS).convert("RGB")
