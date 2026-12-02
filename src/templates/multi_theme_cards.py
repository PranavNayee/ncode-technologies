"""Multi-Theme Branded Post Renderers (1080x1350 @ 2x supersampling).

Implements distinct visual archetypes (Executive Pull Quote, Decision Branching Node,
3-Step Milestone Progress) that seamlessly adapt to any BrandTheme in
src/templates/themes.py so scheduled posts alternate cleanly across light and dark
corporate themes grounded in NCode Technologies' real brand identity.
"""
from __future__ import annotations

import logging
from datetime import date
from pathlib import Path
from typing import Optional, Sequence, Union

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
S = 2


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


def _blend(fg_hex: str, bg_rgb: tuple[int, int, int], alpha_float: float) -> tuple[int, int, int, int]:
    fr, fg_c, fb = _hex_rgb(fg_hex)
    br, bg_c, bb = bg_rgb
    return (
        int(round(fr * alpha_float + br * (1.0 - alpha_float))),
        int(round(fg_c * alpha_float + bg_c * (1.0 - alpha_float))),
        int(round(fb * alpha_float + bb * (1.0 - alpha_float))),
        255,
    )


def _paint_canvas_bg(th: BrandTheme) -> Image.Image:
    cw, ch = _s(W), _s(H)
    canvas = Image.new("RGBA", (cw, ch), (*_hex_rgb(th.bg_top), 255))
    draw = ImageDraw.Draw(canvas)
    top = _hex_rgb(th.bg_top)
    bot = _hex_rgb(th.bg_bottom)
    for y in range(ch):
        t = y / float(ch)
        r = int(top[0] * (1 - t) + bot[0] * t)
        g = int(top[1] * (1 - t) + bot[1] * t)
        b = int(top[2] * (1 - t) + bot[2] * t)
        draw.line([(0, y), (cw, y)], fill=(r, g, b, 255))

    # Subtle architectural grid
    grid = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    gd = ImageDraw.Draw(grid)
    step = _s(60)
    for x in range(0, cw, step):
        gd.line([(x, 0), (x, ch)], fill=th.grid_rgba, width=1)
    for y in range(0, ch, step):
        gd.line([(0, y), (cw, y)], fill=th.grid_rgba, width=1)
    canvas.alpha_composite(grid)

    # Ambient theme glows
    glow = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    g_draw = ImageDraw.Draw(glow)
    g_draw.ellipse([_s(560), _s(120), _s(1120), _s(720)], fill=_hex(th.glow_primary, th.glow_primary_alpha))
    g_draw.ellipse([_s(-120), _s(620), _s(560), _s(1240)], fill=_hex(th.glow_secondary, th.glow_secondary_alpha))
    glow = glow.filter(ImageFilter.GaussianBlur(radius=_s(90)))
    canvas.alpha_composite(glow)
    return canvas


def _draw_header(canvas: Image.Image, th: BrandTheme, date_tag: str, facts: dict) -> None:
    draw = ImageDraw.Draw(canvas)
    horiz_name = "NCode-logo-dark.png" if th.logo_variant == "dark" else "NCode-logo.png"
    horiz_path = ROOT / "assets" / horiz_name
    pasted = False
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
                pasted = True
        except Exception:
            pasted = False

    if not pasted:
        draw.text((_s(64), _s(60)), facts["company_name"], font=_font("Poppins-Bold", 22), fill=_hex(th.text_primary))

    # Date / Pillar pill on top-right
    f_tag = _font("Poppins-SemiBold", 13)
    tb = draw.textbbox((0, 0), date_tag, font=f_tag)
    pill_w = (tb[2] - tb[0]) + _s(54)
    px1 = _s(1016)
    px0 = px1 - pill_w
    pill_fill = _blend(th.accent_primary, _hex_rgb(th.card_bg), 0.10 if not th.is_dark else 0.16)
    draw.rounded_rectangle(
        [px0, _s(60), px1, _s(98)],
        radius=_s(19),
        fill=pill_fill,
        outline=_hex(th.accent_primary if not th.is_dark else th.card_border),
        width=_s(1.5),
    )
    draw.ellipse([px0 + _s(16), _s(74), px0 + _s(26), _s(84)], fill=_hex(th.success))
    draw.text((px0 + _s(36), _s(70)), date_tag, font=f_tag, fill=_hex(th.accent_primary if not th.is_dark else th.text_secondary))
    draw.line([(_s(64), _s(128)), (_s(1016), _s(128))], fill=_hex(th.card_border), width=_s(1.2))


def _draw_footer(canvas: Image.Image, th: BrandTheme, facts: dict) -> None:
    draw = ImageDraw.Draw(canvas)
    f_foot_btn = _font("Poppins-Bold", 15)
    f_foot_txt = _font("Poppins-Medium", 14)
    draw.rounded_rectangle(
        [_s(64), _s(1212), _s(1016), _s(1284)],
        radius=_s(18),
        fill=(*_hex_rgb(th.footer_bg), 255),
        outline=_hex(th.footer_border),
        width=_s(1.5),
    )
    draw.rounded_rectangle([_s(78), _s(1224), _s(348), _s(1272)], radius=_s(24), fill=_hex(th.pill_bg))
    draw.text((_s(104), _s(1238)), f"{facts['domain']}  ->", font=f_foot_btn, fill=_hex(th.pill_text))
    draw.text(
        (_s(374), _s(1239)),
        f"{facts['certification']}  ·  {facts['projects_delivered']} Systems",
        font=f_foot_txt,
        fill=_hex(th.text_muted),
    )
    hb = draw.textbbox((0, 0), facts["handle"], font=f_foot_btn)
    draw.text((_s(992) - (hb[2] - hb[0]), _s(1238)), facts["handle"], font=f_foot_btn, fill=_hex(th.text_primary))


def _add_card_shadow(canvas: Image.Image, box: list[int], radius: int, th: BrandTheme) -> None:
    if th.is_dark:
        return
    shadow = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    sd = ImageDraw.Draw(shadow)
    sd.rounded_rectangle(
        [box[0] + _s(3), box[1] + _s(8), box[2] + _s(3), box[3] + _s(10)],
        radius=radius,
        fill=(12, 25, 98, 20),
    )
    shadow = shadow.filter(ImageFilter.GaussianBlur(radius=_s(12)))
    canvas.alpha_composite(shadow)


def render_editorial_quote_post(
    out_path: Path,
    kicker: str = "PRODUCT LEADERSHIP · CLARITY",
    headline: str = "Focus on the feature that unblocks the customer.",
    pull_quote: str = "Unblocking beats feature count.",
    subtitle: str = "Roadmaps bloat when teams ship checkboxes instead of removing user bottlenecks.",
    tactics: Optional[Sequence[tuple[str, str]]] = None,
    date_tag: str = "DEC 03 · LEADERSHIP",
    include_character: bool = True,
    theme: Optional[Union[str, date, BrandTheme]] = "obsidian_command",
) -> Path:
    """Render 1080x1350 Executive Editorial Pull-Quote post across any BrandTheme."""
    th = get_theme(theme)
    facts = load_verified_company_facts()
    canvas = _paint_canvas_bg(th)
    _draw_header(canvas, th, date_tag, facts)
    draw = ImageDraw.Draw(canvas)

    # ── Kicker & Hook Headline ──────────────────────────────────────────────
    draw.rounded_rectangle([_s(64), _s(154), _s(70), _s(178)], radius=_s(3), fill=_hex(th.accent_primary))
    draw.text((_s(84), _s(154)), kicker.upper(), font=_font("Poppins-SemiBold", 15), fill=_hex(th.accent_primary))

    f_hl = _font("Poppins-Bold", 48)
    hl_lines = _wrap_text(draw, headline, f_hl, _s(940))[:2]
    cy = _s(194)
    for ln in hl_lines:
        draw.text((_s(64), cy), ln, font=f_hl, fill=_hex(th.text_primary))
        cy += _s(60)

    f_sub = _font("Poppins-Regular", 19)
    sub_lines = _wrap_text(draw, subtitle, f_sub, _s(880))[:2]
    cy += _s(10)
    for sln in sub_lines:
        draw.text((_s(64), cy), sln, font=f_sub, fill=_hex(th.text_secondary))
        cy += _s(28)

    # ── Monumental Editorial Pull-Quote Stage Card (y: 408..672) ────────────
    qy0 = max(cy + _s(28), _s(408))
    f_quote = _font("DMSerifDisplay-Regular", 54)
    q_lines = _wrap_text(draw, f"“{pull_quote}”", f_quote, _s(820))[:2]
    q_inner_h = len(q_lines) * _s(72)
    qy1 = qy0 + _s(154) + q_inner_h
    qbox = [_s(64), qy0, _s(1016), qy1]
    _add_card_shadow(canvas, qbox, _s(26), th)
    draw = ImageDraw.Draw(canvas)

    card_rgb = _hex_rgb(th.card_bg)
    draw.rounded_rectangle(qbox, radius=_s(26), fill=(*card_rgb, 255), outline=_hex(th.card_border), width=_s(1.8))
    draw.rounded_rectangle([_s(64), qy0 + _s(24), _s(72), qy1 - _s(24)], radius=_s(4), fill=_hex(th.accent_primary))

    # Pill label inside quote card
    pill_bg = _blend(th.accent_secondary, card_rgb, 0.14)
    draw.rounded_rectangle([_s(102), qy0 + _s(28), _s(290), qy0 + _s(60)], radius=_s(12), fill=pill_bg, outline=_hex(th.accent_secondary), width=_s(1.2))
    draw.text((_s(118), qy0 + _s(35)), "CORE PRINCIPLE", font=_font("Poppins-Bold", 12), fill=_hex(th.accent_secondary))

    # Oversized decorative quote glyph
    draw.text((_s(940), qy0 + _s(68)), "”", font=_font("DMSerifDisplay-Italic", 120), fill=_hex(th.accent_primary, 75), anchor="mm")

    q_txt_y = qy0 + _s(88)
    for ql in q_lines:
        draw.text((_s(102), q_txt_y), ql, font=f_quote, fill=_hex(th.text_primary))
        q_txt_y += _s(72)

    draw.rounded_rectangle([_s(102), qy1 - _s(34), _s(250), qy1 - _s(27)], radius=_s(3), fill=_hex(th.accent_primary))

    # ── Execution Tactics Strip (3 clean horizontal cards) ──────────────────
    items = list(tactics or [
        ("01  IDENTIFY FRICTION", "Watch real customers use the workflow before writing tickets."),
        ("02  REMOVE COMPLEXITY", "One solved bottleneck beats ten half-used settings."),
        ("03  SHIP OUTCOMES", "Every release must measurably speed up the user's job."),
    ])
    ty = qy1 + _s(32)
    card_h = _s(96)
    gap_y = _s(20)
    colors = [th.accent_primary, th.accent_secondary, th.success]
    f_t_title = _font("Poppins-Bold", 17)
    f_t_desc = _font("Poppins-Regular", 15)

    for idx, (t_title, t_desc) in enumerate(items[:3]):
        box = [_s(64), ty, _s(1016), ty + card_h]
        _add_card_shadow(canvas, box, _s(18), th)
        draw = ImageDraw.Draw(canvas)
        col = colors[idx % len(colors)]
        draw.rounded_rectangle(box, radius=_s(18), fill=(*_hex_rgb(th.card_bg_alt), 255), outline=_hex(th.card_border), width=_s(1.4))
        badge_bg = _blend(col, _hex_rgb(th.card_bg_alt), 0.16)
        draw.rounded_rectangle([_s(84), ty + _s(20), _s(132), ty + _s(66)], radius=_s(12), fill=badge_bg, outline=_hex(col), width=_s(1.4))
        draw.text((_s(108), ty + _s(43)), f"0{idx+1}", font=_font("Poppins-Bold", 17), fill=_hex(col), anchor="mm")
        draw.text((_s(154), ty + _s(16)), t_title, font=f_t_title, fill=_hex(th.text_primary))
        draw.text((_s(154), ty + _s(46)), t_desc, font=f_t_desc, fill=_hex(th.text_secondary))
        ty += card_h + gap_y

    # ── Executive Portrait Attribution Strip (above footer: y ~ 1068..1182) ─
    exec_y = _s(1078)
    draw.line([(_s(64), exec_y - _s(12)), (_s(1016), exec_y - _s(12))], fill=_hex(th.card_border), width=_s(1))
    char_file = ROOT / "assets" / "characters" / "ashish_desk_cutout.png"
    avatar_size = _s(94)
    ax, ay = _s(64), exec_y + _s(6)
    draw.ellipse([ax, ay, ax + avatar_size, ay + avatar_size], fill=_hex(th.stage_bg), outline=_hex(th.accent_secondary), width=_s(2))
    if include_character and char_file.exists():
        try:
            cimg = Image.open(char_file).convert("RGBA")
            # Crop tightly around upper chest/head for ultra-crisp circular avatar
            cw_orig, ch_orig = cimg.size
            head_crop = cimg.crop((int(cw_orig * 0.12), 0, int(cw_orig * 0.88), int(ch_orig * 0.72)))
            head_crop = head_crop.resize((avatar_size, avatar_size), Image.Resampling.LANCZOS)
            amask = Image.new("L", (avatar_size, avatar_size), 0)
            ImageDraw.Draw(amask).ellipse([2, 2, avatar_size - 3, avatar_size - 3], fill=255)
            canvas.paste(head_crop, (ax, ay), amask)
            draw = ImageDraw.Draw(canvas)
            draw.ellipse([ax, ay, ax + avatar_size, ay + avatar_size], outline=_hex(th.accent_primary), width=_s(2.5))
        except Exception:
            pass

    draw.text((ax + avatar_size + _s(22), ay + _s(14)), "Ashish Shah", font=_font("Poppins-Bold", 22), fill=_hex(th.text_primary))
    draw.text(
        (ax + avatar_size + _s(22), ay + _s(48)),
        f"Managing Director · NCode Technologies  ·  {facts['clients_served']} Clients Served",
        font=_font("Poppins-Regular", 15),
        fill=_hex(th.text_muted),
    )

    _draw_footer(canvas, th, facts)
    final_rgb = canvas.resize((W, H), Image.Resampling.LANCZOS).convert("RGB")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    final_rgb.save(out_path, format="JPEG", quality=95, optimize=True)
    logger.info("Editorial quote artwork saved [%s]: %s", th.key, out_path)
    return out_path


def render_branching_architecture_post(
    out_path: Path,
    kicker: str = "CLOUD ARCHITECTURE · SCALING STRATEGY",
    headline: str = "Monolith or Microservices?",
    headline_accent: str = "The pragmatic answer.",
    motto: str = "Start unified. Decouple when load demands.",
    date_tag: str = "DEC 04 · ARCHITECTURE",
    theme: Optional[Union[str, date, BrandTheme]] = "studio_ivory",
) -> Path:
    """Render 1080x1350 Decision Branching Node Flowchart post tailored to NCode Cloud/Web Dev."""
    th = get_theme(theme)
    facts = load_verified_company_facts()
    canvas = _paint_canvas_bg(th)
    _draw_header(canvas, th, date_tag, facts)
    draw = ImageDraw.Draw(canvas)

    # Header Zone
    draw.rounded_rectangle([_s(64), _s(154), _s(70), _s(178)], radius=_s(3), fill=_hex(th.accent_primary))
    draw.text((_s(84), _s(154)), kicker.upper(), font=_font("Poppins-SemiBold", 15), fill=_hex(th.accent_primary))

    f_hl = _font("Poppins-Bold", 54)
    draw.text((_s(64), _s(192)), headline, font=f_hl, fill=_hex(th.text_primary))
    draw.text((_s(64), _s(258)), headline_accent, font=f_hl, fill=_hex(th.accent_secondary))
    draw.rounded_rectangle([_s(64), _s(330), _s(260), _s(337)], radius=_s(4), fill=_hex(th.accent_primary))
    draw.text((_s(64), _s(354)), f"“{motto}”", font=_font("Poppins-Medium", 21), fill=_hex(th.text_secondary))

    # ── BRANCHING NODE DIAGRAM ──────────────────────────────────────────────
    # Node 1: Root Start (Unified Modular Monolith)
    n1_x0, n1_y0, n1_x1, n1_y1 = _s(190), _s(414), _s(890), _s(544)
    _add_card_shadow(canvas, [n1_x0, n1_y0, n1_x1, n1_y1], _s(20), th)
    draw = ImageDraw.Draw(canvas)
    card_rgb = _hex_rgb(th.card_bg)
    draw.rounded_rectangle([n1_x0, n1_y0, n1_x1, n1_y1], radius=_s(20), fill=(*card_rgb, 255), outline=_hex(th.accent_secondary), width=_s(2))
    draw.rounded_rectangle([n1_x0 + _s(22), n1_y0 + _s(18), n1_x0 + _s(194), n1_y0 + _s(44)], radius=_s(9), fill=_blend(th.accent_secondary, card_rgb, 0.12))
    draw.text((n1_x0 + _s(34), n1_y0 + _s(23)), "STEP 01 · FOUNDATION", font=_font("Poppins-Bold", 11), fill=_hex(th.accent_secondary))
    draw.text((n1_x0 + _s(22), n1_y0 + _s(56)), "Start with a Clean Modular Monolith", font=_font("Poppins-Bold", 24), fill=_hex(th.text_primary))
    draw.text((n1_x0 + _s(22), n1_y0 + _s(92)), "Single codebase · Clear domain boundaries · Rapid shipping", font=_font("Poppins-Regular", 15), fill=_hex(th.text_muted))

    # Vertical connector down to Decision Node
    cx = _s(540)
    draw.line([(cx, n1_y1), (cx, _s(602))], fill=_hex(th.accent_secondary), width=_s(3))

    # Decision Node Pill
    dn_x0, dn_y0, dn_x1, dn_y1 = _s(290), _s(602), _s(790), _s(672)
    draw.rounded_rectangle([dn_x0, dn_y0, dn_x1, dn_y1], radius=_s(35), fill=_hex(th.pill_bg), outline=_hex(th.accent_primary), width=_s(2))
    draw.text((cx, dn_y0 + _s(35)), "DO YOU HAVE PROVEN LOAD BOTTLENECKS?", font=_font("Poppins-Bold", 14), fill=_hex(th.pill_text), anchor="mm")

    # Branch connectors (Left & Right elbows)
    mid_y = _s(706)
    left_cx, right_cx = _s(290), _s(790)
    draw.line([(cx, dn_y1), (cx, mid_y)], fill=_hex(th.accent_secondary), width=_s(2.5))
    draw.line([(left_cx, mid_y), (right_cx, mid_y)], fill=_hex(th.accent_secondary), width=_s(2.5))
    draw.line([(left_cx, mid_y), (left_cx, _s(754))], fill=_hex(th.success), width=_s(2.5))
    draw.line([(right_cx, mid_y), (right_cx, _s(754))], fill=_hex(th.accent_primary), width=_s(2.5))

    # Branch badges ("NO -> STAY UNIFIED", "YES -> DECOUPLE")
    draw.rounded_rectangle([left_cx - _s(76), mid_y - _s(15), left_cx + _s(76), mid_y + _s(15)], radius=_s(15), fill=_hex(th.success))
    draw.text((left_cx, mid_y), "NO  ·  STAY UNIFIED", font=_font("Poppins-Bold", 11), fill="#FFFFFF", anchor="mm")

    draw.rounded_rectangle([right_cx - _s(84), mid_y - _s(15), right_cx + _s(84), mid_y + _s(15)], radius=_s(15), fill=_hex(th.accent_primary))
    draw.text((right_cx, mid_y), "YES  ·  DECOUPLE", font=_font("Poppins-Bold", 11), fill="#FFFFFF", anchor="mm")

    # Two Branch Comparison Stage Cards (y: 754..1068)
    by0, by1 = _s(754), _s(1062)
    l_box = [_s(64), by0, _s(522), by1]
    r_box = [_s(558), by0, _s(1016), by1]
    _add_card_shadow(canvas, l_box, _s(22), th)
    _add_card_shadow(canvas, r_box, _s(22), th)
    draw = ImageDraw.Draw(canvas)

    # Left Card
    draw.rounded_rectangle(l_box, radius=_s(22), fill=(*card_rgb, 255), outline=_hex(th.success), width=_s(2))
    draw.rounded_rectangle([_s(64), by0 + _s(18), _s(70), by1 - _s(18)], radius=_s(3), fill=_hex(th.success))
    draw.text((_s(92), by0 + _s(26)), "BRANCH A · KEEP CORE SIMPLE", font=_font("Poppins-Bold", 12), fill=_hex(th.success))
    draw.text((_s(92), by0 + _s(56)), "Stay Modular & Fast", font=_font("Poppins-Bold", 24), fill=_hex(th.text_primary))
    l_pts = [
        "Zero distributed network latency tax",
        "One deployment pipeline to maintain",
        "Atomic transactions across orders & users",
        "Ideal for small-to-mid agile engineering",
    ]
    ly = by0 + _s(112)
    for pt in l_pts:
        draw.ellipse([_s(92), ly + _s(6), _s(102), ly + _s(16)], fill=_hex(th.success))
        draw.text((_s(116), ly), pt, font=_font("Poppins-Regular", 16), fill=_hex(th.text_secondary))
        ly += _s(44)

    # Right Card
    draw.rounded_rectangle(r_box, radius=_s(22), fill=(*card_rgb, 255), outline=_hex(th.accent_primary), width=_s(2))
    draw.rounded_rectangle([_s(558), by0 + _s(18), _s(564), by1 - _s(18)], radius=_s(3), fill=_hex(th.accent_primary))
    draw.text((_s(586), by0 + _s(26)), "BRANCH B · SCALE BY SERVICE", font=_font("Poppins-Bold", 12), fill=_hex(th.accent_primary))
    draw.text((_s(586), by0 + _s(56)), "Extract High-Load Nodes", font=_font("Poppins-Bold", 24), fill=_hex(th.text_primary))
    r_pts = [
        "Isolate checkout, search, or AI workers",
        "Independent cloud autoscaling (AWS/GCP)",
        "Autonomous deploys for parallel squads",
        "Fault isolation during peak traffic bursts",
    ]
    ry = by0 + _s(112)
    for pt in r_pts:
        draw.ellipse([_s(586), ry + _s(6), _s(596), ry + _s(16)], fill=_hex(th.accent_primary))
        draw.text((_s(610), ry), pt, font=_font("Poppins-Regular", 16), fill=_hex(th.text_secondary))
        ry += _s(44)

    # Bottom Verdict Strip (y: 1094..1182)
    vbox = [_s(64), _s(1092), _s(1016), _s(1182)]
    _add_card_shadow(canvas, vbox, _s(18), th)
    draw = ImageDraw.Draw(canvas)
    draw.rounded_rectangle(vbox, radius=_s(18), fill=(*_hex_rgb(th.card_bg_alt), 255), outline=_hex(th.card_border), width=_s(1.5))
    draw.rounded_rectangle([_s(84), _s(1115), _s(272), _s(1159)], radius=_s(11), fill=_hex(th.accent_secondary))
    draw.text((_s(178), _s(1137)), "NCODE VERDICT", font=_font("Poppins-Bold", 13), fill="#FFFFFF", anchor="mm")
    draw.text(
        (_s(296), _s(1123)),
        f"Architecture serves the business — {facts['team_size']} engineers building scalable Web & Cloud IP.",
        font=_font("Poppins-SemiBold", 15),
        fill=_hex(th.text_primary),
    )

    _draw_footer(canvas, th, facts)
    final_rgb = canvas.resize((W, H), Image.Resampling.LANCZOS).convert("RGB")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    final_rgb.save(out_path, format="JPEG", quality=95, optimize=True)
    logger.info("Branching architecture artwork saved [%s]: %s", th.key, out_path)
    return out_path


def render_milestone_progress_post(
    out_path: Path,
    kicker: str = "ENGINEERING VELOCITY · WEEKLY SHIP",
    headline: str = "What did your team ship with confidence this week?",
    motto: str = "Finished beats perfect.",
    date_tag: str = "DEC 05 · EXECUTION",
    theme: Optional[Union[str, date, BrandTheme]] = "midnight_royal",
) -> Path:
    """Render 1080x1350 3-Step Milestone Progress post across any BrandTheme."""
    th = get_theme(theme)
    facts = load_verified_company_facts()
    canvas = _paint_canvas_bg(th)
    _draw_header(canvas, th, date_tag, facts)
    draw = ImageDraw.Draw(canvas)

    draw.rounded_rectangle([_s(64), _s(154), _s(70), _s(178)], radius=_s(3), fill=_hex(th.accent_primary))
    draw.text((_s(84), _s(154)), kicker.upper(), font=_font("Poppins-SemiBold", 15), fill=_hex(th.accent_primary))

    f_hl = _font("Poppins-Bold", 48)
    hl_lines = _wrap_text(draw, headline, f_hl, _s(940))[:2]
    cy = _s(194)
    for ln in hl_lines:
        draw.text((_s(64), cy), ln, font=f_hl, fill=_hex(th.text_primary))
        cy += _s(60)

    # Highlight Motto Pill
    draw.text((_s(64), cy + _s(16)), motto, font=_font("DMSerifDisplay-Italic", 38), fill=_hex(th.accent_primary))
    draw.rounded_rectangle([_s(64), cy + _s(68), _s(310), cy + _s(75)], radius=_s(4), fill=_hex(th.accent_primary))

    # ── 3-STEP MILESTONE PROGRESS PIPELINE CARDS ────────────────────────────
    steps = [
        ("01", "CLOSE ONE PRIORITY", "Replace 12 half-started tickets with 1 shipped customer outcome.", "DONE · SCOPED", th.accent_primary, 1.0),
        ("02", "VERIFY WITH REAL QA", "Run automated tests, edge-case checks, and mobile speed audits.", "DONE · VERIFIED", th.accent_secondary, 1.0),
        ("03", "DEPLOY & COLLECT SIGNAL", "Ship small, stable increments cleanly to live users before Friday.", "SHIPPED · LIVE", th.success, 1.0),
    ]

    sy = _s(452)
    step_h = _s(180)
    gap_y = _s(26)
    card_rgb = _hex_rgb(th.card_bg)

    # Vertical pipeline rail connecting the 3 milestone nodes
    rail_x = _s(126)
    draw.line([(rail_x, sy + _s(60)), (rail_x, sy + 2 * (step_h + gap_y) + _s(60))], fill=_hex(th.accent_secondary, 140), width=_s(3))

    for num, title, desc, status_txt, col, prog in steps:
        box = [_s(64), sy, _s(1016), sy + step_h]
        _add_card_shadow(canvas, box, _s(22), th)
        draw = ImageDraw.Draw(canvas)
        draw.rounded_rectangle(box, radius=_s(22), fill=(*card_rgb, 255), outline=_hex(th.card_border), width=_s(1.6))

        # Step circle on rail
        nx, ny = _s(126), sy + _s(64)
        nr = _s(30)
        draw.ellipse([nx - nr, ny - nr, nx + nr, ny + nr], fill=_hex(col))
        draw.text((nx, ny), num, font=_font("Poppins-Bold", 20), fill="#FFFFFF" if col != th.accent_primary or th.key != "midnight_royal" else "#091540", anchor="mm")

        # Title & Status Pill
        draw.text((_s(180), sy + _s(26)), title, font=_font("Poppins-Bold", 24), fill=_hex(th.text_primary))
        sb_txt = status_txt
        f_st = _font("Poppins-Bold", 12)
        sb = draw.textbbox((0, 0), sb_txt, font=f_st)
        sw = (sb[2] - sb[0]) + _s(32)
        draw.rounded_rectangle([_s(990) - sw, sy + _s(26), _s(990), sy + _s(58)], radius=_s(16), fill=_blend(col, card_rgb, 0.16), outline=_hex(col), width=_s(1.3))
        draw.text((_s(990) - sw // 2, sy + _s(42)), sb_txt, font=f_st, fill=_hex(col), anchor="mm")

        # Description
        d_lines = _wrap_text(draw, desc, _font("Poppins-Regular", 17), _s(780))[:2]
        dy = sy + _s(68)
        for dl in d_lines:
            draw.text((_s(180), dy), dl, font=_font("Poppins-Regular", 17), fill=_hex(th.text_secondary))
            dy += _s(24)

        # Horizontal progress bar inside card
        bar_x0, bar_x1 = _s(180), _s(986)
        bar_y0, bar_y1 = sy + step_h - _s(36), sy + step_h - _s(24)
        draw.rounded_rectangle([bar_x0, bar_y0, bar_x1, bar_y1], radius=_s(6), fill=_blend(col, card_rgb, 0.14))
        fill_w = int((bar_x1 - bar_x0) * prog)
        draw.rounded_rectangle([bar_x0, bar_y0, bar_x0 + fill_w, bar_y1], radius=_s(6), fill=_hex(col))

        sy += step_h + gap_y

    # Executive Summary Pill Row at bottom
    sum_box = [_s(64), _s(1078), _s(1016), _s(1180)]
    _add_card_shadow(canvas, sum_box, _s(18), th)
    draw = ImageDraw.Draw(canvas)
    draw.rounded_rectangle(sum_box, radius=_s(18), fill=(*_hex_rgb(th.card_bg_alt), 255), outline=_hex(th.accent_primary), width=_s(1.5))
    draw.text((_s(92), _s(1100)), "NCODE AGILE DELIVERY DISCIPLINE", font=_font("Poppins-Bold", 13), fill=_hex(th.accent_primary))
    draw.text(
        (_s(92), _s(1130)),
        f"Weekly sprint demos · Direct architect ownership · {facts['years_in_business']} Years of shipping production software",
        font=_font("Poppins-SemiBold", 15),
        fill=_hex(th.text_primary),
    )

    _draw_footer(canvas, th, facts)
    final_rgb = canvas.resize((W, H), Image.Resampling.LANCZOS).convert("RGB")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    final_rgb.save(out_path, format="JPEG", quality=95, optimize=True)
    logger.info("Milestone progress artwork saved [%s]: %s", th.key, out_path)
    return out_path


def render_comparison_split_post(
    out_path: Path,
    kicker: str = "CUSTOM WEB APP · SYSTEM MODERNIZATION",
    headline: str = "Your spreadsheet is reaching its capacity limit.",
    motto: str = "Spreadsheets are great prototypes. Dedicated web apps are enterprise assets.",
    left_title: str = "Fragile Spreadsheet",
    left_points: Sequence[str] = (
        "Hidden formula errors with zero audit trail",
        "One person owns critical manual macros",
        "Copy-paste bottlenecks across billing & stock",
        "Permission leaks when sharing entire workbooks",
    ),
    right_title: str = "Custom NCode Web App",
    right_points: Sequence[str] = (
        "Role-based access & automated validation rules",
        "Real-time API & database sync across teams",
        "Full change history & structured audit logs",
        "Scalable cloud architecture built to grow with Q1",
    ),
    date_tag: str = "DEC 06 · WEB APPS",
    theme: Optional[Union[str, date, BrandTheme]] = "mint_blueprint",
) -> Path:
    """Render 1080x1350 Split Risk-vs-Solution Comparison post across any BrandTheme."""
    th = get_theme(theme)
    facts = load_verified_company_facts()
    canvas = _paint_canvas_bg(th)
    _draw_header(canvas, th, date_tag, facts)
    draw = ImageDraw.Draw(canvas)

    draw.rounded_rectangle([_s(64), _s(154), _s(70), _s(178)], radius=_s(3), fill=_hex(th.accent_primary))
    draw.text((_s(84), _s(154)), kicker.upper(), font=_font("Poppins-SemiBold", 15), fill=_hex(th.accent_primary))

    f_hl = _font("Poppins-Bold", 48)
    hl_lines = _wrap_text(draw, headline, f_hl, _s(940))[:2]
    cy = _s(194)
    for ln in hl_lines:
        draw.text((_s(64), cy), ln, font=f_hl, fill=_hex(th.text_primary))
        cy += _s(60)

    f_sub = _font("Poppins-Regular", 19)
    sub_lines = _wrap_text(draw, motto, f_sub, _s(900))[:2]
    cy += _s(10)
    for sln in sub_lines:
        draw.text((_s(64), cy), sln, font=f_sub, fill=_hex(th.text_secondary))
        cy += _s(28)

    # Split Comparison Cards (y: 416..1030)
    top_c = max(cy + _s(28), _s(414))
    bot_c = _s(1030)
    l_box = [_s(64), top_c, _s(522), bot_c]
    r_box = [_s(558), top_c, _s(1016), bot_c]
    _add_card_shadow(canvas, l_box, _s(24), th)
    _add_card_shadow(canvas, r_box, _s(24), th)
    draw = ImageDraw.Draw(canvas)

    card_rgb = _hex_rgb(th.card_bg)
    warn_col = "#DC2626" if not th.is_dark else "#FB7185"
    good_col = th.success

    # Left Card: Legacy Risk
    draw.rounded_rectangle(l_box, radius=_s(24), fill=(*card_rgb, 255), outline=_hex(warn_col, 190), width=_s(2))
    draw.rounded_rectangle([_s(64), top_c + _s(20), _s(71), bot_c - _s(20)], radius=_s(3), fill=_hex(warn_col))
    draw.rounded_rectangle([_s(92), top_c + _s(28), _s(250), top_c + _s(60)], radius=_s(10), fill=_blend(warn_col, card_rgb, 0.14))
    draw.text((_s(106), top_c + _s(36)), "01 · OPERATIONAL RISK", font=_font("Poppins-Bold", 11), fill=_hex(warn_col))
    draw.text((_s(92), top_c + _s(80)), left_title, font=_font("Poppins-Bold", 24), fill=_hex(th.text_primary))

    ly = top_c + _s(146)
    for pt in list(left_points)[:4]:
        draw.ellipse([_s(92), ly + _s(6), _s(104), ly + _s(18)], fill=_hex(warn_col))
        p_lines = _wrap_text(draw, pt, _font("Poppins-Regular", 17), _s(374))[:2]
        for pln in p_lines:
            draw.text((_s(120), ly), pln, font=_font("Poppins-Regular", 17), fill=_hex(th.text_secondary))
            ly += _s(27)
        ly += _s(32)

    draw.rounded_rectangle([_s(92), bot_c - _s(70), _s(494), bot_c - _s(26)], radius=_s(12), fill=_blend(warn_col, card_rgb, 0.12), outline=_hex(warn_col, 130), width=_s(1))
    draw.text((_s(110), bot_c - _s(57)), "BOTTLENECK  ·  Manual Rework & Risk", font=_font("Poppins-Bold", 12), fill=_hex(warn_col))

    # Right Card: Custom Web App Solution
    draw.rounded_rectangle(r_box, radius=_s(24), fill=(*card_rgb, 255), outline=_hex(good_col, 210), width=_s(2))
    draw.rounded_rectangle([_s(558), top_c + _s(20), _s(565), bot_c - _s(20)], radius=_s(3), fill=_hex(good_col))
    draw.rounded_rectangle([_s(586), top_c + _s(28), _s(770), top_c + _s(60)], radius=_s(10), fill=_blend(good_col, card_rgb, 0.14))
    draw.text((_s(600), top_c + _s(36)), "02 · DEDICATED ASSET", font=_font("Poppins-Bold", 11), fill=_hex(good_col))
    draw.text((_s(586), top_c + _s(80)), right_title, font=_font("Poppins-Bold", 24), fill=_hex(th.text_primary))

    ry = top_c + _s(146)
    for pt in list(right_points)[:4]:
        draw.ellipse([_s(586), ry + _s(6), _s(598), ry + _s(18)], fill=_hex(good_col))
        p_lines = _wrap_text(draw, pt, _font("Poppins-Regular", 17), _s(374))[:2]
        for pln in p_lines:
            draw.text((_s(614), ry), pln, font=_font("Poppins-Regular", 17), fill=_hex(th.text_primary))
            ry += _s(27)
        ry += _s(32)

    draw.rounded_rectangle([_s(586), bot_c - _s(70), _s(988), bot_c - _s(26)], radius=_s(12), fill=_blend(good_col, card_rgb, 0.12), outline=_hex(good_col, 130), width=_s(1))
    draw.text((_s(604), bot_c - _s(57)), "OUTCOME  ·  Reliable Enterprise Scale", font=_font("Poppins-Bold", 12), fill=_hex(good_col))

    # Bottom Takeaway Banner
    tbox = [_s(64), _s(1064), _s(1016), _s(1176)]
    _add_card_shadow(canvas, tbox, _s(20), th)
    draw = ImageDraw.Draw(canvas)
    draw.rounded_rectangle(tbox, radius=_s(20), fill=(*_hex_rgb(th.card_bg_alt), 255), outline=_hex(th.accent_primary), width=_s(1.6))
    draw.rounded_rectangle([_s(84), _s(1090), _s(264), _s(1148)], radius=_s(12), fill=_hex(th.accent_primary))
    draw.text((_s(174), _s(1119)), "CUSTOM IP", font=_font("Poppins-Bold", 14), fill="#FFFFFF", anchor="mm")
    draw.text(
        (_s(290), _s(1096)),
        "Replace brittle manual spreadsheets with modern web systems.",
        font=_font("Poppins-Bold", 16),
        fill=_hex(th.text_primary),
    )
    draw.text(
        (_s(290), _s(1126)),
        f"React · Next.js · Python · Laravel  |  {facts['projects_delivered']} Systems Delivered",
        font=_font("Poppins-Regular", 14),
        fill=_hex(th.text_muted),
    )

    _draw_footer(canvas, th, facts)
    final_rgb = canvas.resize((W, H), Image.Resampling.LANCZOS).convert("RGB")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    final_rgb.save(out_path, format="JPEG", quality=95, optimize=True)
    logger.info("Comparison split artwork saved [%s]: %s", th.key, out_path)
    return out_path


def render_phone_quote_post(
    out_path: Path,
    kicker: str = "MOBILE APP ENGINEERING · PRODUCT HABITS",
    headline: str = "An app isn't a smaller website.",
    subtext: str = "Websites get visited. Apps get opened daily.",
    phone_quote: str = "Build for the habit first. Features second.",
    pillars: Sequence[tuple[str, str]] = (
        ("01  DAILY UTILITY LOOP", "Design for quick repeat sessions that solve one real job fast."),
        ("02  NATIVE SPEED", "Flutter & React Native engineering built for smooth transitions."),
        ("03  RETENTION BY TRUST", "Offline resilience and timely alerts users actually appreciate."),
    ),
    date_tag: str = "DEC 03 · MOBILE APPS",
    theme: Optional[Union[str, date, BrandTheme]] = "obsidian_command",
) -> Path:
    """Render 1080x1350 Split Phone-Mockup + One-Line Quote post across any BrandTheme."""
    th = get_theme(theme)
    facts = load_verified_company_facts()
    canvas = _paint_canvas_bg(th)
    _draw_header(canvas, th, date_tag, facts)
    draw = ImageDraw.Draw(canvas)

    # Hero Left Copy
    draw.rounded_rectangle([_s(64), _s(154), _s(70), _s(178)], radius=_s(3), fill=_hex(th.accent_primary))
    draw.text((_s(84), _s(154)), kicker.upper(), font=_font("Poppins-SemiBold", 15), fill=_hex(th.accent_primary))

    f_hl = _font("Poppins-Bold", 56)
    hl_lines = _wrap_text(draw, headline, f_hl, _s(900))[:2]
    cy = _s(192)
    for ln in hl_lines:
        draw.text((_s(64), cy), ln, font=f_hl, fill=_hex(th.text_primary))
        cy += _s(68)

    draw.rounded_rectangle([_s(64), cy + _s(6), _s(236), cy + _s(13)], radius=_s(4), fill=_hex(th.accent_primary))
    draw.text((_s(64), cy + _s(30)), subtext, font=_font("Poppins-Medium", 22), fill=_hex(th.text_secondary))

    # Asymmetric Stage (y: 446..1178) -> Left 3 Pillars, Right Sleek Phone Mockup
    stage_y0, stage_y1 = _s(446), _s(1176)
    card_rgb = _hex_rgb(th.card_bg)
    col_cycle = [th.accent_primary, th.accent_secondary, th.success]

    py = stage_y0
    p_h = _s(222)
    p_gap = _s(28)
    for idx, (pt_title, pt_desc) in enumerate(list(pillars)[:3]):
        box = [_s(64), py, _s(616), py + p_h]
        _add_card_shadow(canvas, box, _s(22), th)
        draw = ImageDraw.Draw(canvas)
        col = col_cycle[idx % len(col_cycle)]
        draw.rounded_rectangle(box, radius=_s(22), fill=(*card_rgb, 255), outline=_hex(th.card_border), width=_s(1.6))
        draw.rounded_rectangle([_s(64), py + _s(20), _s(70), py + p_h - _s(20)], radius=_s(3), fill=_hex(col))
        draw.rounded_rectangle([_s(90), py + _s(26), _s(230), py + _s(54)], radius=_s(10), fill=_blend(col, card_rgb, 0.14), outline=_hex(col), width=_s(1.2))
        draw.text((_s(104), py + _s(33)), f"PILLAR 0{idx+1}", font=_font("Poppins-Bold", 11), fill=_hex(col))
        draw.text((_s(90), py + _s(74)), pt_title, font=_font("Poppins-Bold", 22), fill=_hex(th.text_primary))
        d_lines = _wrap_text(draw, pt_desc, _font("Poppins-Regular", 17), _s(492))[:2]
        dy = py + _s(118)
        for dl in d_lines:
            draw.text((_s(90), dy), dl, font=_font("Poppins-Regular", 17), fill=_hex(th.text_secondary))
            dy += _s(26)
        py += p_h + p_gap

    # Right Phone Mockup Frame (x: 650..1016, y: 446..1176)
    px0, py0, px1, py1 = _s(650), stage_y0, _s(1016), stage_y1
    _add_card_shadow(canvas, [px0, py0, px1, py1], _s(46), th)
    draw = ImageDraw.Draw(canvas)

    bezel_rgb = (18, 28, 54) if th.is_dark else (15, 23, 42)
    draw.rounded_rectangle([px0, py0, px1, py1], radius=_s(46), fill=(*bezel_rgb, 255), outline=_hex(th.accent_secondary), width=_s(2.5))

    # Inner Phone Screen
    sx0, sy0, sx1, sy1 = px0 + _s(14), py0 + _s(14), px1 - _s(14), py1 - _s(14)
    scr_rgb = _hex_rgb(th.stage_bg)
    draw.rounded_rectangle([sx0, sy0, sx1, sy1], radius=_s(36), fill=(*scr_rgb, 255))

    # Dynamic Island Pill at top center
    scx = (sx0 + sx1) // 2
    draw.rounded_rectangle([scx - _s(54), sy0 + _s(14), scx + _s(54), sy0 + _s(38)], radius=_s(12), fill=(0, 0, 0, 255))
    draw.ellipse([scx + _s(24), sy0 + _s(21), scx + _s(34), sy0 + _s(31)], fill=_hex(th.accent_secondary))

    # Mobile App UI Top Tag
    draw.rounded_rectangle([sx0 + _s(24), sy0 + _s(66), sx0 + _s(176), sy0 + _s(98)], radius=_s(12), fill=_blend(th.accent_primary, scr_rgb, 0.16), outline=_hex(th.accent_primary), width=_s(1.2))
    draw.text((sx0 + _s(38), sy0 + _s(74)), "APP PRINCIPLE", font=_font("Poppins-Bold", 11), fill=_hex(th.accent_primary))

    # Big One-Line Quote inside Screen
    f_pq = _font("DMSerifDisplay-Regular", 44)
    pq_lines = _wrap_text(draw, f"“{phone_quote}”", f_pq, (sx1 - sx0) - _s(48))[:5]
    pqy = sy0 + _s(146)
    for ln in pq_lines:
        draw.text((sx0 + _s(24), pqy), ln, font=f_pq, fill=_hex(th.text_primary))
        pqy += _s(56)

    draw.rounded_rectangle([sx0 + _s(24), pqy + _s(14), sx0 + _s(144), pqy + _s(21)], radius=_s(4), fill=_hex(th.accent_primary))

    # Bottom Mobile Stack Telemetry Dock inside phone screen
    dock_y0 = sy1 - _s(176)
    draw.rounded_rectangle([sx0 + _s(20), dock_y0, sx1 - _s(20), sy1 - _s(34)], radius=_s(20), fill=(*card_rgb, 255), outline=_hex(th.card_border), width=_s(1.2))
    draw.text((sx0 + _s(38), dock_y0 + _s(18)), "NCODE MOBILE ENGINEERING", font=_font("Poppins-Bold", 12), fill=_hex(th.accent_secondary))
    draw.text((sx0 + _s(38), dock_y0 + _s(46)), "Flutter · React Native · iOS · Android", font=_font("Poppins-SemiBold", 14), fill=_hex(th.text_primary))
    draw.text((sx0 + _s(38), dock_y0 + _s(78)), f"{facts['projects_delivered']} Apps & Systems Shipped", font=_font("Poppins-Regular", 13), fill=_hex(th.text_muted))
    # Home indicator bar
    draw.rounded_rectangle([scx - _s(52), sy1 - _s(18), scx + _s(52), sy1 - _s(12)], radius=_s(3), fill=_hex(th.text_muted, 160))

    _draw_footer(canvas, th, facts)
    final_rgb = canvas.resize((W, H), Image.Resampling.LANCZOS).convert("RGB")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    final_rgb.save(out_path, format="JPEG", quality=95, optimize=True)
    logger.info("Phone quote artwork saved [%s]: %s", th.key, out_path)
    return out_path
