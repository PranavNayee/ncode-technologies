"""Unified Multi-Format Pillow Rendering Engine for NCode Social Autopilot.

Renders 2x supersampled editorial assets with mathematical precision:
- Portrait 1080x1350 (4:5) for Instagram, LinkedIn, and Facebook
- Landscape Banner 1600x900 (16:9) for X (Twitter)
- Story 1080x1920 (9:16) for Instagram Stories (with poll / question sticker zone)
"""
from __future__ import annotations

import logging
import math
import os
import re
from pathlib import Path
from typing import Optional, Union

from PIL import Image, ImageDraw, ImageFont, ImageFilter

from src.calendar_loader import DayPlan
from src.creative_director import CreativeBrief, CreativeDirector

logger = logging.getLogger(__name__)

ROOT = Path(__file__).resolve().parent.parent

PALETTES = {
    "A": {
        "name": "Website Light",
        "bg_top": "#FFE8DE",
        "bg_bottom": "#FFFFFF",
        "card_bg": "#FFFFFF",
        "primary": "#0C1962",    # Deep Navy
        "accent": "#FF5B2E",     # Vibrant Orange
        "support": "#4A5568",    # Slate
        "border": "#E2E8F0",
        "logo_variant": "light",
    },
    "B": {
        "name": "Obsidian Tech",
        "bg_top": "#0A0F1F",
        "bg_bottom": "#050811",
        "card_bg": "#0E152B",
        "primary": "#FFFFFF",
        "accent": "#00E5FF",     # Electric Cyan
        "support": "#94A3B8",    # Cool Slate
        "border": "#1E293B",
        "logo_variant": "dark",
    }
}


def _hex_to_rgb(hex_code: str) -> tuple[int, int, int]:
    hex_code = hex_code.lstrip("#")
    return tuple(int(hex_code[i:i+2], 16) for i in (0, 2, 4))


def _get_font(name: str, size: int) -> ImageFont.FreeTypeFont:
    font_paths = [
        ROOT / "assets" / "fonts" / f"{name}.ttf",
        ROOT / "assets" / "fonts" / f"{name}.otf",
        ROOT / "assets" / "fonts" / f"Poppins-Bold.ttf",
        Path(f"/System/Library/Fonts/Supplemental/{name}.ttf"),
        Path(f"/System/Library/Fonts/{name}.ttc"),
    ]
    for p in font_paths:
        if p.exists():
            try:
                return ImageFont.truetype(str(p), size)
            except Exception:
                pass
    return ImageFont.load_default()


def _draw_gradient_background(img: Image.Image, rgb_top: tuple[int, int, int], rgb_bottom: tuple[int, int, int]):
    w, h = img.size
    draw = ImageDraw.Draw(img)
    for y in range(h):
        t = y / float(h)
        r = int(rgb_top[0] * (1 - t) + rgb_bottom[0] * t)
        g = int(rgb_top[1] * (1 - t) + rgb_bottom[1] * t)
        b = int(rgb_top[2] * (1 - t) + rgb_bottom[2] * t)
        draw.line([(0, y), (w, y)], fill=(r, g, b, 255))


def render_portrait(brief: CreativeBrief, output_path: Optional[Path] = None) -> Image.Image:
    """Render 1080x1350 (4:5) Portrait Card with 2x supersampling."""
    W, H = 1080, 1350
    SCALE = 2
    sw, sh = W * SCALE, H * SCALE

    def _s(val: float) -> int:
        return int(round(val * SCALE))

    pal = PALETTES.get(brief.palette, PALETTES["A"])
    rgb_top = _hex_to_rgb(pal["bg_top"])
    rgb_bottom = _hex_to_rgb(pal["bg_bottom"])
    c_primary = pal["primary"]
    c_accent = pal["accent"]

    img = Image.new("RGBA", (sw, sh), rgb_bottom)
    _draw_gradient_background(img, rgb_top, rgb_bottom)

    # Ambient depth orbs
    orb_layer = Image.new("RGBA", (sw, sh), (0, 0, 0, 0))
    odraw = ImageDraw.Draw(orb_layer)
    if brief.palette == "A":
        odraw.ellipse([_s(-100), _s(-100), _s(500), _s(500)], fill=(255, 232, 222, 120))
        odraw.ellipse([sw - _s(400), sh - _s(500), sw + _s(200), sh + _s(100)], fill=(255, 232, 222, 90))
    else:
        odraw.ellipse([_s(-100), _s(-100), _s(600), _s(600)], fill=(14, 21, 43, 180))
        odraw.ellipse([sw - _s(500), sh - _s(600), sw + _s(200), sh + _s(100)], fill=(0, 229, 255, 25))
    orb_layer = orb_layer.filter(ImageFilter.GaussianBlur(radius=_s(40)))
    img.alpha_composite(orb_layer)
    draw = ImageDraw.Draw(img)

    margin_x = _s(72)
    top_y = _s(72)

    # 1. Logo Top-Left (real logo)
    logo_file = "NCode-logo-dark.png" if brief.palette == "B" else "NCode-logo.png"
    logo_p = ROOT / "assets" / logo_file
    if logo_p.exists():
        try:
            with Image.open(logo_p) as l_im:
                lh = _s(46)
                lw = int(l_im.width * (lh / l_im.height))
                l_resized = l_im.convert("RGBA").resize((lw, lh), Image.Resampling.LANCZOS)
                img.alpha_composite(l_resized, (margin_x, top_y))
        except Exception:
            pass

    # 2. Category Pill Top-Right
    f_kicker = _get_font("Poppins-Bold", _s(13))
    kicker_txt = f"● {brief.kicker.upper()}"
    bbox_k = f_kicker.getbbox(kicker_txt)
    kw = bbox_k[2] - bbox_k[0] + _s(24)
    kh = _s(28)
    kx = sw - margin_x - kw
    ky = top_y + _s(8)

    pill_bg = (255, 91, 46, 28) if brief.palette == "A" else (0, 229, 255, 35)
    pill_border = (255, 91, 46, 60) if brief.palette == "A" else (0, 229, 255, 70)
    pill_im = Image.new("RGBA", (kw, kh), (0, 0, 0, 0))
    pdraw = ImageDraw.Draw(pill_im)
    pdraw.rounded_rectangle([0, 0, kw, kh], radius=_s(14), fill=pill_bg, outline=pill_border, width=_s(1))
    pdraw.text((_s(12), _s(6)), kicker_txt, font=f_kicker, fill=c_accent)
    img.alpha_composite(pill_im, (kx, ky))

    # 3. Hook Line
    f_hook = _get_font("Poppins-Medium", _s(16))
    hook_y = top_y + _s(100)
    draw.text((margin_x, hook_y), f"● {brief.hook_text}", font=f_hook, fill=c_primary)

    # 4. Headline with accent highlight
    f_headline = _get_font("Poppins-Bold", _s(52))
    h_y = hook_y + _s(44)
    
    # Split headline into 2 lines if needed
    h_words = brief.headline.split()
    if len(h_words) > 4:
        line1 = " ".join(h_words[:len(h_words)//2])
        line2_words = h_words[len(h_words)//2:]
    else:
        line1 = brief.headline
        line2_words = []

    draw.text((margin_x, h_y), line1, font=f_headline, fill=c_primary)
    
    h_y2 = h_y + _s(68)
    if line2_words:
        cur_x = margin_x
        for w in line2_words:
            is_accent = (brief.highlight_word.lower() in w.lower())
            w_fill = c_accent if is_accent else c_primary
            draw.text((cur_x, h_y2), w + " ", font=f_headline, fill=w_fill)
            bbox = f_headline.getbbox(w + " ")
            cur_x += (bbox[2] - bbox[0])
    else:
        h_y2 = h_y

    # Accent underline
    bar_y = h_y2 + _s(74)
    draw.rounded_rectangle([margin_x, bar_y, margin_x + _s(88), bar_y + _s(6)], radius=_s(3), fill=c_accent)

    # 5. Elevated Storytelling Card
    card_x1 = margin_x
    card_x2 = sw - margin_x
    card_w = card_x2 - card_x1
    card_y1 = bar_y + _s(36)
    card_h = _s(530)
    card_y2 = card_y1 + card_h

    # Card shadow
    shadow_pad = _s(24)
    shadow_img = Image.new("RGBA", (card_w + shadow_pad * 2, card_h + shadow_pad * 2), (0, 0, 0, 0))
    sdraw = ImageDraw.Draw(shadow_img)
    sdraw.rounded_rectangle(
        [shadow_pad, shadow_pad + _s(8), shadow_pad + card_w, shadow_pad + card_h + _s(8)],
        radius=_s(24),
        fill=(12, 24, 98, 28) if brief.palette == "A" else (0, 0, 0, 140)
    )
    shadow_img = shadow_img.filter(ImageFilter.GaussianBlur(radius=_s(14)))
    img.alpha_composite(shadow_img, (card_x1 - shadow_pad, card_y1 - shadow_pad))

    card_bg_rgb = _hex_to_rgb(pal["card_bg"])
    draw.rounded_rectangle(
        [card_x1, card_y1, card_x2, card_y2],
        radius=_s(24),
        fill=(*card_bg_rgb, 255),
        outline=(255, 255, 255, 220) if brief.palette == "A" else (30, 45, 80, 200),
        width=_s(1)
    )

    # Render layout inside card
    _render_card_content(draw, brief, card_x1, card_y1, card_x2, card_y2, _s, c_primary, c_accent, pal)

    # 6. Supporting Line
    f_supp = _get_font("Poppins-Regular", _s(18))
    supp_y = card_y2 + _s(36)
    draw.text((margin_x, supp_y), brief.supporting_line, font=f_supp, fill=pal["support"])

    # 7. Action Bar
    f_btn = _get_font("Poppins-SemiBold", _s(15))
    btn_y = sh - top_y - _s(52)
    btn_w = _s(250)
    btn_h = _s(48)
    draw.rounded_rectangle([margin_x, btn_y, margin_x + btn_w, btn_y + btn_h], radius=_s(24), fill=c_primary)
    draw.text((margin_x + _s(26), btn_y + _s(12)), brief.cta, font=f_btn, fill="#FFFFFF")
    # Arrow
    arr_x = margin_x + btn_w - _s(36)
    arr_y = btn_y + _s(24)
    draw.line([(arr_x - _s(12), arr_y), (arr_x, arr_y)], fill="#FFFFFF", width=_s(2))
    draw.polygon([(arr_x, arr_y - _s(4)), (arr_x + _s(6), arr_y), (arr_x, arr_y + _s(4))], fill="#FFFFFF")

    f_handle = _get_font("Poppins-Medium", _s(14))
    draw.text((sw - margin_x - _s(210), btn_y + _s(14)), "@ncodetechnologiesinc", font=f_handle, fill=pal["support"])

    final_img = img.resize((W, H), Image.Resampling.LANCZOS)
    if output_path:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        final_img.convert("RGB").save(str(output_path), "JPEG", quality=98)
    return final_img


def render_banner(brief: CreativeBrief, output_path: Optional[Path] = None) -> Image.Image:
    """Render 1600x900 (16:9) Landscape Banner for X with 2x supersampling."""
    W, H = 1600, 900
    SCALE = 2
    sw, sh = W * SCALE, H * SCALE

    def _s(val: float) -> int:
        return int(round(val * SCALE))

    pal = PALETTES.get(brief.palette, PALETTES["A"])
    rgb_top = _hex_to_rgb(pal["bg_top"])
    rgb_bottom = _hex_to_rgb(pal["bg_bottom"])
    c_primary = pal["primary"]
    c_accent = pal["accent"]

    img = Image.new("RGBA", (sw, sh), rgb_bottom)
    _draw_gradient_background(img, rgb_top, rgb_bottom)

    margin_x = _s(84)
    top_y = _s(64)

    # Logo Top-Left
    logo_file = "NCode-logo-dark.png" if brief.palette == "B" else "NCode-logo.png"
    logo_p = ROOT / "assets" / logo_file
    if logo_p.exists():
        try:
            with Image.open(logo_p) as l_im:
                lh = _s(50)
                lw = int(l_im.width * (lh / l_im.height))
                l_resized = l_im.convert("RGBA").resize((lw, lh), Image.Resampling.LANCZOS)
                img.alpha_composite(l_resized, (margin_x, top_y))
        except Exception:
            pass

    # Kicker Pill
    f_kicker = _get_font("Poppins-Bold", _s(14))
    kicker_txt = f"● {brief.kicker.upper()}"
    bbox_k = f_kicker.getbbox(kicker_txt)
    kw = bbox_k[2] - bbox_k[0] + _s(28)
    kh = _s(32)
    kx = sw - margin_x - kw
    ky = top_y + _s(8)

    pill_bg = (255, 91, 46, 28) if brief.palette == "A" else (0, 229, 255, 35)
    pill_border = (255, 91, 46, 60) if brief.palette == "A" else (0, 229, 255, 70)
    pill_im = Image.new("RGBA", (kw, kh), (0, 0, 0, 0))
    pdraw = ImageDraw.Draw(pill_im)
    pdraw.rounded_rectangle([0, 0, kw, kh], radius=_s(16), fill=pill_bg, outline=pill_border, width=_s(1))
    pdraw.text((_s(14), _s(7)), kicker_txt, font=f_kicker, fill=c_accent)
    img.alpha_composite(pill_im, (kx, ky))

    draw = ImageDraw.Draw(img)

    # Split Canvas: Left Text (55%), Right Hero Card (45%)
    # Hook
    f_hook = _get_font("Poppins-Medium", _s(17))
    hook_y = top_y + _s(120)
    draw.text((margin_x, hook_y), f"● {brief.hook_text}", font=f_hook, fill=c_primary)

    # Headline
    f_headline = _get_font("Poppins-Bold", _s(54))
    h_y = hook_y + _s(46)
    draw.text((margin_x, h_y), brief.headline, font=f_headline, fill=c_primary)

    bar_y = h_y + _s(76)
    draw.rounded_rectangle([margin_x, bar_y, margin_x + _s(92), bar_y + _s(6)], radius=_s(3), fill=c_accent)

    # Supporting
    f_supp = _get_font("Poppins-Regular", _s(19))
    supp_y = bar_y + _s(34)
    draw.text((margin_x, supp_y), brief.supporting_line, font=f_supp, fill=pal["support"])

    # Bottom Button
    f_btn = _get_font("Poppins-SemiBold", _s(15))
    btn_y = sh - top_y - _s(56)
    btn_w = _s(260)
    btn_h = _s(50)
    draw.rounded_rectangle([margin_x, btn_y, margin_x + btn_w, btn_y + btn_h], radius=_s(25), fill=c_primary)
    draw.text((margin_x + _s(26), btn_y + _s(13)), brief.cta, font=f_btn, fill="#FFFFFF")

    # Right Hero Card
    card_x1 = sw - margin_x - _s(560)
    card_x2 = sw - margin_x
    card_y1 = top_y + _s(110)
    card_y2 = sh - top_y - _s(56)
    card_w = card_x2 - card_x1
    card_h = card_y2 - card_y1

    shadow_pad = _s(20)
    shadow_img = Image.new("RGBA", (card_w + shadow_pad * 2, card_h + shadow_pad * 2), (0, 0, 0, 0))
    sdraw = ImageDraw.Draw(shadow_img)
    sdraw.rounded_rectangle([shadow_pad, shadow_pad + _s(8), shadow_pad + card_w, shadow_pad + card_h + _s(8)], radius=_s(24), fill=(12, 24, 98, 25))
    shadow_img = shadow_img.filter(ImageFilter.GaussianBlur(radius=_s(14)))
    img.alpha_composite(shadow_img, (card_x1 - shadow_pad, card_y1 - shadow_pad))

    card_bg_rgb = _hex_to_rgb(pal["card_bg"])
    draw.rounded_rectangle([card_x1, card_y1, card_x2, card_y2], radius=_s(24), fill=(*card_bg_rgb, 255), outline=(255, 255, 255, 220), width=_s(1))

    _render_card_content(draw, brief, card_x1, card_y1, card_x2, card_y2, _s, c_primary, c_accent, pal)

    final_img = img.resize((W, H), Image.Resampling.LANCZOS)
    if output_path:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        final_img.convert("RGB").save(str(output_path), "JPEG", quality=98)
    return final_img


def render_story(brief: CreativeBrief, output_path: Optional[Path] = None) -> Image.Image:
    """Render 1080x1920 (9:16) Instagram Story with safe UI zones and poll space."""
    W, H = 1080, 1920
    SCALE = 2
    sw, sh = W * SCALE, H * SCALE

    def _s(val: float) -> int:
        return int(round(val * SCALE))

    pal = PALETTES.get(brief.palette, PALETTES["A"])
    rgb_top = _hex_to_rgb(pal["bg_top"])
    rgb_bottom = _hex_to_rgb(pal["bg_bottom"])
    c_primary = pal["primary"]
    c_accent = pal["accent"]

    img = Image.new("RGBA", (sw, sh), rgb_bottom)
    _draw_gradient_background(img, rgb_top, rgb_bottom)

    draw = ImageDraw.Draw(img)
    margin_x = _s(80)
    # Story safe area: avoid top 180px and bottom 240px for Instagram native UI
    top_y = _s(240)

    # Logo Centered Top
    logo_file = "NCode-logo-dark.png" if brief.palette == "B" else "NCode-logo.png"
    logo_p = ROOT / "assets" / logo_file
    if logo_p.exists():
        try:
            with Image.open(logo_p) as l_im:
                lh = _s(54)
                lw = int(l_im.width * (lh / l_im.height))
                l_resized = l_im.convert("RGBA").resize((lw, lh), Image.Resampling.LANCZOS)
                img.alpha_composite(l_resized, ((sw - lw) // 2, top_y))
        except Exception:
            pass

    # Kicker
    f_kicker = _get_font("Poppins-Bold", _s(15))
    draw.text((margin_x, top_y + _s(110)), f"● {brief.kicker.upper()}", font=f_kicker, fill=c_accent)

    # Headline
    f_h = _get_font("Poppins-Bold", _s(56))
    draw.text((margin_x, top_y + _s(160)), brief.headline, font=f_h, fill=c_primary)

    # Central Visual Card
    card_x1 = margin_x
    card_x2 = sw - margin_x
    card_y1 = top_y + _s(340)
    card_h = _s(620)
    card_y2 = card_y1 + card_h

    card_bg_rgb = _hex_to_rgb(pal["card_bg"])
    draw.rounded_rectangle([card_x1, card_y1, card_x2, card_y2], radius=_s(28), fill=(*card_bg_rgb, 255), outline=(255, 255, 255, 220), width=_s(2))
    _render_card_content(draw, brief, card_x1, card_y1, card_x2, card_y2, _s, c_primary, c_accent, pal)

    # Interactive Sticker Placeholder Zone (for Instagram Poll / Question sticker)
    sticker_y = card_y2 + _s(60)
    sticker_h = _s(180)
    draw.rounded_rectangle([margin_x, sticker_y, sw - margin_x, sticker_y + sticker_h], radius=_s(24), outline=c_accent, width=_s(2))
    f_poll = _get_font("Poppins-Medium", _s(18))
    draw.text((margin_x + _s(40), sticker_y + _s(40)), "TAP TO VOTE IN TODAY'S POLL 👆", font=f_poll, fill=c_accent)
    draw.text((margin_x + _s(40), sticker_y + _s(90)), brief.hook_text[:50] + "...", font=_get_font("Poppins-Regular", _s(15)), fill=pal["support"])

    final_img = img.resize((W, H), Image.Resampling.LANCZOS)
    if output_path:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        final_img.convert("RGB").save(str(output_path), "JPEG", quality=98)
    return final_img


def _render_card_content(draw, brief: CreativeBrief, x1, y1, x2, y2, _s, c_primary, c_accent, pal):
    """Render layout-specific vector graphics inside the card."""
    w = x2 - x1
    h = y2 - y1
    cx = x1 + w // 2
    cy = y1 + h // 2

    layout = brief.layout

    if layout in ("loop_diagram", "staircase_minimal"):
        # Flywheel Loop / Milestones
        cx1 = x1 + w // 4
        cx2 = x2 - w // 4
        cy_node = cy - _s(10)
        node_r = _s(34)

        # Vector arcs
        draw.arc([cx1 - _s(30), cy_node - _s(120), cx2 + _s(30), cy_node + _s(80)], start=185, end=355, fill=c_primary, width=_s(4))
        draw.polygon([(cx2 - _s(10), cy_node - _s(120)), (cx2 + _s(14), cy_node - _s(110)), (cx2 - _s(6), cy_node - _s(96))], fill=c_primary)
        draw.arc([cx1 - _s(20), cy_node - _s(70), cx2 + _s(20), cy_node + _s(130)], start=5, end=175, fill=c_accent, width=_s(3))

        # Node 1
        draw.ellipse([cx1 - node_r, cy_node - node_r, cx1 + node_r, cy_node + node_r], fill=c_primary)
        draw.text((cx1 - _s(6), cy_node - _s(12)), "1", font=_get_font("Poppins-Bold", _s(18)), fill="#FFFFFF")
        draw.text((cx1 - _s(20), cy_node + node_r + _s(12)), "START", font=_get_font("Poppins-Bold", _s(13)), fill=c_primary)

        # Node 2
        node2_r = _s(42)
        draw.ellipse([cx2 - node2_r - _s(6), cy_node - node2_r - _s(6), cx2 + node2_r + _s(6), cy_node + node2_r + _s(6)], outline=c_accent, width=_s(3))
        draw.ellipse([cx2 - node2_r, cy_node - node2_r, cx2 + node2_r, cy_node + node2_r], fill=c_primary)
        draw.text((cx2 - _s(7), cy_node - _s(13)), "2", font=_get_font("Poppins-Bold", _s(18)), fill="#FFFFFF")
        draw.text((cx2 - _s(34), cy_node + node2_r + _s(12)), "COMPOUND", font=_get_font("Poppins-Bold", _s(13)), fill=c_accent)

    elif layout == "stopwatch":
        # Minimalist Latency Dial
        r = _s(110)
        draw.ellipse([cx - r, cy - r, cx + r, cy + r], outline=c_primary, width=_s(4))
        # Orange accent sweep
        draw.arc([cx - r, cy - r, cx + r, cy + r], start=270, end=45, fill=c_accent, width=_s(8))
        draw.text((cx - _s(54), cy - _s(24)), "< 3.0s", font=_get_font("Poppins-Bold", _s(32)), fill=c_accent)
        draw.text((cx - _s(58), cy + _s(26)), "LOAD TIME", font=_get_font("Poppins-Bold", _s(14)), fill=c_primary)

    elif layout == "festival_greeting":
        # Warm Diyas & Festive Flourish
        d_r = _s(40)
        for offset in (-_s(140), 0, _s(140)):
            dx = cx + offset
            dy = cy + _s(20)
            # Diya base (clay half circle)
            draw.chord([dx - d_r, dy - _s(10), dx + d_r, dy + _s(40)], start=0, end=180, fill=c_accent)
            # Flame apex
            draw.polygon([(dx, dy - _s(36)), (dx - _s(12), dy - _s(6)), (dx + _s(12), dy - _s(6))], fill="#FFB020")
        draw.text((cx - _s(110), cy + _s(90)), "JOY · PROSPERITY · LIGHT", font=_get_font("Poppins-Bold", _s(14)), fill=c_primary)

    elif layout in ("checklist_card", "product_wireframe_callouts"):
        # Structured 3-row checklist
        items = [
            ("01", "Architecture before features"),
            ("02", "Seamless user onboarding"),
            ("03", "Proactive post-launch support"),
        ]
        row_y = y1 + _s(70)
        for num, text in items:
            draw.rounded_rectangle([x1 + _s(40), row_y, x2 - _s(40), row_y + _s(80)], radius=_s(14), fill=(255, 232, 222, 50) if pal["name"] == "Website Light" else (14, 21, 43, 200), outline=c_accent, width=_s(1))
            draw.text((x1 + _s(65), row_y + _s(24)), num, font=_get_font("Poppins-Bold", _s(16)), fill=c_accent)
            draw.text((x1 + _s(130), row_y + _s(24)), text, font=_get_font("Poppins-SemiBold", _s(15)), fill=c_primary)
            row_y += _s(110)

    else:
        # Default: Editorial Quote & Manifesto
        items = [
            "01 Say what you do.",
            "02 Say who it's for.",
            "03 Say it simply.",
        ]
        row_y = y1 + _s(80)
        for text in items:
            draw.text((x1 + _s(60), row_y), text, font=_get_font("Poppins-SemiBold", _s(20)), fill=c_primary)
            row_y += _s(70)


def render_day_package(plan: DayPlan, output_dir: Optional[Path] = None) -> dict[str, Path]:
    """Generate all required platform visual assets for a DayPlan."""
    cd = CreativeDirector()
    brief = cd.create_brief(plan)

    if output_dir is None:
        output_dir = ROOT / "outputs" / plan.date.isoformat()
    output_dir.mkdir(parents=True, exist_ok=True)

    results: dict[str, Path] = {}

    # Portrait 1080x1350 (Always generated for feed posts)
    p_path = output_dir / "portrait_1080x1350.jpg"
    render_portrait(brief, p_path)
    results["portrait"] = p_path

    # Banner 1600x900 (Generated for X in-stream card)
    b_path = output_dir / "banner_1600x900.jpg"
    render_banner(brief, b_path)
    results["banner"] = b_path

    # Story 1080x1920 (Generated on full-post days for Instagram)
    if "instagram" in plan.platforms:
        s_path = output_dir / "story_1080x1920.jpg"
        render_story(brief, s_path)
        results["story"] = s_path

    return results
