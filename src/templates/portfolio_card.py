"""Portfolio / case-study teaser template."""
from __future__ import annotations

from PIL import Image, ImageDraw

from src.templates.base import (
    W, H, COLOR, draw_gradient_background, draw_geometric_accent,
    paste_logo, draw_instagram_handle, fit_text, draw_rounded_rect,
    load_font, ROOT,
)

LOGO = ROOT / "assets" / "logo.png"


def render(
    headline: str,
    subtext: str,
    project_name: str = "",
    project_type: str = "",
) -> Image.Image:
    """Render a portfolio/case-study teaser card."""
    img = Image.new("RGBA", (W, H), (255, 255, 255, 255))
    draw_gradient_background(img, COLOR["primary"], COLOR.get("bg_dark", "#060E3A"))

    overlay = draw_geometric_accent(ImageDraw.Draw(img), W, H, COLOR["accent"], alpha=18)
    img = Image.alpha_composite(img, overlay)
    draw = ImageDraw.Draw(img)

    # Top bar
    draw.rectangle([0, 0, W, 10], fill=COLOR["accent"])

    # "Case Study" label
    cs_font = load_font("Poppins-Medium.ttf", 28)
    draw.text((W // 2, 60), "CASE STUDY SPOTLIGHT", font=cs_font,
              fill=COLOR["accent"], anchor="mm")

    # Project name in large type
    if project_name:
        pn_font = load_font("Poppins-Bold.ttf", 86)
        draw.text((W // 2, 200), project_name, font=pn_font,
                  fill=COLOR["text_light"], anchor="mm")

    # Project type badge
    if project_type:
        pt_font = load_font("Poppins-Medium.ttf", 28)
        bbox = draw.textbbox((0, 0), project_type, font=pt_font)
        pw = bbox[2] - bbox[0]
        px = (W - pw - 40) // 2
        draw_rounded_rect(draw, (px, 265, px + pw + 40, 315), 25, fill=COLOR["accent"])
        draw.text((W // 2, 290), project_type, font=pt_font,
                  fill=COLOR["text_dark"], anchor="mm")

    # Divider
    draw.rectangle([100, 345, W - 100, 350], fill=COLOR.get("secondary", "#1B3BB3"))

    # Headline
    fit_text(
        draw, headline,
        font_name="Poppins-SemiBold.ttf",
        start_size=58, min_size=30,
        max_width=W - 100, max_height=250,
        color=COLOR["text_light"],
        x=50, y=380,
        align="center",
    )

    # Body text card
    card_y = 680
    draw_rounded_rect(draw, (50, card_y, W - 50, card_y + 350), 20,
                      fill=COLOR.get("bg_dark", "#060E3A"))
    fit_text(
        draw, subtext,
        font_name="Poppins-Regular.ttf",
        start_size=38, min_size=22,
        max_width=W - 150, max_height=320,
        color=COLOR["bg_light"],
        x=75, y=card_y + 25,
        align="left",
    )

    # CTA arrow strip
    draw.rectangle([0, 1060, W, 1140], fill=COLOR["accent"])
    cta_font = load_font("Poppins-SemiBold.ttf", 32)
    draw.text((W // 2, 1100), "See more at ncodetechnologies.com",
              font=cta_font, fill=COLOR["text_light"], anchor="mm")

    # Logo
    paste_logo(img, LOGO, position="bottom_center", max_width=180, padding=105)

    # Handle
    draw_instagram_handle(draw, "@ncodetechnologiesinc", W, H,
                          color="#FFFFFF", font_size=24)

    return img.convert("RGB")
