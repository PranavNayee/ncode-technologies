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
        odraw.ellipse([_s(-100), _s(-100), _s(650), _s(650)], fill=(255, 230, 218, 140))
        odraw.ellipse([sw - _s(500), sh - _s(600), sw + _s(250), sh + _s(150)], fill=(255, 230, 218, 110))
    else:
        odraw.ellipse([_s(-100), _s(-100), _s(600), _s(600)], fill=(14, 21, 43, 180))
        odraw.ellipse([sw - _s(500), sh - _s(600), sw + _s(200), sh + _s(100)], fill=(0, 229, 255, 25))
    orb_layer = orb_layer.filter(ImageFilter.GaussianBlur(radius=_s(45)))
    img.alpha_composite(orb_layer)

    # Subtle tech dot matrix in header zone
    dot_layer = Image.new("RGBA", (sw, sh), (0, 0, 0, 0))
    ddraw = ImageDraw.Draw(dot_layer)
    spacing = _s(32)
    dot_fill = (12, 25, 98, 22) if brief.palette == "A" else (255, 255, 255, 20)
    for x in range(_s(80), sw - _s(80), spacing):
        for y in range(_s(80), _s(380), spacing):
            ddraw.ellipse([x, y, x + _s(2), y + _s(2)], fill=dot_fill)
    img.alpha_composite(dot_layer)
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
    f_kicker = _get_font("Poppins-Bold", _s(12))
    kicker_txt = f"✦ {brief.kicker.upper()} STRATEGY"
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

    # 3. Hook Line (Verbatim Hook from Sheet)
    f_hook = _get_font("Poppins-SemiBold", _s(16))
    hook_y = top_y + _s(96)
    draw.text((margin_x, hook_y), f"● {brief.hook_text}", font=f_hook, fill=c_accent)

    # 4. Headline with accent highlight
    f_headline = _get_font("Poppins-Bold", _s(50))
    h_y = hook_y + _s(42)
    
    # Split headline into 2 lines: smart split at highlight word or balanced break
    hl_lower = brief.highlight_word.lower()
    h_words = brief.headline.split()
    if hl_lower and any(hl_lower in w.lower() for w in h_words) and len(h_words) > 3:
        idx = next(i for i, w in enumerate(h_words) if hl_lower in w.lower())
        if idx > 0:
            line1 = " ".join(h_words[:idx])
            line2_words = h_words[idx:]
        else:
            line1 = " ".join(h_words[:len(h_words)//2])
            line2_words = h_words[len(h_words)//2:]
    elif len(h_words) > 4:
        line1 = " ".join(h_words[:len(h_words)//2])
        line2_words = h_words[len(h_words)//2:]
    else:
        line1 = brief.headline
        line2_words = []

    draw.text((margin_x, h_y), line1, font=f_headline, fill=c_primary)
    
    h_y2 = h_y + _s(66)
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
    bar_y = h_y2 + _s(70)
    draw.rounded_rectangle([margin_x, bar_y, margin_x + _s(96), bar_y + _s(6)], radius=_s(3), fill=c_accent)

    # 5. Elevated Storytelling Card (Spacious 570px height)
    card_x1 = margin_x
    card_x2 = sw - margin_x
    card_w = card_x2 - card_x1
    card_y1 = bar_y + _s(32)
    card_h = _s(570)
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

    # 6. Executive 3-Pillar Proof Strip (Fills the previous void with high-trust engineering metrics)
    pillar_y1 = card_y2 + _s(26)
    pillar_h = _s(86)
    pillar_y2 = pillar_y1 + pillar_h
    p_gap = _s(16)
    p_w = (card_w - (p_gap * 2)) // 3

    pillars_data = [
        ("⚡ SUB-3S CHECKOUT", "Zero mobile drop-off friction", "#10B981"),
        ("📦 LIVE ORDER SYNC", "Real-time transparent fulfillment", "#FF5B2E"),
        ("🤝 INSTANT SUPPORT", "Human problem resolution", "#0C1962"),
    ]

    for p_idx, (p_title, p_desc, p_color) in enumerate(pillars_data):
        px1 = card_x1 + p_idx * (p_w + p_gap)
        px2 = px1 + p_w
        p_bg = (248, 250, 254, 255) if brief.palette == "A" else (14, 21, 43, 220)
        p_border = (226, 232, 244, 255) if brief.palette == "A" else (30, 45, 80, 200)
        draw.rounded_rectangle([px1, pillar_y1, px2, pillar_y2], radius=_s(14), fill=p_bg, outline=p_border, width=_s(1))
        
        # Pill indicator
        draw.ellipse([px1 + _s(16), pillar_y1 + _s(18), px1 + _s(24), pillar_y1 + _s(26)], fill=p_color)
        draw.text((px1 + _s(32), pillar_y1 + _s(15)), p_title, font=_get_font("Poppins-Bold", _s(11)), fill=c_primary)
        draw.text((px1 + _s(16), pillar_y1 + _s(46)), p_desc, font=_get_font("Poppins-Regular", _s(10)), fill=pal["support"])

    # 7. Supporting Line
    f_supp = _get_font("Poppins-Medium", _s(16))
    supp_y = pillar_y2 + _s(22)
    draw.text((margin_x, supp_y), f"💡 {brief.supporting_line}", font=f_supp, fill=pal["support"])

    # 8. Action Bar & Brand Credentials
    f_btn = _get_font("Poppins-SemiBold", _s(15))
    btn_y = sh - top_y - _s(50)
    btn_w = _s(250)
    btn_h = _s(48)
    draw.rounded_rectangle([margin_x, btn_y, margin_x + btn_w, btn_y + btn_h], radius=_s(24), fill=c_primary)
    draw.text((margin_x + _s(26), btn_y + _s(12)), brief.cta, font=f_btn, fill="#FFFFFF")
    # Arrow
    arr_x = margin_x + btn_w - _s(36)
    arr_y = btn_y + _s(24)
    draw.line([(arr_x - _s(12), arr_y), (arr_x, arr_y)], fill="#FFFFFF", width=_s(2))
    draw.polygon([(arr_x, arr_y - _s(4)), (arr_x + _s(6), arr_y), (arr_x, arr_y + _s(4))], fill="#FFFFFF")

    f_handle = _get_font("Poppins-SemiBold", _s(13))
    f_subhandle = _get_font("Poppins-Regular", _s(11))
    auth_x = sw - margin_x - _s(280)
    draw.text((auth_x, btn_y + _s(6)), "Ashish Shah · Managing Director", font=f_handle, fill=c_primary)
    draw.text((auth_x, btn_y + _s(26)), "NCode Technologies, Inc. · ISO 9001:2015", font=f_subhandle, fill=pal["support"])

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

    # Ambient depth orbs
    orb_layer = Image.new("RGBA", (sw, sh), (0, 0, 0, 0))
    odraw = ImageDraw.Draw(orb_layer)
    if brief.palette == "A":
        odraw.ellipse([_s(-100), _s(-100), _s(600), _s(600)], fill=(255, 230, 218, 130))
        odraw.ellipse([sw - _s(500), sh - _s(500), sw + _s(200), sh + _s(100)], fill=(255, 230, 218, 100))
    else:
        odraw.ellipse([_s(-100), _s(-100), _s(600), _s(600)], fill=(14, 21, 43, 180))
        odraw.ellipse([sw - _s(500), sh - _s(500), sw + _s(200), sh + _s(100)], fill=(0, 229, 255, 25))
    orb_layer = orb_layer.filter(ImageFilter.GaussianBlur(radius=_s(40)))
    img.alpha_composite(orb_layer)

    # Tech dot matrix in upper corner
    dot_layer = Image.new("RGBA", (sw, sh), (0, 0, 0, 0))
    ddraw = ImageDraw.Draw(dot_layer)
    spacing = _s(32)
    dot_fill = (12, 25, 98, 20) if brief.palette == "A" else (255, 255, 255, 18)
    for x in range(_s(80), _s(800), spacing):
        for y in range(_s(80), _s(320), spacing):
            ddraw.ellipse([x, y, x + _s(2), y + _s(2)], fill=dot_fill)
    img.alpha_composite(dot_layer)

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

    # Headline with Accent Highlight
    f_headline = _get_font("Poppins-Bold", _s(52))
    h_y = hook_y + _s(46)
    
    hl_lower = brief.highlight_word.lower()
    h_words = brief.headline.split()
    if hl_lower and any(hl_lower in w.lower() for w in h_words) and len(h_words) > 3:
        idx = next(i for i, w in enumerate(h_words) if hl_lower in w.lower())
        if idx > 0:
            line1 = " ".join(h_words[:idx])
            line2_words = h_words[idx:]
        else:
            line1 = " ".join(h_words[:len(h_words)//2])
            line2_words = h_words[len(h_words)//2:]
    elif len(h_words) > 4:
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

    bar_y = h_y2 + _s(74)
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

    # Ambient depth orbs
    orb_layer = Image.new("RGBA", (sw, sh), (0, 0, 0, 0))
    odraw = ImageDraw.Draw(orb_layer)
    odraw.ellipse([_s(-100), _s(-100), _s(700), _s(700)], fill=(255, 230, 218, 140))
    odraw.ellipse([sw - _s(600), sh - _s(800), sw + _s(200), sh + _s(100)], fill=(255, 230, 218, 110))
    orb_layer = orb_layer.filter(ImageFilter.GaussianBlur(radius=_s(50)))
    img.alpha_composite(orb_layer)

    draw = ImageDraw.Draw(img)
    margin_x = _s(76)
    # Story safe area: avoid top 180px and bottom 240px for Instagram native UI
    top_y = _s(200)

    # 1. Logo Centered Top
    logo_file = "NCode-logo-dark.png" if brief.palette == "B" else "NCode-logo.png"
    logo_p = ROOT / "assets" / logo_file
    if logo_p.exists():
        try:
            with Image.open(logo_p) as l_im:
                lh = _s(52)
                lw = int(l_im.width * (lh / l_im.height))
                l_resized = l_im.convert("RGBA").resize((lw, lh), Image.Resampling.LANCZOS)
                img.alpha_composite(l_resized, ((sw - lw) // 2, top_y))
        except Exception:
            pass

    # 2. Category Kicker Pill
    f_kicker = _get_font("Poppins-Bold", _s(13))
    kicker_txt = f"✦ {brief.kicker.upper()} STRATEGY"
    bbox_k = f_kicker.getbbox(kicker_txt)
    kw = bbox_k[2] - bbox_k[0] + _s(28)
    kh = _s(30)
    kx = (sw - kw) // 2
    ky = top_y + _s(80)

    draw.rounded_rectangle([kx, ky, kx + kw, ky + kh], radius=_s(15), fill=(255, 91, 46, 25), outline=c_accent, width=_s(1))
    draw.text((kx + _s(14), ky + _s(6)), kicker_txt, font=f_kicker, fill=c_accent)

    # 3. Hook & Headline
    f_hook = _get_font("Poppins-SemiBold", _s(18))
    hook_y = ky + _s(56)
    draw.text((margin_x, hook_y), f"● {brief.hook_text}", font=f_hook, fill=c_accent)

    f_h = _get_font("Poppins-Bold", _s(50))
    draw.text((margin_x, hook_y + _s(40)), brief.headline, font=f_h, fill=c_primary)

    # 4. Vertical Architecture Flow
    v_card_y = hook_y + _s(130)
    card_w = sw - 2 * margin_x
    v_box_h = _s(160)

    # Box 1: Order #1
    b1_y1 = v_card_y
    b1_y2 = b1_y1 + v_box_h
    draw.rounded_rectangle([margin_x, b1_y1, margin_x + card_w, b1_y2], radius=_s(20), fill=(245, 247, 252, 255), outline=(220, 226, 238, 255), width=_s(1))
    draw.rounded_rectangle([margin_x + _s(20), b1_y1 + _s(16), margin_x + _s(190), b1_y1 + _s(40)], radius=_s(11), fill=(12, 25, 98, 20))
    draw.text((margin_x + _s(28), b1_y1 + _s(20)), "ORDER #1: THE SALE", font=_get_font("Poppins-Bold", _s(11)), fill=c_primary)
    draw.text((margin_x + _s(20), b1_y1 + _s(54)), "The Acquisition Transaction", font=_get_font("Poppins-Bold", _s(16)), fill=c_primary)
    draw.text((margin_x + _s(20), b1_y1 + _s(80)), "CAC: $45-$80  |  Discounted Margin  |  68% Churn Risk", font=_get_font("Poppins-Medium", _s(12)), fill=(100, 116, 139))
    draw.text((margin_x + _s(20), b1_y1 + _s(110)), "⚠️ Discounts buy transactions, not enduring loyalty.", font=_get_font("Poppins-SemiBold", _s(12)), fill="#DC2626")

    # Downward Retention Bridge
    bridge_y = b1_y2 + _s(16)
    bridge_h = _s(80)
    draw.rounded_rectangle([margin_x + _s(40), bridge_y, margin_x + card_w - _s(40), bridge_y + bridge_h], radius=_s(16), fill=(12, 25, 98, 255))
    draw.text((margin_x + _s(60), bridge_y + _s(16)), "THE RETENTION BRIDGE ➔ ➔", font=_get_font("Poppins-Bold", _s(11)), fill=c_accent)
    draw.text((margin_x + _s(60), bridge_y + _s(42)), "⚡ Sub-3s Checkout  ·  📦 Live Tracking  ·  🤝 Instant Support", font=_get_font("Poppins-Medium", _s(11)), fill="#FFFFFF")

    # Box 2: Order #2+
    b2_y1 = bridge_y + bridge_h + _s(16)
    b2_y2 = b2_y1 + v_box_h
    draw.rounded_rectangle([margin_x, b2_y1, margin_x + card_w, b2_y2], radius=_s(20), fill=(255, 248, 244, 255), outline=c_accent, width=_s(2))
    draw.rounded_rectangle([margin_x + _s(20), b2_y1 + _s(16), margin_x + _s(210), b2_y1 + _s(40)], radius=_s(11), fill=(255, 91, 46, 30))
    draw.text((margin_x + _s(28), b2_y1 + _s(20)), "ORDER #2+: THE CUSTOMER", font=_get_font("Poppins-Bold", _s(11)), fill=c_accent)
    draw.text((margin_x + _s(20), b2_y1 + _s(54)), "The Compounding Flywheel", font=_get_font("Poppins-Bold", _s(16)), fill=c_accent)
    draw.text((margin_x + _s(20), b2_y1 + _s(80)), "CAC: $0.00 Direct  |  100% Margin  |  Compounding LTV", font=_get_font("Poppins-Medium", _s(12)), fill=(100, 116, 139))
    draw.text((margin_x + _s(20), b2_y1 + _s(110)), "★ 3.8× Lifetime Value earned through user trust.", font=_get_font("Poppins-Bold", _s(12)), fill="#059669")

    # 5. Interactive Sticker Placeholder Zone (for Instagram Poll)
    sticker_y = b2_y2 + _s(34)
    sticker_h = _s(210)
    draw.rounded_rectangle([margin_x, sticker_y, sw - margin_x, sticker_y + sticker_h], radius=_s(24), fill=(255, 255, 255, 200), outline=c_accent, width=_s(2))
    
    draw.text((margin_x + _s(30), sticker_y + _s(24)), "📊 FOUNDER POLL (TAP TO VOTE IN STORY)", font=_get_font("Poppins-Bold", _s(13)), fill=c_accent)
    draw.text((margin_x + _s(30), sticker_y + _s(56)), "Where does your online store lose the most customers?", font=_get_font("Poppins-SemiBold", _s(15)), fill=c_primary)
    
    # Poll Options visual pills
    opt_w = (card_w - _s(70)) // 2
    draw.rounded_rectangle([margin_x + _s(30), sticker_y + _s(104), margin_x + _s(30) + opt_w, sticker_y + _s(164)], radius=_s(14), fill=(12, 25, 98, 12), outline=(12, 25, 98, 40), width=_s(1))
    draw.text((margin_x + _s(46), sticker_y + _s(124)), "[A] Checkout Friction", font=_get_font("Poppins-Bold", _s(12)), fill=c_primary)
    
    draw.rounded_rectangle([margin_x + _s(40) + opt_w, sticker_y + _s(104), margin_x + card_w - _s(30), sticker_y + _s(164)], radius=_s(14), fill=(255, 91, 46, 18), outline=c_accent, width=_s(1))
    draw.text((margin_x + _s(56) + opt_w, sticker_y + _s(124)), "[B] Post-Purchase Silence", font=_get_font("Poppins-Bold", _s(12)), fill=c_accent)

    # 6. Bottom Key Rule Banner & Brand Footer
    rule_y = sticker_y + sticker_h + _s(30)
    draw.rounded_rectangle([margin_x, rule_y, sw - margin_x, rule_y + _s(64)], radius=_s(16), fill=(12, 25, 98, 14), outline=(12, 25, 98, 30), width=_s(1))
    draw.text((margin_x + _s(24), rule_y + _s(20)), "💡 Discounts buy one order. Flawless technology earns the next.", font=_get_font("Poppins-SemiBold", _s(12)), fill=c_primary)

    foot_y = sh - _s(220)
    draw.text((margin_x, foot_y), "Ashish Shah · Managing Director  |  NCode Technologies, Inc.", font=_get_font("Poppins-SemiBold", _s(13)), fill=c_primary)
    draw.text((margin_x, foot_y + _s(24)), "ncodetechnologies.com  ·  ISO 9001:2015", font=_get_font("Poppins-Regular", _s(11)), fill=pal["support"])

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
        # Rich Retention Flywheel / Compounding Architecture Card
        if w >= _s(650):
            # Wide Format (Portrait Card)
            # 1. Header Bar
            f_bar = _get_font("Poppins-Bold", _s(12))
            f_stat = _get_font("Poppins-Bold", _s(12))
            
            draw.ellipse([x1 + _s(24), y1 + _s(22), x1 + _s(36), y1 + _s(34)], fill="#10B981") # emerald pulse
            draw.text((x1 + _s(44), y1 + _s(20)), "RETENTION FLYWHEEL ARCHITECTURE", font=f_bar, fill=c_primary)
            
            badge_text = "LTV COMPOUND: 3.8×"
            bbox_b = f_stat.getbbox(badge_text)
            bw = bbox_b[2] - bbox_b[0] + _s(20)
            bh = _s(26)
            bx = x2 - _s(24) - bw
            by = y1 + _s(16)
            draw.rounded_rectangle([bx, by, bx + bw, by + bh], radius=_s(13), fill=(255, 91, 46, 25), outline=c_accent, width=_s(1))
            draw.text((bx + _s(10), by + _s(5)), badge_text, font=f_stat, fill=c_accent)
            
            div_y = y1 + _s(54)
            draw.line([(x1 + _s(20), div_y), (x2 - _s(20), div_y)], fill=(12, 25, 98, 20), width=_s(1))
            
            # 2. Box 1: Order #1 (Acquisition) - Perfectly Balanced 290px width
            box_w = _s(290)
            box_h = _s(270)
            box1_x1 = x1 + _s(28)
            box1_y1 = div_y + _s(26)
            box1_x2 = box1_x1 + box_w
            box1_y2 = box1_y1 + box_h
            
            draw.rounded_rectangle([box1_x1, box1_y1, box1_x2, box1_y2], radius=_s(18), fill=(245, 247, 252, 255), outline=(220, 226, 238, 255), width=_s(1))
            draw.rounded_rectangle([box1_x1 + _s(16), box1_y1 + _s(16), box1_x1 + _s(168), box1_y1 + _s(38)], radius=_s(11), fill=(12, 25, 98, 20))
            draw.text((box1_x1 + _s(24), box1_y1 + _s(20)), "ORDER #1: THE SALE", font=_get_font("Poppins-Bold", _s(11)), fill=c_primary)
            
            draw.text((box1_x1 + _s(16), box1_y1 + _s(50)), "The First Order", font=_get_font("Poppins-Bold", _s(16)), fill=c_primary)
            draw.text((box1_x1 + _s(16), box1_y1 + _s(74)), "Discount-driven transaction", font=_get_font("Poppins-Regular", _s(11)), fill=(100, 116, 139))
            
            m_items_1 = [
                ("Acquisition Margin", "Low / Discounted"),
                ("Ad Spend (CAC)", "High ($45 - $80)"),
                ("Future Loyalty", "Fragile Single Buy"),
            ]
            my = box1_y1 + _s(104)
            for k, v in m_items_1:
                draw.text((box1_x1 + _s(16), my), k, font=_get_font("Poppins-Medium", _s(10)), fill=(100, 116, 139))
                draw.text((box1_x1 + _s(16), my + _s(16)), v, font=_get_font("Poppins-SemiBold", _s(12)), fill=c_primary)
                my += _s(38)
                
            # Status badge bottom of Box 1
            draw.rounded_rectangle([box1_x1 + _s(16), box1_y2 - _s(36), box1_x2 - _s(16), box1_y2 - _s(14)], radius=_s(11), fill=(239, 68, 68, 20))
            draw.text((box1_x1 + _s(24), box1_y2 - _s(32)), "⚠️ 68% Cart Churn Drop-Off", font=_get_font("Poppins-Bold", _s(10)), fill="#DC2626")

            # 3. Box 2: Order #2 (The Customer) - Perfectly Balanced 290px width
            box2_x2 = x2 - _s(28)
            box2_x1 = box2_x2 - box_w
            box2_y1 = box1_y1
            box2_y2 = box1_y2
            
            draw.rounded_rectangle([box2_x1, box2_y1, box2_x2, box2_y2], radius=_s(18), fill=(255, 248, 244, 255), outline=c_accent, width=_s(2))
            draw.rounded_rectangle([box2_x1 + _s(16), box2_y1 + _s(16), box2_x1 + _s(186), box2_y1 + _s(38)], radius=_s(11), fill=(255, 91, 46, 30))
            draw.text((box2_x1 + _s(24), box2_y1 + _s(20)), "ORDER #2+: THE CUSTOMER", font=_get_font("Poppins-Bold", _s(11)), fill=c_accent)
            
            draw.text((box2_x1 + _s(16), box2_y1 + _s(50)), "The Repeat Buyer", font=_get_font("Poppins-Bold", _s(16)), fill=c_accent)
            draw.text((box2_x1 + _s(16), box2_y1 + _s(74)), "Earned by trust, UX & speed", font=_get_font("Poppins-Regular", _s(11)), fill=(100, 116, 139))
            
            m_items_2 = [
                ("Repeat Margin", "100% Full Price"),
                ("Ad Spend (CAC)", "$0.00 Direct Return"),
                ("Future Loyalty", "Compounding Advocate"),
            ]
            my2 = box2_y1 + _s(104)
            for k, v in m_items_2:
                draw.text((box2_x1 + _s(16), my2), k, font=_get_font("Poppins-Medium", _s(10)), fill=(100, 116, 139))
                draw.text((box2_x1 + _s(16), my2 + _s(16)), v, font=_get_font("Poppins-Bold", _s(12)), fill=c_accent if "0.00" in v or "100%" in v else c_primary)
                my2 += _s(38)

            # Status badge bottom of Box 2
            draw.rounded_rectangle([box2_x1 + _s(16), box2_y2 - _s(36), box2_x2 - _s(16), box2_y2 - _s(14)], radius=_s(11), fill=(16, 185, 129, 25))
            draw.text((box2_x1 + _s(24), box2_y2 - _s(32)), "★ 3.8× Lifetime Value Asset", font=_get_font("Poppins-Bold", _s(10)), fill="#059669")
                
            # 4. Center Connector: The Retention Bridge & Flywheel Loop
            mid_x1 = box1_x2 + _s(12)
            mid_x2 = box2_x1 - _s(12)
            mid_cx = (mid_x1 + mid_x2) // 2
            bridge_cy = box1_y1 + box_h // 2 - _s(16)
            
            # Bridge Line & Arrow
            draw.line([(mid_x1, bridge_cy - _s(34)), (mid_x2, bridge_cy - _s(34))], fill=c_primary, width=_s(3))
            draw.polygon([(mid_x2, bridge_cy - _s(40)), (mid_x2 + _s(12), bridge_cy - _s(34)), (mid_x2, bridge_cy - _s(28))], fill=c_primary)
            
            pill_txt = "THE RETENTION GAP"
            f_pt = _get_font("Poppins-Bold", _s(10))
            bbox_p = f_pt.getbbox(pill_txt)
            pw = bbox_p[2] - bbox_p[0] + _s(18)
            ph = _s(22)
            draw.rounded_rectangle([mid_cx - pw//2, bridge_cy - _s(45), mid_cx + pw//2, bridge_cy - _s(23)], radius=_s(11), fill=(12, 25, 98), outline=(255, 255, 255), width=_s(1))
            draw.text((mid_cx - pw//2 + _s(9), bridge_cy - _s(41)), pill_txt, font=f_pt, fill="#FFFFFF")
            
            pills = [
                "⚡ Sub-3s Checkout",
                "📦 Live Order Sync",
                "🤝 Instant Support",
            ]
            py = bridge_cy - _s(8)
            for p in pills:
                draw.text((mid_cx - _s(68), py), p, font=_get_font("Poppins-SemiBold", _s(11)), fill=c_primary)
                py += _s(22)
                
            loop_box = [mid_x1 + _s(10), bridge_cy + _s(38), mid_x2 - _s(10), bridge_cy + _s(92)]
            draw.arc(loop_box, start=10, end=170, fill=c_accent, width=_s(2))
            draw.polygon([(mid_x1 + _s(20), bridge_cy + _s(65)), (mid_x1 + _s(10), bridge_cy + _s(70)), (mid_x1 + _s(22), bridge_cy + _s(75))], fill=c_accent)
            draw.text((mid_cx - _s(54), bridge_cy + _s(74)), "🔁 $0 CAC Repeat Loop", font=_get_font("Poppins-Bold", _s(10)), fill=c_accent)

            # 5. Bottom Card Callout Banner
            bot_y1 = box1_y2 + _s(20)
            bot_y2 = y2 - _s(18)
            draw.rounded_rectangle([x1 + _s(28), bot_y1, x2 - _s(28), bot_y2], radius=_s(14), fill=(12, 25, 98, 14), outline=(12, 25, 98, 30), width=_s(1))
            callout_txt = "Discounts buy the first transaction. Frictionless technology earns the repeat customer."
            draw.text((x1 + _s(44), bot_y1 + _s(13)), "💡 ARCHITECTURAL RULE:", font=_get_font("Poppins-Bold", _s(11)), fill=c_accent)
            draw.text((x1 + _s(204), bot_y1 + _s(13)), callout_txt, font=_get_font("Poppins-SemiBold", _s(11)), fill=c_primary)
        else:
            # Compact Vertical Format (Banner Right Card)
            draw.ellipse([x1 + _s(20), y1 + _s(20), x1 + _s(28), y1 + _s(28)], fill="#10B981")
            draw.text((x1 + _s(34), y1 + _s(17)), "RETENTION ARCHITECTURE", font=_get_font("Poppins-Bold", _s(10)), fill=c_primary)
            draw.text((x2 - _s(130), y1 + _s(17)), "LTV 3.8×", font=_get_font("Poppins-Bold", _s(10)), fill=c_accent)
            
            b1_y1 = y1 + _s(44)
            b1_y2 = b1_y1 + _s(96)
            draw.rounded_rectangle([x1 + _s(20), b1_y1, x2 - _s(20), b1_y2], radius=_s(12), fill=(245, 247, 252, 255), outline=(220, 226, 238, 255), width=_s(1))
            draw.text((x1 + _s(32), b1_y1 + _s(12)), "ORDER #1: THE SALE", font=_get_font("Poppins-Bold", _s(12)), fill=c_primary)
            draw.text((x1 + _s(32), b1_y1 + _s(34)), "Heavy discounts · High acquisition spend", font=_get_font("Poppins-Regular", _s(10)), fill=(100, 116, 139))
            draw.text((x1 + _s(32), b1_y1 + _s(56)), "CAC: $45-$80 | Margin: Discounted", font=_get_font("Poppins-SemiBold", _s(11)), fill=c_primary)
            
            draw.line([(cx, b1_y2 + _s(8)), (cx, b1_y2 + _s(46))], fill=c_primary, width=_s(2))
            draw.polygon([(cx - _s(5), b1_y2 + _s(46)), (cx + _s(5), b1_y2 + _s(46)), (cx, b1_y2 + _s(54))], fill=c_primary)
            draw.text((cx + _s(14), b1_y2 + _s(20)), "⚡ Sub-3s Checkout & Support", font=_get_font("Poppins-Medium", _s(10)), fill=c_accent)
            
            b2_y1 = b1_y2 + _s(58)
            b2_y2 = b2_y1 + _s(96)
            draw.rounded_rectangle([x1 + _s(20), b2_y1, x2 - _s(20), b2_y2], radius=_s(12), fill=(255, 248, 244, 255), outline=c_accent, width=_s(2))
            draw.text((x1 + _s(32), b2_y1 + _s(12)), "ORDER #2+: THE CUSTOMER", font=_get_font("Poppins-Bold", _s(12)), fill=c_accent)
            draw.text((x1 + _s(32), b2_y1 + _s(34)), "Full margin repeat buyer · Direct return", font=_get_font("Poppins-Regular", _s(10)), fill=(100, 116, 139))
            draw.text((x1 + _s(32), b2_y1 + _s(56)), "CAC: $0.00 | Repeat Margin: 100%", font=_get_font("Poppins-Bold", _s(11)), fill=c_accent)
            
            loop_y = b2_y2 + _s(14)
            draw.text((x1 + _s(24), loop_y), "🔁 Compounding LTV Flywheel", font=_get_font("Poppins-Bold", _s(10)), fill=c_primary)
            draw.text((x1 + _s(24), loop_y + _s(18)), "Earned by UX, speed & reliability.", font=_get_font("Poppins-Medium", _s(9)), fill=(100, 116, 139))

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
