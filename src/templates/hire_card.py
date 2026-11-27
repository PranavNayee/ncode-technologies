"""Hire Developer card template."""
from __future__ import annotations

from PIL import Image, ImageDraw

from src.templates.base import (
    W, H, COLOR, draw_gradient_background, draw_geometric_accent,
    paste_logo, draw_instagram_handle, fit_text, draw_rounded_rect,
    load_font, ROOT,
)

LOGO = ROOT / "assets" / "logo.png"

BENEFITS = [
    "Flexible Engagement Models",
    "Full-Time / Part-Time / Hourly",
    "Direct Communication",
    "Agile & Transparent Process",
    "ISO 9001:2015 Certified",
    "10+ Years Experience",
]


def render(
    headline: str,
    subtext: str,
    stack_name: str = "",
    technologies: list[str] | None = None,
) -> Image.Image:
    """Render a hire-developer card."""
    technologies = technologies or []
    img = Image.new("RGBA", (W, H), (255, 255, 255, 255))

    # Dark gradient matching website dark navy & royal navy
    draw_gradient_background(img, COLOR["bg_dark"], COLOR["primary"])

    overlay = draw_geometric_accent(ImageDraw.Draw(img), W, H, COLOR["secondary"], alpha=20)
    img = Image.alpha_composite(img, overlay)
    draw = ImageDraw.Draw(img)

    # Accent bar
    draw.rectangle([0, 0, W, 10], fill=COLOR["accent"])

    # "Hire" banner
    hire_font = load_font("Poppins-Bold.ttf", 36)
    draw.text((W // 2, 60), "HIRE DEDICATED DEVELOPERS", font=hire_font,
              fill=COLOR["accent"], anchor="mm")

    # Stack badge
    if stack_name:
        sb_font = load_font("Poppins-Bold.ttf", 70)
        draw.text((W // 2, 180), stack_name, font=sb_font,
                  fill=COLOR["text_light"], anchor="mm")
        draw.text((W // 2, 250), "Developer", font=load_font("Poppins-Medium.ttf", 40),
                  fill=COLOR["secondary"], anchor="mm")

    # Headline
    fit_text(
        draw, headline,
        font_name="Poppins-SemiBold.ttf",
        start_size=48, min_size=28,
        max_width=W - 120, max_height=180,
        color=COLOR["bg_light"],
        x=60, y=310,
        align="center",
    )

    # Divider
    draw.rectangle([100, 510, W - 100, 515], fill=COLOR["accent"])

    # Benefits checklist
    check_font = load_font("Poppins-Regular.ttf", 30)
    benefit_y = 540
    for benefit in BENEFITS:
        by = benefit_y + 22
        draw.line([(100, by), (112, by + 12), (134, by - 12)], fill=COLOR["accent"], width=5)
        draw.text((160, benefit_y), benefit, font=check_font,
                  fill=COLOR["text_light"])
        benefit_y += 48

    # Technology tags
    if technologies:
        tag_font = load_font("Poppins-Medium.ttf", 26)
        tag_x = 60
        tag_y = 870
        for tech in technologies[:6]:
            bbox = draw.textbbox((0, 0), tech, font=tag_font)
            tw = bbox[2] - bbox[0]
            if tag_x + tw + 32 > W - 60:
                tag_x = 60
                tag_y += 50
            draw_rounded_rect(draw, (tag_x, tag_y, tag_x + tw + 32, tag_y + 44), 22,
                              fill=COLOR["primary"])
            draw.text((tag_x + 16, tag_y + 22), tech, font=tag_font,
                      fill=COLOR["text_light"], anchor="lm")
            tag_x += tw + 48

    # Subtext
    fit_text(
        draw, subtext,
        font_name="Poppins-Regular.ttf",
        start_size=34, min_size=22,
        max_width=W - 120, max_height=100,
        color=COLOR["bg_light"],
        x=60, y=990,
        align="center",
    )

    # CTA strip
    draw.rectangle([0, 1105, W, 1195], fill=COLOR["accent"])
    cta_font = load_font("Poppins-SemiBold.ttf", 32)
    draw.text((W // 2, 1150), "DM us or call +91 973 737 6131",
              font=cta_font, fill=COLOR["text_light"], anchor="mm")

    # Logo
    paste_logo(img, LOGO, position="bottom_center", max_width=180, padding=105)

    # Handle
    draw_instagram_handle(draw, "@ncodetechnologiesinc", W, H,
                          color="#FFFFFF", font_size=24)

    return img.convert("RGB")
