"""Gold-Standard Reference Renderer for NCode Social Autopilot.

Renders 2x supersampled editorial quote cards and vector diagram layouts matching
the craft quality bar set by the reference design (assets/example.png).
"""
import math
import os
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageFilter

ROOT = Path(__file__).resolve().parent.parent

# Brand Palettes
PALETTES = {
    "A": {
        "name": "Website Light",
        "bg_top": "#FFE8DE",
        "bg_bottom": "#FFFFFF",
        "card_bg": "#FFFFFF",
        "primary": "#0C1962",    # Deep Navy
        "accent": "#FF5B2E",     # Vibrant Orange
        "support": "#4A5568",    # Slate Support
        "pill_bg": "rgba(255, 91, 46, 0.12)",
        "sky": "#289DF2",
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
        "pill_bg": "rgba(0, 229, 255, 0.15)",
        "coral": "#FF5440",
        "amber": "#FFB020",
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


def render_reference_portrait(
    headline: str = "Build for the",
    accent_word: str = "second",
    headline_line2: str = "purchase.",
    hook: str = "A sale doesn't create customers.",
    kicker: str = "ECOMMERCE · RETENTION",
    supporting: str = "Discounts buy one order. Trust, tracking and support earn the next.",
    cta_text: str = "ncodetechnologies.com",
    palette_key: str = "A",
    output_path: Path = None,
) -> Image.Image:
    """Render a 1080x1350 portrait reference card with 2x supersampling."""
    W, H = 1080, 1350
    SCALE = 2
    sw, sh = W * SCALE, H * SCALE

    def _s(val: float) -> int:
        return int(round(val * SCALE))

    pal = PALETTES.get(palette_key, PALETTES["A"])
    rgb_top = _hex_to_rgb(pal["bg_top"])
    rgb_bottom = _hex_to_rgb(pal["bg_bottom"])
    c_primary = pal["primary"]
    c_accent = pal["accent"]

    # 1. Base Gradient Canvas
    img = Image.new("RGBA", (sw, sh), rgb_bottom)
    draw = ImageDraw.Draw(img)

    for y in range(sh):
        t = y / float(sh)
        r = int(rgb_top[0] * (1 - t) + rgb_bottom[0] * t)
        g = int(rgb_top[1] * (1 - t) + rgb_bottom[1] * t)
        b = int(rgb_top[2] * (1 - t) + rgb_bottom[2] * t)
        draw.line([(0, y), (sw, y)], fill=(r, g, b, 255))

    # Soft ambient peach depth orbs
    orb_layer = Image.new("RGBA", (sw, sh), (0, 0, 0, 0))
    orb_draw = ImageDraw.Draw(orb_layer)
    if palette_key == "A":
        orb_draw.ellipse([_s(-100), _s(-100), _s(500), _s(500)], fill=(255, 232, 222, 120))
        orb_draw.ellipse([sw - _s(400), sh - _s(500), sw + _s(200), sh + _s(100)], fill=(255, 232, 222, 90))
    else:
        orb_draw.ellipse([_s(-100), _s(-100), _s(600), _s(600)], fill=(14, 21, 43, 180))
        orb_draw.ellipse([sw - _s(500), sh - _s(600), sw + _s(200), sh + _s(100)], fill=(0, 229, 255, 25))
    orb_layer = orb_layer.filter(ImageFilter.GaussianBlur(radius=_s(40)))
    img.alpha_composite(orb_layer)
    draw = ImageDraw.Draw(img)

    # Margins
    margin_x = _s(72)
    top_y = _s(72)

    # 2. Logo Top-Left (real logo)
    logo_path = ROOT / "assets" / ("NCode-logo-dark.png" if palette_key == "B" else "NCode-logo.png")
    if logo_path.exists():
        try:
            with Image.open(logo_path) as logo_im:
                logo_h = _s(46)
                logo_w = int(logo_im.width * (logo_h / logo_im.height))
                logo_resized = logo_im.convert("RGBA").resize((logo_w, logo_h), Image.Resampling.LANCZOS)
                img.alpha_composite(logo_resized, (margin_x, top_y))
        except Exception:
            pass

    # 3. Kicker Pill Top-Right
    f_kicker = _get_font("Poppins-Bold", _s(13))
    kicker_text = f"● {kicker.upper()}"
    bbox_k = f_kicker.getbbox(kicker_text)
    kw = bbox_k[2] - bbox_k[0] + _s(24)
    kh = _s(28)
    kx = sw - margin_x - kw
    ky = top_y + _s(8)

    pill_bg = (255, 91, 46, 28) if palette_key == "A" else (0, 229, 255, 35)
    pill_border = (255, 91, 46, 60) if palette_key == "A" else (0, 229, 255, 70)
    pill_im = Image.new("RGBA", (kw, kh), (0, 0, 0, 0))
    pdraw = ImageDraw.Draw(pill_im)
    pdraw.rounded_rectangle([0, 0, kw, kh], radius=_s(14), fill=pill_bg, outline=pill_border, width=_s(1))
    pdraw.text((_s(12), _s(6)), kicker_text, font=f_kicker, fill=c_accent)
    img.alpha_composite(pill_im, (kx, ky))

    # 4. Hook Line
    f_hook = _get_font("Poppins-Medium", _s(16))
    hook_y = top_y + _s(100)
    draw.text((margin_x, hook_y), f"● {hook}", font=f_hook, fill=c_primary)

    # 5. Headline (Huge, Bold, Accent Word)
    f_headline = _get_font("Poppins-Bold", _s(54))
    h_y = hook_y + _s(44)
    draw.text((margin_x, h_y), headline, font=f_headline, fill=c_primary)

    # Line 2 with accent word
    h_y2 = h_y + _s(68)
    bbox_acc = f_headline.getbbox(accent_word)
    acc_w = bbox_acc[2] - bbox_acc[0]
    draw.text((margin_x, h_y2), accent_word, font=f_headline, fill=c_accent)
    draw.text((margin_x + acc_w + _s(14), h_y2), headline_line2, font=f_headline, fill=c_primary)

    # Signature Accent Underline Bar
    bar_y = h_y2 + _s(74)
    draw.rounded_rectangle([margin_x, bar_y, margin_x + _s(88), bar_y + _s(6)], radius=_s(3), fill=c_accent)

    # 6. Elevated Vector Card (Floating with Gaussian shadow)
    card_x1 = margin_x
    card_x2 = sw - margin_x
    card_w = card_x2 - card_x1
    card_y1 = bar_y + _s(36)
    card_h = _s(540)
    card_y2 = card_y1 + card_h

    # Gaussian shadow
    shadow_pad = _s(24)
    shadow_img = Image.new("RGBA", (card_w + shadow_pad * 2, card_h + shadow_pad * 2), (0, 0, 0, 0))
    sdraw = ImageDraw.Draw(shadow_img)
    sdraw.rounded_rectangle(
        [shadow_pad, shadow_pad + _s(8), shadow_pad + card_w, shadow_pad + card_h + _s(8)],
        radius=_s(24),
        fill=(12, 24, 98, 30) if palette_key == "A" else (0, 0, 0, 140)
    )
    shadow_img = shadow_img.filter(ImageFilter.GaussianBlur(radius=_s(14)))
    img.alpha_composite(shadow_img, (card_x1 - shadow_pad, card_y1 - shadow_pad))

    # White elevated card
    card_bg_rgb = _hex_to_rgb(pal["card_bg"])
    draw.rounded_rectangle(
        [card_x1, card_y1, card_x2, card_y2],
        radius=_s(24),
        fill=(*card_bg_rgb, 255),
        outline=(255, 255, 255, 220) if palette_key == "A" else (30, 45, 80, 200),
        width=_s(1)
    )

    # Inside Card: Vector Storytelling Flywheel Loop
    cx1 = card_x1 + _s(180)
    cx2 = card_x2 - _s(180)
    cy_node = card_y1 + _s(220)
    node_r = _s(34)

    # Forward vector arc (Node 1 -> Node 2)
    arc_box = [cx1 - _s(40), cy_node - _s(130), cx2 + _s(40), cy_node + _s(90)]
    draw.arc(arc_box, start=185, end=355, fill=c_primary, width=_s(4))

    # Direction arrow
    draw.polygon([
        (cx2 - _s(10), cy_node - _s(130)),
        (cx2 + _s(14), cy_node - _s(118)),
        (cx2 - _s(6), cy_node - _s(104)),
    ], fill=c_primary)

    # Return vector arc (Node 2 -> Node 1)
    arc_box_ret = [cx1 - _s(30), cy_node - _s(80), cx2 + _s(30), cy_node + _s(140)]
    draw.arc(arc_box_ret, start=5, end=175, fill=c_accent, width=_s(3))

    # Node 1 (1: SALE)
    draw.ellipse([cx1 - node_r, cy_node - node_r, cx1 + node_r, cy_node + node_r], fill=c_primary)
    f_node_num = _get_font("Poppins-Bold", _s(18))
    f_node_lbl = _get_font("Poppins-Bold", _s(14))
    draw.text((cx1 - _s(6), cy_node - _s(12)), "1", font=f_node_num, fill="#FFFFFF")
    draw.text((cx1 - _s(22), cy_node + node_r + _s(14)), "SALE", font=f_node_lbl, fill=c_primary)

    # Node 2 (2: CUSTOMER)
    node2_r = _s(42)
    draw.ellipse([cx2 - node2_r - _s(6), cy_node - node2_r - _s(6), cx2 + node2_r + _s(6), cy_node + node2_r + _s(6)], outline=c_accent, width=_s(3))
    draw.ellipse([cx2 - node2_r, cy_node - node2_r, cx2 + node2_r, cy_node + node2_r], fill=c_primary)
    draw.text((cx2 - _s(7), cy_node - _s(13)), "2", font=f_node_num, fill="#FFFFFF")
    draw.text((cx2 - _s(44), cy_node + node2_r + _s(14)), "CUSTOMER", font=f_node_lbl, fill=c_accent)

    # Loop takeaway pill
    f_loop = _get_font("Poppins-Medium", _s(13))
    draw.text((sw // 2 - _s(54), cy_node + _s(154)), "repeat purchase loop", font=f_loop, fill=c_accent)

    # 7. Supporting Line
    f_supp = _get_font("Poppins-Regular", _s(18))
    supp_y = card_y2 + _s(36)
    draw.text((margin_x, supp_y), supporting, font=f_supp, fill=pal["support"])

    # 8. Bottom Action Bar
    f_btn = _get_font("Poppins-SemiBold", _s(15))
    btn_y = sh - top_y - _s(52)
    btn_w = _s(250)
    btn_h = _s(48)
    draw.rounded_rectangle(
        [margin_x, btn_y, margin_x + btn_w, btn_y + btn_h],
        radius=_s(24),
        fill=c_primary
    )
    draw.text((margin_x + _s(26), btn_y + _s(12)), cta_text, font=f_btn, fill="#FFFFFF")
    # Vector arrow in button
    arr_x = margin_x + btn_w - _s(36)
    arr_y = btn_y + _s(24)
    draw.line([(arr_x - _s(12), arr_y), (arr_x, arr_y)], fill="#FFFFFF", width=_s(2))
    draw.polygon([(arr_x, arr_y - _s(4)), (arr_x + _s(6), arr_y), (arr_x, arr_y + _s(4))], fill="#FFFFFF")

    # Right footer handle
    f_handle = _get_font("Poppins-Medium", _s(14))
    draw.text((sw - margin_x - _s(210), btn_y + _s(14)), "@ncodetechnologiesinc", font=f_handle, fill=pal["support"])

    # Final downsample from 2x
    final_img = img.resize((W, H), Image.Resampling.LANCZOS)
    if output_path:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        final_img.convert("RGB").save(str(output_path), "JPEG", quality=98)
    return final_img


def render_reference_banner(
    headline: str = "Build for the second purchase.",
    hook: str = "A sale doesn't create customers.",
    kicker: str = "ECOMMERCE · RETENTION",
    supporting: str = "Discounts buy one order. Trust and post-purchase care earn the next ten.",
    cta_text: str = "ncodetechnologies.com",
    palette_key: str = "A",
    output_path: Path = None,
) -> Image.Image:
    """Render a 1600x900 landscape banner reference card for X (Twitter)."""
    W, H = 1600, 900
    SCALE = 2
    sw, sh = W * SCALE, H * SCALE

    def _s(val: float) -> int:
        return int(round(val * SCALE))

    pal = PALETTES.get(palette_key, PALETTES["A"])
    rgb_top = _hex_to_rgb(pal["bg_top"])
    rgb_bottom = _hex_to_rgb(pal["bg_bottom"])
    c_primary = pal["primary"]
    c_accent = pal["accent"]

    img = Image.new("RGBA", (sw, sh), rgb_bottom)
    draw = ImageDraw.Draw(img)

    for y in range(sh):
        t = y / float(sh)
        r = int(rgb_top[0] * (1 - t) + rgb_bottom[0] * t)
        g = int(rgb_top[1] * (1 - t) + rgb_bottom[1] * t)
        b = int(rgb_top[2] * (1 - t) + rgb_bottom[2] * t)
        draw.line([(0, y), (sw, y)], fill=(r, g, b, 255))

    margin_x = _s(96)
    top_y = _s(72)

    # Logo Top-Left
    logo_path = ROOT / "assets" / ("NCode-logo-dark.png" if palette_key == "B" else "NCode-logo.png")
    if logo_path.exists():
        try:
            with Image.open(logo_path) as logo_im:
                logo_h = _s(54)
                logo_w = int(logo_im.width * (logo_h / logo_im.height))
                logo_resized = logo_im.convert("RGBA").resize((logo_w, logo_h), Image.Resampling.LANCZOS)
                img.alpha_composite(logo_resized, (margin_x, top_y))
        except Exception:
            pass

    # Kicker Pill
    f_kicker = _get_font("Poppins-Bold", _s(14))
    kicker_text = f"● {kicker.upper()}"
    bbox_k = f_kicker.getbbox(kicker_text)
    kw = bbox_k[2] - bbox_k[0] + _s(28)
    kh = _s(34)
    kx = sw - margin_x - kw
    ky = top_y + _s(8)

    pill_bg = (255, 91, 46, 28)
    pill_border = (255, 91, 46, 60)
    pill_im = Image.new("RGBA", (kw, kh), (0, 0, 0, 0))
    pdraw = ImageDraw.Draw(pill_im)
    pdraw.rounded_rectangle([0, 0, kw, kh], radius=_s(17), fill=pill_bg, outline=pill_border, width=_s(1))
    pdraw.text((_s(14), _s(8)), kicker_text, font=f_kicker, fill=c_accent)
    img.alpha_composite(pill_im, (kx, ky))

    # Split Canvas: Left 55% Text, Right 45% Hero Diagram Card
    left_w = _s(800)

    # Hook
    f_hook = _get_font("Poppins-Medium", _s(18))
    hook_y = top_y + _s(130)
    draw.text((margin_x, hook_y), f"● {hook}", font=f_hook, fill=c_primary)

    # Headline
    f_headline = _get_font("Poppins-Bold", _s(56))
    h_y = hook_y + _s(50)
    draw.text((margin_x, h_y), "Build for the", font=f_headline, fill=c_primary)
    h_y2 = h_y + _s(74)
    bbox_acc = f_headline.getbbox("second")
    acc_w = bbox_acc[2] - bbox_acc[0]
    draw.text((margin_x, h_y2), "second", font=f_headline, fill=c_accent)
    draw.text((margin_x + acc_w + _s(16), h_y2), "purchase.", font=f_headline, fill=c_primary)

    bar_y = h_y2 + _s(78)
    draw.rounded_rectangle([margin_x, bar_y, margin_x + _s(96), bar_y + _s(6)], radius=_s(3), fill=c_accent)

    # Supporting
    f_supp = _get_font("Poppins-Regular", _s(20))
    supp_y = bar_y + _s(36)
    draw.text((margin_x, supp_y), supporting, font=f_supp, fill=pal["support"])

    # Bottom Button
    f_btn = _get_font("Poppins-SemiBold", _s(16))
    btn_y = sh - top_y - _s(60)
    btn_w = _s(270)
    btn_h = _s(54)
    draw.rounded_rectangle([margin_x, btn_y, margin_x + btn_w, btn_y + btn_h], radius=_s(27), fill=c_primary)
    draw.text((margin_x + _s(28), btn_y + _s(14)), cta_text, font=f_btn, fill="#FFFFFF")

    # Right Hero Card
    card_x1 = sw - margin_x - _s(540)
    card_x2 = sw - margin_x
    card_y1 = top_y + _s(120)
    card_y2 = sh - top_y - _s(60)
    card_w = card_x2 - card_x1
    card_h = card_y2 - card_y1

    shadow_pad = _s(24)
    shadow_img = Image.new("RGBA", (card_w + shadow_pad * 2, card_h + shadow_pad * 2), (0, 0, 0, 0))
    sdraw = ImageDraw.Draw(shadow_img)
    sdraw.rounded_rectangle([shadow_pad, shadow_pad + _s(8), shadow_pad + card_w, shadow_pad + card_h + _s(8)], radius=_s(24), fill=(12, 24, 98, 28))
    shadow_img = shadow_img.filter(ImageFilter.GaussianBlur(radius=_s(14)))
    img.alpha_composite(shadow_img, (card_x1 - shadow_pad, card_y1 - shadow_pad))

    card_bg_rgb = _hex_to_rgb(pal["card_bg"])
    draw.rounded_rectangle([card_x1, card_y1, card_x2, card_y2], radius=_s(24), fill=(*card_bg_rgb, 255), outline=(255, 255, 255, 220), width=_s(1))

    # Vector flywheel inside card
    cx1 = card_x1 + _s(120)
    cx2 = card_x2 - _s(120)
    cy_node = card_y1 + card_h // 2 - _s(20)
    node_r = _s(32)

    # Arc 1
    draw.arc([cx1 - _s(30), cy_node - _s(100), cx2 + _s(30), cy_node + _s(70)], start=185, end=355, fill=c_primary, width=_s(4))
    draw.polygon([(cx2 - _s(10), cy_node - _s(100)), (cx2 + _s(12), cy_node - _s(90)), (cx2 - _s(6), cy_node - _s(78))], fill=c_primary)

    # Arc 2 (return)
    draw.arc([cx1 - _s(20), cy_node - _s(60), cx2 + _s(20), cy_node + _s(110)], start=5, end=175, fill=c_accent, width=_s(3))

    # Nodes
    draw.ellipse([cx1 - node_r, cy_node - node_r, cx1 + node_r, cy_node + node_r], fill=c_primary)
    f_node_num = _get_font("Poppins-Bold", _s(18))
    draw.text((cx1 - _s(6), cy_node - _s(12)), "1", font=f_node_num, fill="#FFFFFF")
    draw.text((cx1 - _s(20), cy_node + node_r + _s(12)), "SALE", font=_get_font("Poppins-Bold", _s(13)), fill=c_primary)

    node2_r = _s(40)
    draw.ellipse([cx2 - node2_r - _s(6), cy_node - node2_r - _s(6), cx2 + node2_r + _s(6), cy_node + node2_r + _s(6)], outline=c_accent, width=_s(3))
    draw.ellipse([cx2 - node2_r, cy_node - node2_r, cx2 + node2_r, cy_node + node2_r], fill=c_primary)
    draw.text((cx2 - _s(7), cy_node - _s(13)), "2", font=f_node_num, fill="#FFFFFF")
    draw.text((cx2 - _s(40), cy_node + node2_r + _s(12)), "CUSTOMER", font=_get_font("Poppins-Bold", _s(13)), fill=c_accent)

    final_img = img.resize((W, H), Image.Resampling.LANCZOS)
    if output_path:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        final_img.convert("RGB").save(str(output_path), "JPEG", quality=98)
    return final_img


if __name__ == "__main__":
    ref_dir = ROOT / "reference"
    ref_dir.mkdir(parents=True, exist_ok=True)
    p_path = ref_dir / "portrait_reference.png"
    b_path = ref_dir / "banner_reference.png"

    print("Generating reference portrait (1080x1350)...")
    render_reference_portrait(output_path=p_path)
    print(f"Saved: {p_path}")

    print("Generating reference banner (1600x900)...")
    render_reference_banner(output_path=b_path)
    print(f"Saved: {b_path}")
