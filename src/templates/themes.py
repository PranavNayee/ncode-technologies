"""Alternating Brand Theme System grounded in NCode Technologies' real identity.

Supports 5 alternating brand themes inspired by NCode Technologies' official logo,
verified brand facts (config/facts.yaml), and live Instagram/Facebook aesthetic:
  1. peach_editorial  (Light — Warm Peach & NCode Navy, Nov 29 real IG aesthetic)
  2. obsidian_command (Dark  — Deep Obsidian & Electric Cyan / Coral)
  3. studio_ivory     (Light — Studio White & Royal Cobalt Blue, Nov 30 real IG aesthetic)
  4. midnight_royal   (Dark  — NCode Brand Navy & Golden Amber)
  5. mint_blueprint   (Light — Crisp Ice-Mint Engineering Grid & Slate Ink)
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from typing import Any, Optional, Union

import yaml

ROOT = Path(__file__).resolve().parent.parent.parent


@dataclass(frozen=True)
class BrandTheme:
    key: str
    label: str
    is_dark: bool
    bg_top: str
    bg_bottom: str
    grid_rgba: tuple[int, int, int, int]
    glow_primary: str
    glow_primary_alpha: int
    glow_secondary: str
    glow_secondary_alpha: int
    card_bg: str
    card_bg_alt: str
    card_border: str
    stage_bg: str
    stage_dock_bg: str
    text_primary: str
    text_secondary: str
    text_muted: str
    accent_primary: str    # Coral red / signature NCode orange
    accent_secondary: str  # Cyan / cobalt / gold contrast
    accent_tertiary: str   # Amber / secondary highlight
    success: str           # Verified / sealed green
    pill_bg: str
    pill_text: str
    footer_bg: str
    footer_border: str
    logo_variant: str      # "light" -> NCode-logo.png, "dark" -> NCode-logo-dark.png


THEMES: dict[str, BrandTheme] = {
    "peach_editorial": BrandTheme(
        key="peach_editorial",
        label="Peach Editorial Light",
        is_dark=False,
        bg_top="#FFE8DE",
        bg_bottom="#FFFDFB",
        grid_rgba=(12, 25, 98, 9),
        glow_primary="#FF5440",
        glow_primary_alpha=36,
        glow_secondary="#FFB020",
        glow_secondary_alpha=24,
        card_bg="#FFFFFF",
        card_bg_alt="#FFF7F3",
        card_border="#F2D2C4",
        stage_bg="#FFF4EE",
        stage_dock_bg="#FFFFFF",
        text_primary="#0C1962",
        text_secondary="#334155",
        text_muted="#64748B",
        accent_primary="#FF5440",
        accent_secondary="#0C1962",
        accent_tertiary="#D97706",
        success="#059669",
        pill_bg="#0C1962",
        pill_text="#FFFFFF",
        footer_bg="#FFFFFF",
        footer_border="#F2D2C4",
        logo_variant="light",
    ),
    "obsidian_command": BrandTheme(
        key="obsidian_command",
        label="Obsidian Command Dark",
        is_dark=True,
        bg_top="#060A16",
        bg_bottom="#0D162E",
        grid_rgba=(255, 255, 255, 11),
        glow_primary="#00D8F6",
        glow_primary_alpha=46,
        glow_secondary="#FC5B31",
        glow_secondary_alpha=30,
        card_bg="#0C162A",
        card_bg_alt="#101C34",
        card_border="#1F355E",
        stage_bg="#0B1427",
        stage_dock_bg="#0A1222",
        text_primary="#FFFFFF",
        text_secondary="#CBD5E1",
        text_muted="#94A3B8",
        accent_primary="#FC5B31",
        accent_secondary="#00D8F6",
        accent_tertiary="#FFB800",
        success="#00E599",
        pill_bg="#00D8F6",
        pill_text="#060A16",
        footer_bg="#0A1222",
        footer_border="#1B2C4B",
        logo_variant="dark",
    ),
    "studio_ivory": BrandTheme(
        key="studio_ivory",
        label="Studio Ivory & Cobalt",
        is_dark=False,
        bg_top="#FFFFFF",
        bg_bottom="#EFF6FF",
        grid_rgba=(37, 99, 235, 10),
        glow_primary="#3B82F6",
        glow_primary_alpha=28,
        glow_secondary="#FF5440",
        glow_secondary_alpha=20,
        card_bg="#FFFFFF",
        card_bg_alt="#F8FAFC",
        card_border="#CBD5E1",
        stage_bg="#F1F5F9",
        stage_dock_bg="#FFFFFF",
        text_primary="#0B1F5E",
        text_secondary="#334155",
        text_muted="#64748B",
        accent_primary="#FF5440",
        accent_secondary="#1D4ED8",
        accent_tertiary="#D97706",
        success="#059669",
        pill_bg="#0B1F5E",
        pill_text="#FFFFFF",
        footer_bg="#FFFFFF",
        footer_border="#CBD5E1",
        logo_variant="light",
    ),
    "midnight_royal": BrandTheme(
        key="midnight_royal",
        label="Midnight Royal Navy",
        is_dark=True,
        bg_top="#091540",
        bg_bottom="#12276E",
        grid_rgba=(255, 255, 255, 12),
        glow_primary="#FFB020",
        glow_primary_alpha=36,
        glow_secondary="#FF5440",
        glow_secondary_alpha=30,
        card_bg="#102263",
        card_bg_alt="#162D7D",
        card_border="#2E4CB0",
        stage_bg="#0D1D54",
        stage_dock_bg="#091540",
        text_primary="#FFFFFF",
        text_secondary="#E2E8F0",
        text_muted="#93C5FD",
        accent_primary="#FFB020",
        accent_secondary="#38BDF8",
        accent_tertiary="#FF5440",
        success="#34D399",
        pill_bg="#FFB020",
        pill_text="#091540",
        footer_bg="#091540",
        footer_border="#2E4CB0",
        logo_variant="dark",
    ),
    "mint_blueprint": BrandTheme(
        key="mint_blueprint",
        label="Mint Technical Blueprint",
        is_dark=False,
        bg_top="#F0FDF9",
        bg_bottom="#FFFFFF",
        grid_rgba=(2, 132, 199, 12),
        glow_primary="#0EA5E9",
        glow_primary_alpha=24,
        glow_secondary="#10B981",
        glow_secondary_alpha=24,
        card_bg="#FFFFFF",
        card_bg_alt="#F8FAFC",
        card_border="#BEE3DB",
        stage_bg="#ECFDF5",
        stage_dock_bg="#FFFFFF",
        text_primary="#0F172A",
        text_secondary="#334155",
        text_muted="#475569",
        accent_primary="#0284C7",
        accent_secondary="#FF5440",
        accent_tertiary="#D97706",
        success="#059669",
        pill_bg="#0F172A",
        pill_text="#FFFFFF",
        footer_bg="#FFFFFF",
        footer_border="#BEE3DB",
        logo_variant="light",
    ),
}

# Alternating light <-> dark/deep order across sequential calendar dates
THEME_ROTATION: list[str] = [
    "peach_editorial",   # Light warm coral
    "obsidian_command",  # Dark obsidian tech
    "studio_ivory",      # Light studio white & cobalt
    "midnight_royal",    # Deep NCode royal navy & amber
    "mint_blueprint",    # Light architectural mint/cyan
]

# Anchor so 2026-12-02 maps cleanly to peach_editorial, 12-03 -> obsidian_command,
# 12-04 -> studio_ivory, 12-05 -> midnight_royal, 12-06 -> mint_blueprint
_ANCHOR_ORDINAL = date(2026, 12, 2).toordinal()


def get_theme(selector: Optional[Union[str, date, datetime, int, BrandTheme]] = None) -> BrandTheme:
    """Resolve a BrandTheme by explicit key, date (alternating light/dark), or integer index."""
    if isinstance(selector, BrandTheme):
        return selector
    if isinstance(selector, datetime):
        selector = selector.date()
    if isinstance(selector, date):
        idx = (selector.toordinal() - _ANCHOR_ORDINAL) % len(THEME_ROTATION)
        return THEMES[THEME_ROTATION[idx]]
    if isinstance(selector, int):
        return THEMES[THEME_ROTATION[selector % len(THEME_ROTATION)]]
    if isinstance(selector, str):
        key = selector.strip().lower()
        if key in THEMES:
            return THEMES[key]
        if key in ("a", "light", "warm"):
            return THEMES["peach_editorial"]
        if key in ("b", "dark", "obsidian"):
            return THEMES["obsidian_command"]
        try:
            d = date.fromisoformat(key[:10])
            idx = (d.toordinal() - _ANCHOR_ORDINAL) % len(THEME_ROTATION)
            return THEMES[THEME_ROTATION[idx]]
        except Exception:
            pass
    return THEMES["peach_editorial"]


def load_verified_company_facts() -> dict[str, Any]:
    """Load verified NCode Technologies metrics and guardrails from config/facts.yaml."""
    facts_path = ROOT / "config" / "facts.yaml"
    defaults: dict[str, Any] = {
        "company_name": "NCode Technologies, Inc.",
        "short_name": "NCode Technologies",
        "domain": "ncodetechnologies.com",
        "phone": "+91-9825752757",
        "handle": "@ncodetechnologiesinc",
        "certification": "ISO 9001:2015",
        "projects_delivered": "1048+",
        "team_size": "55+",
        "clients_served": "600+",
        "years_in_business": "10+",
    }
    if facts_path.exists():
        try:
            raw = yaml.safe_load(facts_path.read_text(encoding="utf-8")) or {}
            comp = raw.get("company", {})
            mets = raw.get("metrics", {})
            defaults["company_name"] = comp.get("name", defaults["company_name"])
            defaults["domain"] = comp.get("domain", defaults["domain"])
            defaults["phone"] = comp.get("phone", defaults["phone"])
            handles = comp.get("social_handles", {})
            if handles.get("instagram"):
                defaults["handle"] = f"@{handles['instagram'].lstrip('@')}"
            for k in ("projects_delivered", "team_size", "clients_served", "years_in_business"):
                if isinstance(mets.get(k), dict) and mets[k].get("verified") and mets[k].get("display"):
                    defaults[k] = str(mets[k]["display"])
        except Exception:
            pass
    return defaults
