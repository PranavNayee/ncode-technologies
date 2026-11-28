"""AI Hero Card Template — Hybrid AI Art + Programmatic Branding.

Blends state-of-the-art AI-generated 3D artwork with NCode Technologies'
high-contrast typography, frosted glass framing, HUD telemetry, and CTA badges.
"""
from __future__ import annotations

from pathlib import Path
from typing import Sequence, Tuple, Optional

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
    ai_image: Optional[Image.Image] = None,
    category_label: str = "INNOVATION & AI",
) -> Image.Image:
    """Render a hybrid AI-generated visual card (1080 x 1350 RGB)."""
    sw, sh = W * SS, H * SS

    # 1. Base Gradient Canvas (Obsidian Space)
    canvas = _vgrad(sw, sh, ["#030712", "#060B18", "#0B1528"]).convert("RGBA")

    # 2. Ambient Cyber Lighting
    cyan_glow = _glow_disc(_s(750), "#00E5FF", strength=0.25, power=2.0)
    canvas.alpha_composite(cyan_glow, (_s(W - 240), _s(-160)))

    magenta_glow = _glow_disc(_s(800), "#E024C3", strength=0.20, power=2.2)
    canvas.alpha_composite(magenta_glow, (_s(-240), _s(480)))

    blue_glow = _glow_disc(_s(650), "#3B82F6", strength=0.20, power=2.0)
    canvas.alpha_composite(blue_glow, (_s(W // 2 - 325), _s(H - 260)))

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

    # Top Brand Bar
    draw.rectangle([0, 0, sw, _s(8)], fill="#00E5FF")

    # -----------------------------------------------------------------------
    # Top Bar: Telemetry & Status Badges
    # -----------------------------------------------------------------------
    top_meta_font = _load_font_ss("Poppins-Bold.ttf", 16)
    draw_tracked_text(draw, _s(54), _s(66), "// SYS.AI_INTELLIGENCE", top_meta_font, "#00E5FF", tracking=_s(2.2), anchor="lm")

    # Status Pill: AUTONOMOUS AI
    draw.rounded_rectangle((sw - _s(250), _s(46), sw - _s(54), _s(86)), radius=_s(14), fill=(0, 229, 255, 30), outline=_rgba("#00E5FF", 200), width=_s(1.6))
    draw.ellipse([sw - _s(232), _s(61), sw - _s(222), _s(71)], fill="#00E5FF")
    draw.text((sw - _s(212), _s(66)), "ACTIVE AGENT 🟢", font=_load_font_ss("Poppins-Bold.ttf", 13), fill="#FFFFFF", anchor="lm")

    # Center Category Pill
    badge_font = _load_font_ss("Poppins-Bold.ttf", 17)
    badge_text = category_label.upper()
    bw = sum(draw.textlength(c, font=badge_font) for c in badge_text) + _s(2.4) * (len(badge_text) - 1)
    pill_w = bw + _s(84)
    bx1 = _s(W // 2) - pill_w // 2
    bx2 = _s(W // 2) + pill_w // 2
    by1 = _s(104)
    by2 = by1 + _s(40)

    draw.rounded_rectangle((bx1, by1, bx2, by2), radius=_s(20), fill=(6, 11, 24, 230), outline=_rgba("#00E5FF", 200), width=_s(1.6))
    draw_vector_icon(draw, bx1 + _s(24), by1 + _s(20), "sparkle", "#00E5FF", size=_s(12))
    draw_vector_icon(draw, bx2 - _s(24), by1 + _s(20), "sparkle", "#00E5FF", size=_s(12))
    draw_tracked_text(draw, _s(W // 2), by1 + _s(20), badge_text, badge_font, "#00E5FF", tracking=_s(2.4), anchor="mm")

    # -----------------------------------------------------------------------
    # Headline Section with Contrast Assurance Scrim
    # -----------------------------------------------------------------------
    hl_font = _load_font_ss("Poppins-Bold.ttf", 46)
    lines = _wrap_text(draw, headline, hl_font, _s(W - 130))
    if len(lines) > 3:
        hl_font = _load_font_ss("Poppins-Bold.ttf", 38)
        lines = _wrap_text(draw, headline, hl_font, _s(W - 130))

    hl_lh = int(hl_font.size * 1.24)
    hl_y = _s(165)

    # Subtext Hook
    sub_y = hl_y + len(lines[:3]) * hl_lh + _s(16)
    sub_font = _load_font_ss("Poppins-Regular.ttf", 24)
    sub_lines = _wrap_text(draw, subtext, sub_font, _s(W - 180))
    sub_lh = int(sub_font.size * 1.34)
    text_bottom = sub_y + len(sub_lines[:2]) * sub_lh

    # Compute contrast in text region: sample canvas pixels
    text_crop = canvas.crop((_s(54), hl_y - _s(20), sw - _s(54), text_bottom + _s(20))).convert("L")
    crop_data = list(text_crop.get_flattened_data()) if hasattr(text_crop, "get_flattened_data") else list(text_crop.getdata())
    avg_luma = sum(crop_data) / max(1, len(crop_data)) / 255.0
    contrast_ratio = 1.05 / (avg_luma + 0.05)
    if contrast_ratio < 4.5:
        # Soft dark gradient scrim behind text
        scrim = Image.new("RGBA", (sw, sh), (0, 0, 0, 0))
        scrim_draw = ImageDraw.Draw(scrim)
        scrim_draw.rounded_rectangle(
            [_s(40), hl_y - _s(30), sw - _s(40), text_bottom + _s(30)],
            radius=_s(24),
            fill=(6, 11, 24, 190)
        )
        scrim = scrim.filter(ImageFilter.GaussianBlur(_s(16)))
        canvas.alpha_composite(scrim)
        draw = ImageDraw.Draw(canvas)

    for i, ln in enumerate(lines[:3]):
        draw.text((_s(W // 2), hl_y + i * hl_lh), ln, font=hl_font, fill="#FFFFFF", anchor="mm")

    for i, ln in enumerate(sub_lines[:2]):
        draw.text((_s(W // 2), sub_y + i * sub_lh), ln, font=sub_font, fill="#D8E5F8", anchor="mm")

    # -----------------------------------------------------------------------
    # Central AI Artwork Showcase Bento Box
    # -----------------------------------------------------------------------
    bento_x1 = _s(54)
    bento_x2 = _s(W - 54)
    bento_y1 = sub_y + len(sub_lines[:2]) * sub_lh + _s(24)
    bento_h = _s(550)
    bento_y2 = bento_y1 + bento_h
    bw_box = bento_x2 - bento_x1
    bh_box = bento_h

    # Bento Shadow
    sh_mask = Image.new("L", (sw, sh), 0)
    ImageDraw.Draw(sh_mask).rounded_rectangle((bento_x1, bento_y1 + _s(10), bento_x2, bento_y2 + _s(16)), radius=_s(26), fill=150)
    sh_mask = sh_mask.filter(ImageFilter.GaussianBlur(_s(18)))
    sh_layer = Image.new("RGBA", (sw, sh), (0, 0, 0, 160))
    sh_layer.putalpha(sh_mask)
    canvas.alpha_composite(sh_layer)

    if ai_image is not None:
        # Scale and crop AI image to fill bento box
        ai_rgb = ai_image.convert("RGB")
        img_aspect = ai_rgb.width / ai_rgb.height
        box_aspect = bw_box / bh_box
        if img_aspect > box_aspect:
            # wider than box
            new_h = bh_box
            new_w = int(new_h * img_aspect)
        else:
            new_w = bw_box
            new_h = int(new_w / img_aspect)

        ai_resized = ai_rgb.resize((new_w, new_h), Image.LANCZOS)
        crop_x = (new_w - bw_box) // 2
        crop_y = (new_h - bh_box) // 2
        ai_cropped = ai_resized.crop((crop_x, crop_y, crop_x + bw_box, crop_y + bh_box))

        # Create rounded mask for image
        img_mask = Image.new("L", (bw_box, bh_box), 0)
        ImageDraw.Draw(img_mask).rounded_rectangle((0, 0, bw_box, bh_box), radius=_s(26), fill=255)

        # Subtle dark gradient overlay on AI image bottom for depth
        vignette = Image.linear_gradient("L").resize((bw_box, bh_box)).point(lambda v: int(v * 0.45))
        dark_shade = Image.new("RGB", (bw_box, bh_box), (6, 11, 24))
        ai_cropped = Image.composite(dark_shade, ai_cropped, vignette)

        # Paste AI artwork inside bento box
        canvas.paste(ai_cropped, (bento_x1, bento_y1), img_mask)
    else:
        # Fallback dark glass bento background if no AI image
        bento_layer = Image.new("RGBA", (sw, sh), (0, 0, 0, 0))
        bdraw = ImageDraw.Draw(bento_layer)
        bdraw.rounded_rectangle((bento_x1, bento_y1, bento_x2, bento_y2), radius=_s(26), fill=(8, 16, 36, 240))
        canvas.alpha_composite(bento_layer)

    # Glass specular rim highlight & border outline
    rim_layer = Image.new("RGBA", (sw, sh), (0, 0, 0, 0))
    rdraw = ImageDraw.Draw(rim_layer)
    rdraw.rounded_rectangle((bento_x1, bento_y1, bento_x2, bento_y2), radius=_s(26), outline=_rgba("#00E5FF", 160), width=max(1, _s(2)))
    # Top edge 1px specular line
    rdraw.line([(bento_x1 + _s(35), bento_y1), (bento_x2 - _s(35), bento_y1)], fill=(255, 255, 255, 180), width=max(1, _s(2.4)))
    # Bottom HUD chip inside bento box
    chip_w = _s(380)
    chip_h = _s(38)
    cx1 = (sw - chip_w) // 2
    cy1 = bento_y2 - _s(56)
    rdraw.rounded_rectangle((cx1, cy1, cx1 + chip_w, cy1 + chip_h), radius=_s(19), fill=(6, 11, 24, 230), outline=_rgba("#00E5FF", 180), width=_s(1.4))
    draw_tracked_text(rdraw, _s(W // 2), cy1 + chip_h // 2, "⚡ AI-GENERATED ARCHITECTURE", _load_font_ss("Poppins-Bold.ttf", 14), "#00E5FF", tracking=_s(2.0), anchor="mm")
    canvas.alpha_composite(rim_layer)

    draw = ImageDraw.Draw(canvas)

    # -----------------------------------------------------------------------
    # Floating CTA Button: "Partner With NCode Technologies"
    # -----------------------------------------------------------------------
    cta_y = bento_y2 + _s(26)
    cta_h = _s(66)
    cta_w = _s(680)
    cx1 = (sw - cta_w) // 2
    cx2 = cx1 + cta_w

    # Cyan Glowing Shadow
    cta_sh = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    ImageDraw.Draw(cta_sh).rounded_rectangle((cx1 - _s(6), cta_y + _s(4), cx2 + _s(6), cta_y + cta_h + _s(10)), radius=_s(33), fill=(0, 229, 255, 120))
    cta_sh = cta_sh.filter(ImageFilter.GaussianBlur(_s(14)))
    canvas.alpha_composite(cta_sh)

    # Button Gradient Fill
    btn_fill = Image.new("RGBA", (cta_w, cta_h), (0, 0, 0, 0))
    btn_grad = _vgrad(cta_w, cta_h, ["#00E5FF", "#3B82F6"]).convert("RGBA")
    btn_mask = Image.new("L", (cta_w, cta_h), 0)
    ImageDraw.Draw(btn_mask).rounded_rectangle((0, 0, cta_w, cta_h), radius=_s(33), fill=255)
    btn_fill.paste(btn_grad, (0, 0), btn_mask)
    canvas.alpha_composite(btn_fill, (cx1, cta_y))
    draw = ImageDraw.Draw(canvas)

    cta_font = _load_font_ss("Poppins-SemiBold.ttf", 24)
    btn_text = "Partner With NCode Technologies"
    tw = draw.textlength(btn_text, font=cta_font)
    tot_w = tw + _s(28)
    st_x = (sw - tot_w) // 2
    draw.text((st_x, cta_y + cta_h // 2), btn_text, font=cta_font, fill="#FFFFFF", anchor="lm")
    draw_vector_icon(draw, st_x + tw + _s(16), cta_y + cta_h // 2, "arrow", color="#FFFFFF", size=_s(17))

    # -----------------------------------------------------------------------
    # Brand Footer: Official Logo Badge & Tracked Slogan
    # -----------------------------------------------------------------------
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
