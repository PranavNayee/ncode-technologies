#!/usr/bin/env python3
"""NCode Technologies Quantum OS — Plug & Play Quickstart Runner.

Zero-configuration launcher for social media automation:
- Auto-detects Master Calendar (.xlsx / .csv)
- Verifies Python environment and dependencies
- Batch generates creative graphics using hook & graphic idea
- Posts scheduled content across Instagram, LinkedIn, Facebook, and Twitter/X
"""
from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent

BANNER = r"""
  ╔══════════════════════════════════════════════════════════════════════════╗
  ║    _   _  ____ ___  ____  _____   _____ _____ ____ _   _ _   _ _   _    ║
  ║   | \ | |/ ___/ _ \|  _ \| ____| |_   _| ____/ ___| | | | \ | | | | |   ║
  ║   |  \| | |  | | | | | | |  _|     | | |  _|| |   | |_| |  \| | | | |   ║
  ║   | |\  | |__| |_| | |_| | |___    | | | |__| |___|  _  | |\  |_| |_|   ║
  ║   |_| \_|\____\___/|____/|_____|   |_| |_____\____|_| |_|_| \_(_) (_)   ║
  ║                                                                          ║
  ║       QUANTUM OS &middot; PLUG & PLAY MULTI-PLATFORM SOCIAL ENGINE      ║
  ║       ISO 9001:2015 &middot; Master Calendar &middot; Free Quota Generator  ║
  ╚══════════════════════════════════════════════════════════════════════════╝
"""


def check_environment() -> dict:
    """Audit environment, calendar sheets, and credentials."""
    status = {}

    # Python version
    v = sys.version_info
    status["python_ok"] = (v.major == 3 and v.minor >= 9)
    status["python_version"] = f"{v.major}.{v.minor}.{v.micro}"

    # Master Calendar Detection
    from src.calendar_manager import resolve_calendar_path, load_calendar, get_remaining_entries
    cal_path = resolve_calendar_path()
    status["calendar_path"] = cal_path
    status["calendar_found"] = cal_path is not None and cal_path.exists()

    entries = load_calendar(cal_path) if status["calendar_found"] else []
    status["total_entries"] = len(entries)
    rem_entries = get_remaining_entries(cal_path) if status["calendar_found"] else []
    status["remaining_entries"] = len(rem_entries)

    # Sheets in Master Workbook
    sheets_found = []
    if cal_path and cal_path.suffix.lower() in (".xlsx", ".xlsm"):
        try:
            import openpyxl
            wb = openpyxl.load_workbook(cal_path, read_only=True)
            sheets_found = wb.sheetnames
        except Exception:
            pass
    status["sheets"] = sheets_found

    # Social API Credentials
    from src.multi_publisher import (
        is_instagram_enabled,
        is_facebook_enabled,
        is_linkedin_enabled,
        is_twitter_enabled,
        is_youtube_enabled,
    )
    status["ig_ready"] = is_instagram_enabled()
    status["fb_ready"] = is_facebook_enabled()
    status["li_ready"] = is_linkedin_enabled()
    status["tw_ready"] = is_twitter_enabled()
    status["yt_ready"] = is_youtube_enabled()

    # .env existence
    env_file = ROOT / ".env"
    if not env_file.exists():
        example_file = ROOT / ".env.example"
        if example_file.exists():
            shutil.copy2(example_file, env_file)
            status["env_created"] = True
        else:
            status["env_created"] = False
    else:
        status["env_created"] = False

    return status


def print_dashboard(env: dict) -> None:
    """Print an executive-ready terminal dashboard."""
    print(BANNER)
    print("  📋 SYSTEM DIAGNOSTICS & READINESS REPORT")
    print("  " + "─" * 70)
    print(f"  • Python Runtime      : {env['python_version']} {'[✓ OK]' if env['python_ok'] else '[!] Upgrade recommended'}")
    
    cal_name = env['calendar_path'].name if env['calendar_path'] else "NOT FOUND"
    print(f"  • Master Calendar     : {cal_name}")
    if env['sheets']:
        print(f"    └─ Active Sheets    : {', '.join(env['sheets'][:6])}")
    print(f"  • Schedule Overview   : {env['total_entries']} Total Days Indexed &middot; {env['remaining_entries']} Remaining to Post")

    print("\n  📱 SOCIAL PLATFORM DISPATCH STATUS:")
    def _badge(ready: bool) -> str:
        return "🟢 READY (Configured)" if ready else "⚪ SIMULATION (Dry-Run Mode)"

    print(f"  • Instagram (Feed & Reels) : {_badge(env['ig_ready'])}")
    print(f"  • Facebook Business Page   : {_badge(env['fb_ready'])}")
    print(f"  • LinkedIn (Profile/Page)  : {_badge(env['li_ready'])}")
    print(f"  • Twitter / X              : {_badge(env['tw_ready'])}")
    print(f"  • YouTube Shorts           : {_badge(env['yt_ready'])}")

    print("\n  🎨 GRAPHIC GENERATION ENGINE:")
    print("  • 2x Supersampled Studio   : 🟢 ACTIVE (2160x2700 downsampled to 1080x1350 via Lanczos)")
    print("  • Free AI Quota Providers  : Pollinations.ai (FLUX) + Cloudflare Workers AI + Vector Fallback")
    print("  " + "─" * 70)


def run_batch_generation(sheet_path: str = None, ai_image: bool = False) -> None:
    """Generate images for all remaining dates."""
    cmd = [sys.executable, "-m", "src.main", "--generate-remaining"]
    if sheet_path:
        cmd.extend(["--sheet", sheet_path])
    if ai_image:
        cmd.append("--ai-image")
    subprocess.run(cmd, cwd=ROOT)


def run_today_post(sheet_path: str = None, dry_run: bool = False, target_date: str = None) -> None:
    """Post scheduled post for today or specific date."""
    cmd = [sys.executable, "-m", "src.main", "--post-scheduled"]
    if dry_run:
        cmd.append("--dry-run")
    if sheet_path:
        cmd.extend(["--sheet", sheet_path])
    if target_date:
        cmd.extend(["--date", target_date])
    subprocess.run(cmd, cwd=ROOT)


def main():
    parser = argparse.ArgumentParser(description="NCode Technologies Quantum OS Plug & Play Runner")
    parser.add_argument("--generate-all", action="store_true", help="Batch generate graphics for all remaining Master Calendar dates")
    parser.add_argument("--post-today", action="store_true", help="Publish today's scheduled post across all platforms")
    parser.add_argument("--dry-run", action="store_true", help="Simulate post publishing without hitting live APIs")
    parser.add_argument("--date", type=str, default=None, help="Target specific date (YYYY-MM-DD)")
    parser.add_argument("--sheet", type=str, default=None, help="Path to custom Master Calendar (.xlsx)")
    parser.add_argument("--ai-image", action="store_true", help="Enable free AI 3D hero generation tier")
    parser.add_argument("--status", action="store_true", help="Show system status and exit")
    args = parser.parse_args()

    env = check_environment()

    if args.status:
        print_dashboard(env)
        sys.exit(0)

    if args.generate_all:
        print_dashboard(env)
        run_batch_generation(sheet_path=args.sheet, ai_image=args.ai_image)
        sys.exit(0)

    if args.post_today or args.dry_run or args.date:
        print_dashboard(env)
        run_today_post(sheet_path=args.sheet, dry_run=args.dry_run, target_date=args.date)
        sys.exit(0)

    # Interactive Menu
    print_dashboard(env)
    print("\n  👉 SELECT ACTION:")
    print("  [1] Batch generate graphics for ALL remaining dates (2x Supersampled)")
    print("  [2] Test today's scheduled post in DRY-RUN mode (Simulate all platforms)")
    print("  [3] Publish today's scheduled post LIVE across all platforms")
    print("  [4] Open Live Interactive Dashboard (docs/index.html)")
    print("  [0] Exit")
    print("  " + "─" * 70)

    try:
        choice = input("  Enter option [1-4] (default 1): ").strip() or "1"
        if choice == "1":
            run_batch_generation(sheet_path=args.sheet, ai_image=args.ai_image)
        elif choice == "2":
            run_today_post(sheet_path=args.sheet, dry_run=True, target_date=args.date)
        elif choice == "3":
            run_today_post(sheet_path=args.sheet, dry_run=False, target_date=args.date)
        elif choice == "4":
            dash_file = ROOT / "docs" / "index.html"
            print(f"\n  Opening dashboard: {dash_file}")
            if sys.platform == "darwin":
                subprocess.run(["open", str(dash_file)])
            elif sys.platform.startswith("linux"):
                subprocess.run(["xdg-open", str(dash_file)])
            elif sys.platform.startswith("win"):
                os.startfile(str(dash_file))
        else:
            print("\n  Goodbye!")
    except KeyboardInterrupt:
        print("\n\n  Execution cancelled.")
        sys.exit(0)


if __name__ == "__main__":
    main()
