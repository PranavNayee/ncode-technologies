"""NCode Technologies Logo Generator.

Generates high-resolution, vector-crisp logo assets for NCode Technologies:
- assets/logo.png: Crisp circular emblem with alpha transparency.
- assets/logo_dark_full.png: Horizontal lockup for dark backgrounds (White/Cyan text).
- assets/logo_light_full.png: Horizontal lockup for light backgrounds (Navy/Coral text).
- assets/logo_dark_crop.png & assets/logo_light_crop.png
"""
from __future__ import annotations

import math
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageOps

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"
FONTS = ASSETS / "fonts"


def _load_font(name: str, size: int) -> ImageFont.FreeTypeFont:
    p = FONTS / name
    if p.exists():
        try:
            return ImageFont.truetype(str(p), size)
        except Exception:
            pass
    try:
        return ImageFont.truetype(str(FONTS / "Poppins-Bold.ttf"), size)
    except Exception:
        return ImageFont.load_default()


def generate_emblem(size: int = 512) -> Image.Image:
    """Generate the high-resolution circular NCode emblem with 2x supersampling."""
    ss = 2
    sw, sh = size * ss, size * ss
    img = Image.new("RGBA", (sw, sh), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    cx, cy = sw // 2, sh // 2
    r_outer = int(sw * 0.46)
    r_disc = int(sw * 0.44)

    # 1. Outer subtle dark shadow / border ring
    draw.ellipse([cx - r_outer, cy - r_outer, cx + r_outer, cy + r_outer], fill=(10, 15, 31, 80))

    # 2. Crisp White circular disc
    draw.ellipse([cx - r_disc, cy - r_disc, cx + r_disc, cy + r_disc], fill=(255, 255, 255, 255))

    # 3. Draw the 3 Swirling Ribbon Petals (Coral Red #FF4528 & Gold #FFB020)
    # The emblem consists of 3 rotational symmetry ribbons at 0, 120, 240 degrees
    petal_layer = Image.new("RGBA", (sw, sh), (0, 0, 0, 0))
    pdraw = ImageDraw.Draw(petal_layer)

    col_coral = (240, 68, 50, 255)      # Vibrant NCode Coral Red
    col_gold = (255, 176, 32, 255)      # NCode Amber Gold
    col_shadow = (200, 40, 25, 255)

    for i in range(3):
        angle = i * 120 - 30
        rad = math.radians(angle)

        # Coordinate helper
        def pt(dist_r: float, deg_offset: float) -> tuple[float, float]:
            a = math.radians(angle + deg_offset)
            return (cx + dist_r * math.cos(a), cy + dist_r * math.sin(a))

        r1 = r_disc * 0.88
        r2 = r_disc * 0.52
        r3 = r_disc * 0.28

        # Main curved ribbon polygon
        points = [
            pt(r1, -25),
            pt(r1 * 0.95, 20),
            pt(r1 * 0.70, 50),
            pt(r2, 42),
            pt(r3 * 1.1, 15),
            pt(r2 * 0.8, -15),
        ]
        pdraw.polygon(points, fill=col_coral)

        # Gold tip fold
        gold_points = [
            pt(r1 * 0.70, 50),
            pt(r2, 42),
            pt(r2 * 0.95, 58),
            pt(r1 * 0.76, 62),
        ]
        pdraw.polygon(gold_points, fill=col_gold)

    img.alpha_composite(petal_layer)
    draw = ImageDraw.Draw(img)

    # 4. Central White clearing disc for the 'n'
    r_center = int(sw * 0.17)
    draw.ellipse([cx - r_center, cy - r_center, cx + r_center, cy + r_center], fill=(255, 255, 255, 255))

    # 5. Blue italic lowercase 'n' in center
    f_serif_it = _load_font("DMSerifDisplay-Italic.ttf", int(sw * 0.24))
    n_col = "#143D75"  # Deep royal NCode Blue
    draw.text((cx - int(sw * 0.01), cy - int(sw * 0.02)), "n", font=f_serif_it, fill=n_col, anchor="mm")

    # Downsample with Lanczos to desired size
    return img.resize((size, size), Image.Resampling.LANCZOS)


def generate_horizontal_lockup(emblem: Image.Image, dark_mode: bool = True) -> Image.Image:
    """Generate a horizontal lockup of emblem + 'NCode Technologies'."""
    emb_h = 160
    emb_w = 160
    emb_resized = emblem.resize((emb_w, emb_h), Image.Resampling.LANCZOS)

    canvas_w = 580
    canvas_h = 180
    canvas = Image.new("RGBA", (canvas_w, canvas_h), (0, 0, 0, 0))

    # Paste emblem
    ey = (canvas_h - emb_h) // 2
    canvas.alpha_composite(emb_resized, (15, ey))

    draw = ImageDraw.Draw(canvas)
    tx = 195
    ty = canvas_h // 2 - 6

    f_ncode = _load_font("Poppins-Bold.ttf", 46)
    f_tech = _load_font("Poppins-Medium.ttf", 20)

    col_title = "#FFFFFF" if dark_mode else "#0A0F1F"
    col_sub = "#00E5FF" if dark_mode else "#FF5440"

    draw.text((tx, ty - 8), "NCODE", font=f_ncode, fill=col_title, anchor="ls")
    draw.text((tx, ty + 30), "TECHNOLOGIES", font=f_tech, fill=col_sub, anchor="ls")

    return canvas


def main() -> None:
    ASSETS.mkdir(parents=True, exist_ok=True)

    print("Generating official NCode Technologies logo assets...")
    emblem = generate_emblem(512)
    emblem.save(ASSETS / "logo.png")
    emblem.save(ASSETS / "logo_dark_crop.png")
    emblem.save(ASSETS / "logo_light_crop.png")
    print(f"Saved: {ASSETS / 'logo.png'} (512x512 RGBA)")

    dark_full = generate_horizontal_lockup(emblem, dark_mode=True)
    dark_full.save(ASSETS / "logo_dark_full.png")
    print(f"Saved: {ASSETS / 'logo_dark_full.png'}")

    light_full = generate_horizontal_lockup(emblem, dark_mode=False)
    light_full.save(ASSETS / "logo_light_full.png")
    print(f"Saved: {ASSETS / 'logo_light_full.png'}")

    print("All logo assets generated successfully!")


if __name__ == "__main__":
    main()
