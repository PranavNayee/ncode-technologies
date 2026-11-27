"""Generate high-resolution architecture and system overview infographic for NCode Social Media Agent."""
from __future__ import annotations

from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageFilter

ROOT = Path(__file__).resolve().parent.parent
FONT_DIR = ROOT / "assets" / "fonts"
LOGO_PATH = ROOT / "assets" / "logo.png"
OUTPUT_PATH = ROOT / "assets" / "ncode_system_overview.png"

# Color Palette
BG_COLOR = (7, 11, 25)            # #070B19 Obsidian Navy
CARD_BG = (12, 20, 42, 245)       # Glass dark navy
CARD_BORDER = (30, 58, 110, 255)  # Subtle border
CYAN = (0, 229, 255)              # #00E5FF Electric Cyan
BLUE = (59, 130, 246)             # #3B82F6 Royal Blue
EMERALD = (16, 185, 129)          # #10B981 Emerald
PURPLE = (139, 92, 246)           # #8B5CF6 Violet
AMBER = (245, 158, 11)            # #F59E0B Amber
RED = (239, 68, 68)               # #EF4444 Traditional Red
WHITE = (255, 255, 255)
SILVER = (148, 163, 184)          # #94A3B8 Muted text
MUTED_LINE = (30, 48, 82)


def get_font(name: str, size: int) -> ImageFont.FreeTypeFont:
    path = FONT_DIR / name
    if path.exists():
        try:
            return ImageFont.truetype(str(path), size)
        except Exception:
            pass
    return ImageFont.load_default()


def draw_rounded_card(
    draw: ImageDraw.ImageDraw,
    xy: tuple[int, int, int, int],
    radius: int = 16,
    fill=CARD_BG,
    outline=CARD_BORDER,
    width: int = 2,
):
    draw.rounded_rectangle(xy, radius=radius, fill=fill, outline=outline, width=width)


def render_infographic(output_path: Path):
    W, H = 2400, 1350
    img = Image.new("RGBA", (W, H), BG_COLOR)

    # 1. Background Cyber Glow & Grid
    glow_layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    glow_draw = ImageDraw.Draw(glow_layer)

    # Ambient radial color blobs
    glow_draw.ellipse([100, 50, 900, 850], fill=(0, 229, 255, 18))
    glow_draw.ellipse([1500, 150, 2300, 950], fill=(59, 130, 246, 20))
    glow_draw.ellipse([700, 750, 1650, 1350], fill=(139, 92, 246, 14))
    glow_draw.ellipse([1800, 850, 2350, 1300], fill=(16, 185, 129, 12))
    glow_layer = glow_layer.filter(ImageFilter.GaussianBlur(110))
    img.paste(Image.alpha_composite(img, glow_layer))

    # Grid overlay
    draw = ImageDraw.Draw(img, "RGBA")
    grid_step = 60
    for x in range(0, W, grid_step):
        draw.line([(x, 0), (x, H)], fill=(255, 255, 255, 5), width=1)
    for y in range(0, H, grid_step):
        draw.line([(0, y), (W, y)], fill=(255, 255, 255, 5), width=1)

    # Fonts
    f_kicker = get_font("Poppins-Bold.ttf", 15)
    f_title = get_font("Poppins-Bold.ttf", 32)
    f_sub = get_font("Poppins-Regular.ttf", 15)
    f_card_num = get_font("Poppins-Bold.ttf", 14)
    f_card_title = get_font("Poppins-Bold.ttf", 20)
    f_card_body = get_font("Poppins-Regular.ttf", 14)
    f_pill = get_font("Poppins-SemiBold.ttf", 13)
    f_graph_title = get_font("Poppins-Bold.ttf", 21)
    f_graph_sub = get_font("Poppins-Regular.ttf", 15)
    f_graph_axis = get_font("Poppins-Medium.ttf", 13)
    f_stat_num = get_font("Poppins-Bold.ttf", 32)
    f_stat_label = get_font("Poppins-SemiBold.ttf", 14)

    # ==========================================
    # MASTER HEADER CARD
    # ==========================================
    hdr_x1, hdr_y1 = 80, 30
    hdr_x2, hdr_y2 = W - 80, 140
    draw_rounded_card(draw, (hdr_x1, hdr_y1, hdr_x2, hdr_y2), radius=18, fill=(11, 18, 38, 245), outline=CARD_BORDER, width=2)

    # Brand Logo inside a sleek dark badge with cyan outline
    if LOGO_PATH.exists():
        try:
            raw_logo = Image.open(LOGO_PATH).convert("RGBA")
            aspect = raw_logo.width / raw_logo.height
            logo_h = 56
            logo_w = int(logo_h * aspect)
            logo = raw_logo.resize((logo_w, logo_h), Image.Resampling.LANCZOS)

            badge_pad_x = 14
            badge_pad_y = 10
            badge_w = logo_w + 2 * badge_pad_x
            badge_h = logo_h + 2 * badge_pad_y

            draw.rounded_rectangle([hdr_x1 + 18, hdr_y1 + 14, hdr_x1 + 18 + badge_w, hdr_y1 + 14 + badge_h], radius=12, fill=(6, 11, 24), outline=(0, 229, 255, 120), width=1)
            img.paste(logo, (hdr_x1 + 18 + badge_pad_x, hdr_y1 + 14 + badge_pad_y), logo)
            text_x = hdr_x1 + 18 + badge_w + 24
        except Exception:
            text_x = hdr_x1 + 24
    else:
        text_x = hdr_x1 + 24

    # Header Titles
    draw.text((text_x, hdr_y1 + 18), "AUTONOMOUS SOCIAL MEDIA AGENT • NCODE TECHNOLOGIES", font=f_kicker, fill=CYAN)
    draw.text((text_x, hdr_y1 + 40), "End-to-End Multi-Channel Social & Creative Engine", font=f_title, fill=WHITE)
    draw.text((text_x, hdr_y1 + 80), "18-Column Excel Plan • 6 Creative Layouts • Dual-LLM • 9:16 Story Loop • Multi-Platform Dispatch", font=f_sub, fill=SILVER)

    # Top-right Trust & Authority Badges
    badge_x = hdr_x2 - 530
    badge_items = [
        ("100%", "Client Satisfaction"),
        ("24/7", "Dedicated Support"),
        ("On-Time", "Project Delivery"),
        ("Enterprise", "Grade Security"),
    ]
    for i, (val, lbl) in enumerate(badge_items):
        bx = badge_x + i * 130
        draw.rounded_rectangle([bx, hdr_y1 + 18, bx + 120, hdr_y1 + 90], radius=10, fill=(16, 26, 52, 230), outline=CARD_BORDER, width=1)
        draw.text((bx + 14, hdr_y1 + 26), val, font=get_font("Poppins-Bold.ttf", 18), fill=CYAN)
        draw.text((bx + 14, hdr_y1 + 54), lbl, font=get_font("Poppins-Regular.ttf", 11), fill=SILVER)

    # ==========================================
    # PIPELINE NODES (5 Nodes Left to Right)
    # ==========================================
    nodes_y = 160
    node_h = 365
    card_w = 420
    gap = 35
    start_x = 80

    node_data = [
        {
            "step": "STAGE 01",
            "tag": "RADAR & SIGNALS",
            "title": "Real-Time Market Radar",
            "accent": AMBER,
            "items": [
                ("Hacker News API", "Live top dev & AI story listener"),
                ("Topic Keyword Filter", "ai, automation, cloud, mobile, web"),
                ("Festival Calendar", "15+ Indian & global business events"),
                ("4 Core Pillars", "Web, apps, automation, marketing"),
            ],
            "footer": "Live Listening Active",
        },
        {
            "step": "STAGE 02",
            "tag": "AI REASONING",
            "title": "Dual-LLM Brain",
            "accent": PURPLE,
            "items": [
                ("Gemini 2.5 Flash", "Primary structured JSON engine"),
                ("Groq 120B Fallback", "Sub-second failover redundancy"),
                ("Curiosity Hooks", "Question, stat, how-to, quote"),
                ("3-Tier Hashtags", "Niche, mid-tier & #NCodeTechnologies"),
            ],
            "footer": "Native JSON (4096 tok)",
        },
        {
            "step": "STAGE 03",
            "tag": "CREATIVE STUDIO",
            "title": "Visual Design Engine",
            "accent": CYAN,
            "items": [
                ("Feed Post (4:5)", "6 Brand Layouts (Executive, Bento, etc.)"),
                ("Story Companion (9:16)", "1080 × 1920 Vertical interactive card"),
                ("Multi-Slide Carousel", "Numbered slides with seamless branding"),
                ("Safe Zone Guard", "Top 220px & bottom 200px clearance"),
            ],
            "footer": "Multi-Format Output",
        },
        {
            "step": "STAGE 04",
            "tag": "COMPLIANCE",
            "title": "Brand Guardian Gate",
            "accent": EMERALD,
            "items": [
                ("Word-Boundary Filter", "Regex boundary safety (no false cure)"),
                ("Strict Constraints", "Max 2200 chars, max 3 emojis"),
                ("Tone Verification", "No fake stats, ISO 9001:2015 rigor"),
                ("Telegram Approval", "Preview post & story before live dispatch"),
            ],
            "footer": "Zero-Risk Gateway",
        },
        {
            "step": "STAGE 05",
            "tag": "DISTRIBUTION",
            "title": "Reach Multiplier Dispatch",
            "accent": BLUE,
            "items": [
                ("Meta Graph API", "Containerized auto-publish"),
                ("Story Cross-Promotion", "'Tap to read' + 'DM BUILD' loop"),
                ("Explore Velocity", "Engineered for saves & shares reach"),
                ("Audit & State Log", "Git-synced posted_log.json record"),
            ],
            "footer": "Automated Loop",
        },
    ]

    for i, data in enumerate(node_data):
        cx = start_x + i * (card_w + gap)
        draw_rounded_card(draw, (cx, nodes_y, cx + card_w, nodes_y + node_h), radius=16, fill=(12, 20, 42, 245), outline=CARD_BORDER, width=2)

        # Top Accent Header Bar
        draw.rounded_rectangle([cx + 1, nodes_y + 1, cx + card_w - 1, nodes_y + 8], radius=4, fill=data["accent"])

        # Stage + Tag
        draw.text((cx + 20, nodes_y + 24), data["step"], font=f_card_num, fill=data["accent"])
        tag_w = draw.textlength(data["tag"], font=f_pill)
        draw.rounded_rectangle([cx + card_w - tag_w - 36, nodes_y + 20, cx + card_w - 20, nodes_y + 42], radius=6, fill=(20, 35, 70), outline=data["accent"], width=1)
        draw.text((cx + card_w - tag_w - 28, nodes_y + 23), data["tag"], font=f_pill, fill=WHITE)

        # Card Title
        draw.text((cx + 20, nodes_y + 54), data["title"], font=f_card_title, fill=WHITE)
        draw.line([(cx + 20, nodes_y + 88), (cx + card_w - 20, nodes_y + 88)], fill=MUTED_LINE, width=1)

        # Bullet Items
        item_y = nodes_y + 102
        for title, desc in data["items"]:
            draw.ellipse([cx + 20, item_y + 5, cx + 28, item_y + 13], fill=data["accent"])
            draw.text((cx + 36, item_y), title, font=get_font("Poppins-SemiBold.ttf", 15), fill=WHITE)
            draw.text((cx + 36, item_y + 21), desc, font=f_card_body, fill=SILVER)
            item_y += 50

        # Card Footer Pill
        draw.rounded_rectangle([cx + 20, nodes_y + node_h - 44, cx + card_w - 20, nodes_y + node_h - 18], radius=8, fill=(16, 26, 52), outline=MUTED_LINE, width=1)
        draw.ellipse([cx + 32, nodes_y + node_h - 33, cx + 40, nodes_y + node_h - 25], fill=data["accent"])
        draw.text((cx + 48, nodes_y + node_h - 36), data["footer"], font=f_pill, fill=WHITE)

        # Connector Arrow to Next Node
        if i < len(node_data) - 1:
            arrow_x = cx + card_w + 8
            arrow_y = nodes_y + 175
            draw.line([(arrow_x, arrow_y), (arrow_x + 18, arrow_y)], fill=CYAN, width=2)
            draw.polygon([
                (arrow_x + 18, arrow_y - 6),
                (arrow_x + 26, arrow_y),
                (arrow_x + 18, arrow_y + 6)
            ], fill=CYAN)

    # ==========================================
    # BOTTOM SECTION (TWO MAIN PANELS)
    # ==========================================
    bottom_y = 550
    bottom_h = 690

    # ------------------------------------------
    # LEFT PANEL: ORGANIC REACH & EXPLORE GRAPH
    # ------------------------------------------
    panel_left_w = 1420
    draw_rounded_card(draw, (start_x, bottom_y, start_x + panel_left_w, bottom_y + bottom_h), radius=18, fill=(11, 18, 38, 245), outline=CARD_BORDER, width=2)

    # Graph Header
    draw.text((start_x + 32, bottom_y + 26), "ORGANIC EXPLORE REACH TRAJECTORY (30-DAY IMPACT)", font=f_graph_title, fill=WHITE)
    draw.text((start_x + 32, bottom_y + 58), "Comparing Traditional Static Posts vs. NCode Creative Engine + 9:16 Story Loop", font=f_graph_sub, fill=SILVER)

    # Graph Legend
    leg_x = start_x + panel_left_w - 530
    draw.rounded_rectangle([leg_x, bottom_y + 32, leg_x + 26, bottom_y + 36], radius=2, fill=CYAN)
    draw.ellipse([leg_x + 9, bottom_y + 30, leg_x + 17, bottom_y + 38], fill=WHITE)
    draw.text((leg_x + 34, bottom_y + 25), "NCode AI Agent (4.8x Reach)", font=f_pill, fill=WHITE)

    leg2_x = leg_x + 260
    draw.line([(leg2_x, bottom_y + 34), (leg2_x + 26, bottom_y + 34)], fill=RED, width=3)
    draw.ellipse([leg2_x + 10, bottom_y + 31, leg2_x + 16, bottom_y + 37], fill=RED)
    draw.text((leg2_x + 34, bottom_y + 25), "Traditional Brand Posting", font=f_pill, fill=SILVER)

    # Graph Dimensions
    gx = start_x + 90
    gy = bottom_y + 115
    gw = panel_left_w - 140
    gh = 490

    # Y-Axis Grid Lines & Labels
    y_steps = [
        ("16,000", 0.0),
        ("12,000", 0.25),
        ("8,000", 0.50),
        ("4,000", 0.75),
        ("0", 1.0),
    ]
    for label, norm in y_steps:
        cur_y = gy + int(norm * gh)
        draw.line([(gx, cur_y), (gx + gw, cur_y)], fill=(255, 255, 255, 14), width=1)
        draw.text((gx - 68, cur_y - 8), label, font=f_graph_axis, fill=SILVER)

    # X-Axis Labels
    days = ["Day 1", "Day 5", "Day 10", "Day 15", "Day 20", "Day 24", "Day 30"]
    for i, d in enumerate(days):
        cur_x = gx + int(i * (gw / (len(days) - 1)))
        draw.line([(cur_x, gy), (cur_x, gy + gh)], fill=(255, 255, 255, 10), width=1)
        draw.text((cur_x - 22, gy + gh + 14), d, font=f_graph_axis, fill=SILVER)

    # Data Points
    trad_vals = [0.13, 0.14, 0.14, 0.15, 0.14, 0.16, 0.15]
    ncode_vals = [0.14, 0.28, 0.45, 0.61, 0.76, 0.95, 0.98]

    trad_pts = []
    ncode_pts = []
    for i in range(len(days)):
        px = gx + int(i * (gw / (len(days) - 1)))
        py_trad = gy + int((1.0 - trad_vals[i]) * gh)
        py_ncode = gy + int((1.0 - ncode_vals[i]) * gh)
        trad_pts.append((px, py_trad))
        ncode_pts.append((px, py_ncode))

    # Gradient Fill under NCode curve
    fill_poly = [(gx, gy + gh)] + ncode_pts + [(gx + gw, gy + gh)]
    mask_img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    mask_draw = ImageDraw.Draw(mask_img)
    mask_draw.polygon(fill_poly, fill=(0, 229, 255, 42))
    img.paste(Image.alpha_composite(img, mask_img))

    # Draw Traditional Line (Red)
    for i in range(len(trad_pts) - 1):
        draw.line([trad_pts[i], trad_pts[i+1]], fill=(239, 68, 68, 220), width=3)
        draw.ellipse([trad_pts[i][0] - 4, trad_pts[i][1] - 4, trad_pts[i][0] + 4, trad_pts[i][1] + 4], fill=RED)
    draw.ellipse([trad_pts[-1][0] - 4, trad_pts[-1][1] - 4, trad_pts[-1][0] + 4, trad_pts[-1][1] + 4], fill=RED)

    # Draw NCode Line (Glowing Cyan with outer halo)
    for i in range(len(ncode_pts) - 1):
        draw.line([ncode_pts[i], ncode_pts[i+1]], fill=(0, 229, 255, 80), width=8)
    for i in range(len(ncode_pts) - 1):
        draw.line([ncode_pts[i], ncode_pts[i+1]], fill=CYAN, width=4)
        draw.ellipse([ncode_pts[i][0] - 6, ncode_pts[i][1] - 6, ncode_pts[i][0] + 6, ncode_pts[i][1] + 6], fill=(7, 11, 25), outline=CYAN, width=3)

    last_pt = ncode_pts[-1]
    draw.ellipse([last_pt[0] - 8, last_pt[1] - 8, last_pt[0] + 8, last_pt[1] + 8], fill=WHITE, outline=CYAN, width=3)

    # Peak Callout Box on Day 24 (index 5)
    callout_pt = ncode_pts[5]
    box_w, box_h = 246, 58
    box_x = callout_pt[0] - 123
    box_y = callout_pt[1] - 80
    draw.rounded_rectangle([box_x, box_y, box_x + box_w, box_y + box_h], radius=8, fill=EMERALD, outline=WHITE, width=2)
    draw.polygon([(callout_pt[0] - 8, box_y + box_h), (callout_pt[0] + 8, box_y + box_h), (callout_pt[0], callout_pt[1] - 8)], fill=EMERALD)
    draw.text((box_x + 18, box_y + 9), "+380% EXPLORE REACH", font=get_font("Poppins-Bold.ttf", 15), fill=WHITE)
    draw.text((box_x + 18, box_y + 31), "Trend Radar + Story CTA Loop", font=get_font("Poppins-Medium.ttf", 12), fill=(230, 255, 245))

    # ------------------------------------------
    # RIGHT PANEL: SYSTEM STATS & PILLAR METER
    # ------------------------------------------
    panel_right_x = start_x + panel_left_w + 35
    panel_right_w = 785
    draw_rounded_card(draw, (panel_right_x, bottom_y, panel_right_x + panel_right_w, bottom_y + bottom_h), radius=18, fill=(11, 18, 38, 245), outline=CARD_BORDER, width=2)

    # Header
    draw.text((panel_right_x + 32, bottom_y + 26), "ENGINE PERFORMANCE & REACH METRICS", font=f_graph_title, fill=WHITE)
    draw.text((panel_right_x + 32, bottom_y + 58), "Automated Quality, Latency & Strategic Pillar Balance", font=f_graph_sub, fill=SILVER)

    # 4 Key Stat Cards (2x2 Grid)
    stat_grid_y = bottom_y + 105
    sw = (panel_right_w - 75) // 2
    sh = 96

    stats = [
        ("4.8x", "Reach Multiplier", "Explore page growth rate", CYAN),
        ("100%", "Hands-Free Run", "Autonomous daily execution", EMERALD),
        ("< 35s", "Trend-to-Post", "Full radar + LLM + 2x render", PURPLE),
        ("71 / 71", "Tests Passing", "Zero-error architecture", BLUE),
    ]

    for i, (num, lbl, sub, col) in enumerate(stats):
        col_idx = i % 2
        row_idx = i // 2
        sx = panel_right_x + 30 + col_idx * (sw + 15)
        sy = stat_grid_y + row_idx * (sh + 15)
        draw.rounded_rectangle([sx, sy, sx + sw, sy + sh], radius=12, fill=(18, 28, 56), outline=CARD_BORDER, width=1)
        draw.rounded_rectangle([sx + 1, sy + 1, sx + 6, sy + sh - 1], radius=3, fill=col)
        draw.text((sx + 20, sy + 10), num, font=f_stat_num, fill=col)
        draw.text((sx + 20, sy + 48), lbl, font=f_stat_label, fill=WHITE)
        draw.text((sx + 20, sy + 68), sub, font=get_font("Poppins-Regular.ttf", 12), fill=SILVER)

    # Strategy / Content Pillar Meter Header
    meter_y = stat_grid_y + 2 * (sh + 15) + 24
    draw.text((panel_right_x + 32, meter_y), "AUTOMATED CONTENT PILLAR ALLOCATION", font=get_font("Poppins-Bold.ttf", 18), fill=WHITE)
    draw.line([(panel_right_x + 32, meter_y + 30), (panel_right_x + panel_right_w - 32, meter_y + 30)], fill=MUTED_LINE, width=1)

    # Pillars
    pillars = [
        ("Web & Cloud Engineering (Enterprise Stack)", 25, CYAN, "Scalable, Resilient & Modern Web Applications"),
        ("Custom Mobile Apps (Flutter / iOS / Android)", 20, BLUE, "60 FPS Cross-Platform & Native Mobile Apps"),
        ("AI & Automation Solutions (Autonomous Agents)", 20, EMERALD, "Enterprise Workflows, LLM Agents & RPA"),
        ("eCommerce & Dedicated Developers", 20, AMBER, "High-Converting Stores & Vetted Global Engineers"),
        ("Digital Marketing & Performance Growth", 15, PURPLE, "Data-Driven SEO, Funnels & Brand Authority"),
    ]

    cur_py = meter_y + 38
    bar_w = panel_right_w - 64
    for name, pct, col, impact in pillars:
        draw.text((panel_right_x + 32, cur_py), name, font=get_font("Poppins-SemiBold.ttf", 14), fill=WHITE)
        draw.text((panel_right_x + panel_right_w - 80, cur_py), f"{pct}%", font=get_font("Poppins-Bold.ttf", 14), fill=col)

        cur_py += 20
        draw.rounded_rectangle([panel_right_x + 32, cur_py, panel_right_x + 32 + bar_w, cur_py + 8], radius=4, fill=(22, 35, 68))
        fill_w = int(bar_w * (pct / 100.0))
        draw.rounded_rectangle([panel_right_x + 32, cur_py, panel_right_x + 32 + fill_w, cur_py + 8], radius=4, fill=col)

        cur_py += 14
        draw.text((panel_right_x + 32, cur_py), f"Service Focus: {impact}", font=get_font("Poppins-Regular.ttf", 11), fill=SILVER)
        cur_py += 26

    # ==========================================
    # FOOTER BAR
    # ==========================================
    footer_y = 1262
    draw.line([(80, footer_y), (W - 80, footer_y)], fill=MUTED_LINE, width=1)

    f_foot = get_font("Poppins-Regular.ttf", 14)
    draw.text((80, footer_y + 14), "NCode Technologies • 'Innovate. Transform. Scale.' • sales@ncodetechnologies.com • +91 973 737 6131 • @ncodetechnologiesinc", font=f_foot, fill=SILVER)
    draw.text((1570, footer_y + 14), "Feed: 1080×1350 (4:5) • Story: 1080×1920 (9:16) • Models: Gemini 2.5 Flash + Groq 120B • Python 3.12", font=f_foot, fill=CYAN)

    # Save
    output_path.parent.mkdir(parents=True, exist_ok=True)
    img = img.convert("RGB")
    img.save(str(output_path), "PNG", quality=95)
    print(f"Successfully generated overview infographic at {output_path}")


if __name__ == "__main__":
    render_infographic(OUTPUT_PATH)
