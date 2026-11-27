"""Festival greeting template: premium greeting-card look, Pillow only.

Design ideas
- Everything decorative is drawn on a 2x layer and downsampled, so edges are
  smooth (plain Pillow shapes are not anti-aliased).
- A glowing centre piece (diya for Diwali, crescent for Eid, flower for the rest)
  sits inside a layered mandala, over a deep gradient with a warm radial glow.
- Headline uses a gold gradient with a soft shadow, with a letter-spaced label,
  ornamental divider, thin card frame and a brand footer.
- Each festival id maps to a theme (colours + motif). Unknown ids fall back to
  the NCode navy and gold theme, so the template never breaks.

No new dependencies: only Pillow, which the project already uses.
"""
from __future__ import annotations

import math
import random
from typing import Dict, List, Sequence, Tuple

from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

from src.templates.base import W, H, ROOT, load_font, _hex_to_rgb, _wrap_text

LOGO = ROOT / "assets" / "logo.png"
SS = 2  # supersampling factor for decorative art

# Layout constants (1x pixels)
CX = W // 2
MOTIF_CY = 330
MOTIF_R = 250
LABEL_Y = 642
HEAD_BOX = (690, 905)      # top, bottom of the headline box
DIVIDER_Y = 938
SUB_BOX = (968, 1108)
LOGO_CARD_TOP = 1146
FOOT_LINE_Y = 1282
FRAME_INSET = 36

# ---------------------------------------------------------------------------
# Themes
# ---------------------------------------------------------------------------

_GOLD = ("#FFE9B8", "#F5A623", "#B87410")

THEMES: Dict[str, dict] = {
    "default": dict(
        bg=("#060E3A", "#0C1962", "#1B3BB3"), glow="#FFB901", ring="#F5C15C",
        gold=_GOLD, disk="#060E3A", soft="#D6E2FF", motif="flower",
        petals=["#FF5B2E", "#FFB901", "#1B3BB3"], sparkles=16,
    ),
    "diwali": dict(
        bg=("#060E3A", "#0C1962", "#22306B"), glow="#FFB901", ring="#F5C15C",
        gold=_GOLD, disk="#060E3A", soft="#D6E2FF", motif="diya",
        petals=["#FF5B2E", "#FFB901", "#F5C15C"], sparkles=20,
    ),
    "navratri": dict(
        bg=("#250816", "#4A0F2E", "#7A1B35"), glow="#FF9B2F", ring="#F7C65A",
        gold=_GOLD, disk="#2A0A1A", soft="#FFE6D2", motif="flower",
        petals=["#FF7A18", "#E8326B", "#F5C15C"], sparkles=18,
    ),
    "holi": dict(
        bg=("#130A33", "#2A1260", "#4B1A63"), glow="#FF4D94", ring="#FFC857",
        gold=_GOLD, disk="#160C3A", soft="#F1E4FF", motif="flower",
        petals=["#FF3D81", "#FFB300", "#22D3EE", "#8B5CF6"], sparkles=22,
    ),
    "eid": dict(
        bg=("#031A1A", "#06383A", "#0C5A52"), glow="#F5C15C", ring="#F2CF7A",
        gold=_GOLD, disk="#04201F", soft="#DDF3EC", motif="crescent",
        petals=["#F2CF7A", "#2DD4BF"], sparkles=16,
    ),
    "christmas": dict(
        bg=("#07180F", "#0F3322", "#1B5136"), glow="#F5C15C", ring="#F2CF7A",
        gold=_GOLD, disk="#08200F", soft="#E6F5EA", motif="flower",
        petals=["#E23D4B", "#F2CF7A", "#2DB36B"], sparkles=22,
    ),
    "india": dict(
        bg=("#07123A", "#0E2060", "#1A3A8A"), glow="#FF9933", ring="#F5C15C",
        gold=_GOLD, disk="#091744", soft="#E4ECFF", motif="flower",
        petals=["#FF9933", "#FFFFFF", "#138808"], sparkles=12,
    ),
    "tech": dict(
        bg=("#060E3A", "#0C1962", "#1B3BB3"), glow="#1B3BB3", ring="#9CC2FF",
        gold=_GOLD, disk="#060E3A", soft="#DCE8FF", motif="flower",
        petals=["#1B3BB3", "#FF5B2E", "#FFB901"], sparkles=14,
    ),
}

_ID_TO_THEME = {
    "diwali": "diwali",
    "navratri": "navratri", "dussehra": "navratri",
    "holi": "holi",
    "eid_al_fitr": "eid", "eid_al_adha": "eid",
    "christmas": "christmas",
    "republic_day_india": "india", "independence_day_india": "india",
}


def pick_theme(festival_id: str = "", tone: str = "celebratory") -> dict:
    """Resolve a theme dict from a festival id (with or without 'festival_')."""
    fid = (festival_id or "").removeprefix("festival_")
    key = _ID_TO_THEME.get(fid)
    if key is None:
        key = "tech" if tone == "informational" else "default"
    theme = dict(THEMES[key])
    theme["key"] = key
    if tone == "respectful" and key not in ("eid", "india"):
        theme["sparkles"] = max(4, theme["sparkles"] // 3)
    return theme


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------

def _rgb(h: str) -> Tuple[int, int, int]:
    return _hex_to_rgb(h)


def _rgba(h: str, a: int) -> Tuple[int, int, int, int]:
    r, g, b = _hex_to_rgb(h)
    return (r, g, b, a)


def _s(v: float) -> int:
    return int(round(v * SS))


def _vgrad(w: int, h: int, stops: Sequence[str]) -> Image.Image:
    """Vertical gradient (2 or 3 hex stops) as an RGB image."""
    w, h = max(1, w), max(1, h)
    g = Image.linear_gradient("L").resize((w, h), Image.BILINEAR)
    if len(stops) == 3:
        return ImageOps.colorize(g, _rgb(stops[0]), _rgb(stops[2]), mid=_rgb(stops[1]))
    return ImageOps.colorize(g, _rgb(stops[0]), _rgb(stops[-1]))


def _glow_disc(diam: int, color: str, strength: float, power: float = 2.0) -> Image.Image:
    """Soft radial glow as an RGBA disc (transparent edges)."""
    m = Image.radial_gradient("L").resize((diam, diam), Image.BILINEAR)
    # radial_gradient only reaches white at the corners; stretch it so the
    # glow is fully transparent at the inscribed circle (no visible box edge)
    m = m.point(lambda v: min(255, int(v * 255 / 180.0)))
    m = ImageOps.invert(m).point(lambda v: int(255 * strength * ((v / 255.0) ** power)))
    disc = Image.new("RGBA", (diam, diam), _rgba(color, 255))
    disc.putalpha(m)
    return disc


def _paste_glow(bg: Image.Image, cx: int, cy: int, diam: int, color: str,
                strength: float, power: float = 2.0) -> None:
    disc = _glow_disc(diam, color, strength, power)
    bg.paste(disc, (cx - diam // 2, cy - diam // 2), disc)


def _petal_pts(cx: float, cy: float, ang: float, r0: float, r1: float,
               hw: float, n: int = 26) -> List[Tuple[float, float]]:
    ca, sa = math.cos(ang), math.sin(ang)
    px, py = -sa, ca
    left, right = [], []
    for i in range(n + 1):
        t = i / n
        d = r0 + (r1 - r0) * t
        w = hw * (math.sin(math.pi * t) ** 0.85)
        left.append((cx + ca * d + px * w, cy + sa * d + py * w))
        right.append((cx + ca * d - px * w, cy + sa * d - py * w))
    return left + right[::-1]


def _outline(d: ImageDraw.ImageDraw, pts, color, width: float) -> None:
    d.line(list(pts) + [pts[0]], fill=color, width=max(1, _s(width)), joint="curve")


def _circle(d: ImageDraw.ImageDraw, cx, cy, r, outline=None, fill=None, width=1.5) -> None:
    d.ellipse((cx - r, cy - r, cx + r, cy + r), outline=outline, fill=fill,
              width=max(1, _s(width)))


def _star4(d: ImageDraw.ImageDraw, x: float, y: float, size: float, fill) -> None:
    k = size * 0.16
    pts = [(x, y - size), (x + k, y - k), (x + size, y), (x + k, y + k),
           (x, y + size), (x - k, y + k), (x - size, y), (x - k, y - k)]
    d.polygon(pts, fill=fill)


def _fill_gradient(layer: Image.Image, mask: Image.Image, stops: Sequence[str]) -> None:
    bbox = mask.getbbox()
    if not bbox:
        return
    g = _vgrad(bbox[2] - bbox[0], bbox[3] - bbox[1], stops).convert("RGBA")
    layer.paste(g, (bbox[0], bbox[1]), mask.crop(bbox))


# ---------------------------------------------------------------------------
# Background
# ---------------------------------------------------------------------------

def _background(theme: dict) -> Image.Image:
    bg = _vgrad(W, H, theme["bg"]).convert("RGB")
    # warm radial glow behind the centre piece, plus a faint one at the bottom
    _paste_glow(bg, CX, MOTIF_CY + 10, 1250, theme["glow"], 0.40, 2.2)
    _paste_glow(bg, CX, MOTIF_CY + 40, 640, theme["glow"], 0.22, 1.6)
    _paste_glow(bg, CX, H + 40, 1000, theme["petals"][-1], 0.10, 2.0)
    # vignette
    v = Image.radial_gradient("L").resize((int(W * 1.7), int(H * 1.7)), Image.BILINEAR)
    left, top = (v.width - W) // 2, (v.height - H) // 2
    v = v.crop((left, top, left + W, top + H)).point(lambda p: int(150 * (p / 255.0) ** 2.2))
    bg.paste(Image.new("RGB", (W, H), (2, 5, 16)), (0, 0), v)
    return bg


def _add_grain(img: Image.Image, seed: str, amount: float = 0.05) -> Image.Image:
    """Very light, seeded film grain (removes gradient banding, stays reproducible)."""
    if not amount:
        return img
    raw = random.Random(seed + "_grain").getrandbits(8 * W * H).to_bytes(W * H, "little")
    noise = Image.frombytes("L", (W, H), raw).convert("RGB")
    return Image.blend(img, noise, amount * 0.5)


# ---------------------------------------------------------------------------
# Motifs (drawn on the 2x art layer)
# ---------------------------------------------------------------------------

def _draw_mandala(layer: Image.Image, theme: dict) -> None:
    d = ImageDraw.Draw(layer)
    cx, cy, R = _s(CX), _s(MOTIF_CY), _s(MOTIF_R)
    ring = _rgba(theme["ring"], 240)
    soft = _rgba(theme["ring"], 140)
    faint = _rgba(theme["ring"], 80)
    cols = theme["petals"]

    # radiating halo rays
    for i in range(72):
        a = math.radians(i * 5)
        r0, r1 = R * 1.045, R * (1.075 if i % 2 else 1.11)
        d.line([(cx + math.cos(a) * r0, cy + math.sin(a) * r0),
                (cx + math.cos(a) * r1, cy + math.sin(a) * r1)],
               fill=faint if i % 2 else soft, width=_s(1.6))

    # outer rings
    _circle(d, cx, cy, R, outline=ring, width=3)
    _circle(d, cx, cy, R * 0.968, outline=soft, width=1.4)
    _circle(d, cx, cy, R * 0.80, outline=soft, width=1.6)
    _circle(d, cx, cy, R * 0.56, outline=ring, width=2.6)

    # dotted ring
    for i in range(72):
        a = math.radians(i * 5)
        rx, ry = cx + math.cos(a) * R * 0.884, cy + math.sin(a) * R * 0.884
        _circle(d, rx, ry, _s(2.3 if i % 2 else 1.5), fill=ring if i % 2 else soft)

    # outer fine petals (36)
    for i in range(36):
        a = math.radians(i * 10)
        pts = _petal_pts(cx, cy, a, R * 0.805, R * 0.962, R * 0.034)
        d.polygon(pts, fill=_rgba(cols[i % len(cols)], 85))
        _outline(d, pts, soft, 1.4)

    # main petals (18), coloured fills + bright outline
    for i in range(18):
        a = math.radians(i * 20 + 10)
        c = cols[i % len(cols)]
        pts = _petal_pts(cx, cy, a, R * 0.565, R * 0.80, R * 0.085)
        d.polygon(pts, fill=_rgba(c, 105))
        _outline(d, pts, ring, 2)
        inner = _petal_pts(cx, cy, a, R * 0.60, R * 0.745, R * 0.040)
        _outline(d, inner, soft, 1.3)
        tx, ty = cx + math.cos(a) * R * 0.80, cy + math.sin(a) * R * 0.80
        _circle(d, tx, ty, _s(3.2), fill=ring)

    # between-petal accents
    for i in range(18):
        a = math.radians(i * 20)
        pts = _petal_pts(cx, cy, a, R * 0.565, R * 0.69, R * 0.030)
        _outline(d, pts, faint, 1.2)

    # dark centre disk so the centre piece reads clearly
    disk_r = R * 0.545
    _circle(d, cx, cy, disk_r, fill=_rgba(theme["disk"], 238))
    _circle(d, cx, cy, disk_r, outline=ring, width=2.6)
    _circle(d, cx, cy, disk_r * 0.93, outline=faint, width=1.2)


def _draw_flower_core(layer: Image.Image, theme: dict) -> None:
    d = ImageDraw.Draw(layer)
    cx, cy, R = _s(CX), _s(MOTIF_CY), _s(MOTIF_R)
    ring = _rgba(theme["ring"], 240)
    cols = theme["petals"]
    for i in range(12):
        a = math.radians(i * 30)
        pts = _petal_pts(cx, cy, a, R * 0.10, R * 0.50, R * 0.095)
        d.polygon(pts, fill=_rgba(cols[i % len(cols)], 95))
        _outline(d, pts, ring, 2)
    for i in range(12):
        a = math.radians(i * 30 + 15)
        pts = _petal_pts(cx, cy, a, R * 0.08, R * 0.30, R * 0.05)
        _outline(d, pts, _rgba(theme["ring"], 150), 1.4)
    mask = Image.new("L", layer.size, 0)
    ImageDraw.Draw(mask).ellipse(
        (cx - R * 0.115, cy - R * 0.115, cx + R * 0.115, cy + R * 0.115), fill=255)
    _fill_gradient(layer, mask, theme["gold"])


def _flame_pts(cx: float, base_y: float, h: float, w: float, lean: float = 0.07, n: int = 48):
    raw = [(i / n) ** 0.72 * ((1 - (i / n) ** 3.4) ** 0.55) for i in range(n + 1)]
    peak = max(raw) or 1.0
    left, right = [], []
    for i, hw in enumerate(raw):
        t = i / n
        y = base_y - h + h * t
        x_off = lean * h * ((1 - t) ** 2)
        wv = w * hw / peak
        left.append((cx + x_off - wv, y))
        right.append((cx + x_off + wv, y))
    return left + right[::-1]


def _draw_diya(layer: Image.Image, theme: dict) -> None:
    cx, cy, R = _s(CX), _s(MOTIF_CY), _s(MOTIF_R)
    size = layer.size

    a = R * 0.44          # bowl half width
    b = R * 0.23          # bowl depth
    rim_y = cy + R * 0.16

    # bowl
    bowl = Image.new("L", size, 0)
    pts = []
    for i in range(61):
        th = math.pi * i / 60
        pts.append((cx + a * math.cos(th), rim_y + b * (math.sin(th) ** 0.92)))
    ImageDraw.Draw(bowl).polygon(pts, fill=255)
    _fill_gradient(layer, bowl, ("#FFD98A", "#F5A623", "#9A5B0A"))

    # foot
    foot = Image.new("L", size, 0)
    ImageDraw.Draw(foot).rounded_rectangle(
        (cx - R * 0.14, rim_y + b - R * 0.015, cx + R * 0.14, rim_y + b + R * 0.045),
        radius=_s(8), fill=255)
    _fill_gradient(layer, foot, ("#E39A1D", "#8A5208"))

    d = ImageDraw.Draw(layer)
    # decorative dots and highlight along the bowl
    for i in range(1, 8):
        th = math.pi * i / 8
        x = cx + a * 0.80 * math.cos(th)
        y = rim_y + b * 0.58 * (math.sin(th) ** 0.9)
        _circle(d, x, y, _s(3.6), fill=_rgba("#7A4606", 210))
    d.arc((cx - a * 0.86, rim_y - b * 0.55, cx + a * 0.86, rim_y + b * 0.95),
          start=20, end=160, fill=_rgba("#FFF0C8", 150), width=_s(1.6))

    # rim and oil
    d.ellipse((cx - a, rim_y - R * 0.05, cx + a, rim_y + R * 0.05), fill=_rgba("#FFE3A0", 255))
    d.ellipse((cx - a * 0.90, rim_y - R * 0.038, cx + a * 0.90, rim_y + R * 0.040),
              fill=_rgba("#6B3A04", 255))
    d.ellipse((cx - a * 0.55, rim_y - R * 0.020, cx + a * 0.55, rim_y + R * 0.028),
              fill=_rgba("#9A5A0C", 255))

    # wick
    d.rounded_rectangle((cx - _s(2.6), rim_y - R * 0.075, cx + _s(2.6), rim_y + R * 0.01),
                        radius=_s(2), fill=_rgba("#2A1704", 255))

    # flame: outer, middle, inner
    base = rim_y - R * 0.055
    fh, fw = R * 0.44, R * 0.105
    for sh, sw, stops in [
        (1.00, 1.00, ("#FFE9A0", "#FF8A1F")),
        (0.72, 0.64, ("#FFF6D2", "#FFC24A")),
        (0.40, 0.34, ("#FFFFFF", "#FFF1B8")),
    ]:
        m = Image.new("L", size, 0)
        ImageDraw.Draw(m).polygon(_flame_pts(cx, base, fh * sh, fw * sw), fill=255)
        _fill_gradient(layer, m, stops)


def _draw_crescent(layer: Image.Image, theme: dict) -> None:
    cx, cy, R = _s(CX), _s(MOTIF_CY), _s(MOTIF_R)
    size = layer.size
    r = R * 0.36
    mask = Image.new("L", size, 0)
    md = ImageDraw.Draw(mask)
    ox = cx - R * 0.04
    md.ellipse((ox - r, cy - r, ox + r, cy + r), fill=255)
    md.ellipse((ox - r + r * 0.42, cy - r * 0.86, ox + r + r * 0.48, cy + r * 0.86), fill=0)
    _fill_gradient(layer, mask, theme["gold"])
    # five-point star
    sx, sy, sr = cx + R * 0.20, cy - R * 0.05, R * 0.095
    pts = []
    for i in range(10):
        ang = -math.pi / 2 + i * math.pi / 5
        rad = sr if i % 2 == 0 else sr * 0.42
        pts.append((sx + math.cos(ang) * rad, sy + math.sin(ang) * rad))
    sm = Image.new("L", size, 0)
    ImageDraw.Draw(sm).polygon(pts, fill=255)
    _fill_gradient(layer, sm, theme["gold"])


def _draw_frame(layer: Image.Image, theme: dict) -> None:
    d = ImageDraw.Draw(layer)
    i = _s(FRAME_INSET)
    ring = _rgba(theme["ring"], 150)
    faint = _rgba(theme["ring"], 70)
    d.rounded_rectangle((i, i, _s(W) - i, _s(H) - i), radius=_s(26), outline=ring, width=_s(2))
    j = i + _s(10)
    d.rounded_rectangle((j, j, _s(W) - j, _s(H) - j), radius=_s(18), outline=faint, width=_s(1))
    for y in (i, _s(H) - i):
        x, s = _s(CX), _s(7)
        d.polygon([(x, y - s), (x + s, y), (x, y + s), (x - s, y)], fill=_rgba(theme["ring"], 255))
    for x in (i, _s(W) - i):
        for y in (i, _s(H) - i):
            _circle(d, x, y, _s(4), fill=_rgba(theme["ring"], 255))


def _draw_sparkles(layer: Image.Image, theme: dict, seed: str) -> None:
    rng = random.Random(seed)
    d = ImageDraw.Draw(layer)
    mx, my, mr = CX, MOTIF_CY, MOTIF_R * 1.18

    def allowed(x: float, y: float, pad: float = 0) -> bool:
        lo = FRAME_INSET + 26
        if not (lo < x < W - lo and lo < y < H - lo):
            return False
        if math.hypot(x - mx, y - my) < mr + pad:
            return False
        if 610 < y < 1125 and 70 < x < W - 70:       # text zone
            return False
        if 1125 <= y < 1312 and 190 < x < 890:       # logo + footer line zone
            return False
        return True

    placed, tries, target = 0, 0, theme["sparkles"]
    while placed < target and tries < 600:
        tries += 1
        x, y = rng.uniform(0, W), rng.uniform(0, H)
        size = rng.choice([7, 9, 11, 14, 18, 24])
        if not allowed(x, y, size):
            continue
        col = _rgba(rng.choice(["#FFFFFF", theme["ring"], theme["gold"][0]]), rng.randint(150, 255))
        _star4(d, _s(x), _s(y), _s(size), col)
        placed += 1

    for _ in range(int(target * 1.6)):
        x, y = rng.uniform(0, W), rng.uniform(0, H)
        r = rng.uniform(2.0, 4.2)
        if allowed(x, y, r):
            _circle(d, _s(x), _s(y), _s(r), fill=_rgba(theme["ring"], rng.randint(90, 190)))


def _soft_bokeh(bg: Image.Image, theme: dict, seed: str) -> None:
    """Large, faint out-of-focus circles near the sides for depth."""
    rng = random.Random(seed + "_bokeh")
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    for _ in range(9):
        x = rng.choice([rng.uniform(-30, 190), rng.uniform(W - 190, W + 30)])
        y = rng.uniform(60, H - 60)
        r = rng.uniform(26, 70)
        d.ellipse((x - r, y - r, x + r, y + r),
                  fill=_rgba(rng.choice([theme["ring"], theme["glow"]]), rng.randint(14, 30)))
    layer = layer.filter(ImageFilter.GaussianBlur(5))
    bg.paste(layer, (0, 0), layer)


# ---------------------------------------------------------------------------
# Text helpers
# ---------------------------------------------------------------------------

def _layout(draw: ImageDraw.ImageDraw, text: str, font_name: str, start: int,
            min_size: int, max_w: int, max_h: int, lead: float = 1.16):
    """Pick the biggest font size where the wrapped text fits the box."""
    size = start
    while size >= min_size:
        font = load_font(font_name, size)
        lines = _wrap_text(draw, text, font, max_w)
        lh = int(size * lead)
        widest = max(draw.textlength(ln, font=font) for ln in lines)
        if widest <= max_w and len(lines) * lh <= max_h:
            return font, lines, lh
        size -= 2
    font = load_font(font_name, min_size)
    lh = int(min_size * lead)
    lines = _wrap_text(draw, text, font, max_w)
    n = max(1, max_h // lh)
    if len(lines) > n:
        lines = lines[:n]
        lines[-1] = lines[-1].rstrip(" .,;:") + "..."
    fixed = []
    for ln in lines:
        while len(ln) > 1 and draw.textlength(ln, font=font) > max_w:
            ln = ln[:-1]
        fixed.append(ln)
    return font, fixed, lh


def _tracked_width(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.FreeTypeFont,
                   tracking: float) -> float:
    return sum(draw.textlength(c, font=font) for c in text) + tracking * max(0, len(text) - 1)


def _draw_tracked(draw: ImageDraw.ImageDraw, cx: float, cy: float, text: str,
                  font: ImageFont.FreeTypeFont, fill, tracking: float) -> float:
    total = _tracked_width(draw, text, font, tracking)
    x = cx - total / 2
    for ch in text:
        draw.text((x, cy), ch, font=font, fill=fill, anchor="lm")
        x += draw.textlength(ch, font=font) + tracking
    return total


def _mix(a: str, b: str, t: float) -> Tuple[int, int, int]:
    ra, rb = _rgb(a), _rgb(b)
    return tuple(int(ra[i] + (rb[i] - ra[i]) * t) for i in range(3))  # type: ignore[return-value]


def _draw_gold_headline(img: Image.Image, lines: List[str], font: ImageFont.FreeTypeFont,
                        lh: int, box: Tuple[int, int], theme: dict) -> None:
    top, bottom = box
    y0 = top + (bottom - top - lh * len(lines)) // 2
    mask = Image.new("L", (W, H), 0)
    md = ImageDraw.Draw(mask)
    for i, ln in enumerate(lines):
        md.text((CX, y0 + i * lh), ln, font=font, fill=255, anchor="ma")
    shadow = mask.filter(ImageFilter.GaussianBlur(10)).point(lambda p: int(p * 0.75))
    img.paste(Image.new("RGB", (W, H), (2, 6, 20)), (0, 3), shadow)
    glow = mask.filter(ImageFilter.GaussianBlur(18)).point(lambda p: int(p * 0.30))
    img.paste(Image.new("RGB", (W, H), _rgb(theme["glow"])), (0, 0), glow)
    bbox = mask.getbbox()
    if bbox:
        grad = _vgrad(bbox[2] - bbox[0], bbox[3] - bbox[1], theme["gold"]).convert("RGB")
        img.paste(grad, (bbox[0], bbox[1]), mask.crop(bbox))


def _draw_divider(layer: Image.Image, theme: dict) -> None:
    d = ImageDraw.Draw(layer)
    y, cx = _s(DIVIDER_Y), _s(CX)
    ring = _rgba(theme["ring"], 235)
    for sign in (-1, 1):
        for i in range(60):
            t = i / 59
            x0 = cx + sign * (_s(22) + _s(190) * t)
            x1 = cx + sign * (_s(22) + _s(190) * min(1, t + 1 / 59))
            d.line([(x0, y), (x1, y)], fill=_rgba(theme["ring"], int(235 * (1 - t) ** 1.2)),
                   width=_s(1.8))
        _circle(d, cx + sign * _s(36), y, _s(2.8), fill=ring)
    s = _s(9)
    d.polygon([(cx, y - s), (cx + s, y), (cx, y + s), (cx - s, y)], fill=ring)
    s2 = _s(4)
    d.polygon([(cx, y - s2), (cx + s2, y), (cx, y + s2), (cx - s2, y)], fill=_rgba(theme["disk"], 255))


def _paste_logo_card(img: Image.Image) -> None:
    """White rounded card with a soft shadow, logo centred inside."""
    if not LOGO.exists():
        return
    logo = Image.open(LOGO).convert("RGBA")
    target_w = 260
    logo = logo.resize((target_w, int(logo.height * target_w / logo.width)), Image.LANCZOS)
    pad_x, pad_y = 26, 16
    cw, ch = logo.width + pad_x * 2, logo.height + pad_y * 2
    x, y = (W - cw) // 2, LOGO_CARD_TOP
    sh = Image.new("L", (W, H), 0)
    ImageDraw.Draw(sh).rounded_rectangle((x, y + 8, x + cw, y + ch + 8), radius=20, fill=170)
    sh = sh.filter(ImageFilter.GaussianBlur(14))
    img.paste(Image.new("RGB", (W, H), (0, 0, 0)), (0, 0), sh)
    card = Image.new("L", (cw * SS, ch * SS), 0)
    ImageDraw.Draw(card).rounded_rectangle((0, 0, cw * SS - 1, ch * SS - 1), radius=18 * SS, fill=255)
    card = card.resize((cw, ch), Image.LANCZOS)
    img.paste(Image.new("RGB", (cw, ch), (255, 255, 255)), (x, y), card)
    img.paste(logo, (x + pad_x, y + pad_y), logo)


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def render(
    headline: str,
    subtext: str,
    festival_name: str,
    emoji_hint: str = "",
    tone: str = "celebratory",
    festival_id: str = "",
) -> Image.Image:
    """Render a festival greeting card (1080 x 1350 RGB)."""
    theme = pick_theme(festival_id, tone)
    seed = festival_id or festival_name or "festival"
    motif = theme["motif"]

    # 1) background (1x)
    bg = _background(theme)
    _soft_bokeh(bg, theme, seed)

    # 2) art layers (2x): back = mandala and disk, front = centre piece and details
    back = Image.new("RGBA", (W * SS, H * SS), (0, 0, 0, 0))
    _draw_mandala(back, theme)
    art = Image.new("RGBA", (W * SS, H * SS), (0, 0, 0, 0))
    if motif == "diya":
        _draw_diya(art, theme)
    elif motif == "crescent":
        _draw_crescent(art, theme)
    else:
        _draw_flower_core(art, theme)
    _draw_sparkles(art, theme, seed)
    _draw_frame(art, theme)
    _draw_divider(art, theme)

    # label flanking lines (need the label width first)
    probe = ImageDraw.Draw(Image.new("RGB", (10, 10)))
    label = (festival_name or "").upper()
    label_font = load_font("Poppins-Medium.ttf", 26)
    tracking = 5.0
    max_label_w = W - 360
    while _tracked_width(probe, label, label_font, tracking) > max_label_w and tracking > 1.0:
        tracking -= 0.5
    while _tracked_width(probe, label, label_font, tracking) > max_label_w and len(label) > 8:
        label = label[:-2].rstrip() + "."
    lw = _tracked_width(probe, label, label_font, tracking)
    ad = ImageDraw.Draw(art)
    for sign in (-1, 1):
        x0 = _s(CX + sign * (lw / 2 + 24))
        x1 = _s(CX + sign * (lw / 2 + 24 + 70))
        ad.line([(x0, _s(LABEL_Y)), (x1, _s(LABEL_Y))], fill=_rgba(theme["ring"], 200), width=_s(1.8))
        _circle(ad, x0, _s(LABEL_Y), _s(2.6), fill=_rgba(theme["ring"], 255))

    # 3) composite: bloom (soft glow of the art) + flame glow + crisp art
    both = Image.alpha_composite(back, art)
    bloom = both.filter(ImageFilter.GaussianBlur(_s(10)))
    bloom.putalpha(bloom.getchannel("A").point(lambda a: min(255, int(a * 1.35))))
    base = bg.convert("RGBA")
    base.alpha_composite(bloom.resize((W, H), Image.LANCZOS))
    base.alpha_composite(back.resize((W, H), Image.LANCZOS))
    if motif == "diya":   # warm light from the flame, above the dark disk
        fy = int(MOTIF_CY + MOTIF_R * 0.14 - MOTIF_R * 0.22)
        base.alpha_composite(_glow_disc(420, "#FFB347", 0.75, 1.8), (CX - 210, fy - 210))
    base.alpha_composite(art.resize((W, H), Image.LANCZOS))
    img = _add_grain(base.convert("RGB"), seed, 0.05)

    draw = ImageDraw.Draw(img)

    # 4) label
    _draw_tracked(draw, CX, LABEL_Y, label, label_font, _rgb(theme["ring"]), tracking)

    # 5) headline (gold gradient)
    font, lines, lh = _layout(draw, headline, "Poppins-Bold.ttf", 132, 44,
                              W - 170, HEAD_BOX[1] - HEAD_BOX[0])
    _draw_gold_headline(img, lines, font, lh, HEAD_BOX, theme)

    # 6) message
    draw = ImageDraw.Draw(img)
    sfont, slines, slh = _layout(draw, subtext, "Poppins-Light.ttf", 40, 24,
                                 W - 220, SUB_BOX[1] - SUB_BOX[0], lead=1.32)
    sy = SUB_BOX[0] + (SUB_BOX[1] - SUB_BOX[0] - slh * len(slines)) // 2
    for i, ln in enumerate(slines):
        draw.text((CX, sy + i * slh), ln, font=sfont, fill=_rgb(theme["soft"]), anchor="ma")

    # 7) footer: logo card, tagline and handle
    _paste_logo_card(img)
    draw = ImageDraw.Draw(img)
    foot_font = load_font("Poppins-Medium.ttf", 21)
    muted = _mix(theme["ring"], theme["bg"][1], 0.30)
    _draw_tracked(draw, CX, FOOT_LINE_Y, "INNOVATE. TRANSFORM. SCALE.   \u2022   @ncodetechnologiesinc",
                  foot_font, muted, 2.0)
    return img
