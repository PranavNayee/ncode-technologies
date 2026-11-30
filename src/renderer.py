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

from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageOps

from src.calendar_loader import DayPlan
from src.creative_director import CreativeBrief, CreativeDirector
from src.templates.base import _wrap_text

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
        "cyan": "#00A3C4",       # Cyan Accent
        "support": "#4A5568",    # Slate
        "border": "#E2E8F0",
        "logo_variant": "light",
    },
    "B": {
        "name": "Obsidian Tech",
        "bg_top": "#070C18",     # Deep Obsidian Navy
        "bg_bottom": "#0E152B",  # Cyber Navy
        "card_bg": "#0A0F1E",    # Elevated Card Obsidian
        "primary": "#FFFFFF",    # Crisp White
        "accent": "#FF5B2E",     # Vibrant Orange (Signature Brand)
        "cyan": "#00E5FF",       # Electric Cyan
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
        ROOT / "assets" / "fonts" / "Poppins-Bold.ttf",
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


def _get_ai_visual(brief: CreativeBrief, aspect_ratio: str = "4:5") -> Optional[Image.Image]:
    """Retrieve cached or generate fresh AI hero imagery for the brief."""
    cache_dir = ROOT / "assets" / "generated" / "ai_cache"
    if cache_dir.exists():
        topic_check = (brief.headline + " " + getattr(brief, "hook_text", "") + " " + getattr(brief, "kicker", "")).lower()
        if any(k in topic_check for k in ("cyber monday", "uptime", "server", "site reliability", "ecommerce", "discount")):
            nov30_cache = cache_dir / "nov30_cyber_monday_server.jpg"
            if nov30_cache.exists():
                try:
                    return Image.open(nov30_cache).convert("RGBA")
                except Exception:
                    pass
        if any(k in topic_check for k in ("one month", "dec 31", "december", "year-end", "thoughtful", "hourglass")):
            nov29_cache = cache_dir / "nov29_hourglass.jpg"
            if nov29_cache.exists():
                try:
                    return Image.open(nov29_cache).convert("RGBA")
                except Exception:
                    pass
        if any(k in topic_check for k in ("second purchase", "retention", "loop", "momentum", "flywheel", "customer")):
            flywheel_cache = cache_dir / "a6624b180f85d161.jpg"
            if flywheel_cache.exists():
                try:
                    return Image.open(flywheel_cache).convert("RGBA")
                except Exception:
                    pass
        # Fallback to recent valid cached images
        for p in sorted(cache_dir.glob("*.jpg"), key=lambda x: x.stat().st_mtime, reverse=True):
            if p.stat().st_size > 15000:
                try:
                    return Image.open(p).convert("RGBA")
                except Exception:
                    pass

    # If not cached, attempt generate_ai_hero_image if enabled
    try:
        from src.ai_image import generate_ai_hero_image, build_image_prompt
        topic = brief.winning_metaphor.concept if brief.winning_metaphor else brief.headline
        prompt = (
            f"A high-end 3D glowing toroidal flywheel energy loop floating in space, "
            f"octane render, cinematic lighting, iridescent glass and cybernetic orange #FF5B2E "
            f"and electric cyan #00E5FF light streaks, hyper-detailed 8k, dark obsidian background, "
            f"clean minimalist aesthetic, no people, no text, no hands"
        )
        return generate_ai_hero_image(prompt=prompt, aspect_ratio=aspect_ratio, mode="background")
    except Exception as e:
        logger.debug("[Renderer] Could not generate AI visual: %s", e)
        return None


def render_portrait(
    brief: CreativeBrief,
    output_path: Optional[Path] = None,
    ai_image: Optional[Image.Image] = None,
) -> Image.Image:
    """Render 1080x1350 (4:5) Portrait Card with 2x supersampling."""
    W, H = 1080, 1350
    SCALE = 2
    sw, sh = W * SCALE, H * SCALE

    def _s(val: float) -> int:
        return int(round(val * SCALE))

    # Retrieve AI visual if available
    ai_img = ai_image
    if ai_img is None:
        ai_img = _get_ai_visual(brief, "4:5")

    # If AI hero visual is present, Obsidian Tech (Palette B) creates optimal cinematic contrast
    effective_palette = "B" if ai_img is not None else brief.palette
    pal = PALETTES.get(effective_palette, PALETTES["A"])
    rgb_top = _hex_to_rgb(pal["bg_top"])
    rgb_bottom = _hex_to_rgb(pal["bg_bottom"])
    c_primary = pal["primary"]
    c_accent = pal["accent"]
    c_cyan = pal.get("cyan", "#00E5FF")

    img = Image.new("RGBA", (sw, sh), rgb_bottom)
    _draw_gradient_background(img, rgb_top, rgb_bottom)

    # Ambient depth orbs
    orb_layer = Image.new("RGBA", (sw, sh), (0, 0, 0, 0))
    odraw = ImageDraw.Draw(orb_layer)
    if effective_palette == "A":
        odraw.ellipse([_s(-100), _s(-100), _s(650), _s(650)], fill=(255, 230, 218, 140))
        odraw.ellipse([sw - _s(500), sh - _s(600), sw + _s(250), sh + _s(150)], fill=(255, 230, 218, 110))
    else:
        odraw.ellipse([_s(-150), _s(-150), _s(700), _s(700)], fill=(0, 229, 255, 25))
        odraw.ellipse([sw - _s(700), _s(250), sw + _s(200), _s(1150)], fill=(255, 91, 46, 32))
    orb_layer = orb_layer.filter(ImageFilter.GaussianBlur(radius=_s(55)))
    img.alpha_composite(orb_layer)

    # Subtle tech dot matrix in header zone
    dot_layer = Image.new("RGBA", (sw, sh), (0, 0, 0, 0))
    ddraw = ImageDraw.Draw(dot_layer)
    spacing = _s(36)
    dot_fill = (12, 25, 98, 22) if effective_palette == "A" else (255, 255, 255, 16)
    for x in range(_s(60), sw - _s(60), spacing):
        for y in range(_s(60), _s(360), spacing):
            ddraw.ellipse([x, y, x + _s(2), y + _s(2)], fill=dot_fill)
    img.alpha_composite(dot_layer)
    draw = ImageDraw.Draw(img)

    margin_x = _s(72)
    top_y = _s(72)

    # 1. Logo Top-Left (real logo)
    logo_file = "NCode-logo-dark.png" if effective_palette == "B" else "NCode-logo.png"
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

    # 2. Category Pill Top-Right (NO BROKEN UNICODE)
    f_kicker = _get_font("Poppins-Bold", _s(11))
    kicker_txt = f"{brief.kicker.upper()} STRATEGY"
    bbox_k = f_kicker.getbbox(kicker_txt)
    kw = bbox_k[2] - bbox_k[0] + _s(36)
    kh = _s(32)
    kx = sw - margin_x - kw
    ky = top_y + _s(7)

    if effective_palette == "B":
        draw.rounded_rectangle([kx, ky, kx + kw, ky + kh], radius=_s(16), fill=(14, 21, 43, 255), outline=(255, 91, 46, 180), width=_s(1))
        draw.text((kx + _s(18), ky + _s(8)), kicker_txt, font=f_kicker, fill="#FFFFFF")
    else:
        pill_bg = (255, 91, 46, 28)
        pill_border = (255, 91, 46, 60)
        draw.rounded_rectangle([kx, ky, kx + kw, ky + kh], radius=_s(16), fill=pill_bg, outline=pill_border, width=_s(1))
        draw.text((kx + _s(18), ky + _s(8)), kicker_txt, font=f_kicker, fill=c_accent)

    # 3. Hook Line (Verbatim Hook from Sheet, programmatic bullet dot, NO EMOJIS)
    f_hook = _get_font("Poppins-SemiBold", _s(16))
    hook_y = top_y + _s(96)
    draw.ellipse([margin_x, hook_y + _s(6), margin_x + _s(9), hook_y + _s(15)], fill=c_accent)
    draw.text((margin_x + _s(18), hook_y), brief.hook_text, font=f_hook, fill=c_accent)

    # 4. Headline with accent highlight
    f_headline = _get_font("Poppins-Bold", _s(50))
    h_y = hook_y + _s(42)
    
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
        [shadow_pad, shadow_pad + _s(10), shadow_pad + card_w, shadow_pad + card_h + _s(10)],
        radius=_s(24),
        fill=(12, 24, 98, 28) if effective_palette == "A" else (0, 0, 0, 160)
    )
    shadow_img = shadow_img.filter(ImageFilter.GaussianBlur(radius=_s(16)))
    img.alpha_composite(shadow_img, (card_x1 - shadow_pad, card_y1 - shadow_pad))

    card_bg_rgb = _hex_to_rgb(pal["card_bg"])
    draw.rounded_rectangle(
        [card_x1, card_y1, card_x2, card_y2],
        radius=_s(24),
        fill=(10, 15, 30, 255) if effective_palette == "B" else (*card_bg_rgb, 255),
        outline=(30, 45, 80, 220) if effective_palette == "B" else (255, 255, 255, 220),
        width=_s(1)
    )

    # Render layout inside card
    _render_card_content(draw, brief, card_x1, card_y1, card_x2, card_y2, _s, c_primary, c_accent, pal, canvas_img=img, ai_img=ai_img, c_cyan=c_cyan)

    # 6. Executive 3-Pillar Proof Strip (High-trust engineering metrics, NO BROKEN EMOJIS)
    pillar_y1 = card_y2 + _s(26)
    pillar_h = _s(86)
    pillar_y2 = pillar_y1 + pillar_h
    p_gap = _s(16)
    p_w = (card_w - (p_gap * 2)) // 3

    pillars_data = [
        ("SUB-3S CHECKOUT", "Zero mobile drop-off friction", "#10B981"),
        ("LIVE ORDER SYNC", "Real-time transparent fulfillment", "#FF5B2E"),
        ("INSTANT SUPPORT", "Human problem resolution", c_cyan if effective_palette == "B" else "#0C1962"),
    ]

    for p_idx, (p_title, p_desc, p_color) in enumerate(pillars_data):
        px1 = card_x1 + p_idx * (p_w + p_gap)
        px2 = px1 + p_w
        p_bg = (14, 21, 43, 255) if effective_palette == "B" else (248, 250, 254, 255)
        p_border = (35, 50, 85, 255) if effective_palette == "B" else (226, 232, 244, 255)
        draw.rounded_rectangle([px1, pillar_y1, px2, pillar_y2], radius=_s(14), fill=p_bg, outline=p_border, width=_s(1))
        
        # Pill indicator
        draw.ellipse([px1 + _s(16), pillar_y1 + _s(18), px1 + _s(24), pillar_y1 + _s(26)], fill=p_color)
        draw.text((px1 + _s(32), pillar_y1 + _s(15)), p_title, font=_get_font("Poppins-Bold", _s(11)), fill=c_primary)
        draw.text((px1 + _s(16), pillar_y1 + _s(46)), p_desc, font=_get_font("Poppins-Regular", _s(10)), fill=pal["support"])

    # 7. Supporting Line (NO BROKEN EMOJIS)
    f_supp = _get_font("Poppins-Medium", _s(16))
    supp_y = pillar_y2 + _s(22)
    draw.text((margin_x, supp_y), brief.supporting_line, font=f_supp, fill=pal["support"])

    # 8. Action Bar & Brand Credentials
    f_btn = _get_font("Poppins-SemiBold", _s(14))
    btn_y = sh - top_y - _s(50)
    btn_w = _s(260)
    btn_h = _s(48)
    draw.rounded_rectangle([margin_x, btn_y, margin_x + btn_w, btn_y + btn_h], radius=_s(24), fill=c_accent)
    draw.text((margin_x + _s(26), btn_y + _s(12)), "ncodetechnologies.com ->", font=f_btn, fill="#FFFFFF")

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


def render_banner(
    brief: CreativeBrief,
    output_path: Optional[Path] = None,
    ai_image: Optional[Image.Image] = None,
) -> Image.Image:
    """Render 1600x900 (16:9) Landscape Banner for X with 2x supersampling."""
    W, H = 1600, 900
    SCALE = 2
    sw, sh = W * SCALE, H * SCALE

    def _s(val: float) -> int:
        return int(round(val * SCALE))

    # Retrieve AI visual if available
    ai_img = ai_image
    if ai_img is None:
        ai_img = _get_ai_visual(brief, "16:9")

    effective_palette = "B" if ai_img is not None else brief.palette
    pal = PALETTES.get(effective_palette, PALETTES["A"])
    rgb_top = _hex_to_rgb(pal["bg_top"])
    rgb_bottom = _hex_to_rgb(pal["bg_bottom"])
    c_primary = pal["primary"]
    c_accent = pal["accent"]
    c_cyan = pal.get("cyan", "#00E5FF")

    img = Image.new("RGBA", (sw, sh), rgb_bottom)
    _draw_gradient_background(img, rgb_top, rgb_bottom)

    # Ambient depth orbs
    orb_layer = Image.new("RGBA", (sw, sh), (0, 0, 0, 0))
    odraw = ImageDraw.Draw(orb_layer)
    if effective_palette == "A":
        odraw.ellipse([_s(-100), _s(-100), _s(600), _s(600)], fill=(255, 230, 218, 130))
        odraw.ellipse([sw - _s(500), sh - _s(500), sw + _s(200), sh + _s(100)], fill=(255, 230, 218, 100))
    else:
        odraw.ellipse([_s(-100), _s(-100), _s(700), _s(700)], fill=(0, 229, 255, 25))
        odraw.ellipse([sw - _s(700), sh - _s(700), sw + _s(200), sh + _s(100)], fill=(255, 91, 46, 32))
    orb_layer = orb_layer.filter(ImageFilter.GaussianBlur(radius=_s(50)))
    img.alpha_composite(orb_layer)

    # Tech dot matrix in upper corner
    dot_layer = Image.new("RGBA", (sw, sh), (0, 0, 0, 0))
    ddraw = ImageDraw.Draw(dot_layer)
    spacing = _s(36)
    dot_fill = (12, 25, 98, 20) if effective_palette == "A" else (255, 255, 255, 16)
    for x in range(_s(80), _s(900), spacing):
        for y in range(_s(80), _s(400), spacing):
            ddraw.ellipse([x, y, x + _s(2), y + _s(2)], fill=dot_fill)
    img.alpha_composite(dot_layer)

    margin_x = _s(84)
    top_y = _s(64)

    # Logo Top-Left
    logo_file = "NCode-logo-dark.png" if effective_palette == "B" else "NCode-logo.png"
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

    # Kicker Pill (NO BROKEN EMOJIS)
    f_kicker = _get_font("Poppins-Bold", _s(13))
    kicker_txt = f"{brief.kicker.upper()} ARCHITECTURE"
    bbox_k = f_kicker.getbbox(kicker_txt)
    kw = bbox_k[2] - bbox_k[0] + _s(36)
    kh = _s(34)
    kx = sw - margin_x - kw
    ky = top_y + _s(8)

    draw = ImageDraw.Draw(img)
    if effective_palette == "B":
        draw.rounded_rectangle([kx, ky, kx + kw, ky + kh], radius=_s(17), fill=(14, 21, 43, 255), outline=(255, 91, 46, 180), width=_s(1))
        draw.text((kx + _s(18), ky + _s(8)), kicker_txt, font=f_kicker, fill="#FFFFFF")
    else:
        pill_bg = (255, 91, 46, 28)
        pill_border = (255, 91, 46, 60)
        draw.rounded_rectangle([kx, ky, kx + kw, ky + kh], radius=_s(17), fill=pill_bg, outline=pill_border, width=_s(1))
        draw.text((kx + _s(18), ky + _s(8)), kicker_txt, font=f_kicker, fill=c_accent)

    # Split Canvas: Left Text (55%), Right Hero Card (45%)
    # Hook Line (NO BROKEN EMOJIS)
    f_hook = _get_font("Poppins-SemiBold", _s(18))
    hook_y = top_y + _s(120)
    draw.ellipse([margin_x, hook_y + _s(7), margin_x + _s(10), hook_y + _s(17)], fill=c_accent)
    draw.text((margin_x + _s(20), hook_y), brief.hook_text, font=f_hook, fill=c_accent)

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
    draw.rounded_rectangle([margin_x, bar_y, margin_x + _s(96), bar_y + _s(6)], radius=_s(3), fill=c_accent)

    # Supporting
    f_supp = _get_font("Poppins-Regular", _s(19))
    supp_y = bar_y + _s(34)
    draw.text((margin_x, supp_y), brief.supporting_line, font=f_supp, fill=pal["support"])

    # Bottom Button
    f_btn = _get_font("Poppins-SemiBold", _s(15))
    btn_y = sh - top_y - _s(56)
    btn_w = _s(260)
    btn_h = _s(50)
    draw.rounded_rectangle([margin_x, btn_y, margin_x + btn_w, btn_y + btn_h], radius=_s(25), fill=c_accent)
    draw.text((margin_x + _s(26), btn_y + _s(13)), "ncodetechnologies.com ->", font=f_btn, fill="#FFFFFF")

    # Right Hero Card
    card_x1 = sw - margin_x - _s(620)
    card_x2 = sw - margin_x
    card_y1 = top_y + _s(100)
    card_y2 = sh - top_y - _s(56)
    card_w = card_x2 - card_x1
    card_h = card_y2 - card_y1

    shadow_pad = _s(20)
    shadow_img = Image.new("RGBA", (card_w + shadow_pad * 2, card_h + shadow_pad * 2), (0, 0, 0, 0))
    sdraw = ImageDraw.Draw(shadow_img)
    sdraw.rounded_rectangle([shadow_pad, shadow_pad + _s(10), shadow_pad + card_w, shadow_pad + card_h + _s(10)], radius=_s(24), fill=(0, 0, 0, 160))
    shadow_img = shadow_img.filter(ImageFilter.GaussianBlur(radius=_s(16)))
    img.alpha_composite(shadow_img, (card_x1 - shadow_pad, card_y1 - shadow_pad))

    card_bg_rgb = _hex_to_rgb(pal["card_bg"])
    draw.rounded_rectangle([card_x1, card_y1, card_x2, card_y2], radius=_s(24), fill=(10, 15, 30, 255) if effective_palette == "B" else (*card_bg_rgb, 255), outline=(30, 45, 80, 220) if effective_palette == "B" else (255, 255, 255, 220), width=_s(1))

    # Inside Banner Card: Split top 52% AI art + bottom 48% Metrics if AI art present
    if ai_img is not None:
        hero_h = _s(320)
        hero_w = card_w - _s(36)
        hero_x = card_x1 + _s(18)
        hero_y = card_y1 + _s(18)

        ai_b_resized = ai_img.resize((hero_w, hero_h), Image.Resampling.LANCZOS)
        b_mask = Image.new("L", (hero_w, hero_h), 0)
        bmdraw = ImageDraw.Draw(b_mask)
        bmdraw.rounded_rectangle([0, 0, hero_w, hero_h], radius=_s(18), fill=255)
        img.paste(ai_b_resized, (hero_x, hero_y), b_mask)
        draw.rounded_rectangle([hero_x, hero_y, hero_x + hero_w, hero_y + hero_h], radius=_s(18), outline=(255, 255, 255, 35), width=_s(1))

        topic_text = (brief.headline + " " + getattr(brief, "hook_text", "") + " " + getattr(brief, "kicker", "")).lower()
        is_year_end = any(k in topic_text for k in ("one month", "dec", "year-end", "thoughtful"))

        met_y = hero_y + hero_h + _s(16)
        draw.ellipse([hero_x + _s(8), met_y + _s(6), hero_x + _s(18), met_y + _s(16)], fill="#10B981")
        draw.text((hero_x + _s(26), met_y + _s(4)), "YEAR-END SPRINT" if is_year_end else "RETENTION ARCHITECTURE", font=_get_font("Poppins-Bold", _s(11)), fill=c_cyan)
        draw.text((card_x2 - _s(130), met_y + _s(4)), "DEC 31" if is_year_end else "LTV 3.8X", font=_get_font("Poppins-Bold", _s(11)), fill=c_accent)

        r1_y = met_y + _s(30)
        draw.rounded_rectangle([hero_x, r1_y, hero_x + hero_w, r1_y + _s(80)], radius=_s(12), fill=(15, 22, 45, 255), outline=(35, 50, 85, 255), width=_s(1))
        if is_year_end:
            draw.text((hero_x + _s(16), r1_y + _s(12)), "Q4 TRAP: LOW-PRIORITY BUSYWORK", font=_get_font("Poppins-Bold", _s(11)), fill="#94A3B8")
            draw.text((hero_x + _s(16), r1_y + _s(36)), "Tasks: 50+ Backlog Items  |  Impact: Low  |  Momentum Drain", font=_get_font("Poppins-SemiBold", _s(11)), fill="#FFFFFF")
        else:
            draw.text((hero_x + _s(16), r1_y + _s(12)), "ORDER #1: THE SALE", font=_get_font("Poppins-Bold", _s(11)), fill="#94A3B8")
            draw.text((hero_x + _s(16), r1_y + _s(36)), "CAC: $45-$80  |  Margin: Discounted  |  68% Churn Risk", font=_get_font("Poppins-SemiBold", _s(11)), fill="#FFFFFF")

        r2_y = r1_y + _s(92)
        draw.rounded_rectangle([hero_x, r2_y, hero_x + hero_w, r2_y + _s(80)], radius=_s(12), fill=(24, 20, 36, 255), outline=(255, 91, 46, 200), width=_s(1))
        if is_year_end:
            draw.text((hero_x + _s(16), r2_y + _s(12)), "DEC 31: THE 3 WINS THAT MATTER", font=_get_font("Poppins-Bold", _s(11)), fill=c_accent)
            draw.text((hero_x + _s(16), r2_y + _s(36)), "Focus: 3 Core Milestones  |  Ship Software  |  Compound Growth", font=_get_font("Poppins-Bold", _s(11)), fill="#FFFFFF")
        else:
            draw.text((hero_x + _s(16), r2_y + _s(12)), "ORDER #2+: THE CUSTOMER", font=_get_font("Poppins-Bold", _s(11)), fill=c_accent)
            draw.text((hero_x + _s(16), r2_y + _s(36)), "CAC: $0.00 Direct  |  Repeat Margin: 100%  |  Compounding LTV", font=_get_font("Poppins-Bold", _s(11)), fill="#FFFFFF")
    else:
        _render_card_content(draw, brief, card_x1, card_y1, card_x2, card_y2, _s, c_primary, c_accent, pal, canvas_img=img, ai_img=None, c_cyan=c_cyan)

    final_img = img.resize((W, H), Image.Resampling.LANCZOS)
    if output_path:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        final_img.convert("RGB").save(str(output_path), "JPEG", quality=98)
    return final_img


def render_story(
    brief: CreativeBrief,
    output_path: Optional[Path] = None,
    ai_image: Optional[Image.Image] = None,
) -> Image.Image:
    """Render 1080x1920 (9:16) Instagram Story with safe UI zones and poll space."""
    W, H = 1080, 1920
    SCALE = 2
    sw, sh = W * SCALE, H * SCALE

    def _s(val: float) -> int:
        return int(round(val * SCALE))

    # Retrieve AI visual if available
    ai_img = ai_image
    if ai_img is None:
        ai_img = _get_ai_visual(brief, "9:16")

    effective_palette = "B" if ai_img is not None else brief.palette
    pal = PALETTES.get(effective_palette, PALETTES["A"])
    rgb_top = _hex_to_rgb(pal["bg_top"])
    rgb_bottom = _hex_to_rgb(pal["bg_bottom"])
    c_primary = pal["primary"]
    c_accent = pal["accent"]
    c_cyan = pal.get("cyan", "#00E5FF")

    img = Image.new("RGBA", (sw, sh), rgb_bottom)
    _draw_gradient_background(img, rgb_top, rgb_bottom)

    # Ambient depth orbs
    orb_layer = Image.new("RGBA", (sw, sh), (0, 0, 0, 0))
    odraw = ImageDraw.Draw(orb_layer)
    if effective_palette == "A":
        odraw.ellipse([_s(-100), _s(-100), _s(700), _s(700)], fill=(255, 230, 218, 140))
        odraw.ellipse([sw - _s(600), sh - _s(800), sw + _s(200), sh + _s(100)], fill=(255, 230, 218, 110))
    else:
        odraw.ellipse([_s(-150), _s(-150), _s(800), _s(800)], fill=(0, 229, 255, 25))
        odraw.ellipse([sw - _s(700), sh - _s(900), sw + _s(200), sh + _s(100)], fill=(255, 91, 46, 32))
    orb_layer = orb_layer.filter(ImageFilter.GaussianBlur(radius=_s(55)))
    img.alpha_composite(orb_layer)

    draw = ImageDraw.Draw(img)
    margin_x = _s(76)
    top_y = _s(180)

    # 1. Logo Centered Top
    logo_file = "NCode-logo-dark.png" if effective_palette == "B" else "NCode-logo.png"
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

    # 2. Category Kicker Pill (NO BROKEN EMOJIS)
    f_kicker = _get_font("Poppins-Bold", _s(13))
    kicker_txt = f"{brief.kicker.upper()} STRATEGY"
    bbox_k = f_kicker.getbbox(kicker_txt)
    kw = bbox_k[2] - bbox_k[0] + _s(36)
    kh = _s(34)
    kx = (sw - kw) // 2
    ky = top_y + _s(86)

    if effective_palette == "B":
        draw.rounded_rectangle([kx, ky, kx + kw, ky + kh], radius=_s(17), fill=(14, 21, 43, 255), outline=(255, 91, 46, 180), width=_s(1))
        draw.text((kx + _s(18), ky + _s(8)), kicker_txt, font=f_kicker, fill="#FFFFFF")
    else:
        draw.rounded_rectangle([kx, ky, kx + kw, ky + kh], radius=_s(17), fill=(255, 91, 46, 25), outline=c_accent, width=_s(1))
        draw.text((kx + _s(18), ky + _s(8)), kicker_txt, font=f_kicker, fill=c_accent)

    # 3. Hook & Headline (NO BROKEN EMOJIS & WRAPPED HEADLINE)
    f_hook = _get_font("Poppins-SemiBold", _s(18))
    hook_y = ky + _s(58)
    draw.ellipse([margin_x, hook_y + _s(7), margin_x + _s(10), hook_y + _s(17)], fill=c_accent)
    draw.text((margin_x + _s(20), hook_y), brief.hook_text, font=f_hook, fill=c_accent)

    f_h_size = _s(36) if len(brief.headline) > 40 else (_s(42) if len(brief.headline) > 28 else _s(48))
    f_h = _get_font("Poppins-Bold", f_h_size)
    h_lines = _wrap_text(draw, brief.headline, f_h, sw - 2 * margin_x)
    cur_hy = hook_y + _s(40)
    for hln in h_lines[:2]:
        draw.text((margin_x, cur_hy), hln, font=f_h, fill=c_primary)
        cur_hy += int(f_h_size * 1.25)
    v_card_y = cur_hy + _s(24)

    # 4. 3D AI Hero Showcase if present (Smart aspect ratio preservation)
    hero_w = sw - 2 * margin_x
    if ai_img is not None:
        hero_h = _s(480)
        # Background: soft ambient blur expansion
        card_composite = ai_img.convert("RGBA").resize((hero_w, hero_h), Image.Resampling.BILINEAR).filter(ImageFilter.GaussianBlur(_s(24)))
        wash_col = (14, 21, 43, 160) if effective_palette == "B" else (255, 255, 255, 140)
        wash = Image.new("RGBA", (hero_w, hero_h), wash_col)
        card_composite.alpha_composite(wash)

        # Center portrait photo inside hero card with original proportions preserved
        asp = ai_img.width / max(1, ai_img.height)
        fit_h = hero_h
        fit_w = int(fit_h * asp)
        if fit_w > hero_w:
            fit_w = hero_w
            fit_h = int(fit_w / asp)
        p_resized = ai_img.convert("RGBA").resize((fit_w, fit_h), Image.Resampling.LANCZOS)
        offset_x = (hero_w - fit_w) // 2
        offset_y = (hero_h - fit_h) // 2
        card_composite.alpha_composite(p_resized, (offset_x, offset_y))

        s_mask = Image.new("L", (hero_w, hero_h), 0)
        smdraw = ImageDraw.Draw(s_mask)
        smdraw.rounded_rectangle([0, 0, hero_w, hero_h], radius=_s(22), fill=255)
        img.paste(card_composite, (margin_x, v_card_y), s_mask)
        draw.rounded_rectangle([margin_x, v_card_y, margin_x + hero_w, v_card_y + hero_h], radius=_s(22), outline=(255, 255, 255, 40) if effective_palette == "B" else (226, 232, 240, 200), width=_s(1))
        v_card_y = v_card_y + hero_h + _s(22)

    topic_text = (brief.headline + " " + getattr(brief, "hook_text", "") + " " + getattr(brief, "kicker", "")).lower()
    is_year_end = any(k in topic_text for k in ("one month", "dec", "year-end", "thoughtful"))

    v_box_h = _s(150)
    # Box 1
    b1_y1 = v_card_y
    b1_y2 = b1_y1 + v_box_h
    draw.rounded_rectangle([margin_x, b1_y1, margin_x + hero_w, b1_y2], radius=_s(18), fill=(15, 22, 45, 255) if effective_palette == "B" else (245, 247, 252, 255), outline=(35, 50, 85, 255) if effective_palette == "B" else (220, 226, 238, 255), width=_s(1))
    if is_year_end:
        draw.text((margin_x + _s(24), b1_y1 + _s(16)), "THE Q4 TRAP: LOW-PRIORITY BUSYWORK", font=_get_font("Poppins-Bold", _s(12)), fill="#94A3B8")
        draw.text((margin_x + _s(24), b1_y1 + _s(46)), "Tasks: 50+ Backlog Items  |  Impact: Fragmented", font=_get_font("Poppins-Bold", _s(14)), fill="#FFFFFF" if effective_palette == "B" else c_primary)
        draw.text((margin_x + _s(24), b1_y1 + _s(80)), "Nobody remembers the busywork when the year ends.", font=_get_font("Poppins-SemiBold", _s(12)), fill="#FF5440" if effective_palette == "B" else "#DC2626")
    else:
        draw.text((margin_x + _s(24), b1_y1 + _s(16)), "ORDER #1: THE DISCOUNT TRANSACTION", font=_get_font("Poppins-Bold", _s(12)), fill="#94A3B8")
        draw.text((margin_x + _s(24), b1_y1 + _s(46)), "CAC: $45-$80  |  Discounted Margin  |  68% Churn Risk", font=_get_font("Poppins-Bold", _s(14)), fill="#FFFFFF" if effective_palette == "B" else c_primary)
        draw.text((margin_x + _s(24), b1_y1 + _s(80)), "Discounts buy single transactions, not enduring brand loyalty.", font=_get_font("Poppins-SemiBold", _s(12)), fill="#FF5440" if effective_palette == "B" else "#DC2626")

    # Bridge
    bridge_y = b1_y2 + _s(14)
    bridge_h = _s(70)
    draw.rounded_rectangle([margin_x + _s(30), bridge_y, margin_x + hero_w - _s(30), bridge_y + bridge_h], radius=_s(16), fill=(14, 21, 43, 255) if effective_palette == "B" else (12, 25, 98, 255), outline=c_cyan if effective_palette == "B" else (255, 255, 255), width=_s(1))
    bridge_title = "THE STRATEGIC MILESTONE FILTER ->" if is_year_end else "THE RETENTION BRIDGE ->"
    bridge_desc = "Ship Core Software  ·  Eliminate Bottlenecks  ·  Retain Key Clients" if is_year_end else "Sub-3s Checkout  ·  Live Order Tracking  ·  Instant Human Support"
    draw.text((margin_x + _s(50), bridge_y + _s(14)), bridge_title, font=_get_font("Poppins-Bold", _s(11)), fill=c_cyan if effective_palette == "B" else c_accent)
    draw.text((margin_x + _s(50), bridge_y + _s(38)), bridge_desc, font=_get_font("Poppins-Medium", _s(11)), fill="#FFFFFF")

    # Box 2
    b2_y1 = bridge_y + bridge_h + _s(14)
    b2_y2 = b2_y1 + v_box_h
    draw.rounded_rectangle([margin_x, b2_y1, margin_x + hero_w, b2_y2], radius=_s(18), fill=(24, 20, 36, 255) if effective_palette == "B" else (255, 248, 244, 255), outline=(255, 91, 46, 220) if effective_palette == "B" else c_accent, width=_s(2))
    if is_year_end:
        draw.text((margin_x + _s(24), b2_y1 + _s(16)), "DEC 31: THE 3 WINS THAT MATTER", font=_get_font("Poppins-Bold", _s(12)), fill=c_accent)
        draw.text((margin_x + _s(24), b2_y1 + _s(46)), "Focus: 3 Core Milestones  |  Execution: 100%", font=_get_font("Poppins-Bold", _s(14)), fill="#FFFFFF" if effective_palette == "B" else c_accent)
        draw.text((margin_x + _s(24), b2_y1 + _s(80)), "Finish 2026 proud of the software and revenue built.", font=_get_font("Poppins-Bold", _s(12)), fill="#10B981" if effective_palette == "B" else "#059669")
    else:
        draw.text((margin_x + _s(24), b2_y1 + _s(16)), "ORDER #2+: THE COMPOUNDING CUSTOMER", font=_get_font("Poppins-Bold", _s(12)), fill=c_accent)
        draw.text((margin_x + _s(24), b2_y1 + _s(46)), "CAC: $0.00 Direct  |  100% Margin  |  Compounding LTV", font=_get_font("Poppins-Bold", _s(14)), fill="#FFFFFF" if effective_palette == "B" else c_accent)
        draw.text((margin_x + _s(24), b2_y1 + _s(80)), "3.8X Lifetime Value asset earned through user trust and speed.", font=_get_font("Poppins-Bold", _s(12)), fill="#10B981" if effective_palette == "B" else "#059669")

    # 5. Interactive Sticker Placeholder Zone (for Instagram Poll)
    sticker_y = b2_y2 + _s(26)
    sticker_h = _s(190)
    draw.rounded_rectangle([margin_x, sticker_y, sw - margin_x, sticker_y + sticker_h], radius=_s(22), fill=(14, 21, 43, 255) if effective_palette == "B" else (255, 255, 255, 200), outline=(35, 50, 85, 255) if effective_palette == "B" else c_accent, width=_s(1))
    
    poll_q = "What is your team's #1 priority before Dec 31?" if is_year_end else "Where does your online store lose the most customers?"
    opt_a = "[A] Ship Core Software" if is_year_end else "[A] Checkout Friction"
    opt_b = "[B] Hit Revenue Targets" if is_year_end else "[B] Post-Purchase Silence"

    draw.text((margin_x + _s(30), sticker_y + _s(20)), "FOUNDER POLL (TAP TO VOTE IN STORY)", font=_get_font("Poppins-Bold", _s(12)), fill=c_cyan if effective_palette == "B" else c_accent)
    draw.text((margin_x + _s(30), sticker_y + _s(50)), poll_q, font=_get_font("Poppins-SemiBold", _s(15)), fill="#FFFFFF" if effective_palette == "B" else c_primary)
    
    # Poll Options visual pills
    opt_w = (hero_w - _s(50)) // 2
    draw.rounded_rectangle([margin_x + _s(20), sticker_y + _s(95), margin_x + _s(20) + opt_w, sticker_y + _s(155)], radius=_s(14), fill=(15, 22, 45, 255) if effective_palette == "B" else (12, 25, 98, 12), outline=(35, 50, 85, 255) if effective_palette == "B" else (12, 25, 98, 40), width=_s(1))
    draw.text((margin_x + _s(36), sticker_y + _s(115)), opt_a, font=_get_font("Poppins-Bold", _s(13)), fill="#FFFFFF" if effective_palette == "B" else c_primary)
    
    draw.rounded_rectangle([margin_x + _s(30) + opt_w, sticker_y + _s(95), margin_x + hero_w - _s(20), sticker_y + _s(155)], radius=_s(14), fill=(24, 20, 36, 255) if effective_palette == "B" else (255, 91, 46, 18), outline=(255, 91, 46, 220) if effective_palette == "B" else c_accent, width=_s(1))
    draw.text((margin_x + _s(46) + opt_w, sticker_y + _s(115)), opt_b, font=_get_font("Poppins-Bold", _s(13)), fill=c_accent)

    # 6. Bottom Key Rule Banner & Brand Footer
    rule_y = sticker_y + sticker_h + _s(24)
    draw.rounded_rectangle([margin_x, rule_y, sw - margin_x, rule_y + _s(60)], radius=_s(14), fill=(14, 21, 43, 255) if effective_palette == "B" else (12, 25, 98, 14), outline=(35, 50, 85, 255) if effective_palette == "B" else (12, 25, 98, 30), width=_s(1))
    law_rule = "THE ARCHITECTURAL LAW: December rewards ruthless focus. Pick 3 wins and sprint." if is_year_end else "THE ARCHITECTURAL LAW: Discounts buy one order. Flawless technology earns the next."
    draw.text((margin_x + _s(24), rule_y + _s(18)), law_rule, font=_get_font("Poppins-SemiBold", _s(11)), fill="#FFFFFF" if effective_palette == "B" else c_primary)

    foot_y = sh - _s(160)
    draw.text((margin_x, foot_y), "Ashish Shah · Managing Director  |  NCode Technologies, Inc.", font=_get_font("Poppins-SemiBold", _s(13)), fill="#FFFFFF" if effective_palette == "B" else c_primary)
    draw.text((margin_x, foot_y + _s(24)), "ncodetechnologies.com  ·  ISO 9001:2015", font=_get_font("Poppins-Regular", _s(11)), fill=pal["support"])

    final_img = img.resize((W, H), Image.Resampling.LANCZOS)
    if output_path:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        final_img.convert("RGB").save(str(output_path), "JPEG", quality=98)
    return final_img


def _render_card_content(
    draw: ImageDraw.ImageDraw,
    brief: CreativeBrief,
    x1: int,
    y1: int,
    x2: int,
    y2: int,
    _s,
    c_primary: str,
    c_accent: str,
    pal: dict,
    canvas_img: Optional[Image.Image] = None,
    ai_img: Optional[Image.Image] = None,
    c_cyan: str = "#00E5FF",
):
    """Render layout-specific vector graphics inside the card."""
    w = x2 - x1
    h = y2 - y1
    cx = x1 + w // 2
    cy = y1 + h // 2

    layout = brief.layout

    if layout in ("loop_diagram", "staircase_minimal", "stat_spotlight"):
        if ai_img is not None and canvas_img is not None:
            # -------------------------------------------------------------
            # HYBRID SPLIT LAYOUT (3D AI Hero on Left + Data on Right)
            # -------------------------------------------------------------
            ai_w = _s(370)
            ai_h = _s(480)
            ai_x = x1 + _s(24)
            ai_y = y1 + _s(22)

            ai_resized = ai_img.resize((ai_w, ai_h), Image.Resampling.LANCZOS)
            mask = Image.new("L", (ai_w, ai_h), 0)
            mdraw = ImageDraw.Draw(mask)
            mdraw.rounded_rectangle([0, 0, ai_w, ai_h], radius=_s(20), fill=255)
            canvas_img.paste(ai_resized, (ai_x, ai_y), mask)
            draw.rounded_rectangle([ai_x, ai_y, ai_x + ai_w, ai_y + ai_h], radius=_s(20), outline=(255, 255, 255, 35), width=_s(1))

            # Right Side Data Architecture
            data_x1 = ai_x + ai_w + _s(28)
            data_x2 = x2 - _s(24)

            topic_text = (brief.headline + " " + getattr(brief, "hook_text", "") + " " + getattr(brief, "kicker", "")).lower()
            is_year_end = any(k in topic_text for k in ("one month", "dec", "year-end", "thoughtful"))
            is_uptime = any(k in topic_text for k in ("cyber monday", "uptime", "server", "site reliability", "ecommerce", "discount"))

            # Header Pulse
            if is_uptime:
                header_title = "CYBER MONDAY INFRASTRUCTURE SLA"
            elif is_year_end:
                header_title = "YEAR-END SPRINT BENCHMARK"
            else:
                header_title = "RETENTION FLYWHEEL BENCHMARK"

            draw.ellipse([data_x1, y1 + _s(30), data_x1 + _s(12), y1 + _s(42)], fill="#10B981")
            draw.text((data_x1 + _s(20), y1 + _s(27)), header_title, font=_get_font("Poppins-Bold", _s(11)), fill=c_cyan)

            # Box 1: Order #1 / Bottleneck
            b1_y1 = y1 + _s(56)
            b1_h = _s(165)
            b1_y2 = b1_y1 + b1_h
            draw.rounded_rectangle([data_x1, b1_y1, data_x2, b1_y2], radius=_s(16), fill=(15, 22, 45, 255), outline=(35, 50, 85, 255), width=_s(1))

            if is_uptime:
                draw.text((data_x1 + _s(18), b1_y1 + _s(16)), "THE 0.1% RISK: INELASTIC SERVER QUEUES", font=_get_font("Poppins-Bold", _s(11)), fill="#94A3B8")
                draw.text((data_x1 + _s(18), b1_y1 + _s(46)), "Peak Traffic: 15,000 req/s  |  Latency: > 3.8s", font=_get_font("Poppins-Bold", _s(13)), fill="#FFFFFF")
                draw.text((data_x1 + _s(18), b1_y1 + _s(80)), "74% of buyers abandon carts during micro-outages.", font=_get_font("Poppins-SemiBold", _s(11)), fill="#FF5440")
                draw.text((data_x1 + _s(18), b1_y1 + _s(110)), "Marketing discounts are wasted when the checkout stalls.", font=_get_font("Poppins-Regular", _s(10)), fill="#64748B")
            elif is_year_end:
                draw.text((data_x1 + _s(18), b1_y1 + _s(16)), "THE Q4 TRAP: LOW-PRIORITY BUSYWORK", font=_get_font("Poppins-Bold", _s(11)), fill="#94A3B8")
                draw.text((data_x1 + _s(18), b1_y1 + _s(46)), "Tasks: 50+ Backlog Items  |  Impact: Fragmented", font=_get_font("Poppins-Bold", _s(13)), fill="#FFFFFF")
                draw.text((data_x1 + _s(18), b1_y1 + _s(80)), "Fragmented focus drains momentum before Dec 31.", font=_get_font("Poppins-SemiBold", _s(11)), fill="#FF5440")
                draw.text((data_x1 + _s(18), b1_y1 + _s(110)), "Nobody remembers the busywork when the year ends.", font=_get_font("Poppins-Regular", _s(10)), fill="#64748B")
            else:
                draw.text((data_x1 + _s(18), b1_y1 + _s(16)), "ORDER #1: THE DISCOUNT TRANSACTION", font=_get_font("Poppins-Bold", _s(11)), fill="#94A3B8")
                draw.text((data_x1 + _s(18), b1_y1 + _s(46)), "CAC: $45 - $80   |   Margin: Discounted", font=_get_font("Poppins-Bold", _s(14)), fill="#FFFFFF")
                draw.text((data_x1 + _s(18), b1_y1 + _s(80)), "68% of first-time buyers never return.", font=_get_font("Poppins-SemiBold", _s(11)), fill="#FF5440")
                draw.text((data_x1 + _s(18), b1_y1 + _s(110)), "High ad spend drains unit economics without repeat purchases.", font=_get_font("Poppins-Regular", _s(10)), fill="#64748B")

            # Connector: The Resilience Bridge
            br_y = b1_y2 + _s(14)
            draw.line([(data_x1 + _s(180), br_y - _s(2)), (data_x1 + _s(180), br_y + _s(14))], fill=c_cyan, width=_s(2))
            draw.polygon([(data_x1 + _s(176), br_y + _s(14)), (data_x1 + _s(184), br_y + _s(14)), (data_x1 + _s(180), br_y + _s(20))], fill=c_cyan)
            if is_uptime:
                bridge_lbl = "THE RESILIENCE BRIDGE (Edge Caching + Autoscaling Fleet)"
            elif is_year_end:
                bridge_lbl = "THE STRATEGIC MILESTONE FILTER (Focus on the 3 Big Wins)"
            else:
                bridge_lbl = "THE RETENTION BRIDGE (Sub-3s Checkout + Real-Time Sync)"
            draw.text((data_x1 + _s(196), br_y + _s(2)), bridge_lbl, font=_get_font("Poppins-Bold", _s(10)), fill=c_cyan)

            # Box 2: Order #2+ / High-Performance Standard
            b2_y1 = br_y + _s(26)
            b2_h = _s(190)
            b2_y2 = b2_y1 + b2_h
            draw.rounded_rectangle([data_x1, b2_y1, data_x2, b2_y2], radius=_s(16), fill=(24, 20, 36, 255), outline=(255, 91, 46, 220), width=_s(2))

            if is_uptime:
                draw.text((data_x1 + _s(18), b2_y1 + _s(16)), "THE ENTERPRISE SLA: 99.99% ZERO-DOWNTIME", font=_get_font("Poppins-Bold", _s(11)), fill=c_accent)
                draw.text((data_x1 + _s(18), b2_y1 + _s(46)), "Uptime: 99.99% Guaranteed  |  Response: < 650ms", font=_get_font("Poppins-Bold", _s(13)), fill="#FFFFFF")
                draw.text((data_x1 + _s(18), b2_y1 + _s(78)), "1. Global edge caching absorbs 94% of static load.", font=_get_font("Poppins-Bold", _s(11)), fill="#10B981")
                draw.text((data_x1 + _s(18), b2_y1 + _s(104)), "2. Async checkout queue prevents database lockups.", font=_get_font("Poppins-Bold", _s(11)), fill=c_cyan)
                draw.text((data_x1 + _s(18), b2_y1 + _s(130)), "3. 100% transaction capture during peak flash sales.", font=_get_font("Poppins-Bold", _s(11)), fill=c_accent)
            elif is_year_end:
                draw.text((data_x1 + _s(18), b2_y1 + _s(16)), "DEC 31: THE 3 WINS THAT MATTER", font=_get_font("Poppins-Bold", _s(11)), fill=c_accent)
                draw.text((data_x1 + _s(18), b2_y1 + _s(46)), "Focus: 3 Core Milestones  |  Impact: 100%", font=_get_font("Poppins-Bold", _s(13)), fill="#FFFFFF")
                draw.text((data_x1 + _s(18), b2_y1 + _s(78)), "1. Ship critical core software release.", font=_get_font("Poppins-Bold", _s(11)), fill="#10B981")
                draw.text((data_x1 + _s(18), b2_y1 + _s(104)), "2. Eliminate primary revenue bottleneck.", font=_get_font("Poppins-Bold", _s(11)), fill=c_cyan)
                draw.text((data_x1 + _s(18), b2_y1 + _s(130)), "3. Compound enterprise client retention.", font=_get_font("Poppins-Bold", _s(11)), fill=c_accent)
            else:
                draw.text((data_x1 + _s(18), b2_y1 + _s(16)), "ORDER #2+: THE COMPOUNDING CUSTOMER", font=_get_font("Poppins-Bold", _s(11)), fill=c_accent)
                draw.text((data_x1 + _s(18), b2_y1 + _s(46)), "CAC: $0.00 Direct   |   Margin: 100% Full Price", font=_get_font("Poppins-Bold", _s(14)), fill="#FFFFFF")
                draw.text((data_x1 + _s(18), b2_y1 + _s(80)), "3.8X Lifetime Value asset with zero ad spend.", font=_get_font("Poppins-Bold", _s(11)), fill="#10B981")
                draw.text((data_x1 + _s(18), b2_y1 + _s(110)), "Direct repeat purchases compound revenue month-over-month.", font=_get_font("Poppins-Regular", _s(10)), fill="#94A3B8")
                draw.text((data_x1 + _s(18), b2_y1 + _s(138)), "Earned exclusively through flawless UX, speed & reliability.", font=_get_font("Poppins-Medium", _s(10)), fill=c_cyan)

            # Bottom Card Banner
            law_y1 = y2 - _s(50)
            law_y2 = y2 - _s(16)
            draw.rounded_rectangle([x1 + _s(20), law_y1, x2 - _s(20), law_y2], radius=_s(12), fill=(14, 21, 43, 255), outline=(35, 50, 85, 255), width=_s(1))
            if is_uptime:
                law_text = "THE ARCHITECTURAL LAW: Discounts attract the surge. Rock-solid site reliability captures the revenue."
            elif is_year_end:
                law_text = "THE ARCHITECTURAL LAW: December rewards ruthless focus. Pick 3 wins and sprint."
            else:
                law_text = "THE ARCHITECTURAL LAW: Discounts buy the first cart. Flawless technology earns the repeat buyer."
            draw.text((x1 + _s(36), law_y1 + _s(9)), law_text, font=_get_font("Poppins-SemiBold", _s(11)), fill="#FFFFFF")

        elif w >= _s(650):
            # -------------------------------------------------------------
            # Pure Pillow Fallback (Wide Format)
            # -------------------------------------------------------------
            f_bar = _get_font("Poppins-Bold", _s(12))
            f_stat = _get_font("Poppins-Bold", _s(12))
            
            draw.ellipse([x1 + _s(24), y1 + _s(22), x1 + _s(36), y1 + _s(34)], fill="#10B981")
            draw.text((x1 + _s(44), y1 + _s(20)), "RETENTION FLYWHEEL ARCHITECTURE", font=f_bar, fill=c_primary)
            
            badge_text = "LTV COMPOUND: 3.8X"
            bbox_b = f_stat.getbbox(badge_text)
            bw = bbox_b[2] - bbox_b[0] + _s(20)
            bh = _s(26)
            bx = x2 - _s(24) - bw
            by = y1 + _s(16)
            draw.rounded_rectangle([bx, by, bx + bw, by + bh], radius=_s(13), fill=(255, 91, 46, 25), outline=c_accent, width=_s(1))
            draw.text((bx + _s(10), by + _s(5)), badge_text, font=f_stat, fill=c_accent)
            
            div_y = y1 + _s(54)
            draw.line([(x1 + _s(20), div_y), (x2 - _s(20), div_y)], fill=(12, 25, 98, 20), width=_s(1))
            
            # Box 1: Order #1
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
                
            draw.rounded_rectangle([box1_x1 + _s(16), box1_y2 - _s(36), box1_x2 - _s(16), box1_y2 - _s(14)], radius=_s(11), fill=(239, 68, 68, 255))
            draw.text((box1_x1 + _s(24), box1_y2 - _s(32)), "68% Cart Churn Drop-Off", font=_get_font("Poppins-Bold", _s(10)), fill="#FFFFFF")

            # Box 2: Order #2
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

            draw.rounded_rectangle([box2_x1 + _s(16), box2_y2 - _s(36), box2_x2 - _s(16), box2_y2 - _s(14)], radius=_s(11), fill=(16, 185, 129, 255))
            draw.text((box2_x1 + _s(24), box2_y2 - _s(32)), "3.8X Lifetime Value Asset", font=_get_font("Poppins-Bold", _s(10)), fill="#FFFFFF")
                
            # Connector
            mid_x1 = box1_x2 + _s(12)
            mid_x2 = box2_x1 - _s(12)
            mid_cx = (mid_x1 + mid_x2) // 2
            bridge_cy = box1_y1 + box_h // 2 - _s(16)
            
            draw.line([(mid_x1, bridge_cy - _s(34)), (mid_x2, bridge_cy - _s(34))], fill=c_primary, width=_s(3))
            draw.polygon([(mid_x2, bridge_cy - _s(40)), (mid_x2 + _s(12), bridge_cy - _s(34)), (mid_x2, bridge_cy - _s(28))], fill=c_primary)
            
            pill_txt = "THE RETENTION GAP"
            f_pt = _get_font("Poppins-Bold", _s(10))
            bbox_p = f_pt.getbbox(pill_txt)
            pw = bbox_p[2] - bbox_p[0] + _s(18)
            draw.rounded_rectangle([mid_cx - pw//2, bridge_cy - _s(45), mid_cx + pw//2, bridge_cy - _s(23)], radius=_s(11), fill=(12, 25, 98), outline=(255, 255, 255), width=_s(1))
            draw.text((mid_cx - pw//2 + _s(9), bridge_cy - _s(41)), pill_txt, font=f_pt, fill="#FFFFFF")
            
            pills = [
                "Sub-3s Checkout",
                "Live Order Sync",
                "Instant Support",
            ]
            py = bridge_cy - _s(8)
            for p in pills:
                draw.text((mid_cx - _s(60), py), p, font=_get_font("Poppins-SemiBold", _s(11)), fill=c_primary)
                py += _s(22)
                
            loop_box = [mid_x1 + _s(10), bridge_cy + _s(38), mid_x2 - _s(10), bridge_cy + _s(92)]
            draw.arc(loop_box, start=10, end=170, fill=c_accent, width=_s(2))
            draw.polygon([(mid_x1 + _s(20), bridge_cy + _s(65)), (mid_x1 + _s(10), bridge_cy + _s(70)), (mid_x1 + _s(22), bridge_cy + _s(75))], fill=c_accent)
            draw.text((mid_cx - _s(54), bridge_cy + _s(74)), "$0 CAC Repeat Loop", font=_get_font("Poppins-Bold", _s(10)), fill=c_accent)

            bot_y1 = box1_y2 + _s(20)
            bot_y2 = y2 - _s(18)
            draw.rounded_rectangle([x1 + _s(28), bot_y1, x2 - _s(28), bot_y2], radius=_s(14), fill=(12, 25, 98, 255), outline=(12, 25, 98, 255), width=_s(1))
            callout_txt = "Discounts buy the first transaction. Frictionless technology earns the repeat customer."
            draw.text((x1 + _s(44), bot_y1 + _s(13)), "ARCHITECTURAL RULE:", font=_get_font("Poppins-Bold", _s(11)), fill=c_accent)
            draw.text((x1 + _s(190), bot_y1 + _s(13)), callout_txt, font=_get_font("Poppins-SemiBold", _s(11)), fill="#FFFFFF")
        else:
            # Compact Vertical Format (Banner Fallback)
            draw.ellipse([x1 + _s(20), y1 + _s(20), x1 + _s(28), y1 + _s(28)], fill="#10B981")
            draw.text((x1 + _s(34), y1 + _s(17)), "RETENTION ARCHITECTURE", font=_get_font("Poppins-Bold", _s(10)), fill=c_primary)
            draw.text((x2 - _s(130), y1 + _s(17)), "LTV 3.8X", font=_get_font("Poppins-Bold", _s(10)), fill=c_accent)
            
            b1_y1 = y1 + _s(44)
            b1_y2 = b1_y1 + _s(96)
            draw.rounded_rectangle([x1 + _s(20), b1_y1, x2 - _s(20), b1_y2], radius=_s(12), fill=(245, 247, 252, 255), outline=(220, 226, 238, 255), width=_s(1))
            draw.text((x1 + _s(32), b1_y1 + _s(12)), "ORDER #1: THE SALE", font=_get_font("Poppins-Bold", _s(12)), fill=c_primary)
            draw.text((x1 + _s(32), b1_y1 + _s(34)), "Heavy discounts · High acquisition spend", font=_get_font("Poppins-Regular", _s(10)), fill=(100, 116, 139))
            draw.text((x1 + _s(32), b1_y1 + _s(56)), "CAC: $45-$80 | Margin: Discounted", font=_get_font("Poppins-SemiBold", _s(11)), fill=c_primary)
            
            draw.line([(cx, b1_y2 + _s(8)), (cx, b1_y2 + _s(46))], fill=c_primary, width=_s(2))
            draw.polygon([(cx - _s(5), b1_y2 + _s(46)), (cx + _s(5), b1_y2 + _s(46)), (cx, b1_y2 + _s(54))], fill=c_primary)
            draw.text((cx + _s(14), b1_y2 + _s(20)), "Sub-3s Checkout & Support", font=_get_font("Poppins-Medium", _s(10)), fill=c_accent)
            
            b2_y1 = b1_y2 + _s(58)
            b2_y2 = b2_y1 + _s(96)
            draw.rounded_rectangle([x1 + _s(20), b2_y1, x2 - _s(20), b2_y2], radius=_s(12), fill=(255, 248, 244, 255), outline=c_accent, width=_s(2))
            draw.text((x1 + _s(32), b2_y1 + _s(12)), "ORDER #2+: THE CUSTOMER", font=_get_font("Poppins-Bold", _s(12)), fill=c_accent)
            draw.text((x1 + _s(32), b2_y1 + _s(34)), "Full margin repeat buyer · Direct return", font=_get_font("Poppins-Regular", _s(10)), fill=(100, 116, 139))
            draw.text((x1 + _s(32), b2_y1 + _s(56)), "CAC: $0.00 | Repeat Margin: 100%", font=_get_font("Poppins-Bold", _s(11)), fill=c_accent)
            
            loop_y = b2_y2 + _s(14)
            draw.text((x1 + _s(24), loop_y), "Compounding LTV Flywheel", font=_get_font("Poppins-Bold", _s(10)), fill=c_primary)
            draw.text((x1 + _s(24), loop_y + _s(18)), "Earned by UX, speed & reliability.", font=_get_font("Poppins-Medium", _s(9)), fill=(100, 116, 139))

    elif layout == "stopwatch":
        r = _s(110)
        draw.ellipse([cx - r, cy - r, cx + r, cy + r], outline=c_primary, width=_s(4))
        draw.arc([cx - r, cy - r, cx + r, cy + r], start=270, end=45, fill=c_accent, width=_s(8))
        draw.text((cx - _s(54), cy - _s(24)), "< 3.0s", font=_get_font("Poppins-Bold", _s(32)), fill=c_accent)
        draw.text((cx - _s(58), cy + _s(26)), "LOAD TIME", font=_get_font("Poppins-Bold", _s(14)), fill=c_primary)

    elif layout == "festival_greeting":
        d_r = _s(40)
        for offset in (-_s(140), 0, _s(140)):
            dx = cx + offset
            dy = cy + _s(20)
            draw.chord([dx - d_r, dy - _s(10), dx + d_r, dy + _s(40)], start=0, end=180, fill=c_accent)
            draw.polygon([(dx, dy - _s(36)), (dx - _s(12), dy - _s(6)), (dx + _s(12), dy - _s(6))], fill="#FFB020")
        draw.text((cx - _s(110), cy + _s(90)), "JOY · PROSPERITY · LIGHT", font=_get_font("Poppins-Bold", _s(14)), fill=c_primary)

    elif layout in ("checklist_card", "product_wireframe_callouts"):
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
