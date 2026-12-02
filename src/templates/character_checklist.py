"""Character-Integrated Friction Checklist Renderer (1080x1350 @ 2x supersampling).

Combines an executive studio cutout from assets/characters/ with an asymmetric
Obsidian Tech diagnostic checklist layout tailored to the post's graphic idea.
"""
from __future__ import annotations

import logging
from pathlib import Path
from typing import Optional

from PIL import Image, ImageDraw, ImageFilter, ImageFont

from src.templates.base import _wrap_text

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


def _blend_on_dark(fg_hex: str, bg_rgb: tuple[int, int, int], alpha_float: float) -> tuple[int, int, int, int]:
    """Pre-blend a translucent accent tint onto an opaque dark surface (safe for JPEG RGB export)."""
    fg = fg_hex.lstrip("#")
    fr, fg_c, fb = int(fg[0:2], 16), int(fg[2:4], 16), int(fg[4:6], 16)
    br, bg_c, bb = bg_rgb
    r = int(round(fr * alpha_float + br * (1.0 - alpha_float)))
    g = int(round(fg_c * alpha_float + bg_c * (1.0 - alpha_float)))
    b = int(round(fb * alpha_float + bb * (1.0 - alpha_float)))
    return (r, g, b, 255)


def _draw_bg(canvas: Image.Image) -> None:
    cw, ch = canvas.size
    draw = ImageDraw.Draw(canvas)
    top = (6, 10, 22)
    bot = (13, 22, 46)
    for y in range(ch):
        t = y / float(ch)
        r = int(top[0] * (1 - t) + bot[0] * t)
        g = int(top[1] * (1 - t) + bot[1] * t)
        b = int(top[2] * (1 - t) + bot[2] * t)
        draw.line([(0, y), (cw, y)], fill=(r, g, b, 255))

    # Subtle architectural CAD blueprint grid
    grid = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    gd = ImageDraw.Draw(grid)
    step = _s(60)
    for x in range(0, cw, step):
        gd.line([(x, 0), (x, ch)], fill=(255, 255, 255, 11), width=1)
    for y in range(0, ch, step):
        gd.line([(0, y), (cw, y)], fill=(255, 255, 255, 11), width=1)
    canvas.alpha_composite(grid)

    # Ambient studio glows: Cyan behind character stage + warm coral behind headline
    glow = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    g_draw = ImageDraw.Draw(glow)
    # Character backlight rim aura (right stage)
    g_draw.ellipse([_s(620), _s(410), _s(1090), _s(1120)], fill=_hex("#00D8F6", 48))
    g_draw.ellipse([_s(690), _s(580), _s(1050), _s(1160)], fill=_hex("#0C1862", 125))
    # Subtle coral warmth top-left behind Q1 headline accent
    g_draw.ellipse([_s(-80), _s(120), _s(540), _s(520)], fill=_hex("#FC5B31", 32))
    glow = glow.filter(ImageFilter.GaussianBlur(radius=_s(85)))
    canvas.alpha_composite(glow)


def _draw_checkout_wireframe_motif(canvas: Image.Image) -> None:
    """Draw subtle futuristic cart & pipeline telemetry motif in top-right background."""
    cw, ch = canvas.size
    layer = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    ox, oy = _s(852), _s(200)
    col = _hex("#00D8F6", 46)
    w = _s(2.5)
    # Cart body trapezoid
    d.polygon(
        [(ox, oy), (ox + _s(138), oy + _s(12)), (ox + _s(120), oy + _s(86)), (ox + _s(18), oy + _s(86))],
        outline=col,
        width=w,
    )
    # Internal grid detail inside cart
    d.line([(ox + _s(48), oy + _s(5)), (ox + _s(48), oy + _s(86))], fill=_hex("#00D8F6", 28), width=_s(1.5))
    d.line([(ox + _s(88), oy + _s(8)), (ox + _s(88), oy + _s(86))], fill=_hex("#00D8F6", 28), width=_s(1.5))
    # Handle
    d.line([(ox - _s(26), oy - _s(22)), (ox - _s(6), oy - _s(22)), (ox + _s(18), oy + _s(86))], fill=col, width=w)
    # Wheels
    d.ellipse([ox + _s(24), oy + _s(98), ox + _s(48), oy + _s(122)], outline=col, width=w)
    d.ellipse([ox + _s(92), oy + _s(98), ox + _s(116), oy + _s(122)], outline=col, width=w)
    # Telemetry signal rings
    d.arc([ox + _s(86), oy - _s(46), ox + _s(166), oy + _s(34)], start=270, end=360, fill=_hex("#FC5B31", 72), width=w)
    d.arc([ox + _s(100), oy - _s(32), ox + _s(152), oy + _s(20)], start=270, end=360, fill=_hex("#00E599", 82), width=w)
    canvas.alpha_composite(layer)


def _draw_check_glyph(draw: ImageDraw.ImageDraw, cx: int, cy: int, color: tuple[int, int, int, int]) -> None:
    """Draw a crisp vector checkmark icon."""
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
) -> Path:
    """Render 1080x1350 character-integrated diagnostic checklist post."""
    items = checklist_items or [
        {
            "num": "01",
            "color": "#FC5B31",
            "status": "SEALED",
            "title": "Hidden Shipping & Tax Fees",
            "desc": "Show real-time shipping & taxes before checkout begins.",
            "pill": "SPEED  ·  Upfront Cost Estimator",
        },
        {
            "num": "02",
            "color": "#FFB800",
            "status": "SEALED",
            "title": "Forced Account Creation",
            "desc": "Enable 1-tap guest checkout with instant OTP verification.",
            "pill": "SIMPLICITY  ·  Guest Express Flow",
        },
        {
            "num": "03",
            "color": "#00E599",
            "status": "SEALED",
            "title": "Slow Mobile Gateway Handoff",
            "desc": "Keep mobile payment transitions under 1.5s with trust badges.",
            "pill": "TRUST  ·  Sub-1.5s Checkout SLA",
        },
    ]

    canvas = Image.new("RGBA", (_s(W), _s(H)), (6, 10, 22, 255))
    _draw_bg(canvas)
    _draw_checkout_wireframe_motif(canvas)
    draw = ImageDraw.Draw(canvas)

    # ── 1. TOP HEADER STRIP (y: 54..112) ────────────────────────────────────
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
    draw.text((_s(134), _s(58)), "NCode Technologies", font=f_brand, fill=_hex("#FFFFFF"))
    draw.text((_s(134), _s(86)), "ECOMMERCE ARCHITECTURE  ·  ISO 9001:2015", font=f_sub, fill=_hex("#00D8F6"))

    # Right header diagnostic pill
    f_tag = _font("Poppins-SemiBold", 13)
    pill_box = [_s(824), _s(62), _s(1016), _s(100)]
    draw.rounded_rectangle(pill_box, radius=_s(18), fill=(12, 21, 39, 255), outline=_hex("#1E345C"), width=_s(1.5))
    draw.ellipse([_s(842), _s(76), _s(852), _s(86)], fill=_hex("#00E599"))
    draw.text((_s(862), _s(72)), date_tag, font=f_tag, fill=_hex("#E2E8F0"))

    # Hairline divider
    draw.line([(_s(64), _s(128)), (_s(1016), _s(128))], fill=_hex("#1B2C4B"), width=_s(1))

    # ── 2. HERO TYPOGRAPHY ZONE (y: 152..424) ───────────────────────────────
    draw.rounded_rectangle([_s(64), _s(154), _s(70), _s(178)], radius=_s(3), fill=_hex("#FC5B31"))
    f_kicker = _font("Poppins-SemiBold", 15)
    draw.text((_s(84), _s(154)), kicker.upper(), font=f_kicker, fill=_hex("#FC5B31"))

    f_head = _font("Poppins-Bold", 62)
    draw.text((_s(64), _s(192)), headline_line1, font=f_head, fill=_hex("#FFFFFF"))

    y_line2 = _s(264)
    draw.text((_s(64), y_line2), headline_line2_prefix, font=f_head, fill=_hex("#FFFFFF"))
    bbox_pref = draw.textbbox((_s(64), y_line2), headline_line2_prefix, font=f_head)
    hx = bbox_pref[2]
    bbox_hi = draw.textbbox((hx, y_line2), headline_highlight, font=f_head)
    draw.rounded_rectangle(
        [bbox_hi[0] - _s(4), bbox_hi[3] + _s(4), bbox_hi[2] + _s(6), bbox_hi[3] + _s(11)],
        radius=_s(4),
        fill=_hex("#FC5B31"),
    )
    draw.text((hx, y_line2), headline_highlight, font=f_head, fill=_hex("#FC5B31"))

    f_hook = _font("Poppins-Regular", 21)
    hook_lines = _wrap_text(draw, f"“{hook_text}”", f_hook, _s(760))[:2]
    hy = _s(354)
    for ln in hook_lines:
        draw.text((_s(64), hy), ln, font=f_hook, fill=_hex("#CBD5E1"))
        hy += _s(31)

    # ── 3. MAIN SPLIT STAGE: LEFT CHECKLIST (x: 64..648) & RIGHT CHARACTER ──
    # Pipeline connector spine behind cards
    spine = Image.new("RGBA", (_s(W), _s(H)), (0, 0, 0, 0))
    sp_draw = ImageDraw.Draw(spine)
    sp_draw.line([(_s(98), _s(540)), (_s(98), _s(1060))], fill=_hex("#00D8F6", 110), width=_s(2.5))
    canvas.alpha_composite(spine)

    card_bg_rgb = (12, 22, 42)
    card_x0, card_x1 = _s(64), _s(648)
    card_h = _s(204)
    gap_y = _s(26)
    start_y = _s(458)

    f_num = _font("Poppins-Bold", 19)
    f_stat = _font("Poppins-Bold", 12)
    f_title = _font("Poppins-Bold", 25)
    f_desc = _font("Poppins-Regular", 17)
    f_pill = _font("Poppins-SemiBold", 13)

    for idx, item in enumerate(items[:3]):
        cy0 = start_y + idx * (card_h + gap_y)
        cy1 = cy0 + card_h
        col_hex = item["color"]

        # Composite translucent card surface cleanly
        card_layer = Image.new("RGBA", (_s(W), _s(H)), (0, 0, 0, 0))
        cd = ImageDraw.Draw(card_layer)
        cd.rounded_rectangle(
            [card_x0, cy0, card_x1, cy1],
            radius=_s(20),
            fill=(12, 22, 42, 236),
            outline=_hex("#1F355E", 230),
            width=_s(1.5),
        )
        cd.rounded_rectangle(
            [card_x0, cy0 + _s(18), card_x0 + _s(6), cy1 - _s(18)],
            radius=_s(3),
            fill=_hex(col_hex),
        )
        canvas.alpha_composite(card_layer)
        draw = ImageDraw.Draw(canvas)

        # Number badge: pre-blended dark tinted glass + crisp colored border & text
        nx, ny = card_x0 + _s(26), cy0 + _s(24)
        num_fill = _blend_on_dark(col_hex, card_bg_rgb, 0.16)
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

        # Label next to number badge: "LEAK #01"
        f_tag_sm = _font("Poppins-SemiBold", 12)
        draw.text((nx + _s(60), ny + _s(10)), f"CHECKOUT LEAK {item['num']}", font=f_tag_sm, fill=_hex("#94A3B8"))

        # Status badge (top right of card): dark emerald tint + crisp vector check + bright emerald text
        stat_txt = item["status"]
        sb = draw.textbbox((0, 0), stat_txt, font=f_stat)
        sw = sb[2] - sb[0] + _s(40)
        sx0 = card_x1 - _s(24) - sw
        sy0 = cy0 + _s(26)
        stat_fill = _blend_on_dark("#00E599", card_bg_rgb, 0.14)
        draw.rounded_rectangle(
            [sx0, sy0, sx0 + sw, sy0 + _s(30)],
            radius=_s(15),
            fill=stat_fill,
            outline=_hex("#00E599"),
            width=_s(1.2),
        )
        _draw_check_glyph(draw, sx0 + _s(16), sy0 + _s(15), _hex("#00E599"))
        draw.text((sx0 + _s(30), sy0 + _s(7)), stat_txt, font=f_stat, fill=_hex("#00E599"))

        # Card Title
        draw.text((card_x0 + _s(26), cy0 + _s(74)), item["title"], font=f_title, fill=_hex("#FFFFFF"))

        # Card Description
        d_lines = _wrap_text(draw, item["desc"], f_desc, card_x1 - card_x0 - _s(52))[:2]
        dy = cy0 + _s(114)
        for dl in d_lines:
            draw.text((card_x0 + _s(26), dy), dl, font=f_desc, fill=_hex("#CBD5E1"))
            dy += _s(24)

        # Bottom micro-pill tag: dark cyan tint + cyan border + crisp cyan text
        pb = draw.textbbox((0, 0), item["pill"], font=f_pill)
        pw = pb[2] - pb[0] + _s(28)
        px0 = card_x0 + _s(26)
        py0 = cy1 - _s(42)
        pill_fill = _blend_on_dark("#00D8F6", card_bg_rgb, 0.12)
        draw.rounded_rectangle(
            [px0, py0, px0 + pw, py0 + _s(28)],
            radius=_s(9),
            fill=pill_fill,
            outline=_hex("#00D8F6"),
            width=_s(1.1),
        )
        draw.text((px0 + _s(14), py0 + _s(5)), item["pill"], font=f_pill, fill=_hex("#00D8F6"))

    # ── 4. RIGHT STAGE: GROUNDED CHARACTER MODEL & ARCHITECTURAL PODIUM ────
    char_file = character_path or (ROOT / "assets" / "characters" / "ashish_45_cutout.png")
    if char_file.exists():
        char_img = Image.open(char_file).convert("RGBA")
        # Balanced full height matching checklist top-to-bottom (y: 446..1136)
        target_h = _s(690)
        scale = target_h / float(char_img.height)
        target_w = int(round(char_img.width * scale))
        char_resized = char_img.resize((target_w, target_h), Image.Resampling.LANCZOS)

        # Horizontal center inside right column (x: 672..1016 -> center = 844)
        cx_floor = _s(844)
        char_x = cx_floor - target_w // 2
        char_y = _s(446)
        foot_y = char_y + target_h  # 1136

        # Floor perspective ring centered under shoes
        stage = Image.new("RGBA", (_s(W), _s(H)), (0, 0, 0, 0))
        sd = ImageDraw.Draw(stage)
        sd.ellipse(
            [cx_floor - _s(142), foot_y - _s(24), cx_floor + _s(142), foot_y + _s(22)],
            fill=_hex("#00D8F6", 26),
            outline=_hex("#00D8F6", 150),
            width=_s(2),
        )
        sd.ellipse(
            [cx_floor - _s(106), foot_y - _s(15), cx_floor + _s(106), foot_y + _s(14)],
            outline=_hex("#FC5B31", 120),
            width=_s(1.5),
        )
        stage = stage.filter(ImageFilter.GaussianBlur(radius=_s(1.2)))
        canvas.alpha_composite(stage)

        # Soft elliptical contact shadow right under soles
        shadow = Image.new("RGBA", (_s(W), _s(H)), (0, 0, 0, 0))
        shd = ImageDraw.Draw(shadow)
        shd.ellipse(
            [cx_floor - _s(88), foot_y - _s(10), cx_floor + _s(82), foot_y + _s(10)],
            fill=(0, 0, 0, 210),
        )
        shadow = shadow.filter(ImageFilter.GaussianBlur(radius=_s(7)))
        canvas.alpha_composite(shadow)

        # Composite character cutout
        canvas.alpha_composite(char_resized, (char_x, char_y))

        # Executive Nameplate Card tucked cleanly below floor podium (y: 1160..1198)
        draw = ImageDraw.Draw(canvas)
        f_exec = _font("Poppins-Bold", 14)
        f_role = _font("Poppins-Medium", 12)
        np_box = [_s(688), _s(1160), _s(1002), _s(1198)]
        draw.rounded_rectangle(np_box, radius=_s(12), fill=(10, 19, 36, 255), outline=_hex("#1E345C"), width=_s(1.5))
        draw.ellipse([_s(704), _s(1174), _s(714), _s(1184)], fill=_hex("#00E599"))
        draw.text((_s(724), _s(1169)), "ASHISH SHAH", font=f_exec, fill=_hex("#FFFFFF"))
        draw.text((_s(826), _s(1171)), "·  Managing Director", font=f_role, fill=_hex("#94A3B8"))

    # ── 5. BOTTOM FOOTER BAR (y: 1218..1284) ────────────────────────────────
    draw = ImageDraw.Draw(canvas)
    f_foot_l = _font("Poppins-SemiBold", 15)
    f_foot_r = _font("Poppins-Medium", 15)
    draw.rounded_rectangle(
        [_s(64), _s(1218), _s(1016), _s(1284)],
        radius=_s(16),
        fill=(10, 18, 34, 255),
        outline=_hex("#1B2C4B"),
        width=_s(1.5),
    )
    draw.text((_s(90), _s(1240)), "Save this checklist for your Q1 eCommerce architecture audit", font=f_foot_l, fill=_hex("#E2E8F0"))
    cta_r = "ncodetechnologies.com  ·  +91-9825752757"
    rb = draw.textbbox((0, 0), cta_r, font=f_foot_r)
    draw.text((_s(992) - (rb[2] - rb[0]), _s(1240)), cta_r, font=f_foot_r, fill=_hex("#00D8F6"))

    # Final 2x LANCZOS downsample -> crisp 1080x1350 JPEG
    final_rgb = canvas.resize((W, H), Image.Resampling.LANCZOS).convert("RGB")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    final_rgb.save(out_path, format="JPEG", quality=95, optimize=True)
    logger.info("Character checklist artwork saved: %s (%d KB)", out_path, out_path.stat().st_size // 1024)
    return out_path
