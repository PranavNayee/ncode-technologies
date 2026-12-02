#!/usr/bin/env python3
"""Generate an HD 1080p System Overview Video with Neural Voiceover & Ambient Audio.

Builds a crisp 1920x1080 (30fps) walkthrough of NCode Social Autopilot showcasing:
  1. Brand Identity & Verified Company Profile
  2. End-to-End Automation Architecture (Excel -> AI -> QA -> Approval -> Publish)
  3. Alternating 5-Theme Multi-Archetype Post Engine (actual Dec 2-6 previews)
  4. Executive Portrait Integration & Brand Facts Guardrail
  5. 3-State Approval Command Center Dashboard
  6. Connected Live Channels & Closing CTA
"""
from __future__ import annotations

import asyncio
import json
import logging
import math
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Optional

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from dotenv import load_dotenv
load_dotenv(ROOT / ".env")

from src.reels.voice import AUDIO_DSP_FILTER, get_audio_duration, try_gemini_tts
from src.templates.base import _wrap_text

logging.basicConfig(level=logging.INFO, format="[%(levelname)s] %(message)s")
logger = logging.getLogger("system_video")

VW, VH = 1920, 1080
FPS = 30
VOICE_NAME = "Charon"
FALLBACK_EDGE_VOICE = "hi-IN-MadhurNeural"

OUT_MP4 = ROOT / "outputs" / "ncode_system_overview_video.mp4"
DOCS_MP4 = ROOT / "docs" / "assets" / "generated" / "ncode_system_overview_video.mp4"
WORK_DIR = Path("/tmp/ncode_system_video_hinglish")


@dataclass
class SceneSpec:
    key: str
    badge: str
    title: str
    narration: str
    speech: str
    renderer: Callable[[float, float, dict], Image.Image]


def _font(name: str, size: int) -> ImageFont.FreeTypeFont:
    for p in (
        ROOT / "assets" / "fonts" / f"{name}.ttf",
        ROOT / "assets" / "fonts" / f"{name}.otf",
        ROOT / "assets" / "fonts" / "Poppins-Bold.ttf",
    ):
        if p.exists():
            try:
                return ImageFont.truetype(str(p), size)
            except Exception:
                pass
    return ImageFont.load_default()


def _hex(h: str, a: int = 255) -> tuple[int, int, int, int]:
    h = h.lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), a)


def _blend(fg_hex: str, bg_rgb: tuple[int, int, int], alpha_float: float) -> tuple[int, int, int, int]:
    h = fg_hex.lstrip("#")
    fr, fg_c, fb = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    br, bg_c, bb = bg_rgb
    return (
        int(round(fr * alpha_float + br * (1.0 - alpha_float))),
        int(round(fg_c * alpha_float + bg_c * (1.0 - alpha_float))),
        int(round(fb * alpha_float + bb * (1.0 - alpha_float))),
        255,
    )


def _ease_out(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return 1.0 - (1.0 - t) ** 3


def _build_base_bg() -> Image.Image:
    """Pre-render crisp Obsidian Command 1920x1080 studio canvas for fast per-frame compositing."""
    arr = np.zeros((VH, VW, 3), dtype=np.uint8)
    y = np.linspace(0.0, 1.0, VH)[:, None]
    top = np.array([7, 12, 24], dtype=np.float32)
    bot = np.array([14, 23, 46], dtype=np.float32)
    grad = top * (1.0 - y) + bot * y
    arr[:, :] = np.broadcast_to(grad[:, None, :], (VH, VW, 3)).astype(np.uint8)

    base = Image.fromarray(arr, mode="RGB").convert("RGBA")

    # CAD Grid
    grid = Image.new("RGBA", (VW, VH), (0, 0, 0, 0))
    gd = ImageDraw.Draw(grid)
    for gx in range(0, VW, 64):
        gd.line([(gx, 0), (gx, VH)], fill=(255, 255, 255, 10), width=1)
    for gy in range(0, VH, 64):
        gd.line([(0, gy), (VW, gy)], fill=(255, 255, 255, 10), width=1)
    base.alpha_composite(grid)

    # Ambient glows
    glow = Image.new("RGBA", (VW, VH), (0, 0, 0, 0))
    g_d = ImageDraw.Draw(glow)
    g_d.ellipse([1150, -140, 2050, 760], fill=_hex("#00D8F6", 44))
    g_d.ellipse([-200, 380, 720, 1220], fill=_hex("#FF5440", 30))
    glow = glow.filter(ImageFilter.GaussianBlur(radius=110))
    base.alpha_composite(glow)

    # Header bar logo + top-right tag
    logo_p = ROOT / "assets" / "NCode-logo-dark.png"
    if logo_p.exists():
        with Image.open(logo_p) as im:
            limg = im.convert("RGBA")
            bb = limg.getbbox()
            if bb:
                limg = limg.crop(bb)
            th = 54
            tw = int(round(th * (limg.width / limg.height)))
            limg = limg.resize((tw, th), Image.Resampling.LANCZOS)
            base.alpha_composite(limg, (72, 42))

    return base


def _load_assets() -> dict:
    assets: dict = {"base_bg": _build_base_bg()}

    # Load generated preview cards
    card_paths = [
        ("Dec 2 · Peach Editorial", "LIGHT", "#FF5440", ROOT / "docs" / "assets" / "generated" / "2026-12-02_checkout_leaks_peach_v3.jpg"),
        ("Dec 3 · Obsidian Command", "DARK", "#00D8F6", ROOT / "docs" / "assets" / "generated" / "2026-12-03_unblocking_quote_obsidian.jpg"),
        ("Dec 4 · Studio Ivory", "LIGHT", "#3B82F6", ROOT / "docs" / "assets" / "generated" / "2026-12-04_monolith_branching_studio.jpg"),
        ("Dec 5 · Midnight Royal", "DARK", "#FFB020", ROOT / "docs" / "assets" / "generated" / "2026-12-05_milestone_progress_royal.jpg"),
        ("Dec 6 · Mint Blueprint", "LIGHT", "#10B981", ROOT / "docs" / "assets" / "generated" / "2026-12-06_spreadsheet_comparison_mint.jpg"),
    ]
    cards = []
    for label, polarity, col, cp in card_paths:
        if cp.exists():
            im = Image.open(cp).convert("RGBA")
            cards.append({"label": label, "polarity": polarity, "color": col, "img": im})
    assets["cards"] = cards

    char_p = ROOT / "assets" / "characters" / "ashish_desk_cutout.png"
    if char_p.exists():
        assets["ashish"] = Image.open(char_p).convert("RGBA")

    logo_dark = ROOT / "assets" / "NCode-logo-dark.png"
    if logo_dark.exists():
        with Image.open(logo_dark) as ld:
            im = ld.convert("RGBA")
            bb = im.getbbox()
            assets["logo_dark"] = im.crop(bb) if bb else im

    return assets


def _draw_chrome(
    canvas: Image.Image,
    badge: str,
    scene_idx: int,
    total_scenes: int,
    progress_global: float,
    subtitle_text: str,
) -> None:
    d = ImageDraw.Draw(canvas)

    # Top-right live badge
    f_b = _font("Poppins-Bold", 16)
    tb = d.textbbox((0, 0), badge, font=f_b)
    bw = (tb[2] - tb[0]) + 56
    bx0, by0 = VW - 72 - bw, 46
    d.rounded_rectangle([bx0, by0, VW - 72, by0 + 44], radius=22, fill=(14, 24, 48, 235), outline=_hex("#1F355E"), width=2)
    d.ellipse([bx0 + 18, by0 + 16, bx0 + 30, by0 + 28], fill=_hex("#10B981"))
    d.text((bx0 + 40, by0 + 10), badge, font=f_b, fill="#E2E8F0")

    # Header divider
    d.line([(72, 114), (VW - 72, 114)], fill=_hex("#1E2D54"), width=1)

    # Bottom subtitle bar + progress rail
    if subtitle_text:
        f_sub = _font("DMSans-Variable", 24)
        sb = d.textbbox((0, 0), subtitle_text, font=f_sub)
        sw = min(VW - 200, (sb[2] - sb[0]) + 72)
        sx0 = (VW - sw) // 2
        sy0 = VH - 102
        d.rounded_rectangle([sx0, sy0, sx0 + sw, sy0 + 56], radius=16, fill=(8, 13, 28, 225), outline=_hex("#233663"), width=1)
        d.text((VW // 2, sy0 + 28), subtitle_text, font=f_sub, fill="#F8FAFC", anchor="mm")

    # Bottom progress rail
    bar_y = VH - 20
    d.rectangle([0, bar_y, VW, VH], fill=(10, 16, 32, 255))
    fill_w = int(VW * max(0.0, min(1.0, progress_global)))
    if fill_w > 0:
        d.rectangle([0, bar_y + 4, fill_w, VH], fill=_hex("#00D8F6"))

    # Scene step indicator top center
    dots_x = VW // 2 - (total_scenes * 28) // 2
    for i in range(total_scenes):
        col = "#00D8F6" if i == scene_idx else ("#10B981" if i < scene_idx else "#334155")
        w_dot = 26 if i == scene_idx else 14
        d.rounded_rectangle([dots_x, 62, dots_x + w_dot, 72], radius=5, fill=_hex(col))
        dots_x += w_dot + 12


def _paste_rounded(canvas: Image.Image, img: Image.Image, x: int, y: int, w: int, h: int, radius: int = 20, border_col: Optional[str] = None) -> None:
    resized = img.resize((w, h), Image.Resampling.LANCZOS).convert("RGBA")
    mask = Image.new("L", (w, h), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, w - 1, h - 1], radius=radius, fill=255)
    canvas.paste(resized, (x, y), mask)
    if border_col:
        d = ImageDraw.Draw(canvas)
        d.rounded_rectangle([x, y, x + w, y + h], radius=radius, outline=_hex(border_col), width=2)


# ---------------------------------------------------------------------------
# 6 Custom Scene Renderers (1920x1080)
# ---------------------------------------------------------------------------

def _scene_hero(p: float, dt: float, assets: dict) -> Image.Image:
    canvas = assets["base_bg"].copy()
    d = ImageDraw.Draw(canvas)
    e = _ease_out(min(1.0, p / 0.25))

    # Left hero copy
    slide_x = int(72 - (1.0 - e) * 40)
    d.rounded_rectangle([slide_x, 180, slide_x + 8, 212], radius=4, fill=_hex("#FF5440"))
    d.text((slide_x + 22, 182), "NCODE TECHNOLOGIES · ENTERPRISE AUTOMATION", font=_font("Poppins-Bold", 20), fill="#FF5440")

    f_h1 = _font("Poppins-Bold", 78)
    d.text((slide_x, 240), "Autonomous Social", font=f_h1, fill="#FFFFFF")
    d.text((slide_x, 330), "Media Autopilot", font=f_h1, fill="#00D8F6")
    d.rounded_rectangle([slide_x, 428, slide_x + 220, 436], radius=4, fill=_hex("#FF5440"))

    f_sub = _font("Poppins-Regular", 28)
    d.text((slide_x, 466), "From Master Excel Calendar to 5-Theme Branded Creatives,", font=f_sub, fill="#CBD5E1")
    d.text((slide_x, 508), "3-State Human Approval, and Multi-Channel Publishing.", font=f_sub, fill="#CBD5E1")

    # 4 Verified Company KPI Pills
    kpis = [
        ("1048+", "Systems Delivered", "#00D8F6"),
        ("55+", "In-House Engineers", "#10B981"),
        ("600+", "Global Clients", "#FFB020"),
        ("ISO 9001", "2015 Certified", "#FF5440"),
    ]
    kx = slide_x
    ky = 610
    for idx, (val, lbl, col) in enumerate(kpis):
        ke = _ease_out(max(0.0, min(1.0, (p - 0.12 - idx * 0.08) / 0.22)))
        if ke <= 0.01:
            continue
        card_y = int(ky + (1.0 - ke) * 28)
        d.rounded_rectangle([kx, card_y, kx + 220, card_y + 132], radius=18, fill=(14, 24, 48, 240), outline=_hex("#1F355E"), width=2)
        d.rounded_rectangle([kx, card_y + 18, kx + 6, card_y + 114], radius=3, fill=_hex(col))
        d.text((kx + 24, card_y + 24), val, font=_font("Poppins-Bold", 38), fill=col)
        d.text((kx + 24, card_y + 82), lbl, font=_font("Poppins-Medium", 17), fill="#CBD5E1")
        kx += 242

    # Right Stage: Crisp Ashish Shah Executive Portrait Card
    ashish = assets.get("ashish")
    re = _ease_out(max(0.0, min(1.0, (p - 0.08) / 0.30)))
    rx0 = int(1240 + (1.0 - re) * 60)
    ry0, rx1, ry1 = 180, rx0 + 590, 910
    d.rounded_rectangle([rx0, ry0, rx1, ry1], radius=28, fill=(11, 21, 42, 248), outline=_hex("#254074"), width=2)
    if ashish is not None:
        split_y = 755
        tw = 590
        th = int(round(ashish.height * (tw / ashish.width)))
        a_res = ashish.resize((tw, th), Image.Resampling.LANCZOS)
        # Clip inside stage top
        stage_tmp = Image.new("RGBA", (590, split_y - ry0), (0, 0, 0, 0))
        stage_tmp.alpha_composite(a_res, (0, (split_y - ry0) - th))
        mask = Image.new("L", (590, split_y - ry0), 0)
        ImageDraw.Draw(mask).rounded_rectangle([0, 0, 589, split_y - ry0 + 30], radius=28, fill=255)
        canvas.paste(stage_tmp, (rx0, ry0), mask)
        d = ImageDraw.Draw(canvas)
        d.line([(rx0, split_y), (rx1, split_y)], fill=_hex("#00D8F6"), width=3)
        d.text((rx0 + 34, split_y + 28), "Ashish Shah", font=_font("Poppins-Bold", 34), fill="#FFFFFF")
        d.text((rx0 + 34, split_y + 78), "Managing Director · NCode Technologies, Inc.", font=_font("Poppins-Medium", 20), fill="#94A3B8")
        d.rounded_rectangle([rx0 + 26, ry0 + 24, rx0 + 258, ry0 + 62], radius=14, fill=(14, 28, 56, 240), outline=_hex("#00D8F6"), width=1)
        d.text((rx0 + 44, ry0 + 33), "LEADERSHIP ENGINE", font=_font("Poppins-Bold", 15), fill="#00D8F6")

    return canvas


def _scene_pipeline(p: float, dt: float, assets: dict) -> Image.Image:
    canvas = assets["base_bg"].copy()
    d = ImageDraw.Draw(canvas)

    d.text((72, 160), "SYSTEM ARCHITECTURE · END-TO-END WORKFLOW", font=_font("Poppins-Bold", 20), fill="#00D8F6")
    d.text((72, 198), "From Spreadsheet Schedule to Verified Live Broadcast", font=_font("Poppins-Bold", 50), fill="#FFFFFF")

    stages = [
        ("01", "CALENDAR LOADER", "Reads Master Excel rows, topics, hooks & slot times.", "#FF5440"),
        ("02", "CREATIVE AI BRAIN", "Generates structured copy & layout via Gemini + Groq.", "#FFB020"),
        ("03", "5-THEME RENDERER", "Builds 2x supersampled cards rotating light & dark.", "#00D8F6"),
        ("04", "QA & FACTS GATE", "Enforces verified stats & safe typography rules.", "#A855F7"),
        ("05", "3-STATE APPROVAL", "Approve, Decline, or Auto-Regenerate on Dashboard.", "#3B82F6"),
        ("06", "LIVE DISPATCHER", "Publishes to IG, FB & LinkedIn + logs telemetry.", "#10B981"),
    ]

    # Pipeline spine behind cards
    d.line([(160, 440), (1760, 440)], fill=_hex("#1F355E"), width=5)
    beam_x = int(160 + (1600 * ((p * 1.4) % 1.0)))
    d.ellipse([beam_x - 10, 430, beam_x + 10, 450], fill=_hex("#00D8F6"))

    cw, ch, gap = 278, 340, 22
    sx = 72
    for idx, (num, title, desc, col) in enumerate(stages):
        se = _ease_out(max(0.0, min(1.0, (p - idx * 0.08) / 0.22)))
        cy = int(310 + (1.0 - se) * 36)
        d.rounded_rectangle([sx, cy, sx + cw, cy + ch], radius=22, fill=(13, 23, 46, 245), outline=_hex(col, 200), width=2)
        d.rounded_rectangle([sx, cy + 20, sx + 6, cy + ch - 20], radius=3, fill=_hex(col))
        d.rounded_rectangle([sx + 24, cy + 26, sx + 84, cy + 72], radius=12, fill=_blend(col, (13, 23, 46), 0.16), outline=_hex(col), width=2)
        d.text((sx + 54, cy + 49), num, font=_font("Poppins-Bold", 24), fill=col, anchor="mm")
        d.text((sx + 24, cy + 100), title, font=_font("Poppins-Bold", 21), fill="#FFFFFF")
        lines = _wrap_text(d, desc, _font("DMSans-Variable", 19), cw - 48)[:4]
        dy = cy + 150
        for ln in lines:
            d.text((sx + 24, dy), ln, font=_font("DMSans-Variable", 19), fill="#CBD5E1")
            dy += 28
        sx += cw + gap

    # Bottom verification metrics row
    b_cards = [
        ("158 / 158 TESTS PASSING", "Full pytest coverage across loaders, renderers & scheduler", "#10B981"),
        ("0 ERRORS · HEALTH CHECK", "Clean API, asset, and dashboard integrity validation", "#00D8F6"),
        ("15-MIN GITHUB CRON", "Hands-free autonomous scheduler with atomic Excel write-back", "#FFB020"),
    ]
    bx = 72
    for btitle, bsub, bcol in b_cards:
        d.rounded_rectangle([bx, 720, bx + 572, 868], radius=20, fill=(11, 20, 40, 245), outline=_hex("#1F355E"), width=2)
        d.ellipse([bx + 28, 756, bx + 44, 772], fill=_hex(bcol))
        d.text((bx + 58, 750), btitle, font=_font("Poppins-Bold", 24), fill=bcol)
        d.text((bx + 28, 804), bsub, font=_font("DMSans-Variable", 19), fill="#CBD5E1")
        bx += 602

    return canvas


def _scene_themes(p: float, dt: float, assets: dict) -> Image.Image:
    canvas = assets["base_bg"].copy()
    d = ImageDraw.Draw(canvas)

    d.text((72, 152), "BRAND ENGINE · ALTERNATING 5-THEME SYSTEM", font=_font("Poppins-Bold", 20), fill="#FF5440")
    d.text((72, 188), "Every Post Gets Its Own Theme & Visual Structure", font=_font("Poppins-Bold", 48), fill="#FFFFFF")

    cards = assets.get("cards", [])
    # Display all 5 actual rendered Dec 2-6 previews cleanly side by side with active highlight spotlight
    card_w, card_h = 332, 415
    gap = 28
    start_x = 74
    active_idx = min(len(cards) - 1, int(p * len(cards) * 1.15))

    for idx, c in enumerate(cards[:5]):
        ce = _ease_out(max(0.0, min(1.0, (p - idx * 0.08) / 0.20)))
        cx = start_x + idx * (card_w + gap)
        lift = -26 if idx == active_idx else 0
        cy = int(316 + (1.0 - ce) * 45 + lift)

        # Glow behind active card
        if idx == active_idx:
            d.rounded_rectangle([cx - 8, cy - 8, cx + card_w + 8, cy + card_h + 8], radius=24, outline=_hex(c["color"]), width=4)

        _paste_rounded(canvas, c["img"], cx, cy, card_w, card_h, radius=18, border_col=c["color"] if idx == active_idx else "#1F355E")
        d = ImageDraw.Draw(canvas)

        # Theme pill under card
        py = cy + card_h + 18
        d.rounded_rectangle([cx, py, cx + card_w, py + 76], radius=14, fill=(13, 23, 46, 245), outline=_hex(c["color"] if idx == active_idx else "#1F355E"), width=2)
        d.rounded_rectangle([cx + 14, py + 14, cx + 82, py + 38], radius=8, fill=_hex(c["color"]))
        txt_col = "#091540" if c["color"] == "#FFB020" else "#FFFFFF"
        d.text((cx + 48, py + 26), c["polarity"], font=_font("Poppins-Bold", 12), fill=txt_col, anchor="mm")
        d.text((cx + 96, py + 15), c["label"], font=_font("Poppins-Bold", 17), fill="#FFFFFF")
        d.text((cx + 14, py + 48), "2x Supersampled · 1080×1350px", font=_font("DMSans-Variable", 15), fill="#94A3B8")

    return canvas


def _scene_character(p: float, dt: float, assets: dict) -> Image.Image:
    canvas = assets["base_bg"].copy()
    d = ImageDraw.Draw(canvas)
    e = _ease_out(min(1.0, p / 0.25))

    cards = assets.get("cards", [])
    if cards:
        # Left enlarged preview of Dec 2 Peach Editorial Character Checklist
        c0 = cards[0]["img"]
        lx = int(84 - (1.0 - e) * 30)
        _paste_rounded(canvas, c0, lx, 164, 595, 744, radius=24, border_col="#FF5440")
        d = ImageDraw.Draw(canvas)

    # Right explanation panels
    rx = 748
    d.text((rx, 180), "VERIFIED BRAND DATA & EXECUTIVE PORTRAIT ENGINE", font=_font("Poppins-Bold", 20), fill="#00D8F6")
    d.text((rx, 218), "Zero Invented Claims. Crisp Human Presence.", font=_font("Poppins-Bold", 46), fill="#FFFFFF")

    points = [
        ("High-Resolution Executive Cutout", "Uses studio-grade Ashish Shah desk portrait masked crisply without upscaling artifacts.", "#FF5440"),
        ("Single Source of Truth (facts.yaml)", "Pulls audited metrics (1048+ projects, 55+ engineers, 600+ clients, 10+ years, ISO 9001:2015).", "#10B981"),
        ("Live Account Brand Sync", "Grounded in NCode's horizontal logo, @ncode.technologies IG, and Facebook Page APIs.", "#FFB020"),
    ]
    py = 330
    for idx, (pt_title, pt_desc, col) in enumerate(points):
        pe = _ease_out(max(0.0, min(1.0, (p - 0.1 - idx * 0.12) / 0.22)))
        cy = int(py + (1.0 - pe) * 30)
        d.rounded_rectangle([rx, cy, rx + 1090, cy + 162], radius=22, fill=(13, 23, 46, 245), outline=_hex("#1F355E"), width=2)
        d.rounded_rectangle([rx, cy + 20, rx + 8, cy + 142], radius=4, fill=_hex(col))
        d.text((rx + 36, cy + 28), pt_title, font=_font("Poppins-Bold", 28), fill=col)
        lines = _wrap_text(d, pt_desc, _font("DMSans-Variable", 22), 1010)[:2]
        dy = cy + 80
        for ln in lines:
            d.text((rx + 36, dy), ln, font=_font("DMSans-Variable", 22), fill="#E2E8F0")
            dy += 32
        py += 192

    return canvas


def _scene_dashboard(p: float, dt: float, assets: dict) -> Image.Image:
    canvas = assets["base_bg"].copy()
    d = ImageDraw.Draw(canvas)

    d.text((72, 152), "HUMAN-IN-THE-LOOP GOVERNANCE", font=_font("Poppins-Bold", 20), fill="#10B981")
    d.text((72, 188), "Interactive 3-State Approval Command Center", font=_font("Poppins-Bold", 48), fill="#FFFFFF")

    # Mock Obsidian Browser Window Frame
    wx0, wy0, wx1, wy1 = 72, 286, 1848, 926
    d.rounded_rectangle([wx0, wy0, wx1, wy1], radius=24, fill=(10, 17, 34, 250), outline=_hex("#233966"), width=2)
    # Browser top dots
    d.ellipse([wx0 + 26, wy0 + 20, wx0 + 40, wy0 + 34], fill=_hex("#EF4444"))
    d.ellipse([wx0 + 50, wy0 + 20, wx0 + 64, wy0 + 34], fill=_hex("#F59E0B"))
    d.ellipse([wx0 + 74, wy0 + 20, wx0 + 88, wy0 + 34], fill=_hex("#10B981"))
    d.text((wx0 + 120, wy0 + 16), "pranavnayee.github.io/ncode-technologies/  ·  Obsidian Command Center", font=_font("Inter-Variable", 17), fill="#94A3B8")
    d.line([(wx0, wy0 + 54), (wx1, wy0 + 54)], fill=_hex("#1E2D54"), width=1)

    # Left: Upcoming Preview Thumbnail inside Dashboard Frame
    cards = assets.get("cards", [])
    if cards:
        _paste_rounded(canvas, cards[0]["img"], wx0 + 36, wy0 + 82, 424, 530, radius=18, border_col="#FF5440")
        d = ImageDraw.Draw(canvas)

    # Right: 3-State Workflow Cards inside Dashboard Window
    states = [
        ("STATE 01 · PENDING REVIEW", "Preview renders automatically to GitHub Pages with uncached assets and platform captions.", "#FFB020", "AWAITING HUMAN CHECK"),
        ("STATE 02 · APPROVED -> LIVE", "One click marks APPROVED and dispatches cleanly across Instagram, Facebook & LinkedIn.", "#10B981", "INSTANT PUBLISH"),
        ("STATE 03 · DECLINED -> REGENERATE", "Declining triggers an automatic AI rewrite & fresh creative layout regeneration.", "#FF5440", "AUTO RE-SYNTHESIS"),
    ]
    sx, sy = wx0 + 498, wy0 + 82
    for idx, (st_title, st_desc, st_col, pill) in enumerate(states):
        se = _ease_out(max(0.0, min(1.0, (p - idx * 0.14) / 0.22)))
        cy = int(sy + (1.0 - se) * 24)
        d.rounded_rectangle([sx, cy, wx1 - 36, cy + 160], radius=18, fill=(15, 26, 52, 245), outline=_hex(st_col, 190), width=2)
        d.rounded_rectangle([sx, cy + 18, sx + 7, cy + 142], radius=4, fill=_hex(st_col))
        d.text((sx + 30, cy + 26), st_title, font=_font("Poppins-Bold", 24), fill=st_col)
        # Right badge
        d.rounded_rectangle([wx1 - 286, cy + 22, wx1 - 58, cy + 58], radius=18, fill=_blend(st_col, (15, 26, 52), 0.16), outline=_hex(st_col), width=2)
        d.text((wx1 - 172, cy + 40), pill, font=_font("Poppins-Bold", 14), fill=st_col, anchor="mm")
        d.text((sx + 30, cy + 82), st_desc, font=_font("DMSans-Variable", 21), fill="#E2E8F0")
        sy += 184

    return canvas


def _scene_closing(p: float, dt: float, assets: dict) -> Image.Image:
    canvas = assets["base_bg"].copy()
    d = ImageDraw.Draw(canvas)
    e = _ease_out(min(1.0, p / 0.25))

    # Centered Closing Lockup
    logo = assets.get("logo_dark")
    if logo is not None:
        tw = 420
        th = int(round(tw * (logo.height / logo.width)))
        lres = logo.resize((tw, th), Image.Resampling.LANCZOS)
        canvas.alpha_composite(lres, ((VW - tw) // 2, int(200 + (1.0 - e) * 20)))
        d = ImageDraw.Draw(canvas)

    d.text((VW // 2, 370), "Transforming Ideas into Digital Realities.", font=_font("Poppins-Bold", 54), fill="#FFFFFF", anchor="mm")
    d.text((VW // 2, 438), "Web Development · Mobile Apps · eCommerce · AI & Cloud Engineering", font=_font("Poppins-Regular", 26), fill="#94A3B8", anchor="mm")

    # Connected Platform Status Pills
    channels = [
        ("Instagram Business", "@ncode.technologies · Permanent Token Active", "#FF5440"),
        ("Facebook Page", "Ncode Technologies · Permanent Token Active", "#00D8F6"),
        ("LinkedIn + X", "Multi-Publisher Dispatcher & Ready Packs", "#10B981"),
    ]
    cx = 162
    for idx, (ch_name, ch_sub, col) in enumerate(channels):
        ce = _ease_out(max(0.0, min(1.0, (p - 0.12 - idx * 0.10) / 0.22)))
        cy = int(530 + (1.0 - ce) * 25)
        d.rounded_rectangle([cx, cy, cx + 506, cy + 150], radius=22, fill=(13, 23, 46, 245), outline=_hex(col, 200), width=2)
        d.ellipse([cx + 28, cy + 36, cx + 44, cy + 52], fill=_hex(col))
        d.text((cx + 58, cy + 28), ch_name, font=_font("Poppins-Bold", 24), fill="#FFFFFF")
        d.text((cx + 28, cy + 82), ch_sub, font=_font("DMSans-Variable", 19), fill="#CBD5E1")
        cx += 544

    # CTA Pill
    d.rounded_rectangle([580, 760, 1340, 844], radius=42, fill=_hex("#00D8F6"))
    d.text((VW // 2, 802), "www.ncodetechnologies.com   |   +91-9825752757", font=_font("Poppins-Bold", 24), fill="#070C18", anchor="mm")

    return canvas


# ---------------------------------------------------------------------------
# Voiceover Synthesis & Ambient Background Music Bed
# ---------------------------------------------------------------------------

async def _edge_synthesize(text: str, out_mp3: Path, voice_name: str = FALLBACK_EDGE_VOICE) -> None:
    import edge_tts
    comm = edge_tts.Communicate(text, voice_name, rate="+4%", pitch="-3Hz")
    await comm.save(str(out_mp3))


def _synthesize_scene_wav(speech_text: str, out_wav: Path) -> float:
    import time

    if out_wav.exists() and out_wav.stat().st_size > 16000:
        return get_audio_duration(out_wav)

    clean_text = speech_text.replace("—", ",").replace("·", ",")
    raw_src = out_wav.with_suffix(".raw_tts.wav")
    synthesized = False

    # 1. Primary: Gemini TTS with prebuilt "Charon" voice in Hinglish
    for attempt in range(3):
        try:
            res = try_gemini_tts(clean_text, raw_src, voice_name="Charon", language="hinglish")
            if res and raw_src.exists() and raw_src.stat().st_size > 2000:
                synthesized = True
                logger.info("Synthesized [%s] via Gemini Charon TTS (%.2fs)", out_wav.stem, res[0])
                break
        except Exception as e:
            logger.warning("Gemini Charon attempt %d failed: %s", attempt + 1, e)
        time.sleep(2.5 + attempt * 2.0)

    # 2. Secondary fallback: Edge-TTS Hinglish (hi-IN-MadhurNeural)
    if not synthesized:
        raw_mp3 = out_wav.with_suffix(".raw.mp3")
        for voice_try in (FALLBACK_EDGE_VOICE, "en-IN-PrabhatNeural"):
            for attempt in range(2):
                try:
                    asyncio.run(_edge_synthesize(clean_text, raw_mp3, voice_name=voice_try))
                    if raw_mp3.exists() and raw_mp3.stat().st_size > 2000:
                        raw_src = raw_mp3
                        synthesized = True
                        logger.info("Synthesized [%s] via Edge-TTS fallback (%s)", out_wav.stem, voice_try)
                        break
                except Exception as e:
                    logger.warning("Edge-TTS (%s, attempt %d) failed: %s", voice_try, attempt + 1, e)
                    time.sleep(1.5)
            if synthesized:
                break

    if not synthesized:
        raise RuntimeError(f"TTS synthesis failed for {out_wav.stem}")

    # Broadcast audio polish (warmth + compression + clean peak limiting)
    cmd = [
        "ffmpeg", "-y", "-loglevel", "error",
        "-i", str(raw_src),
        "-af", AUDIO_DSP_FILTER,
        "-ar", "44100", "-ac", "2",
        str(out_wav),
    ]
    subprocess.run(cmd, check=True)
    if raw_src.exists():
        raw_src.unlink()
    time.sleep(1.2)
    return get_audio_duration(out_wav)


def _generate_ambient_bed(dur_sec: float, out_wav: Path) -> None:
    """Generate warm, subtle corporate ambient pad wav matched to total video duration."""
    sr = 44100
    n = int(math.ceil(dur_sec * sr))
    t = np.linspace(0.0, dur_sec, n, endpoint=False)

    # Warm Cmaj9 / Am7 / Fmaj7 / G6 subtle pad chord progression
    chords = [
        (130.81, 196.00, 246.94, 293.66),  # Cmaj9
        (110.00, 164.81, 220.00, 261.63),  # Am7
        (87.31,  130.81, 174.61, 220.00),  # Fmaj7
        (98.00,  146.83, 196.00, 246.94),  # G6
    ]
    seg_len = dur_sec / 8.0
    pad = np.zeros_like(t)
    for idx in range(8):
        ch = chords[idx % len(chords)]
        t0, t1 = idx * seg_len, (idx + 1) * seg_len
        mask = (t >= t0) & (t < t1)
        lt = t[mask] - t0
        # Smooth bell envelope per chord measure
        env = np.sin(np.pi * np.clip(lt / seg_len, 0.0, 1.0)) ** 0.7
        chord_wave = sum(0.25 * np.sin(2.0 * np.pi * f * t[mask]) for f in ch)
        pad[mask] = chord_wave * env

    # Fade in & out cleanly
    fade = min(int(1.2 * sr), n // 6)
    pad[:fade] *= np.linspace(0.0, 1.0, fade)
    pad[-fade:] *= np.linspace(1.0, 0.0, fade)

    # Keep ultra-subtle (-24dB under voiceover)
    stereo = np.stack([pad * 0.06, pad * 0.055], axis=1)
    pcm = np.clip(stereo * 32767.0, -32767, 32767).astype(np.int16)

    import wave
    with wave.open(str(out_wav), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())


def build_video() -> tuple[Path, float]:
    WORK_DIR.mkdir(parents=True, exist_ok=True)

    scenes: list[SceneSpec] = [
        SceneSpec(
            key="01_hero",
            badge="01 / 06 · OVERVIEW",
            title="Autonomous Social Media Autopilot",
            narration=(
                "NCode Social Autopilot mein aapka swagat hai — yeh hamara end-to-end automated system hai, "
                "1048 plus projects aur ISO 9001 quality standards ke saath."
            ),
            speech=(
                "NCode Social Autopilot में आपका स्वागत है! यह हमारा end-to-end automated social media system है, "
                "एक हज़ार अड़तालीस से ज़्यादा systems और ISO 9001 quality standards के साथ।"
            ),
            renderer=_scene_hero,
        ),
        SceneSpec(
            key="02_pipeline",
            badge="02 / 06 · ARCHITECTURE",
            title="Automated Content Pipeline",
            narration=(
                "Har subah scheduler aapka Excel calendar padhta hai, Gemini aur Groq se copy banata hai, "
                "aur har creative ko strict QA gate se verify karta hai."
            ),
            speech=(
                "हर सुबह हमारा scheduler आपका master Excel calendar पढ़ता है, Gemini और Groq से structured copy generate करता है, "
                "और हर creative को strict QA gate से verify करता है।"
            ),
            renderer=_scene_pipeline,
        ),
        SceneSpec(
            key="03_themes",
            badge="03 / 06 · MULTI-THEME ENGINE",
            title="Alternating 5-Theme Engine",
            narration=(
                "Ab har post sirf dark theme mein nahi banta — design engine 5 brand themes alternate karta hai: "
                "Peach Editorial, Obsidian, Studio Ivory, Midnight Royal, aur Mint Blueprint."
            ),
            speech=(
                "अब हर post सिर्फ़ dark theme में नहीं बनता। हमारा design engine अपने आप पाँच brand themes alternate करता है — "
                "Peach Editorial, Obsidian Command, Studio Ivory, Midnight Royal, और Mint Blueprint।"
            ),
            renderer=_scene_themes,
        ),
        SceneSpec(
            key="04_character",
            badge="04 / 06 · BRAND GUARDRAILS",
            title="Executive Portrait & Verified Facts",
            narration=(
                "Leadership posts mein Ashish Shah ka high-resolution portrait crisp clarity se stage hota hai, "
                "aur facts.yaml ke verified company metrics hi use hote hain."
            ),
            speech=(
                "Leadership posts में Ashish Shah का high-resolution executive portrait बिल्कुल crisp clarity के साथ stage होता है, "
                "और facts dot yaml के verified company metrics ही use होते हैं।"
            ),
            renderer=_scene_character,
        ),
        SceneSpec(
            key="05_dashboard",
            badge="05 / 06 · APPROVAL COMMAND",
            title="Three-State Approval Dashboard",
            narration=(
                "Live jaane se pehle har post GitHub Pages Command Center par preview hota hai — "
                "Pending Review, One-Click Approve, ya Decline par instant AI regeneration ke saath."
            ),
            speech=(
                "Live जाने से पहले हर graphic सीधे आपके GitHub Pages Command Center पर preview होता है — तीन clear states के साथ: "
                "Pending Review, Approved to Publish, या Decline करने पर instant AI regeneration।"
            ),
            renderer=_scene_dashboard,
        ),
        SceneSpec(
            key="06_closing",
            badge="06 / 06 · LIVE BROADCAST",
            title="Multi-Channel Live Distribution",
            narration=(
                "Instagram aur Facebook ke permanent Meta tokens verified hain aur LinkedIn bhi ready hai — "
                "NCode Autopilot daily strategy ko brand momentum mein badalta hai. Visit ncodetechnologies.com."
            ),
            speech=(
                "Instagram और Facebook के permanent Meta tokens अब verified हैं और LinkedIn भी जुड़ने के लिए तैयार है। "
                "NCode Social Autopilot आपकी daily strategy को reliable brand momentum में बदलता है। आज ही visit करें ncodetechnologies.com।"
            ),
            renderer=_scene_closing,
        ),
    ]

    # 1. Synthesize each scene's voiceover cleanly with padding
    scene_wavs: list[Path] = []
    scene_durs: list[float] = []
    for sc in scenes:
        wpath = WORK_DIR / f"{sc.key}.wav"
        padded_wpath = WORK_DIR / f"{sc.key}_padded.wav"
        dur = _synthesize_scene_wav(sc.speech, wpath)
        pad_dur = dur + 0.65
        subprocess.run(
            [
                "ffmpeg", "-y", "-loglevel", "error",
                "-i", str(wpath),
                "-af", f"apad=pad_dur=0.65",
                "-t", f"{pad_dur:.3f}",
                str(padded_wpath),
            ],
            check=True,
        )
        scene_wavs.append(padded_wpath)
        scene_durs.append(pad_dur)
        logger.info("Scene %s voiceover ready: %.2fs", sc.key, pad_dur)

    # Concatenate voiceover track
    concat_txt = WORK_DIR / "concat.txt"
    concat_txt.write_text("\n".join(f"file '{p}'" for p in scene_wavs), encoding="utf-8")
    voice_master = WORK_DIR / "voice_master.wav"
    subprocess.run(
        ["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(concat_txt), "-c", "copy", str(voice_master)],
        check=True,
    )
    total_dur = get_audio_duration(voice_master)
    logger.info("Total narration duration: %.2fs", total_dur)

    # Generate ambient music bed & mix with voiceover
    bed_wav = WORK_DIR / "ambient_bed.wav"
    _generate_ambient_bed(total_dur, bed_wav)
    mixed_wav = WORK_DIR / "master_audio.wav"
    subprocess.run(
        [
            "ffmpeg", "-y", "-loglevel", "error",
            "-i", str(voice_master),
            "-i", str(bed_wav),
            "-filter_complex", "[0:a][1:a]amix=inputs=2:duration=first:dropout_transition=2[a]",
            "-map", "[a]",
            "-ar", "44100", "-ac", "2",
            str(mixed_wav),
        ],
        check=True,
    )

    # 2. Load visual assets & stream 1080p raw frames straight into ffmpeg
    assets = _load_assets()
    OUT_MP4.parent.mkdir(parents=True, exist_ok=True)
    DOCS_MP4.parent.mkdir(parents=True, exist_ok=True)

    cmd = [
        "ffmpeg", "-y", "-loglevel", "warning",
        "-f", "rawvideo", "-vcodec", "rawvideo",
        "-s", f"{VW}x{VH}", "-pix_fmt", "rgb24", "-r", str(FPS),
        "-i", "-",
        "-i", str(mixed_wav),
        "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "192k", "-shortest",
        "-movflags", "+faststart",
        str(OUT_MP4),
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    assert proc.stdin is not None

    cum_t = 0.0
    total_frames_all = sum(int(round(d * FPS)) for d in scene_durs)
    rendered_frames = 0

    for s_idx, (sc, sdur) in enumerate(zip(scenes, scene_durs)):
        n_frames = int(round(sdur * FPS))
        # Split narration into short readable subtitle chunks
        words = sc.narration.split()
        mid = len(words) // 2
        chunks = [" ".join(words[:mid]), " ".join(words[mid:])]

        for f_i in range(n_frames):
            p = f_i / max(1, n_frames - 1)
            dt = f_i / float(FPS)
            frame_rgba = sc.renderer(p, dt, assets)

            sub_txt = chunks[0] if p < 0.48 else chunks[1]
            global_p = rendered_frames / max(1, total_frames_all - 1)
            _draw_chrome(frame_rgba, sc.badge, s_idx, len(scenes), global_p, sub_txt)

            # Quick 0.25s cross-fade from black at start and at end
            frame_rgb = frame_rgba.convert("RGB")
            if s_idx == 0 and f_i < 8:
                alpha = f_i / 8.0
                frame_rgb = Image.blend(Image.new("RGB", (VW, VH), (7, 12, 24)), frame_rgb, alpha)
            elif s_idx == len(scenes) - 1 and f_i > n_frames - 10:
                alpha = max(0.0, (n_frames - 1 - f_i) / 10.0)
                frame_rgb = Image.blend(Image.new("RGB", (VW, VH), (7, 12, 24)), frame_rgb, alpha)

            proc.stdin.write(frame_rgb.tobytes())
            rendered_frames += 1

        cum_t += sdur

    proc.stdin.close()
    ret = proc.wait()
    if ret != 0:
        raise RuntimeError(f"ffmpeg failed with exit code {ret}")

    import shutil
    shutil.copy2(OUT_MP4, DOCS_MP4)
    logger.info("System overview video complete: %s (%.1fs, %.2f MB)", OUT_MP4, total_dur, OUT_MP4.stat().st_size / (1024 * 1024))
    return OUT_MP4, total_dur


if __name__ == "__main__":
    build_video()
