"""Character-Integrated Friction Checklist Renderer (1080x1350 @ 2x supersampling).

Combines a high-resolution executive cutout from assets/characters/ with an
asymmetric diagnostic checklist layout supporting NCode Technologies' 5 alternating
light/dark brand themes and verified company metrics (config/facts.yaml).
"""
from __future__ import annotations

import logging
from datetime import date
from pathlib import Path
from typing import Optional, Union

from PIL import Image, ImageDraw, ImageFilter, ImageFont

from src.templates.base import _wrap_text
from src.templates.themes import (
    BrandTheme,
    get_theme,
    load_verified_company_facts,
)

logger = logging.getLogger(__name__)

ROOT = Path(__file__).resolve().parent.parent.parent
W, H = 1080, 1350
S = 2  # 2x supersampling -> 2160 x 2700 canvas


def _s(v: float) -> int:
    return int(round(v * S))


def _font(name: str, size: int) -> ImageFont.FreeTypeFont:
    candidates = [
        ROOT / "assets" / "fonts" / f"{name}.ttf",
        ROOT / "assets" / "fonts" / f"{name}.otf",
        ROOT / "assets" / "fonts" / "Poppins-Bold.ttf",
    ]
    for p in candidates:
        if p.exists():
            try:
                return ImageFont.truetype(str(p), _s(size))
            except Exception:
                pass
    return ImageFont.load_default()


def _hex(h: str, alpha: int = 255) -> tuple[int, int, int, int]:
    h = h.lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), alpha)


def _hex_rgb(h: str) -> tuple[int, int, int]:
    h = h.lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


def _blend_on_surface(fg_hex: str, bg_rgb: tuple[int, int, int], alpha_float: float) -> tuple[int, int, int, int]:
    """Pre-blend a translucent accent tint onto an opaque surface color."""
    fr, fg_c, fb = _hex_rgb(fg_hex)
    br, bg_c, bb = bg_rgb
    r = int(round(fr * alpha_float + br * (1.0 - alpha_float)))
    g = int(round(fg_c * alpha_float + bg_c * (1.0 - alpha_float)))
    b = int(round(fb * alpha_float + bb * (1.0 - alpha_float)))
    return (r, g, b, 255)


def _rounded_mask(width: int, height: int, radius: int) -> Image.Image:
    mask = Image.new("L", (width, height), 0)
    md = ImageDraw.Draw(mask)
    md.rounded_rectangle([0, 0, width - 1, height - 1], radius=radius, fill=255)
    return mask


def _draw_bg(canvas: Image.Image, theme: BrandTheme) -> None:
    cw, ch = canvas.size
    draw = ImageDraw.Draw(canvas)
    top = _hex_rgb(theme.bg_top)
    bot = _hex_rgb(theme.bg_bottom)
    for y in range(ch):
        t = y / float(ch)
        r = int(top[0] * (1 - t) + bot[0] * t)
        g = int(top[1] * (1 - t) + bot[1] * t)
        b = int(top[2] * (1 - t) + bot[2] * t)
        draw.line([(0, y), (cw, y)], fill=(r, g, b, 255))

    # Subtle architectural grid matched to theme polarity
    grid = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    gd = ImageDraw.Draw(grid)
    step = _s(60)
    for x in range(0, cw, step):
        gd.line([(x, 0), (x, ch)], fill=theme.grid_rgba, width=1)
    for y in range(0, ch, step):
        gd.line([(0, y), (cw, y)], fill=theme.grid_rgba, width=1)
    canvas.alpha_composite(grid)

    # Ambient radial washes matching light or dark theme polarity
    glow = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    g_draw = ImageDraw.Draw(glow)
    g_draw.ellipse(
        [_s(620), _s(390), _s(1100), _s(1060)],
        fill=_hex(theme.glow_primary, theme.glow_primary_alpha),
    )
    g_draw.ellipse(
        [_s(-80), _s(120), _s(540), _s(520)],
        fill=_hex(theme.glow_secondary, theme.glow_secondary_alpha),
    )
    glow = glow.filter(ImageFilter.GaussianBlur(radius=_s(85)))
    canvas.alpha_composite(glow)


def _draw_checkout_wireframe_motif(canvas: Image.Image, theme: BrandTheme) -> None:
    """Draw subtle architectural eCommerce cart telemetry motif in top-right background."""
    cw, ch = canvas.size
    layer = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    ox, oy = _s(852), _s(200)
    base_alpha = 52 if theme.is_dark else 42
    col = _hex(theme.accent_secondary, base_alpha)
    col_soft = _hex(theme.accent_secondary, 26)
    w = _s(2.5)
    d.polygon(
        [(ox, oy), (ox + _s(138), oy + _s(12)), (ox + _s(120), oy + _s(86)), (ox + _s(18), oy + _s(86))],
        outline=col,
        width=w,
    )
    d.line([(ox + _s(48), oy + _s(5)), (ox + _s(48), oy + _s(86))], fill=col_soft, width=_s(1.5))
    d.line([(ox + _s(88), oy + _s(8)), (ox + _s(88), oy + _s(86))], fill=col_soft, width=_s(1.5))
    d.line([(ox - _s(26), oy - _s(22)), (ox - _s(6), oy - _s(22)), (ox + _s(18), oy + _s(86))], fill=col, width=w)
    d.ellipse([ox + _s(24), oy + _s(98), ox + _s(48), oy + _s(122)], outline=col, width=w)
    d.ellipse([ox + _s(92), oy + _s(98), ox + _s(116), oy + _s(122)], outline=col, width=w)
    d.arc([ox + _s(86), oy - _s(46), ox + _s(166), oy + _s(34)], start=270, end=360, fill=_hex(theme.accent_primary, 90), width=w)
    d.arc([ox + _s(100), oy - _s(32), ox + _s(152), oy + _s(20)], start=270, end=360, fill=_hex(theme.success, 95), width=w)
    canvas.alpha_composite(layer)


def _draw_check_glyph(draw: ImageDraw.ImageDraw, cx: int, cy: int, color: tuple[int, int, int, int]) -> None:
    pts = [
        (cx - _s(5), cy),
        (cx - _s(1.5), cy + _s(4)),
        (cx + _s(6), cy - _s(4.5)),
    ]
    draw.line(pts, fill=color, width=_s(2.2), joint="curve")


def render_character_checklist_post(
    out_path: Path,
    kicker: str = "FRICTION CHECKLIST · CART RECOVERY",
    headline_line1: str = "3 Checkout Leaks",
    headline_line2_prefix: str = "to Seal Before ",
    headline_highlight: str = "Q1",
    hook_text: str = "Cart recovery starts with transparent shipping. Shoppers don't abandon products — they abandon surprise friction.",
    date_tag: str = "DEC 02 · Q1 AUDIT",
    character_path: Optional[Path] = None,
    checklist_items: Optional[list[dict[str, str]]] = None,
    theme: Optional[Union[str, date, BrandTheme]] = "peach_editorial",
    item_tag_prefix: str = "CHECKOUT LEAK",
    show_cart_motif: Optional[bool] = None,
) -> Path:
    """Render 1080x1350 character-integrated diagnostic checklist post using any BrandTheme."""
    th = get_theme(theme)
    facts = load_verified_company_facts()

    items = checklist_items or [
        {
            "num": "01",
            "color": th.accent_primary,
            "status": "SEALED",
            "title": "Hidden Shipping & Tax Fees",
            "desc": "Show real-time shipping & taxes before checkout begins.",
            "pill": "SPEED  ·  Upfront Cost Estimator",
        },
        {
            "num": "02",
            "color": th.accent_tertiary,
            "status": "SEALED",
            "title": "Forced Account Creation",
            "desc": "Enable 1-tap guest checkout with instant OTP verification.",
            "pill": "SIMPLICITY  ·  Guest Express Flow",
        },
        {
            "num": "03",
            "color": th.success,
            "status": "SEALED",
            "title": "Slow Mobile Gateway Handoff",
            "desc": "Keep mobile payment transitions cleanly fast with trust badges.",
            "pill": "TRUST  ·  Verified Express Checkout",
        },
    ]

    canvas = Image.new("RGBA", (_s(W), _s(H)), (*_hex_rgb(th.bg_top), 255))
    _draw_bg(canvas, th)
    use_cart = show_cart_motif if show_cart_motif is not None else ("checkout" in item_tag_prefix.lower() or "cart" in kicker.lower())
    if use_cart:
        _draw_checkout_wireframe_motif(canvas, th)
    draw = ImageDraw.Draw(canvas)

    # ── 1. TOP HEADER STRIP (y: 52..114) ────────────────────────────────────
    # Prefer official horizontal NCode logo for crisp brand fidelity (matches real IG posts)
    horiz_name = "NCode-logo-dark.png" if th.logo_variant == "dark" else "NCode-logo.png"
    horiz_path = ROOT / "assets" / horiz_name
    pasted_horiz = False
    if horiz_path.exists():
        try:
            with Image.open(horiz_path) as hl:
                limg = hl.convert("RGBA")
                bbox = limg.getbbox()
                if bbox:
                    limg = limg.crop(bbox)
                target_h = _s(58)
                target_w = int(round(target_h * (limg.width / limg.height)))
                limg = limg.resize((target_w, target_h), Image.Resampling.LANCZOS)
                canvas.alpha_composite(limg, (_s(64), _s(50)))
                pasted_horiz = True
        except Exception:
            pasted_horiz = False

    if not pasted_horiz:
        logo_box = [_s(64), _s(54), _s(118), _s(108)]
        draw.rounded_rectangle(logo_box, radius=_s(14), fill=(255, 255, 255, 255))
        logo_path = ROOT / "assets" / "logo.png"
        if logo_path.exists():
            try:
                logo = Image.open(logo_path).convert("RGBA")
                logo.thumbnail((_s(42), _s(42)), Image.Resampling.LANCZOS)
                lx = _s(64) + (_s(54) - logo.width) // 2
                ly = _s(54) + (_s(54) - logo.height) // 2
                canvas.alpha_composite(logo, (lx, ly))
            except Exception:
                pass
        f_brand = _font("Poppins-Bold", 20)
        f_sub = _font("DMSans-Variable", 13)
        draw.text((_s(134), _s(58)), "NCode Technologies", font=f_brand, fill=_hex(th.text_primary))
        draw.text((_s(134), _s(86)), f"ECOMMERCE ARCHITECTURE  ·  {facts['certification']}", font=f_sub, fill=_hex(th.accent_secondary))

    f_tag = _font("Poppins-SemiBold", 13)
    pill_box = [_s(812), _s(60), _s(1016), _s(98)]
    pill_surface = _blend_on_surface(th.accent_primary, _hex_rgb(th.card_bg), 0.08 if not th.is_dark else 0.14)
    draw.rounded_rectangle(
        pill_box,
        radius=_s(19),
        fill=pill_surface,
        outline=_hex(th.accent_primary if not th.is_dark else th.card_border),
        width=_s(1.5),
    )
    draw.ellipse([_s(830), _s(74), _s(840), _s(84)], fill=_hex(th.success))
    draw.text(
        (_s(850), _s(70)),
        date_tag,
        font=f_tag,
        fill=_hex(th.accent_primary if not th.is_dark else th.text_secondary),
    )

    draw.line([(_s(64), _s(128)), (_s(1016), _s(128))], fill=_hex(th.card_border), width=_s(1.2))

    # ── 2. HERO TYPOGRAPHY ZONE (y: 152..424) ───────────────────────────────
    draw.rounded_rectangle([_s(64), _s(154), _s(70), _s(178)], radius=_s(3), fill=_hex(th.accent_primary))
    f_kicker = _font("Poppins-SemiBold", 15)
    draw.text((_s(84), _s(154)), kicker.upper(), font=f_kicker, fill=_hex(th.accent_primary))

    head_size = 54 if max(len(headline_line1), len(headline_line2_prefix + headline_highlight)) > 19 else 62
    f_head = _font("Poppins-Bold", head_size)
    draw.text((_s(64), _s(192)), headline_line1, font=f_head, fill=_hex(th.text_primary))

    y_line2 = _s(264)
    draw.text((_s(64), y_line2), headline_line2_prefix, font=f_head, fill=_hex(th.text_primary))
    bbox_pref = draw.textbbox((_s(64), y_line2), headline_line2_prefix, font=f_head)
    hx = bbox_pref[2]
    bbox_hi = draw.textbbox((hx, y_line2), headline_highlight, font=f_head)
    draw.rounded_rectangle(
        [bbox_hi[0] - _s(4), bbox_hi[3] + _s(4), bbox_hi[2] + _s(6), bbox_hi[3] + _s(11)],
        radius=_s(4),
        fill=_hex(th.accent_primary),
    )
    draw.text((hx, y_line2), headline_highlight, font=f_head, fill=_hex(th.accent_primary))

    f_hook = _font("Poppins-Regular", 21)
    hook_lines = _wrap_text(draw, f"“{hook_text}”", f_hook, _s(760))[:2]
    hy = _s(354)
    for ln in hook_lines:
        draw.text((_s(64), hy), ln, font=f_hook, fill=_hex(th.text_secondary))
        hy += _s(31)

    # ── 3. MAIN SPLIT STAGE: LEFT CHECKLIST (x: 64..642) ────────────────────
    spine = Image.new("RGBA", (_s(W), _s(H)), (0, 0, 0, 0))
    sp_draw = ImageDraw.Draw(spine)
    sp_col = _hex(th.accent_primary if not th.is_dark else th.accent_secondary, 95)
    sp_draw.line([(_s(98), _s(540)), (_s(98), _s(1090))], fill=sp_col, width=_s(2.5))
    canvas.alpha_composite(spine)

    card_bg_rgb = _hex_rgb(th.card_bg)
    card_x0, card_x1 = _s(64), _s(642)
    card_h = _s(222)
    gap_y = _s(28)
    start_y = _s(458)  # Ends cleanly at 1180

    f_num = _font("Poppins-Bold", 19)
    f_stat = _font("Poppins-Bold", 12)
    f_title = _font("Poppins-Bold", 25)
    f_desc = _font("Poppins-Regular", 17)
    f_pill = _font("Poppins-SemiBold", 13)
    f_tag_sm = _font("Poppins-SemiBold", 12)

    for idx, item in enumerate(items[:3]):
        cy0 = start_y + idx * (card_h + gap_y)
        cy1 = cy0 + card_h
        col_hex = item["color"]

        if not th.is_dark:
            # Soft ambient drop shadow on light backgrounds
            shadow = Image.new("RGBA", (_s(W), _s(H)), (0, 0, 0, 0))
            sd = ImageDraw.Draw(shadow)
            sd.rounded_rectangle(
                [card_x0 + _s(3), cy0 + _s(8), card_x1 + _s(3), cy1 + _s(10)],
                radius=_s(20),
                fill=(12, 25, 98, 18),
            )
            shadow = shadow.filter(ImageFilter.GaussianBlur(radius=_s(10)))
            canvas.alpha_composite(shadow)

        card_layer = Image.new("RGBA", (_s(W), _s(H)), (0, 0, 0, 0))
        cd = ImageDraw.Draw(card_layer)
        cd.rounded_rectangle(
            [card_x0, cy0, card_x1, cy1],
            radius=_s(20),
            fill=(*card_bg_rgb, 245 if th.is_dark else 255),
            outline=_hex(th.card_border, 240),
            width=_s(1.6),
        )
        cd.rounded_rectangle(
            [card_x0, cy0 + _s(18), card_x0 + _s(6), cy1 - _s(18)],
            radius=_s(3),
            fill=_hex(col_hex),
        )
        canvas.alpha_composite(card_layer)
        draw = ImageDraw.Draw(canvas)

        # Number badge
        nx, ny = card_x0 + _s(26), cy0 + _s(24)
        num_fill = _blend_on_surface(col_hex, card_bg_rgb, 0.14)
        draw.rounded_rectangle(
            [nx, ny, nx + _s(48), ny + _s(36)],
            radius=_s(10),
            fill=num_fill,
            outline=_hex(col_hex),
            width=_s(1.5),
        )
        nb = draw.textbbox((0, 0), item["num"], font=f_num)
        nw, nh = nb[2] - nb[0], nb[3] - nb[1]
        draw.text(
            (nx + (_s(48) - nw) // 2, ny + (_s(36) - nh) // 2 - _s(3)),
            item["num"],
            font=f_num,
            fill=_hex(col_hex),
        )
        draw.text((nx + _s(60), ny + _s(10)), f"{item_tag_prefix} {item['num']}", font=f_tag_sm, fill=_hex(th.text_muted))

        # Status badge
        stat_txt = item["status"]
        sb = draw.textbbox((0, 0), stat_txt, font=f_stat)
        sw = sb[2] - sb[0] + _s(40)
        sx0 = card_x1 - _s(24) - sw
        sy0 = cy0 + _s(26)
        stat_fill = _blend_on_surface(th.success, card_bg_rgb, 0.12)
        draw.rounded_rectangle(
            [sx0, sy0, sx0 + sw, sy0 + _s(30)],
            radius=_s(15),
            fill=stat_fill,
            outline=_hex(th.success),
            width=_s(1.2),
        )
        _draw_check_glyph(draw, sx0 + _s(16), sy0 + _s(15), _hex(th.success))
        draw.text((sx0 + _s(30), sy0 + _s(7)), stat_txt, font=f_stat, fill=_hex(th.success))

        # Title & Description
        draw.text((card_x0 + _s(26), cy0 + _s(78)), item["title"], font=f_title, fill=_hex(th.text_primary))
        d_lines = _wrap_text(draw, item["desc"], f_desc, card_x1 - card_x0 - _s(52))[:2]
        dy = cy0 + _s(120)
        for dl in d_lines:
            draw.text((card_x0 + _s(26), dy), dl, font=f_desc, fill=_hex(th.text_secondary))
            dy += _s(24)

        # Bottom micro-pill
        pb = draw.textbbox((0, 0), item["pill"], font=f_pill)
        pw = pb[2] - pb[0] + _s(28)
        px0 = card_x0 + _s(26)
        py0 = cy1 - _s(44)
        pill_col = th.accent_secondary
        pill_fill = _blend_on_surface(pill_col, card_bg_rgb, 0.08 if not th.is_dark else 0.12)
        draw.rounded_rectangle(
            [px0, py0, px0 + pw, py0 + _s(28)],
            radius=_s(9),
            fill=pill_fill,
            outline=_hex(pill_col),
            width=_s(1.1),
        )
        draw.text((px0 + _s(14), py0 + _s(5)), item["pill"], font=f_pill, fill=_hex(pill_col))

    # ── 4. RIGHT STAGE: HIGH-RES EXECUTIVE STAGE CARD (x: 668..1016, y: 458..1180)
    rx0, ry0, rx1, ry1 = _s(668), _s(458), _s(1016), _s(1180)
    rw, rh = rx1 - rx0, ry1 - ry0

    if not th.is_dark:
        rshadow = Image.new("RGBA", (_s(W), _s(H)), (0, 0, 0, 0))
        rsd = ImageDraw.Draw(rshadow)
        rsd.rounded_rectangle(
            [rx0 + _s(4), ry0 + _s(10), rx1 + _s(4), ry1 + _s(12)],
            radius=_s(22),
            fill=(12, 25, 98, 20),
        )
        rshadow = rshadow.filter(ImageFilter.GaussianBlur(radius=_s(12)))
        canvas.alpha_composite(rshadow)

    stage_rgb = _hex_rgb(th.stage_bg)
    dock_rgb = _hex_rgb(th.stage_dock_bg)
    stage_card = Image.new("RGBA", (rw, rh), (*stage_rgb, 255))
    sc_draw = ImageDraw.Draw(stage_card)

    # Soft studio aura behind character
    back_glow = Image.new("RGBA", (rw, rh), (0, 0, 0, 0))
    bgd = ImageDraw.Draw(back_glow)
    bgd.ellipse([_s(30), _s(25), rw - _s(30), _s(385)], fill=_hex(th.glow_primary, 48))
    bgd.ellipse([_s(55), _s(55), rw - _s(55), _s(350)], fill=_hex(th.glow_secondary, 32))
    back_glow = back_glow.filter(ImageFilter.GaussianBlur(radius=_s(45)))
    stage_card.alpha_composite(back_glow)

    # Top-left micro-tag inside stage
    f_stage_tag = _font("Poppins-SemiBold", 11)
    tag_col = th.accent_secondary if th.is_dark else th.accent_primary
    sc_draw.rounded_rectangle(
        [_s(18), _s(18), _s(154), _s(44)],
        radius=_s(10),
        fill=_blend_on_surface(tag_col, stage_rgb, 0.12),
        outline=_hex(tag_col),
        width=_s(1),
    )
    sc_draw.ellipse([_s(28), _s(27), _s(36), _s(35)], fill=_hex(th.success))
    sc_draw.text((_s(43), _s(24)), "LEADERSHIP BRIEF", font=f_stage_tag, fill=_hex(tag_col))

    # High-res studio desk cutout
    char_file = character_path or (ROOT / "assets" / "characters" / "ashish_desk_cutout.png")
    split_y = _s(426)
    if char_file.exists():
        char_img = Image.open(char_file).convert("RGBA")
        target_w = rw
        scale = target_w / float(char_img.width)
        target_h = int(round(char_img.height * scale))
        char_resized = char_img.resize((target_w, target_h), Image.Resampling.LANCZOS)
        char_y_rel = split_y - target_h
        stage_card.alpha_composite(char_resized, (0, char_y_rel))

    # Sleek divider separating portrait and verified company dock
    sc_draw = ImageDraw.Draw(stage_card)
    sc_draw.rectangle([0, split_y, rw, rh], fill=(*dock_rgb, 255))
    sc_draw.line([(0, split_y), (rw, split_y)], fill=_hex(th.accent_primary if not th.is_dark else th.accent_secondary, 210), width=_s(2.5))

    # Executive Name & Role
    f_exec = _font("Poppins-Bold", 20)
    f_role = _font("Poppins-Medium", 13)
    sc_draw.text((_s(22), split_y + _s(18)), "Ashish Shah", font=f_exec, fill=_hex(th.text_primary))
    sc_draw.text((_s(22), split_y + _s(46)), "Managing Director · NCode Technologies", font=f_role, fill=_hex(th.text_muted))

    sc_draw.line([(_s(22), split_y + _s(76)), (rw - _s(22), split_y + _s(76))], fill=_hex(th.card_border), width=_s(1))

    # Verified Company Track Record (strictly from config/facts.yaml)
    f_kpi_lbl = _font("Poppins-SemiBold", 11)
    f_kpi_num = _font("Poppins-Bold", 34)
    f_kpi_sub = _font("Poppins-SemiBold", 13)
    sc_draw.text((_s(22), split_y + _s(88)), "VERIFIED DELIVERY TRACK RECORD", font=f_kpi_lbl, fill=_hex(th.accent_primary))
    sc_draw.text((_s(22), split_y + _s(108)), facts["projects_delivered"], font=f_kpi_num, fill=_hex(th.text_primary if not th.is_dark else th.success))
    sc_draw.text((_s(138), split_y + _s(122)), "Systems Delivered", font=f_kpi_sub, fill=_hex(th.text_secondary))

    # Three crisp principle telemetry rows
    f_bar_txt = _font("Poppins-SemiBold", 12)
    f_bar_val = _font("Poppins-Bold", 12)
    bars = [
        ("Speed Matters", "Sub-1.5s UX", th.accent_primary),
        ("Simplicity Scales", "1-Tap Flow", th.accent_tertiary),
        ("Engineers", f"{facts['team_size']} In-House", th.success),
    ]
    by = split_y + _s(168)
    row_bg = _hex_rgb(th.card_bg_alt)
    for b_title, b_val, b_col in bars:
        sc_draw.rounded_rectangle(
            [_s(22), by, rw - _s(22), by + _s(34)],
            radius=_s(10),
            fill=(*row_bg, 255),
            outline=_hex(th.card_border),
            width=_s(1),
        )
        sc_draw.ellipse([_s(34), by + _s(13), _s(42), by + _s(21)], fill=_hex(b_col))
        sc_draw.text((_s(52), by + _s(9)), b_title, font=f_bar_txt, fill=_hex(th.text_primary))
        vb = sc_draw.textbbox((0, 0), b_val, font=f_bar_val)
        sc_draw.text((rw - _s(34) - (vb[2] - vb[0]), by + _s(9)), b_val, font=f_bar_val, fill=_hex(b_col))
        by += _s(42)

    mask = _rounded_mask(rw, rh, _s(22))
    canvas.paste(stage_card, (rx0, ry0), mask)

    draw = ImageDraw.Draw(canvas)
    draw.rounded_rectangle([rx0, ry0, rx1, ry1], radius=_s(22), outline=_hex(th.card_border), width=_s(1.6))

    # ── 5. BOTTOM FOOTER BAR (y: 1212..1284) matching real IG account CTA ────
    f_foot_btn = _font("Poppins-Bold", 15)
    f_foot_txt = _font("Poppins-Medium", 14)
    draw.rounded_rectangle(
        [_s(64), _s(1212), _s(1016), _s(1284)],
        radius=_s(18),
        fill=(*_hex_rgb(th.footer_bg), 255),
        outline=_hex(th.footer_border),
        width=_s(1.5),
    )
    # Navy / Accent pill button matching real IG posts
    draw.rounded_rectangle(
        [_s(78), _s(1224), _s(348), _s(1272)],
        radius=_s(24),
        fill=_hex(th.pill_bg),
    )
    draw.text((_s(104), _s(1238)), f"{facts['domain']}  ->", font=f_foot_btn, fill=_hex(th.pill_text))
    draw.text((_s(374), _s(1239)), f"{facts['certification']} Certified  ·  {facts['years_in_business']} Years", font=f_foot_txt, fill=_hex(th.text_muted))
    hb = draw.textbbox((0, 0), facts["handle"], font=f_foot_btn)
    draw.text((_s(992) - (hb[2] - hb[0]), _s(1238)), facts["handle"], font=f_foot_btn, fill=_hex(th.text_primary))

    final_rgb = canvas.resize((W, H), Image.Resampling.LANCZOS).convert("RGB")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    final_rgb.save(out_path, format="JPEG", quality=95, optimize=True)
    logger.info("Character checklist artwork saved [%s]: %s (%d KB)", th.key, out_path, out_path.stat().st_size // 1024)
    return out_path
