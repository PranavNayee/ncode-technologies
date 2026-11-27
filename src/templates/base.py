"""Base template helpers — shared drawing primitives."""
from __future__ import annotations

import logging
from pathlib import Path
from typing import Optional, Tuple

from PIL import Image, ImageDraw, ImageFont, ImageFilter

logger = logging.getLogger(__name__)

ROOT = Path(__file__).resolve().parent.parent.parent

# Canvas size (Instagram 4:5)
W, H = 1080, 1350

# Brand colours matching NCode Technologies brand identity
COLOR = {
    "primary":     "#060B18",  # Deep Space Obsidian Navy
    "secondary":   "#00E5FF",  # Vibrant Electric Neon Cyan
    "accent":      "#E024C3",  # Signature Cyber Neon Magenta / Pink
    "accent_blue": "#3B82F6",  # Electric Royal Blue
    "accent_gold": "#FFB901",  # Golden Amber
    "bg_light":    "#0B132B",  # Deep Tech Midnight Blue
    "bg_dark":     "#060B18",  # Deep Space Obsidian
    "text_dark":   "#060B18",  # Crisp deep obsidian text
    "text_light":  "#FFFFFF",  # Pure crisp white text
    "text_muted":  "#94A3B8",  # Slate silver secondary text
    "success":     "#10B981",  # Emerald verified green
    "card_bg":     "#0C142A",  # Frosted dark glassmorphism card
}


def get_brand_colors() -> dict[str, str]:
    """Return unified brand color palette from config/brand.yaml with fallback."""
    colors = dict(COLOR)
    try:
        from src.utils import load_brand
        b = load_brand()
        if "colors" in b:
            colors.update(b["colors"])
    except Exception:
        pass
    return colors

FONT_DIR = ROOT / "assets" / "fonts"


def _hex_to_rgb(hex_color: str) -> Tuple[int, int, int]:
    h = hex_color.lstrip("#")
    return tuple(int(h[i:i+2], 16) for i in (0, 2, 4))  # type: ignore[return-value]


def _hex_to_rgba(hex_color: str, alpha: int = 255) -> Tuple[int, int, int, int]:
    r, g, b = _hex_to_rgb(hex_color)
    return (r, g, b, alpha)


def load_font(name: str, size: int) -> ImageFont.FreeTypeFont:
    """Load a font by filename from assets/fonts, with fallback."""
    path = FONT_DIR / name
    if path.exists():
        try:
            return ImageFont.truetype(str(path), size)
        except Exception as e:
            logger.warning("Failed to load %s at size %d: %s", name, size, e)
    # Fallback
    try:
        return ImageFont.truetype(str(FONT_DIR / "Poppins-Regular.ttf"), size)
    except Exception:
        return ImageFont.load_default()


def draw_gradient_background(
    img: Image.Image,
    color_top: str,
    color_bottom: str,
) -> None:
    """Draw a vertical linear gradient on the image in-place."""
    top = _hex_to_rgb(color_top)
    bot = _hex_to_rgb(color_bottom)
    draw = ImageDraw.Draw(img)
    for y in range(img.height):
        t = y / img.height
        r = int(top[0] + (bot[0] - top[0]) * t)
        g = int(top[1] + (bot[1] - top[1]) * t)
        b = int(top[2] + (bot[2] - top[2]) * t)
        draw.line([(0, y), (img.width, y)], fill=(r, g, b))


def draw_rosette(img: Image.Image, cx: int, cy: int, r: int, color: str) -> None:
    """Draw a festival-neutral rosette (rings + petals) — no emoji fonts needed."""
    import math
    d = ImageDraw.Draw(img)
    for i in range(12):
        a = math.radians(i * 30)
        px, py = cx + math.cos(a) * r * 0.62, cy + math.sin(a) * r * 0.62
        pr = r * 0.30
        d.ellipse((px - pr, py - pr, px + pr, py + pr), outline=color, width=4)
    d.ellipse((cx - r, cy - r, cx + r, cy + r), outline=color, width=5)
    d.ellipse((cx - r * 0.28, cy - r * 0.28, cx + r * 0.28, cy + r * 0.28), fill=color)


def draw_geometric_accent(
    draw: ImageDraw.Draw,
    img_w: int,
    img_h: int,
    color: str,
    alpha: int = 30,
) -> Image.Image:
    """Draw subtle geometric shapes as decorative background elements."""
    # Large circle top-right
    r, g, b = _hex_to_rgb(color)
    # We use an overlay image for transparency
    overlay = Image.new("RGBA", (img_w, img_h), (0, 0, 0, 0))
    odraw = ImageDraw.Draw(overlay)
    # Big circle top-right
    odraw.ellipse(
        [img_w - 300, -150, img_w + 150, 300],
        fill=(r, g, b, alpha),
    )
    # Small circle bottom-left
    odraw.ellipse(
        [-100, img_h - 200, 200, img_h + 100],
        fill=(r, g, b, alpha),
    )
    # Diagonal band
    odraw.polygon(
        [(0, img_h - 400), (img_w, img_h - 100), (img_w, img_h), (0, img_h)],
        fill=(r, g, b, int(alpha * 0.5)),
    )
    return overlay


def paste_logo(
    img: Image.Image,
    logo_path: Path,
    position: str = "bottom_center",
    max_width: int = 200,
    padding: int = 40,
) -> None:
    """Paste the NCode logo onto the image at the specified position."""
    if not logo_path.exists():
        logger.warning("Logo not found at %s", logo_path)
        return
    try:
        logo = Image.open(logo_path).convert("RGBA")
        # Resize maintaining aspect ratio
        ratio = min(max_width / logo.width, 60 / logo.height)
        new_w = int(logo.width * ratio)
        new_h = int(logo.height * ratio)
        logo = logo.resize((new_w, new_h), Image.LANCZOS)

        iw, ih = img.size
        if position == "bottom_center":
            x = (iw - new_w) // 2
            y = ih - new_h - padding
        elif position == "top_left":
            x = padding
            y = padding
        elif position == "top_center":
            x = (iw - new_w) // 2
            y = padding
        else:
            x = padding
            y = padding

        # Create a white background patch for the logo area
        card = Image.new("RGBA", img.size, (0, 0, 0, 0))
        ImageDraw.Draw(card).rounded_rectangle(
            (x - 18, y - 12, x + new_w + 18, y + new_h + 12),
            radius=14, fill=(255, 255, 255, 255),
        )
        img.alpha_composite(card) if img.mode == "RGBA" else img.paste(card, (0, 0), card)
        img.paste(logo, (x, y), logo)
    except Exception as e:
        logger.warning("Failed to paste logo: %s", e)


def draw_vector_icon(
    draw: ImageDraw.Draw,
    cx: float,
    cy: float,
    name: str,
    color: str | tuple,
    size: float = 24.0,
    line_width: float = 2.0,
) -> None:
    """Draw a clean, crisp vector icon using PIL shapes with zero emoji dependencies.

    Supported names:
    - 'bolt' / 'lightning': High-performance lightning bolt
    - 'shield': Security shield with checkmark
    - 'server' / 'cloud' / 'layers': Cloud server stack
    - 'code' / 'brackets': Engineering < / >
    - 'rocket': Rocket ship
    - 'arrow': Right-pointing triangle arrow
    - 'check': Clean checkmark
    - 'sparkle' / 'diamond': 4-pointed diamond star
    """
    s = size / 24.0
    lw = max(1, int(round(line_width * s)))

    if name in ("bolt", "lightning"):
        pts = [
            (cx + 1 * s, cy - 11 * s),
            (cx - 7 * s, cy + 1 * s),
            (cx - 1 * s, cy + 1 * s),
            (cx - 3 * s, cy + 11 * s),
            (cx + 7 * s, cy - 1 * s),
            (cx + 1 * s, cy - 1 * s),
        ]
        draw.polygon(pts, fill=color)
    elif name == "shield":
        pts = [
            (cx, cy - 11 * s),
            (cx + 9 * s, cy - 7 * s),
            (cx + 9 * s, cy + 2 * s),
            (cx, cy + 11 * s),
            (cx - 9 * s, cy + 2 * s),
            (cx - 9 * s, cy - 7 * s),
        ]
        draw.polygon(pts, outline=color, width=lw)
        c_pts = [
            (cx - 4 * s, cy),
            (cx - 1 * s, cy + 4 * s),
            (cx + 5 * s, cy - 3 * s),
        ]
        draw.line(c_pts, fill=color, width=lw)
    elif name in ("server", "layers", "cloud"):
        for dy in (-6 * s, 0, 6 * s):
            draw.rounded_rectangle(
                (cx - 9 * s, cy + dy - 2 * s, cx + 9 * s, cy + dy + 2 * s),
                radius=max(1, int(2 * s)),
                fill=color,
            )
            draw.ellipse(
                [cx - 7 * s, cy + dy - 1 * s, cx - 5 * s, cy + dy + 1 * s],
                fill="#FFFFFF",
            )
    elif name in ("code", "brackets"):
        draw.line([(cx - 3 * s, cy - 7 * s), (cx - 8 * s, cy), (cx - 3 * s, cy + 7 * s)], fill=color, width=lw)
        draw.line([(cx + 3 * s, cy - 7 * s), (cx + 8 * s, cy), (cx + 3 * s, cy + 7 * s)], fill=color, width=lw)
        draw.line([(cx + 2 * s, cy - 8 * s), (cx - 2 * s, cy + 8 * s)], fill=color, width=lw)
    elif name == "arrow":
        pts = [
            (cx - 4 * s, cy - 6 * s),
            (cx + 6 * s, cy),
            (cx - 4 * s, cy + 6 * s),
        ]
        draw.polygon(pts, fill=color)
    elif name == "check":
        pts = [
            (cx - 7 * s, cy),
            (cx - 2 * s, cy + 6 * s),
            (cx + 8 * s, cy - 6 * s),
        ]
        draw.line(pts, fill=color, width=lw)
    elif name in ("sparkle", "diamond"):
        pts = [
            (cx, cy - 10 * s),
            (cx + 3 * s, cy - 3 * s),
            (cx + 10 * s, cy),
            (cx + 3 * s, cy + 3 * s),
            (cx, cy + 10 * s),
            (cx - 3 * s, cy + 3 * s),
            (cx - 10 * s, cy),
            (cx - 3 * s, cy - 3 * s),
        ]
        draw.polygon(pts, fill=color)


def draw_tracked_text(
    draw: ImageDraw.Draw,
    x: float,
    y: float,
    text: str,
    font: ImageFont.FreeTypeFont,
    fill,
    tracking: float = 2.0,
    anchor: str = "mm",
) -> float:
    """Draw text with character-by-character tracking and accurate anchor positioning."""
    total_w = sum(draw.textlength(ch, font=font) for ch in text) + tracking * max(0, len(text) - 1)
    h_align = anchor[0] if len(anchor) >= 1 else "m"
    if h_align == "m":
        cur_x = x - total_w / 2
    elif h_align == "r":
        cur_x = x - total_w
    else:  # "l"
        cur_x = x

    v_align = anchor[1] if len(anchor) >= 2 else "m"
    for ch in text:
        draw.text((cur_x, y), ch, font=font, fill=fill, anchor=f"l{v_align}")
        cur_x += draw.textlength(ch, font=font) + tracking
    return total_w


def draw_instagram_handle(
    draw: ImageDraw.Draw,
    handle: str,
    img_w: int,
    img_h: int,
    color: str = "#FFFFFF",
    font_size: int = 24,
) -> None:
    """Draw the Instagram handle at the bottom of the image."""
    font = load_font("Poppins-Medium.ttf", font_size)
    bbox = draw.textbbox((0, 0), handle, font=font)
    text_w = bbox[2] - bbox[0]
    x = (img_w - text_w) // 2
    y = img_h - 62
    # Drop shadow
    draw.text((x + 2, y + 2), handle, font=font, fill=(0, 0, 0, 100))
    draw.text((x, y), handle, font=font, fill=color)


def fit_text(
    draw: ImageDraw.Draw,
    text: str,
    font_name: str,
    start_size: int,
    min_size: int,
    max_width: int,
    max_height: int,
    color: str,
    x: int,
    y: int,
    align: str = "center",
) -> Tuple[int, int]:
    """Draw text that auto-shrinks to fit within max_width x max_height.

    Returns (text_width, text_height).
    """
    size = start_size
    while size >= min_size:
        font = load_font(font_name, size)
        # Wrap text
        lines = _wrap_text(draw, text, font, max_width)
        line_height = size + 8
        total_h = len(lines) * line_height
        max_line_w = max(
            (draw.textbbox((0, 0), ln, font=font)[2] for ln in lines),
            default=0,
        )
        if max_line_w <= max_width and total_h <= max_height:
            # Draw it
            cur_y = y
            for ln in lines:
                bbox = draw.textbbox((0, 0), ln, font=font)
                lw = bbox[2] - bbox[0]
                if align == "center":
                    lx = x + (max_width - lw) // 2
                elif align == "right":
                    lx = x + max_width - lw
                else:
                    lx = x
                draw.text((lx, cur_y), ln, font=font, fill=color)
                cur_y += line_height
            return max_line_w, total_h
        size -= 2

    # Force-draw at min_size with clipping
    font = load_font(font_name, min_size)
    lines = _wrap_text(draw, text, font, max_width)
    cur_y = y
    drawn_h = 0
    for ln in lines:
        if drawn_h + min_size > max_height:
            break
        bbox = draw.textbbox((0, 0), ln, font=font)
        lw = bbox[2] - bbox[0]
        if align == "center":
            lx = x + (max_width - lw) // 2
        else:
            lx = x
        draw.text((lx, cur_y), ln, font=font, fill=color)
        cur_y += min_size + 8
        drawn_h += min_size + 8
    return max_width, min(drawn_h, max_height)


def _wrap_text(
    draw: ImageDraw.Draw,
    text: str,
    font: ImageFont.FreeTypeFont,
    max_width: int,
) -> list[str]:
    """Word-wrap text to fit within max_width pixels."""
    words = text.split()
    lines: list[str] = []
    current = ""
    for word in words:
        test = (current + " " + word).strip()
        bbox = draw.textbbox((0, 0), test, font=font)
        if bbox[2] - bbox[0] <= max_width:
            current = test
        else:
            if current:
                lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines or [""]


def draw_rounded_rect(
    draw: ImageDraw.Draw,
    xy: Tuple[int, int, int, int],
    radius: int,
    fill: str,
    outline: Optional[str] = None,
    outline_width: int = 2,
) -> None:
    """Draw a rectangle with rounded corners."""
    x1, y1, x2, y2 = xy
    draw.rounded_rectangle(xy, radius=radius, fill=fill,
                           outline=outline, width=outline_width)
