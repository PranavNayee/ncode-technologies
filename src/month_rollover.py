"""Month Rollover Engine for NCode Social Autopilot.

Drafts a new month's master Excel calendar maintaining the exact 8-sheet architecture:
1. Overview & Key Dates
2. Master Calendar (# | Date | Day | Post On | Topic | Hook | Graphic idea | Time | Needs your input | Status)
3. LinkedIn (Date/Day/Time | Topic & Hook | Caption | Hashtags — paste in FIRST COMMENT)
4. Instagram (Date/Day/Time | Topic & Hook | Caption)
5. Facebook (Date/Day/Time | Topic & Hook | Caption)
6. X — Daily Tweets (Date/Day/Time | Topic & Hook | Caption)
7. X — Threads (Date/Day/Time | Topic & Hook | Caption)
8. Weekly Tracker (Week | Platform | Metrics...)
"""
from __future__ import annotations

import calendar
import logging
from datetime import date, datetime
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)

ROOT = Path(__file__).resolve().parent.parent


def plan_month(year_month: str, output_path: Optional[Path] = None) -> Path:
    """Draft a new month's master workbook for review.
    
    Args:
        year_month: Target month formatted as 'YYYY-MM' (e.g. '2026-12').
    """
    try:
        import openpyxl  # type: ignore
        from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
    except ImportError:
        raise RuntimeError("openpyxl required for plan_month.")

    dt_start = datetime.strptime(year_month.strip(), "%Y-%m").date()
    year = dt_start.year
    month = dt_start.month
    month_name = dt_start.strftime("%B")
    num_days = calendar.monthrange(year, month)[1]

    target_file = output_path or (ROOT / f"CEO_{month_name}{year}_Calendar.xlsx")

    wb = openpyxl.Workbook()
    # Remove default sheet
    wb.remove(wb.active)

    # Styling helpers
    navy_fill = PatternFill(start_color="0C1962", end_color="0C1962", fill_type="solid")
    header_font = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
    title_font = Font(name="Calibri", size=14, bold=True, color="0C1962")
    center_align = Alignment(horizontal="center", vertical="center", wrap_text=True)
    left_align = Alignment(horizontal="left", vertical="center", wrap_text=True)

    # 1. Overview & Key Dates Sheet
    ws_ov = wb.create_sheet(title="Overview & Key Dates")
    ws_ov.append([f"{month_name} {year} — CEO Personal Brand Calendar | NCode Technologies"])
    ws_ov.append([f"{num_days} days · 4 platforms · Strategic eCommerce, Systems & Leadership"])
    ws_ov.append([])
    ws_ov.append(["KEY DATES THIS MONTH (Draft - Awaiting Human Review)"])
    if month == 12:
        ws_ov.append(["  Fri 25 Dec — Christmas Day. Warm festive greeting."])
        ws_ov.append(["  Thu 31 Dec — New Year's Eve / Annual Close. Reflection on Q4 milestones."])
    ws_ov.cell(1, 1).font = title_font

    # 2. Master Calendar Sheet
    ws_m = wb.create_sheet(title="Master Calendar")
    ws_m.append([f"{month_name} {year} — Master Calendar | NCode Technologies"])
    ws_m.cell(1, 1).font = title_font

    m_headers = ["#", "Date", "Day", "Post On", "Topic", "Hook (first line)", "Graphic idea", "Time", "Needs your input", "Status"]
    ws_m.append(m_headers)
    for col_idx in range(1, len(m_headers) + 1):
        cell = ws_m.cell(2, col_idx)
        cell.fill = navy_fill
        cell.font = header_font
        cell.alignment = center_align

    # 3. Platform Sheets
    ws_li = wb.create_sheet(title="LinkedIn")
    ws_ig = wb.create_sheet(title="Instagram")
    ws_fb = wb.create_sheet(title="Facebook")
    ws_x = wb.create_sheet(title="X — Daily Tweets")
    ws_th = wb.create_sheet(title="X — Threads")
    ws_tr = wb.create_sheet(title="Weekly Tracker")

    # Setup platform sheet headers
    for ws, name in [(ws_li, "LinkedIn"), (ws_ig, "Instagram"), (ws_fb, "Facebook"), (ws_x, "X — Daily Tweets"), (ws_th, "X — Threads")]:
        ws.append([f"{name} — {month_name} {year} | NCode Technologies"])
        ws.cell(1, 1).font = title_font
        ws.append(["💡 Draft AI-generated content plan. Review and edit before scheduling."])
        if name == "LinkedIn":
            ws.append(["Date / Day / Time", "Topic & Hook", "Caption — copy & post", "Hashtags — paste in FIRST COMMENT"])
        else:
            ws.append(["Date / Day / Time", "Topic & Hook", "Caption — copy & post"])
        for col_idx in range(1, ws.max_column + 1):
            cell = ws.cell(3, col_idx)
            cell.fill = navy_fill
            cell.font = header_font
            cell.alignment = center_align

    # Topics rotation for drafting
    topic_rotation = [
        ("🌐 Custom Web App", "Your spreadsheet is reaching its capacity limit.", "Comparison card: 'Spreadsheet risk vs Dedicated Web Application'", "A web application turns fragile spreadsheets into permanent business assets."),
        ("🛒 eCommerce", "Cart recovery starts with transparent shipping.", "Friction checklist: '3 checkout leaks to seal before Q1'", "Shoppers don't abandon products; they abandon unexpected checkout friction."),
        ("💡 Thoughtful", "Focus on the feature that unblocks the customer.", "Minimal pull quote: 'Unblocking beats feature count.'", "Half of software engineering is removing complexity nobody asked for."),
        ("⚙️ Architecture", "Monolith or Microservices? The pragmatic answer.", "Decision branching node: 'Start unified. Decouple when load demands.'", "Premature microservices add network latency before you have user traction."),
        ("🏆 Leadership", "What did your team ship with confidence this week?", "3-step milestone progress: 'Finished beats perfect.'", "Celebrate shipped increments to build unstoppable team momentum."),
    ]

    for day_num in range(1, num_days + 1):
        cur_date = date(year, month, day_num)
        day_name = cur_date.strftime("%A")
        is_weekend = (day_name in ("Saturday", "Sunday"))
        post_on = "X only" if is_weekend else "LinkedIn · Instagram · Facebook · X"
        slot_time = "9:00 AM" if not is_weekend else "10:00 AM"

        t_idx = (day_num - 1) % len(topic_rotation)
        topic, hook, graphic_idea, supporting = topic_rotation[t_idx]

        # Row in Master Calendar
        needs_input = "✏️ Review drafted copy" if not is_weekend else ""
        ws_m.append([
            str(day_num),
            cur_date.strftime("%d %b %Y"),
            day_name,
            post_on,
            topic,
            hook,
            graphic_idea,
            slot_time,
            needs_input,
            "📅 Draft (Awaiting Approval)"
        ])

        # Date cell formatted
        d_cell = f"{cur_date.strftime('%d %b %Y')}\n{day_name}\n⏰ {slot_time}"
        th_cell = f"{topic}\n\n{hook}"

        # LinkedIn
        if not is_weekend:
            li_cap = f"{hook}\n\n{supporting}\n\nKey Focus:\n→ System stability\n→ Clean user journeys\n→ Predictable scalability\n\nHow is your business addressing this in {month_name}?\n\n📞 +91-9825752757 | 🌐 www.ncodetechnologies.com"
            li_tags = "#CustomSoftware #WebDevelopment #eCommerce #NCodeTechnologies #TechLeadership #BusinessGrowth"
            ws_li.append([d_cell, th_cell, li_cap, li_tags])
        else:
            ws_li.append([d_cell, th_cell, "[X-only day. Post the tweet from the 'X — Daily Tweets' tab.]", ""])

        # Instagram
        if not is_weekend:
            ig_cap = f"{hook} 🚀✨\n\n{supporting}\n\nThree principles:\n⚡ Speed matters\n🎯 Simplicity scales\n🤝 Trust wins\n\nSave this post for your next architecture review! 📲\n\n📞 +91-9825752757 | 🌐 www.ncodetechnologies.com\n\n#SoftwareDevelopment #eCommerce #NCodeTechnologies #TechLeadership #WebApps"
            ws_ig.append([d_cell, th_cell, ig_cap])
        else:
            ws_ig.append([d_cell, th_cell, "[X-only day. Post the tweet from the 'X — Daily Tweets' tab.]"])

        # Facebook
        if not is_weekend:
            fb_cap = f"{hook}\n\n{supporting}\n\nNeed to modernize your business systems? Connect with our development team:\n📞 +91-9825752757 | 🌐 www.ncodetechnologies.com\n\n#SoftwareDevelopment #BusinessGrowth #NCodeTechnologies"
            ws_fb.append([d_cell, th_cell, fb_cap])
        else:
            ws_fb.append([d_cell, th_cell, "[X-only day. Post the tweet from the 'X — Daily Tweets' tab.]"])

        # X Daily Tweets
        x_tweet = f"{hook}\n\n{supporting}\n\nBuild with purpose.\n\n#TechLeadership #NCodeTechnologies"
        ws_x.append([d_cell, th_cell, x_tweet])

        # X Threads
        ws_th.append([d_cell, th_cell, "[No thread today. Use the single tweet.]"])

    # 4. Weekly Tracker Sheet
    ws_tr.append(["November 2026 — Weekly Tracker | NCode Technologies"])
    ws_tr.append(["Week", "Platform", "New followers", "Engagements", "Profile visits", "DMs / enquiries", "Best post", "Next-week action"])
    for col_idx in range(1, 9):
        cell = ws_tr.cell(2, col_idx)
        cell.fill = navy_fill
        cell.font = header_font

    wb.save(target_file)
    logger.info("Successfully drafted new month calendar at %s (%d days)", target_file, num_days)
    return target_file
