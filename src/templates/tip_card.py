"""Tip card template — Modern educational carousel & single card design system.

High-end graphic design principles:
- 2x Supersampled rendering for anti-aliased geometry and crisp typography.
- Contemporary tech light theme: subtle blue-white gradient with fine dot-matrix grid.
- Modern floating Bento card with soft multi-layer drop shadow.
- Pill counter and progress indicators with NCode Coral & Navy accents.
- High-contrast typography with generous line-height and breathing room.
- Polished logo badge and editorial footer.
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
        return ImageFont.truetype(str(ROOT / "assets" / "fonts" / "Poppins-Regular.ttf"), size)
    except Exception:
        return ImageFont.load_default()


def _vgrad(w: int, h: int, stops: Sequence[str]) -> Image.Image:
    w, h = max(1, w), max(1, h)
    g = Image.linear_gradient("L").resize((w, h), Image.BILINEAR)
    if len(stops) == 3:
        return ImageOps.colorize(g, _hex_to_rgb(stops[0]), _hex_to_rgb(stops[2]), mid=_hex_to_rgb(stops[1]))
    return ImageOps.colorize(g, _hex_to_rgb(stops[0]), _hex_to_rgb(stops[-1]))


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


def render(
    headline: str,
    subtext: str,
    tip_number: int = 0,
    slide_total: int = 0,
    is_first_slide: bool = False,
    is_last_slide: bool = False,
) -> Image.Image:
    """Render an educational tip card in contemporary light tech agency style."""
    sw, sh = W * SS, H * SS

    # 1. Base gradient: Soft Website Light Blue tint (#EAF2FF) -> Crisp White
    canvas = _vgrad(sw, sh, ["#EBF3FF", "#F4F8FF", "#FFFFFF"]).convert("RGBA")

    # 2. Tech dot matrix background
    grid = Image.new("RGBA", (sw, sh), (0, 0, 0, 0))
    gdraw = ImageDraw.Draw(grid)
    dot_color = (12, 25, 98, 12)  # subtle navy dots
    step = _s(48)
    dot_r = _s(1.5)
    for x in range(_s(40), sw - _s(40), step):
        for y in range(_s(40), sh - _s(40), step):
            gdraw.ellipse([x - dot_r, y - dot_r, x + dot_r, y + dot_r], fill=dot_color)

    # Ambient soft coral accent bloom top-right
    coral_blob = Image.new("RGBA", (_s(500), _s(500)), (0, 0, 0, 0))
    ImageDraw.Draw(coral_blob).ellipse([0, 0, _s(500), _s(500)], fill=(255, 91, 46, 28))
    coral_blob = coral_blob.filter(ImageFilter.GaussianBlur(_s(60)))
    canvas.alpha_composite(coral_blob, (_s(W - 250), _s(-120)))
    canvas.alpha_composite(grid)

    draw = ImageDraw.Draw(canvas)

    # 3. Top Accent Strip
    draw.rectangle([0, 0, sw, _s(8)], fill="#00E5FF")

    # 4. Header Bar: Tip Badge + Slide Counter + Brand Label
    # Left badge
    if tip_number > 0:
        badge_font = _load_font_ss("Poppins-Bold.ttf", 17)
        badge_text = f"TIP #{tip_number:02d}" if slide_total == 0 else f"PART {tip_number}/{slide_total}"
        draw.rounded_rectangle(
            (_s(54), _s(48), _s(185), _s(92)),
            radius=_s(12),
            fill="#060B18",
            outline="#00E5FF",
            width=_s(1.2),
        )
        draw.text((_s(119), _s(70)), badge_text, font=badge_font, fill="#00E5FF", anchor="mm")

    # Right slide indicator dots
    if slide_total > 1 and tip_number > 0:
        total_pills = min(slide_total, 7)
        for i in range(total_pills):
            px = sw - _s(60) - (total_pills - 1 - i) * _s(24)
            is_active = (i + 1 == tip_number)
            if is_active:
                draw.rounded_rectangle([px - _s(14), _s(64), px + _s(8), _s(76)], radius=_s(6), fill="#00E5FF")
            else:
                draw.ellipse([px - _s(5), _s(65), px + _s(5), _s(75)], fill=(12, 25, 98, 50))

    # Center brand label
    brand_font = _load_font_ss("Poppins-SemiBold.ttf", 19)
    _draw_tracked_text(draw, _s(W // 2), _s(68), "NCODE TECHNOLOGIES", brand_font, "#060B18", tracking_1x=2.4, anchor="mm")
    draw.rectangle([_s(W // 2 - 50), _s(86), _s(W // 2 + 50), _s(90)], fill="#00E5FF")

    # 5. Main Headline
    hl_font = _load_font_ss("Poppins-Bold.ttf", 46)
    lines = _wrap_text(draw, headline, hl_font, _s(W - 130))
    if len(lines) > 3:
        hl_font = _load_font_ss("Poppins-Bold.ttf", 38)
        lines = _wrap_text(draw, headline, hl_font, _s(W - 130))

    hl_lh = int(hl_font.size * 1.24)
    hl_y = _s(150)
    for i, ln in enumerate(lines[:3]):
        draw.text((_s(W // 2), hl_y + i * hl_lh), ln, font=hl_font, fill="#0C1962", anchor="mm")

    # 6. Hero Bento Card
    card_x1 = _s(54)
    card_x2 = _s(W - 54)
    card_y1 = hl_y + len(lines[:3]) * hl_lh + _s(34)
    card_h = _s(580 if is_last_slide or slide_total > 1 else 660)
    card_y2 = card_y1 + card_h

    # Card shadow
    sh_mask = Image.new("L", (sw, sh), 0)
    ImageDraw.Draw(sh_mask).rounded_rectangle(
        (card_x1, card_y1 + _s(10), card_x2, card_y2 + _s(16)),
        radius=_s(24), fill=110
    )
    sh_mask = sh_mask.filter(ImageFilter.GaussianBlur(_s(18)))
    sh_layer = Image.new("RGBA", (sw, sh), (12, 25, 98, 45))
    sh_layer.putalpha(sh_mask)
    canvas.alpha_composite(sh_layer)

    # Card body
    card_layer = Image.new("RGBA", (sw, sh), (0, 0, 0, 0))
    cdraw = ImageDraw.Draw(card_layer)
    cdraw.rounded_rectangle((card_x1, card_y1, card_x2, card_y2), radius=_s(24), fill=(255, 255, 255, 248))
    cdraw.rounded_rectangle((card_x1, card_y1, card_x2, card_y2), radius=_s(24), outline=(12, 25, 98, 28), width=max(1, _s(1.6)))
    # Top left cyan accent bar inside card
    cdraw.rounded_rectangle((card_x1 + _s(36), card_y1 + _s(36), card_x1 + _s(44), card_y1 + _s(96)), radius=_s(4), fill="#00E5FF")

    # Subtext / Body inside Bento Card
    body_font = _load_font_ss("Poppins-Regular.ttf", 30)
    body_lines = _wrap_text(cdraw, subtext, body_font, _s(W - 220))
    body_lh = int(body_font.size * 1.48)
    for i, ln in enumerate(body_lines[:7]):
        cdraw.text((card_x1 + _s(68), card_y1 + _s(52) + i * body_lh), ln, font=body_font, fill="#110A32", anchor="lm")

    # Swipe indicator on Slide 1 for multi-slide carousel engagement
    if is_first_slide or (tip_number == 1 and slide_total > 1):
        swipe_w = _s(170)
        swipe_h = _s(38)
        sx2 = card_x2 - _s(30)
        sx1 = sx2 - swipe_w
        sy2 = card_y2 - _s(24)
        sy1 = sy2 - swipe_h
        cdraw.rounded_rectangle((sx1, sy1, sx2, sy2), radius=_s(19), fill="#060B18", outline=_rgba("#00E5FF", 180), width=max(1, _s(1.4)))
        swipe_font = _load_font_ss("Poppins-Bold.ttf", 15)
        cdraw.text((sx1 + _s(22), sy1 + swipe_h // 2), "SWIPE", font=swipe_font, fill="#FFFFFF", anchor="lm")
        draw_vector_icon(cdraw, sx2 - _s(24), sy1 + swipe_h // 2, "arrow", color="#00E5FF", size=_s(13))

    canvas.alpha_composite(card_layer)
    draw = ImageDraw.Draw(canvas)

    # 7. Last Slide CTA or Interactive Action Button
    if is_last_slide:
        cta_y = card_y2 + _s(26)
        cta_h = _s(64)
        cta_w = _s(640)
        cx1 = (W * SS - cta_w) // 2
        cx2 = cx1 + cta_w

        # CTA shadow
        cta_sh = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
        ImageDraw.Draw(cta_sh).rounded_rectangle((cx1, cta_y + _s(4), cx2, cta_y + cta_h + _s(6)), radius=_s(30), fill=(0, 229, 255, 90))
        cta_sh = cta_sh.filter(ImageFilter.GaussianBlur(_s(12)))
        canvas.alpha_composite(cta_sh)

        cta_pill = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
        ImageDraw.Draw(cta_pill).rounded_rectangle((cx1, cta_y, cx2, cta_y + cta_h), radius=_s(30), fill="#060B18", outline="#00E5FF", width=max(1, _s(2)))
        canvas.alpha_composite(cta_pill)
        draw = ImageDraw.Draw(canvas)

        cta_font = _load_font_ss("Poppins-SemiBold.ttf", 22)
        btn_text = "Save & Share With Your Team"
        tw = draw.textlength(btn_text, font=cta_font)
        tot_w = tw + _s(28)
        st_x = (sw - tot_w) // 2
        draw.text((st_x, cta_y + cta_h // 2), btn_text, font=cta_font, fill="#FFFFFF", anchor="lm")
        draw_vector_icon(draw, st_x + tw + _s(16), cta_y + cta_h // 2, "arrow", color="#00E5FF", size=_s(16))

    # 8. Logo & Footer
    footer_y = _s(H - 120)
    if LOGO.exists():
        logo = Image.open(LOGO).convert("RGBA")
        target_w = _s(220)
        target_h = int(logo.height * target_w / logo.width)
        logo = logo.resize((target_w, target_h), Image.LANCZOS)

        pad_x, pad_y = _s(18), _s(10)
        cw, ch = target_w + pad_x * 2, target_h + pad_y * 2
        card_x = (W * SS - cw) // 2
        card_y = footer_y

        # White badge
        draw.rounded_rectangle((card_x, card_y, card_x + cw, card_y + ch), radius=_s(14), fill="#FFFFFF", outline=(12, 25, 98, 22), width=max(1, _s(1)))
        canvas.paste(logo, (card_x + pad_x, card_y + pad_y), logo)

    foot_font = _load_font_ss("Poppins-SemiBold.ttf", 16)
    draw_tracked_text(
        draw,
        _s(W // 2),
        _s(H - 26),
        "INNOVATE. TRANSFORM. SCALE.   •   @ncodetechnologiesinc",
        foot_font,
        "#0C1962",
        tracking=_s(2.2),
        anchor="mm",
    )

    final_img = canvas.resize((W, H), Image.LANCZOS).convert("RGB")
    return final_img
