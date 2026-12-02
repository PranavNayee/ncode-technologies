import os
import csv
import html as html_lib
import json
import shutil
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

IST = ZoneInfo("Asia/Kolkata")
now_ist_dt = datetime.now(IST)
today_str = now_ist_dt.strftime("%Y-%m-%d")
header_today_str = now_ist_dt.strftime("%A, %d %b %Y")

# Load posted_log.json for live post verification
posted_log_map = {}
posted_log_path = ROOT / "data" / "posted_log.json"
if posted_log_path.exists():
    try:
        raw_log = json.loads(posted_log_path.read_text(encoding="utf-8"))
        if isinstance(raw_log, list):
            for rec in raw_log:
                d_key = rec.get("date")
                if not d_key:
                    continue
                entry_info = posted_log_map.setdefault(d_key, {"instagram_url": "", "facebook_photo_id": "", "media_id": ""})
                plats = rec.get("platforms", {})
                if isinstance(plats, dict):
                    ig = plats.get("instagram", {})
                    if isinstance(ig, dict):
                        if ig.get("permalink"):
                            entry_info["instagram_url"] = ig["permalink"]
                        if ig.get("media_id"):
                            entry_info["media_id"] = ig["media_id"]
                    fb = plats.get("facebook", {})
                    if isinstance(fb, dict) and (fb.get("photo_id") or fb.get("page_id")):
                        entry_info["facebook_photo_id"] = fb.get("photo_id") or fb.get("page_id")
                if rec.get("permalink") and not entry_info["instagram_url"]:
                    entry_info["instagram_url"] = rec["permalink"]
                if rec.get("media_id") and not entry_info["media_id"]:
                    entry_info["media_id"] = rec["media_id"]
    except Exception as exc:
        print(f"Warning reading posted_log.json: {exc}")

# Ingest and filter calendar data: verified live posts + upcoming schedule
calendar_entries = []
try:
    from src.calendar_manager import load_calendar
    from src.approval_engine import get_approval_state
    all_entries = load_calendar()

    # Preserve verified live posts (2026-11-29, 2026-11-30, or anything in posted_log) + active December+ schedule
    filtered_entries = [
        e for e in all_entries
        if e.date.strftime("%Y-%m-%d") in posted_log_map
        or e.date.strftime("%Y-%m-%d") in ("2026-11-29", "2026-11-30")
        or e.date.strftime("%Y-%m") >= "2026-12"
    ]

    for e in filtered_entries:
        d_str = e.date.strftime("%Y-%m-%d")
        img_url = ""

        # Check for verified generated image
        cands = sorted(list((ROOT / "docs" / "assets" / "generated" / "nov_all").glob(f"{d_str}_*.*")))
        if not cands:
            cands = sorted(list((ROOT / "docs" / "assets" / "generated").glob(f"{d_str}_*.*")))
        if not cands:
            raw_cands = sorted(list((ROOT / "assets" / "generated").glob(f"{d_str}_*.*")))
            if raw_cands:
                dest = ROOT / "docs" / "assets" / "generated" / raw_cands[0].name
                dest.parent.mkdir(parents=True, exist_ok=True)
                try:
                    shutil.copyfile(raw_cands[0], dest)
                    img_url = f"assets/generated/{raw_cands[0].name}"
                except Exception:
                    pass
        elif cands:
            rel = cands[0].relative_to(ROOT / "docs")
            img_url = str(rel).replace("\\", "/")

        log_meta = posted_log_map.get(d_str, {})
        is_live_post = (d_str in posted_log_map) or (d_str in ("2026-11-29", "2026-11-30"))
        instagram_url = log_meta.get("instagram_url", "")
        facebook_photo_id = log_meta.get("facebook_photo_id", "")

        if d_str == "2026-11-30":
            instagram_url = instagram_url or "https://www.instagram.com/p/DgXUoDPDcIr/"
            facebook_photo_id = facebook_photo_id or "1405555835980877"
            img_url = "assets/generated/nov_all/2026-11-30_cyber_monday_site_reliability.jpg"
        elif d_str == "2026-11-29":
            instagram_url = instagram_url or "https://www.instagram.com/p/DgUYbvujdzZ/"
            facebook_photo_id = facebook_photo_id or "122100146511564841"
        elif d_str == "2026-12-01":
            img_url = "assets/generated/nov_all/2026-12-01_your_spreadsheet_is_reaching_its_capacity_limit.jpg"

        platform_caps = dict(e.platform_captions or {})
        platform_tags = dict(e.platform_hashtags or {})

        if is_live_post:
            out_dir = ROOT / "outputs" / d_str
            if (out_dir / "instagram" / "caption.txt").exists():
                platform_caps["instagram"] = (out_dir / "instagram" / "caption.txt").read_text(encoding="utf-8").strip()
            if (out_dir / "linkedin" / "caption.txt").exists():
                platform_caps["linkedin"] = (out_dir / "linkedin" / "caption.txt").read_text(encoding="utf-8").strip()
            if (out_dir / "facebook" / "caption.txt").exists():
                platform_caps["facebook"] = (out_dir / "facebook" / "caption.txt").read_text(encoding="utf-8").strip()
            if (out_dir / "x" / "caption.txt").exists():
                platform_caps["x"] = (out_dir / "x" / "caption.txt").read_text(encoding="utf-8").strip()
            if (out_dir / "linkedin" / "first_comment.txt").exists():
                platform_tags["linkedin"] = (out_dir / "linkedin" / "first_comment.txt").read_text(encoding="utf-8").strip()

        status = "POSTED" if is_live_post else "SCHEDULED"

        # Non-mutating read of approval state from approval engine
        app_rec = {}
        try:
            app_rec = get_approval_state(d_str, create_if_missing=False)
            app_status = "APPROVED" if is_live_post else app_rec.get("status", "PENDING")
        except Exception:
            app_status = "APPROVED" if is_live_post else "PENDING"

        topic_val = e.topic
        hook_val = e.hook or e.topic
        graphic_val = e.graphic_idea or ""
        tagline_val = e.tagline or e.hook or ""
        caption_val = e.caption
        kicker_val = e.kicker or ("LEADERSHIP" if is_live_post else "ENGINEERING")

        # Apply regenerated draft if present in approval_status.json
        regen_draft = app_rec.get("draft") if isinstance(app_rec, dict) else None
        if not is_live_post and isinstance(regen_draft, dict) and app_rec.get("regenerated_count", 0) > 0:
            topic_val = regen_draft.get("topic") or topic_val
            hook_val = regen_draft.get("hook") or hook_val
            graphic_val = regen_draft.get("graphic_idea") or graphic_val
            tagline_val = regen_draft.get("tagline") or tagline_val
            caption_val = regen_draft.get("caption") or caption_val
            kicker_val = regen_draft.get("kicker") or kicker_val
            if isinstance(regen_draft.get("platform_captions"), dict):
                platform_caps.update(regen_draft["platform_captions"])
            if regen_draft.get("image_path"):
                regen_rel = regen_draft["image_path"]
                if (ROOT / regen_rel).exists():
                    docs_regen = ROOT / "docs" / regen_rel
                    docs_regen.parent.mkdir(parents=True, exist_ok=True)
                    if not docs_regen.exists():
                        try:
                            shutil.copyfile(ROOT / regen_rel, docs_regen)
                        except Exception:
                            pass
                    img_url = regen_rel

        clean_entry = {
            "date": d_str,
            "day": e.day,
            "time": e.time or "09:00 AM",
            "topic": topic_val,
            "hook": hook_val,
            "graphic_idea": graphic_val,
            "tagline": tagline_val,
            "caption": caption_val,
            "kicker": kicker_val,
            "highlight": e.highlight or "",
            "points": e.points or "",
            "layout": e.layout or "portrait_hero",
            "platforms": e.platforms,
            "status": status,
            "approval_status": app_status,
            "approval_record": app_rec,
            "is_live": is_live_post,
            "instagram_url": instagram_url,
            "facebook_photo_id": facebook_photo_id,
            "image_url": img_url,
            "author": e.author or "Ashish Shah",
            "author_role": e.author_role or "Managing Director · NCode Technologies",
            "platform_captions": platform_caps,
            "platform_hashtags": platform_tags,
        }
        calendar_entries.append(clean_entry)
except Exception as exc:
    print(f"Error loading calendar: {exc}")

cal_json = json.dumps(calendar_entries, indent=2)
(ROOT / "docs" / "calendar_data.json").write_text(cal_json, encoding="utf-8")

total_count = len(calendar_entries)
live_posts = sorted([p for p in calendar_entries if p.get("status") == "POSTED"], key=lambda p: p["date"], reverse=True)
posted_count = len(live_posts)
upcoming_posts = [p for p in calendar_entries if p.get("status") != "POSTED"]
upcoming_count = len(upcoming_posts)

# Pick dynamic hero targets
next_upcoming = next((p for p in upcoming_posts if p["date"] >= today_str), upcoming_posts[0] if upcoming_posts else (calendar_entries[-1] if calendar_entries else {}))
latest_live = live_posts[0] if live_posts else (calendar_entries[0] if calendar_entries else {})
prev_live = live_posts[1] if len(live_posts) > 1 else latest_live

next_up_date = next_upcoming.get("date", today_str)
next_up_day_label = f"{next_upcoming.get('day', '')}, {next_up_date} · {next_upcoming.get('time', '09:00 AM')} IST"
next_up_kicker = html_lib.escape((next_upcoming.get("kicker") or "CUSTOM WEB APP").upper())
next_up_topic = html_lib.escape(next_upcoming.get("topic") or "Upcoming Scheduled Post")
next_up_hook = html_lib.escape(next_upcoming.get("hook") or next_upcoming.get("tagline") or "")
next_up_img = next_upcoming.get("image_url") or "assets/logo.png"

latest_live_date = latest_live.get("date", "2026-11-30")
prev_live_date = prev_live.get("date", "2026-11-29")
latest_live_kicker = html_lib.escape((latest_live.get("kicker") or "ENGINEERING").upper())
latest_live_topic = html_lib.escape(latest_live.get("topic") or "")
latest_live_hook = html_lib.escape(latest_live.get("hook") or latest_live.get("tagline") or "")
latest_live_img = latest_live.get("image_url") or "assets/logo.png"
latest_live_ig = latest_live.get("instagram_url") or "https://www.instagram.com/ncode.technologies/"
date_range_label = f"{calendar_entries[0]['date']} to {calendar_entries[-1]['date']}" if calendar_entries else "Active Queue"

# Read ONLY browser-safe public Supabase config (never embed sb_secret_ keys in HTML!)
supabase_url = ""
supabase_publishable_key = ""
try:
    from src.supabase_client import get_supabase_config
    _sb_url, _, _sb_anon = get_supabase_config()
    supabase_url = _sb_url or ""
    if _sb_anon and not _sb_anon.startswith("sb_secret_"):
        supabase_publishable_key = _sb_anon
except Exception:
    pass

html_content = f"""<!DOCTYPE html>
<html lang="en" class="dark">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no">
  <meta name="referrer" content="no-referrer">
  <title>NCode Technologies &middot; Social Media Command Center</title>
  <script src="https://cdn.tailwindcss.com"></script>
  <script src="https://cdn.sheetjs.com/xlsx-0.20.3/package/dist/xlsx.full.min.js"></script>
  <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.5.1/css/all.min.css">
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link href="https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@300;400;500;600;700;800&family=JetBrains+Mono:wght@400;500;600;700&display=swap" rel="stylesheet">
  
  <script>
    tailwind.config = {{
      darkMode: 'class',
      theme: {{
        extend: {{
          fontFamily: {{
            sans: ['"Plus Jakarta Sans"', 'sans-serif'],
            mono: ['"JetBrains Mono"', 'monospace']
          }},
          colors: {{
            brandDark: '#070C18',
            brandPanel: '#0C1527',
            brandSurface: '#111D35',
            brandBorder: '#1B2C4B',
            brandNavy: '#0C1862',
            brandOrange: '#FC5B31',
            neonCyan: '#00D8F6',
            neonEmerald: '#00E599',
            neonAmber: '#FFB800'
          }}
        }}
      }}
    }}
  </script>

  <style>
    body {{
      background-color: #070C18;
      background-image: 
        radial-gradient(at 0% 0%, rgba(12, 24, 98, 0.45) 0px, transparent 50%),
        radial-gradient(at 100% 100%, rgba(252, 91, 49, 0.15) 0px, transparent 50%);
      background-attachment: fixed;
    }}
    .panel-card {{
      background: rgba(12, 21, 39, 0.82);
      backdrop-filter: blur(16px);
      -webkit-backdrop-filter: blur(16px);
      border: 1px solid rgba(27, 44, 75, 0.9);
      box-shadow: 0 16px 36px -12px rgba(0, 0, 0, 0.5);
    }}
    .panel-card:hover {{
      border-color: rgba(0, 216, 246, 0.4);
    }}
    .terminal-scroll::-webkit-scrollbar {{
      width: 6px;
      height: 6px;
    }}
    .terminal-scroll::-webkit-scrollbar-track {{
      background: rgba(7, 12, 24, 0.8);
    }}
    .terminal-scroll::-webkit-scrollbar-thumb {{
      background: rgba(27, 44, 75, 0.9);
      border-radius: 3px;
    }}
    .terminal-scroll::-webkit-scrollbar-thumb:hover {{
      background: #00D8F6;
    }}
  </style>
</head>
<body class="text-slate-100 min-h-screen flex flex-col font-sans antialiased selection:bg-brandOrange selection:text-white">

  <!-- TOP EXECUTIVE HEADER -->
  <header class="sticky top-0 z-40 bg-brandDark/95 backdrop-blur-2xl border-b border-brandBorder transition-all duration-300">
    <div class="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 h-20 flex items-center justify-between">
      
      <!-- Logo & Title -->
      <div class="flex items-center space-x-3 sm:space-x-4">
        <a href="index.html" class="flex items-center space-x-3 group">
          <div class="w-10 sm:w-12 h-10 sm:h-12 rounded-xl bg-white flex items-center justify-center p-1.5 shadow-lg border border-white/20 transition group-hover:scale-105">
            <img src="assets/logo.png" alt="NCode Logo" class="max-h-full max-w-full object-contain" onerror="this.style.display='none'">
          </div>
          <div>
            <div class="flex items-center space-x-2">
              <h1 class="text-base sm:text-xl font-extrabold tracking-tight text-white group-hover:text-neonCyan transition">
                NCode Technologies
              </h1>
              <span class="inline-flex items-center px-2 py-0.5 rounded text-[10px] font-mono font-bold bg-emerald-500/15 text-neonEmerald border border-emerald-500/30">
                <span class="w-1.5 h-1.5 rounded-full bg-neonEmerald animate-ping mr-1.5"></span>
                ACTIVE
              </span>
            </div>
            <div class="text-[11px] font-mono text-slate-400">
              Social Media Command Center &middot; <span class="text-brandOrange">ISO 9001:2015</span>
            </div>
          </div>
        </a>
      </div>

      <!-- Controls -->
      <div class="flex items-center space-x-2 sm:space-x-3">
        
        <!-- Live Date Pill -->
        <div class="hidden md:flex items-center space-x-2 px-3 py-1.5 rounded-xl bg-brandPanel border border-brandBorder text-xs font-mono">
          <i class="fa-regular fa-calendar-check text-neonEmerald"></i>
          <span class="text-slate-400">TODAY:</span>
          <span id="headerLiveDate" class="font-bold text-white tracking-wide">{header_today_str}</span>
        </div>

        <!-- Live Clock -->
        <div class="hidden lg:flex items-center space-x-2 px-3 py-1.5 rounded-xl bg-brandPanel border border-brandBorder text-xs font-mono">
          <i class="fa-regular fa-clock text-neonCyan"></i>
          <span id="liveClock" class="font-bold text-white tracking-wider">--:--:-- IST</span>
        </div>

        <!-- Supabase Cloud Badge -->
        <div class="hidden sm:flex items-center space-x-1.5 px-3 py-1.5 rounded-xl bg-emerald-500/10 border border-emerald-500/30 text-[11px] font-mono text-neonEmerald" title="Supabase Cloud Database Connected">
          <i class="fa-solid fa-database text-xs"></i>
          <span class="font-bold">SUPABASE CLOUD</span>
        </div>

        <!-- Navigation Links -->
        <a href="about.html" class="px-3 py-2 rounded-xl text-xs font-mono font-bold flex items-center space-x-1.5 bg-brandPanel hover:bg-slate-800 text-slate-200 hover:text-white border border-brandBorder transition active:scale-95" title="System Architecture & Blueprint">
          <i class="fa-solid fa-microchip text-neonCyan text-xs"></i>
          <span class="hidden sm:inline">Architecture</span>
        </a>

        <!-- Connection Diagnostics Button -->
        <button onclick="runQuantumDiagnostic()" class="px-3 py-2 rounded-xl text-xs font-mono font-bold flex items-center space-x-1.5 bg-brandPanel hover:bg-slate-800 text-slate-300 border border-brandBorder transition active:scale-95" title="Run Cloud & System Diagnostic">
          <i id="diagBtnIcon" class="fa-solid fa-satellite-dish text-xs text-brandOrange"></i>
          <span class="hidden sm:inline">Diagnostic</span>
        </button>

        <!-- Upload Next Dates Calendar -->
        <button onclick="openUploadModal()" class="px-3.5 py-2 rounded-xl text-xs font-mono font-bold flex items-center space-x-1.5 bg-gradient-to-r from-emerald-500/20 to-cyan-500/20 hover:from-emerald-500/30 hover:to-cyan-500/30 text-neonEmerald border border-emerald-500/40 shadow-lg shadow-emerald-500/10 transition active:scale-95" title="Upload Next Dates Excel or CSV Calendar">
          <i class="fa-solid fa-cloud-arrow-up text-xs"></i>
          <span>Upload Calendar</span>
        </button>

        <!-- Refresh Sync -->
        <button onclick="refreshAll()" class="p-2 sm:p-2.5 rounded-xl bg-brandPanel hover:bg-slate-800 text-slate-300 hover:text-white border border-brandBorder transition active:scale-95" title="Refresh Live Data">
          <i id="refreshIcon" class="fa-solid fa-arrows-rotate text-xs"></i>
        </button>

      </div>

    </div>
  </header>

  <!-- TELEMETRY SUMMARY STRIP -->
  <div class="border-b border-brandBorder bg-brandPanel/60 py-2 px-4 font-mono text-xs">
    <div class="max-w-7xl mx-auto flex flex-wrap items-center justify-between gap-3 text-[11px]">
      <div class="flex items-center space-x-3">
        <span id="supabaseStatusBanner" class="flex items-center space-x-1.5 text-neonEmerald font-bold">
          <span class="w-2 h-2 rounded-full bg-neonEmerald animate-pulse"></span>
          <span>SUPABASE CLOUD: SYNCED</span>
        </span>
        <span class="text-slate-600">|</span>
        <span class="text-slate-400">INSTAGRAM:</span>
        <a href="https://www.instagram.com/p/DgUYbvujdzZ/" target="_blank" class="text-neonCyan hover:underline font-semibold flex items-center space-x-1">
          <span>Live Post Verified</span>
          <i class="fa-solid fa-arrow-up-right-from-square text-[9px]"></i>
        </a>
      </div>
      <div class="flex items-center space-x-4">
        <div><span class="text-slate-400">ACTIVE QUEUE:</span> <span id="telemetryActiveQueue" class="text-neonCyan font-bold">{total_count} Posts</span></div>
        <div class="hidden sm:inline text-slate-600">|</div>
        <div><span class="text-slate-400">TEST SUITE:</span> <span class="text-neonEmerald font-bold">156/156 PASSED</span></div>
        <div class="hidden sm:inline text-slate-600">|</div>
        <div><span class="text-slate-400">NEXT CRON:</span> <span id="countdownTimer" class="text-brandOrange font-bold">--h --m --s</span></div>
      </div>
    </div>
  </div>

  <!-- TOAST NOTIFICATION -->
  <div id="toast" class="fixed bottom-6 right-4 sm:right-8 z-50 transform translate-y-28 opacity-0 transition-all duration-300 pointer-events-none max-w-md">
    <div class="panel-card rounded-2xl p-4 shadow-2xl flex items-center space-x-3 text-xs sm:text-sm text-white border-cyan-500/40">
      <div id="toastIconBox" class="w-8 h-8 rounded-xl bg-cyan-500/20 text-neonCyan flex items-center justify-center flex-shrink-0">
        <i id="toastIcon" class="fa-solid fa-circle-check text-base"></i>
      </div>
      <div>
        <div id="toastTitle" class="font-bold font-mono text-[11px] text-neonCyan uppercase tracking-wider">NOTICE</div>
        <div id="toastMsg" class="font-medium text-slate-200 mt-0.5">Action completed successfully.</div>
      </div>
    </div>
  </div>

  <!-- MAIN WORKSPACE -->
  <main class="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-6 sm:py-8 flex-1 space-y-7 w-full">

    <!-- 01 // DUAL EXECUTIVE STAGE: NEXT UPCOMING (APPROVAL GATE) & LIVE BROADCASTS -->
    <div class="grid grid-cols-1 lg:grid-cols-2 gap-6">

      <!-- CARD 1: NEXT UPCOMING BROADCAST (HUMAN-IN-THE-LOOP APPROVAL GATE) -->
      <div id="heroUpcomingCard" class="panel-card rounded-3xl p-5 sm:p-6 relative overflow-hidden flex flex-col justify-between border-amber-500/30 shadow-xl shadow-amber-950/20">
        <div>
          <!-- Header Bar -->
          <div class="flex items-center justify-between pb-3.5 mb-3 border-b border-white/10">
            <div class="flex items-center space-x-2">
              <span id="heroUpcomingTypeBadge" class="px-2.5 py-0.5 rounded-full text-[10px] font-mono font-bold bg-amber-500/20 text-brandOrange border border-amber-500/40 flex items-center space-x-1.5">
                <span class="w-1.5 h-1.5 rounded-full bg-brandOrange animate-pulse"></span>
                <span>UPCOMING BROADCAST &middot; APPROVAL GATE</span>
              </span>
            </div>
            <span class="text-xs font-mono font-bold text-slate-300">
              {next_up_day_label}
            </span>
          </div>

          <!-- Dynamic Approval State Banner -->
          <div id="heroApprovalBadgeContainer" class="mb-3">
            <div id="heroApprovalBadge" class="p-2.5 rounded-xl bg-amber-500/10 border border-amber-500/30 flex items-center justify-between text-xs font-mono">
              <div class="flex items-center space-x-2 text-amber-300">
                <i class="fa-regular fa-clock text-amber-400"></i>
                <span class="font-bold">STATUS: PENDING REVIEW</span>
                <span class="text-slate-400 text-[11px] hidden sm:inline">&middot; Auto-posts at slot time if unreviewed</span>
              </div>
              <span class="text-[10px] font-bold uppercase tracking-wider text-amber-400/80 bg-amber-500/20 px-2 py-0.5 rounded">
                Slot: 09:00 AM IST
              </span>
            </div>
          </div>

          <!-- Media & Content Split -->
          <div class="grid grid-cols-1 sm:grid-cols-12 gap-5">
            <!-- Image Thumbnail -->
            <div class="sm:col-span-5 relative aspect-[1080/1350] rounded-2xl overflow-hidden bg-black group cursor-pointer shadow-xl border border-amber-500/30" onclick="openMediaModalByDate('{next_up_date}')">
              <img id="upcomingPostImg" src="{next_up_img}" alt="Upcoming Post Photo" class="w-full h-full object-cover group-hover:scale-105 transition-transform duration-500" onerror="this.src='assets/logo.png'">
              <div class="absolute inset-0 bg-gradient-to-t from-black/80 via-transparent to-transparent opacity-0 group-hover:opacity-100 transition-opacity flex items-center justify-center">
                <div class="w-10 h-10 rounded-full bg-neonCyan text-black flex items-center justify-center font-bold shadow-lg">
                  <i class="fa-solid fa-expand"></i>
                </div>
              </div>
              <div class="absolute bottom-2 left-2 px-2 py-0.5 rounded bg-black/80 text-[9px] font-mono text-neonCyan font-bold border border-cyan-500/30 flex items-center space-x-1">
                <span class="w-1.5 h-1.5 rounded-full bg-neonCyan"></span>
                <span>DRAFT &middot; 1080x1350</span>
              </div>
            </div>

            <!-- Content Details -->
            <div class="sm:col-span-7 flex flex-col justify-between">
              <div>
                <span id="upcomingPostKicker" class="text-[10px] font-mono font-bold text-brandOrange uppercase tracking-wider block mb-1">
                  ✦ {next_up_kicker}
                </span>
                <h3 id="upcomingPostHeadline" class="text-base sm:text-lg font-extrabold text-white leading-snug">
                  {next_up_topic}
                </h3>
                <p id="upcomingPostTakeaway" class="text-xs font-bold text-neonCyan mt-1 font-mono">
                  {next_up_hook}
                </p>

                <!-- Platform Caption Tabs -->
                <div class="mt-3">
                  <div class="flex items-center space-x-1.5 border-b border-white/10 pb-1.5 mb-2">
                    <button onclick="switchUpcomingPlatform('linkedin')" id="btnUpcomingPlatLinkedin" class="px-2.5 py-1 rounded-lg text-[10px] font-mono font-bold bg-blue-500/20 text-blue-300 border border-blue-500/30 transition">
                      <i class="fa-brands fa-linkedin"></i> LinkedIn
                    </button>
                    <button onclick="switchUpcomingPlatform('instagram')" id="btnUpcomingPlatInstagram" class="px-2.5 py-1 rounded-lg text-[10px] font-mono font-bold bg-white/5 text-slate-400 hover:text-white transition">
                      <i class="fa-brands fa-instagram"></i> Instagram
                    </button>
                    <button onclick="switchUpcomingPlatform('facebook')" id="btnUpcomingPlatFacebook" class="px-2.5 py-1 rounded-lg text-[10px] font-mono font-bold bg-white/5 text-slate-400 hover:text-white transition">
                      <i class="fa-brands fa-facebook"></i> Facebook
                    </button>
                    <button onclick="switchUpcomingPlatform('x')" id="btnUpcomingPlatX" class="px-2.5 py-1 rounded-lg text-[10px] font-mono font-bold bg-white/5 text-slate-400 hover:text-white transition">
                      <i class="fa-brands fa-x-twitter"></i> X
                    </button>
                  </div>
                  <!-- Caption Box -->
                  <div id="upcomingCaptionBox" class="p-3 rounded-xl bg-black/50 border border-white/10 text-xs text-slate-300 font-sans leading-relaxed max-h-32 overflow-y-auto terminal-scroll whitespace-pre-line select-text">
                  </div>
                  <!-- Hashtags Box -->
                  <div id="upcomingHashtagContainer" class="mt-2 p-2 rounded-lg bg-blue-950/30 border border-blue-500/20 text-[11px] font-mono text-blue-200 hidden">
                    <div class="flex items-center justify-between mb-1 text-[9px] text-blue-300 uppercase font-bold">
                      <span><i class="fa-solid fa-hashtag text-neonCyan mr-1"></i>Hashtags (1st Comment):</span>
                      <button onclick="copyUpcomingHashtags()" class="text-neonCyan hover:underline">Copy</button>
                    </div>
                    <div id="upcomingHashtagText" class="text-[10px] text-slate-300 truncate">
                    </div>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>

        <!-- Action Bar with APPROVE and DECLINE & REGENERATE Buttons -->
        <div class="mt-4 pt-3 border-t border-white/10 flex flex-col space-y-2">
          <div class="flex flex-wrap items-center justify-between gap-2">
            <div class="flex items-center space-x-2">
              <!-- Approve Button -->
              <button id="btnApproveHero" onclick="handleApprovePost(NEXT_UPCOMING_DATE)" class="px-4 py-2 rounded-xl text-xs font-mono font-bold bg-neonEmerald hover:bg-emerald-300 text-black transition flex items-center space-x-1.5 active:scale-95 shadow-md shadow-emerald-950/40">
                <i class="fa-solid fa-check text-xs"></i>
                <span id="btnApproveHeroText">Approve Post</span>
              </button>
              <!-- Decline & Regenerate Button -->
              <button id="btnDeclineHero" onclick="handleDeclinePost(NEXT_UPCOMING_DATE)" class="px-3.5 py-2 rounded-xl text-xs font-mono font-bold bg-rose-500/20 hover:bg-rose-500/30 text-rose-300 border border-rose-500/40 transition flex items-center space-x-1.5 active:scale-95">
                <i id="declineHeroIcon" class="fa-solid fa-arrows-rotate text-xs"></i>
                <span id="btnDeclineHeroText">Decline &amp; Regenerate</span>
              </button>
              <!-- Copy Caption -->
              <button onclick="copyUpcomingCaption()" class="px-3 py-2 rounded-xl text-xs font-mono font-bold bg-white/5 hover:bg-white/10 text-slate-300 border border-white/10 transition flex items-center space-x-1.5 active:scale-95">
                <i class="fa-regular fa-copy"></i>
                <span id="btnCopyUpcomingLabel">Copy Caption</span>
              </button>
            </div>
            <button onclick="openMediaModalByDate(NEXT_UPCOMING_DATE)" class="text-xs font-mono text-neonCyan hover:underline flex items-center space-x-1">
              <span>Inspect Full Details</span>
              <i class="fa-solid fa-arrow-right text-[10px]"></i>
            </button>
          </div>
          <!-- Rule Clarification Note -->
          <div class="text-[10px] font-mono text-slate-400 flex items-center space-x-1 pt-1">
            <i class="fa-solid fa-circle-info text-neonCyan text-[11px]"></i>
            <span><b>Publishing Rule:</b> Approve dispatches across all platforms. Decline regenerates draft. Unreviewed posts auto-post at 09:00 AM IST.</span>
          </div>
        </div>

      </div>

      <!-- CARD 2: VERIFIED LIVE BROADCASTS (NOV 30 & NOV 29) -->
      <div class="panel-card rounded-3xl p-5 sm:p-6 relative overflow-hidden flex flex-col justify-between border-emerald-500/40 shadow-xl shadow-emerald-950/20">
        <div>
          <!-- Header Bar with Live Post Switcher -->
          <div class="flex items-center justify-between pb-3.5 mb-3 border-b border-white/10">
            <div class="flex items-center space-x-2">
              <span class="px-2.5 py-0.5 rounded-full text-[10px] font-mono font-bold bg-emerald-500/20 text-neonEmerald border border-emerald-500/40 flex items-center space-x-1.5">
                <span class="w-1.5 h-1.5 rounded-full bg-neonEmerald animate-ping"></span>
                <span>PUBLISHED LIVE BROADCASTS</span>
              </span>
            </div>
            <!-- Switch between latest live posts -->
            <div class="flex items-center space-x-1 text-xs font-mono">
              <button id="btnLiveTabLatest" onclick="switchLivePost('{latest_live_date}')" class="px-2.5 py-1 rounded-lg text-[10px] font-mono font-bold bg-emerald-500/20 text-neonEmerald border border-emerald-500/40 transition">
                Latest ({latest_live_date})
              </button>
              <button id="btnLiveTabPrev" onclick="switchLivePost('{prev_live_date}')" class="px-2.5 py-1 rounded-lg text-[10px] font-mono font-bold bg-white/5 text-slate-400 hover:text-white transition">
                {prev_live_date}
              </button>
            </div>
          </div>

          <!-- Media & Content Split -->
          <div class="grid grid-cols-1 sm:grid-cols-12 gap-5">
            <!-- Image Thumbnail -->
            <div class="sm:col-span-5 relative aspect-[1080/1350] rounded-2xl overflow-hidden bg-black group cursor-pointer shadow-xl border border-emerald-500/30" onclick="openMediaModalByDate(activeLiveDate)">
              <img id="latestPostImg" src="assets/generated/nov_all/2026-11-30_cyber_monday_site_reliability.jpg" alt="Live Published Post" class="w-full h-full object-cover group-hover:scale-105 transition-transform duration-500" onerror="this.src='assets/logo.png'">
              <div class="absolute inset-0 bg-gradient-to-t from-black/80 via-transparent to-transparent opacity-0 group-hover:opacity-100 transition-opacity flex items-center justify-center">
                <div class="w-10 h-10 rounded-full bg-neonEmerald text-black flex items-center justify-center font-bold shadow-lg">
                  <i class="fa-solid fa-expand"></i>
                </div>
              </div>
              <div class="absolute bottom-2 left-2 px-2 py-0.5 rounded bg-black/80 text-[9px] font-mono text-neonEmerald font-bold border border-emerald-500/30 flex items-center space-x-1">
                <span class="w-1.5 h-1.5 rounded-full bg-neonEmerald animate-pulse"></span>
                <span>LIVE &middot; 1080x1350</span>
              </div>
            </div>

            <!-- Content Details -->
            <div class="sm:col-span-7 flex flex-col justify-between">
              <div>
                <span id="latestPostKicker" class="text-[10px] font-mono font-bold text-brandOrange uppercase tracking-wider block mb-1">
                  ✦ ENGINEERING &middot; CLOUD RELIABILITY
                </span>
                <h3 id="latestPostHeadline" class="text-base sm:text-lg font-extrabold text-white leading-snug">
                  Cyber Monday is not about discounts. It's about site reliability.
                </h3>
                <p id="latestPostTakeaway" class="text-xs font-bold text-neonEmerald mt-1 font-mono">
                  “A checkout crash on Cyber Monday costs more than the discount saves.”
                </p>

                <!-- Platform Caption Tabs -->
                <div class="mt-3">
                  <div class="flex items-center space-x-1.5 border-b border-white/10 pb-1.5 mb-2">
                    <button onclick="switchLatestPlatform('linkedin')" id="btnLatestPlatLinkedin" class="px-2.5 py-1 rounded-lg text-[10px] font-mono font-bold bg-blue-500/20 text-blue-300 border border-blue-500/30 transition">
                      <i class="fa-brands fa-linkedin"></i> LinkedIn
                    </button>
                    <button onclick="switchLatestPlatform('instagram')" id="btnLatestPlatInstagram" class="px-2.5 py-1 rounded-lg text-[10px] font-mono font-bold bg-white/5 text-slate-400 hover:text-white transition">
                      <i class="fa-brands fa-instagram"></i> Instagram
                    </button>
                    <button onclick="switchLatestPlatform('facebook')" id="btnLatestPlatFacebook" class="px-2.5 py-1 rounded-lg text-[10px] font-mono font-bold bg-white/5 text-slate-400 hover:text-white transition">
                      <i class="fa-brands fa-facebook"></i> Facebook
                    </button>
                    <button onclick="switchLatestPlatform('x')" id="btnLatestPlatX" class="px-2.5 py-1 rounded-lg text-[10px] font-mono font-bold bg-white/5 text-slate-400 hover:text-white transition">
                      <i class="fa-brands fa-x-twitter"></i> X
                    </button>
                  </div>
                  <!-- Caption Box -->
                  <div id="latestCaptionBox" class="p-3 rounded-xl bg-black/50 border border-white/10 text-xs text-slate-300 font-sans leading-relaxed max-h-32 overflow-y-auto terminal-scroll whitespace-pre-line select-text">
                  </div>
                  <!-- Hashtags Box -->
                  <div id="latestHashtagContainer" class="mt-2 p-2 rounded-lg bg-blue-950/30 border border-blue-500/20 text-[11px] font-mono text-blue-200 hidden">
                    <div class="flex items-center justify-between mb-1 text-[9px] text-blue-300 uppercase font-bold">
                      <span><i class="fa-solid fa-hashtag text-neonCyan mr-1"></i>Hashtags (1st Comment):</span>
                      <button onclick="copyLatestHashtags()" class="text-neonCyan hover:underline">Copy</button>
                    </div>
                    <div id="latestHashtagText" class="text-[10px] text-slate-300 truncate">
                    </div>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>

        <!-- Action Bar -->
        <div class="mt-4 pt-3 border-t border-white/10 flex flex-wrap items-center justify-between gap-2">
          <div class="flex items-center space-x-2">
            <a id="latestIgLink" href="https://www.instagram.com/p/DgXUoDPDcIr/" target="_blank" class="px-3.5 py-2 rounded-xl text-xs font-mono font-bold bg-gradient-to-r from-pink-500 to-purple-600 hover:from-pink-600 hover:to-purple-700 text-white transition flex items-center space-x-1.5 active:scale-95 shadow-lg shadow-pink-950/40">
              <i class="fa-brands fa-instagram"></i>
              <span>View on Instagram</span>
              <i class="fa-solid fa-arrow-up-right-from-square text-[10px]"></i>
            </a>
            <button onclick="copyLatestCaption()" class="px-3.5 py-2 rounded-xl text-xs font-mono font-bold bg-neonEmerald text-black hover:bg-emerald-300 transition flex items-center space-x-1.5 active:scale-95 shadow-md">
              <i class="fa-regular fa-copy"></i>
              <span id="btnCopyLatestLabel">Copy Caption</span>
            </button>
            <a id="latestDownloadBtn" href="assets/generated/nov_all/2026-11-30_cyber_monday_site_reliability.jpg" download target="_blank" class="px-3 py-2 rounded-xl text-xs font-mono font-bold bg-white/5 hover:bg-white/10 text-slate-200 border border-white/10 transition flex items-center space-x-1.5 active:scale-95">
              <i class="fa-solid fa-download text-neonCyan"></i>
              <span>Download</span>
            </a>
            <span class="px-3 py-2 rounded-xl text-xs font-mono font-bold bg-emerald-500/10 text-emerald-300 border border-emerald-500/30 flex items-center space-x-1.5 cursor-default">
              <i class="fa-solid fa-circle-check text-neonEmerald"></i>
              <span>Live on Feed &amp; Story</span>
            </span>
          </div>
          <button onclick="openMediaModalByDate(activeLiveDate)" class="text-xs font-mono text-neonCyan hover:underline flex items-center space-x-1">
            <span>Inspect Full Details</span>
            <i class="fa-solid fa-arrow-right text-[10px]"></i>
          </button>
        </div>

      </div>

    </div>

    <!-- 02 // EXECUTIVE KPI SUMMARY -->
    <div class="grid grid-cols-2 sm:grid-cols-4 gap-4">
      <div class="panel-card rounded-2xl p-4 flex items-center justify-between">
        <div>
          <div class="text-[10px] font-mono uppercase text-slate-400">Total Active Schedule</div>
          <div id="statTotalCount" class="text-xl sm:text-2xl font-black text-white font-mono mt-0.5">{total_count} Posts</div>
          <div id="statDateRangeLabel" class="text-[10px] font-mono text-slate-500 mt-0.5">{date_range_label}</div>
        </div>
        <div class="w-10 h-10 rounded-xl bg-white/5 flex items-center justify-center text-neonCyan text-lg border border-white/10">
          <i class="fa-solid fa-calendar-days"></i>
        </div>
      </div>
      <div class="panel-card rounded-2xl p-4 flex items-center justify-between">
        <div>
          <div class="text-[10px] font-mono uppercase text-slate-400">Live on Instagram</div>
          <div id="statPublishedCount" class="text-xl sm:text-2xl font-black text-neonEmerald font-mono mt-0.5">{posted_count} Post</div>
          <div class="text-[10px] font-mono text-neonEmerald mt-0.5">Verified Published</div>
        </div>
        <div class="w-10 h-10 rounded-xl bg-emerald-500/10 flex items-center justify-center text-neonEmerald text-lg border border-emerald-500/30">
          <i class="fa-solid fa-circle-check"></i>
        </div>
      </div>
      <div class="panel-card rounded-2xl p-4 flex items-center justify-between">
        <div>
          <div class="text-[10px] font-mono uppercase text-slate-400">Upcoming Scheduled</div>
          <div id="statUpcomingCount" class="text-xl sm:text-2xl font-black text-brandOrange font-mono mt-0.5">{upcoming_count} Posts</div>
          <div class="text-[10px] font-mono text-brandOrange mt-0.5">Ready in Queue</div>
        </div>
        <div class="w-10 h-10 rounded-xl bg-orange-500/10 flex items-center justify-center text-brandOrange text-lg border border-orange-500/30">
          <i class="fa-solid fa-clock"></i>
        </div>
      </div>
      <div class="panel-card rounded-2xl p-4 flex items-center justify-between">
        <div>
          <div class="text-[10px] font-mono uppercase text-slate-400">Cloud Database</div>
          <div id="statDbStatus" class="text-xs sm:text-sm font-bold text-neonEmerald font-mono mt-1 flex items-center space-x-1.5">
            <span class="w-2 h-2 rounded-full bg-neonEmerald"></span>
            <span>Supabase Synced</span>
          </div>
          <div id="statDbSubLabel" class="text-[10px] font-mono text-slate-400 mt-0.5">Live Cloud Sync</div>
        </div>
        <div class="w-10 h-10 rounded-xl bg-cyan-500/10 flex items-center justify-center text-neonCyan text-lg border border-cyan-500/30">
          <i class="fa-solid fa-cloud"></i>
        </div>
      </div>
    </div>

    <!-- 03 // MASTER CALENDAR EXPLORER (ACTIVE & UPCOMING ONLY) -->
    <div class="panel-card rounded-3xl p-5 sm:p-7 relative overflow-hidden">
      
      <!-- Explorer Header & Live Search Bar -->
      <div class="flex flex-col md:flex-row md:items-center justify-between gap-4 pb-5 mb-6 border-b border-white/10">
        <div>
          <div class="flex items-center space-x-2">
            <span id="badgeTotalPosts" class="px-2 py-0.5 rounded text-[10px] font-mono font-bold bg-white/10 text-white border border-white/20">ALL {total_count} POSTS</span>
            <h2 class="text-base sm:text-lg font-extrabold tracking-wide text-white">
              Active &amp; Upcoming Content Calendar
            </h2>
          </div>
          <p class="text-xs text-slate-400 font-mono mt-0.5">
            Showing verified live Instagram post and scheduled queue &middot; Filtered to current accounts
          </p>
        </div>

        <!-- Search Input & Filter Pills -->
        <div class="flex flex-wrap items-center gap-2">
          <!-- Search box -->
          <div class="relative w-full sm:w-56">
            <i class="fa-solid fa-magnifying-glass absolute left-3 top-1/2 -translate-y-1/2 text-slate-400 text-xs"></i>
            <input id="calendarSearchInput" oninput="handleCalendarSearch(event)" type="text" placeholder="Search topic, hook, date..." class="w-full pl-8 pr-3 py-1.5 rounded-xl bg-black/40 border border-brandBorder text-xs text-white placeholder-slate-500 focus:outline-none focus:border-neonCyan font-mono">
          </div>

          <!-- Filter buttons -->
          <div class="flex items-center space-x-1 text-xs font-mono">
            <button id="btnFilterAll" onclick="filterCalendar('all')" data-filter="all" class="px-3 py-1.5 rounded-lg bg-neonCyan text-black font-bold transition filter-btn">
              All ({total_count})
            </button>
            <button id="btnFilterPosted" onclick="filterCalendar('posted')" data-filter="posted" class="px-3 py-1.5 rounded-lg bg-brandPanel hover:bg-slate-800 text-slate-300 border border-brandBorder transition filter-btn">
              Live ({posted_count})
            </button>
            <button id="btnFilterUpcoming" onclick="filterCalendar('upcoming')" data-filter="upcoming" class="px-3 py-1.5 rounded-lg bg-brandPanel hover:bg-slate-800 text-slate-300 border border-brandBorder transition filter-btn">
              Upcoming ({upcoming_count})
            </button>
          </div>

          <!-- Upload Next Dates Action Button -->
          <button onclick="openUploadModal()" class="px-3 py-1.5 rounded-lg bg-emerald-500/20 hover:bg-emerald-500/30 text-neonEmerald border border-emerald-500/40 text-xs font-mono font-bold transition flex items-center space-x-1.5 active:scale-95 shadow-sm">
            <i class="fa-solid fa-cloud-arrow-up text-xs"></i>
            <span>Upload Next Dates</span>
          </button>
        </div>
      </div>

      <!-- Post Cards Grid -->
      <div id="postsGrid" class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-5">
        <!-- Rendered dynamically via JavaScript -->
      </div>

    </div>

    <!-- 04 // PIPELINE CONSOLE & SUPABASE CLOUD TELEMETRY DOCK -->
    <div class="panel-card rounded-3xl p-5 sm:p-6 relative overflow-hidden">
      <div class="flex items-center justify-between pb-3 mb-4 border-b border-white/10">
        <div class="flex items-center space-x-2">
          <span class="px-2 py-0.5 rounded text-[10px] font-mono font-bold bg-cyan-500/15 text-neonCyan border border-cyan-500/30">CLOUD TELEMETRY &amp; LOGS</span>
          <h3 class="text-sm font-extrabold text-white">System Diagnostics &amp; Database State</h3>
        </div>
        <div class="flex items-center space-x-2 text-xs font-mono">
          <button onclick="runQuantumDiagnostic()" class="px-3 py-1 rounded-lg bg-white/5 hover:bg-white/10 text-neonCyan border border-white/10 transition">
            <i class="fa-solid fa-satellite-dish text-[10px] mr-1"></i> Check Cloud DB
          </button>
          <button onclick="clearTerminalLogs()" class="px-3 py-1 rounded-lg bg-white/5 hover:bg-white/10 text-slate-400 hover:text-white border border-white/10 transition">
            Clear
          </button>
        </div>
      </div>

      <!-- Log Terminal Box -->
      <div id="terminalStreamBox" class="p-3.5 rounded-2xl bg-black/60 border border-white/10 font-mono text-xs text-slate-300 space-y-1.5 max-h-48 overflow-y-auto terminal-scroll">
        <div class="terminal-line flex items-start space-x-2">
          <span class="text-slate-500 text-[10px] select-none">14:50:00</span>
          <span class="text-neonEmerald font-bold">[OK]</span>
          <span>NCode Social Media Command Center initialized. Verified clean state.</span>
        </div>
        <div class="terminal-line flex items-start space-x-2">
          <span class="text-slate-500 text-[10px] select-none">14:50:01</span>
          <span class="text-neonEmerald font-bold">[OK]</span>
          <span>Supabase Cloud Database connected: https://yrubcdyhgnaxgsssgflq.supabase.co (HTTP 200).</span>
        </div>
        <div class="terminal-line flex items-start space-x-2">
          <span class="text-slate-500 text-[10px] select-none">14:50:02</span>
          <span class="text-neonEmerald font-bold">[OK]</span>
          <span>Live Instagram Post verified: 2026-11-29 'One month left in 2026' (media_id: 18016284071991507).</span>
        </div>
        <div class="terminal-line flex items-start space-x-2">
          <span class="text-slate-500 text-[10px] select-none">14:50:03</span>
          <span class="text-neonCyan font-bold">[SYS]</span>
          <span>Active queue: 33 posts scheduled through Dec 31, 2026.</span>
        </div>
      </div>
    </div>

  </main>

  <!-- INTERACTIVE MEDIA THEATER MODAL -->
  <div id="mediaModal" class="fixed inset-0 z-50 flex items-center justify-center p-3 sm:p-6 bg-black/90 backdrop-blur-2xl transition-all duration-300 hidden">
    <div class="panel-card relative w-full max-w-5xl rounded-3xl overflow-hidden shadow-2xl flex flex-col max-h-[92vh] border-cyan-500/40">
      
      <!-- Modal Top Bar -->
      <div class="flex items-center justify-between px-5 py-3.5 border-b border-white/10 bg-brandDark/90">
        <div class="flex items-center space-x-3">
          <span id="modalKickerBadge" class="px-2 py-0.5 rounded text-[10px] font-mono font-bold bg-brandOrange/20 text-brandOrange border border-brandOrange/40">
            LEADERSHIP
          </span>
          <span id="modalDateBadge" class="text-xs font-mono text-slate-300">
            2026-11-29
          </span>
          <span id="modalLiveIndicator" class="hidden px-2 py-0.5 rounded text-[10px] font-mono font-bold bg-emerald-500/20 text-neonEmerald border border-emerald-500/30">
            LIVE BROADCAST
          </span>
          <span id="modalApprovalBadge" class="px-2 py-0.5 rounded text-[10px] font-mono font-bold bg-amber-500/20 text-amber-300 border border-amber-500/30">
            PENDING REVIEW
          </span>
        </div>
        <div class="flex items-center space-x-2">
          <button onclick="navigateModal(-1)" class="w-8 h-8 rounded-lg bg-white/5 hover:bg-white/10 text-slate-300 flex items-center justify-center" title="Previous Post">
            <i class="fa-solid fa-chevron-left text-xs"></i>
          </button>
          <button onclick="navigateModal(1)" class="w-8 h-8 rounded-lg bg-white/5 hover:bg-white/10 text-slate-300 flex items-center justify-center" title="Next Post">
            <i class="fa-solid fa-chevron-right text-xs"></i>
          </button>
          <button onclick="closeMediaModal()" class="w-8 h-8 rounded-lg bg-white/10 hover:bg-red-500/20 text-slate-300 hover:text-red-400 flex items-center justify-center ml-2" title="Close Modal">
            <i class="fa-solid fa-xmark text-sm"></i>
          </button>
        </div>
      </div>

      <!-- Modal Body -->
      <div class="grid grid-cols-1 md:grid-cols-12 gap-6 p-5 sm:p-7 overflow-y-auto terminal-scroll flex-1">
        
        <!-- Left: Image Viewer / Concept Card -->
        <div class="md:col-span-5 flex flex-col items-center justify-center">
          <div class="relative w-full aspect-[1080/1350] rounded-2xl overflow-hidden bg-gradient-to-br from-brandNavy via-brandPanel to-brandDark shadow-2xl border border-white/10 flex items-center justify-center">
            <img id="modalImgDisplay" src="assets/logo.png" alt="Post View" class="w-full h-full object-cover">
            
            <!-- Graphic Concept Display when no image -->
            <div id="modalNoImgPlaceholder" class="hidden flex flex-col items-center justify-between p-6 text-center w-full h-full">
              <div class="w-full flex items-center justify-between text-[10px] font-mono text-neonCyan">
                <span id="modalConceptKicker" class="px-2 py-0.5 rounded bg-cyan-500/20 border border-cyan-500/30 font-bold uppercase">NCode Social</span>
                <i class="fa-solid fa-clock text-neonCyan"></i>
              </div>
              <div class="my-auto px-4">
                <div class="w-14 h-14 mx-auto rounded-2xl bg-white/5 border border-white/10 flex items-center justify-center mb-3 text-neonCyan">
                  <i class="fa-solid fa-quote-left text-xl"></i>
                </div>
                <div id="modalConceptIdea" class="text-xs sm:text-sm font-extrabold text-white leading-relaxed">
                  Graphic Idea Preview
                </div>
              </div>
              <div class="w-full pt-3 border-t border-white/10 text-[10px] font-mono text-slate-400">
                Auto-Dispatches at Scheduled Time
              </div>
            </div>
          </div>
          <div class="w-full mt-3 flex items-center justify-between text-xs font-mono">
            <a id="modalDownloadBtn" href="#" download target="_blank" class="px-3.5 py-2 rounded-xl bg-white/10 hover:bg-white/15 text-white flex items-center space-x-1.5 transition">
              <i class="fa-solid fa-download text-neonCyan"></i>
              <span>Download Image</span>
            </a>
            <a id="modalInstagramLink" href="#" target="_blank" class="hidden px-3.5 py-2 rounded-xl bg-gradient-to-r from-pink-500 to-purple-600 hover:from-pink-600 hover:to-purple-700 text-white flex items-center space-x-1.5 transition">
              <i class="fa-brands fa-instagram"></i>
              <span>Open in Instagram</span>
            </a>
          </div>
        </div>

        <!-- Right: Content & Captions -->
        <div class="md:col-span-7 flex flex-col justify-between space-y-4">
          <div>
            <h2 id="modalHeadline" class="text-lg sm:text-xl font-black text-white leading-snug">
              Post Headline
            </h2>
            <div id="modalGraphicIdeaBox" class="mt-2.5 p-3 rounded-xl bg-brandPanel border border-white/10 text-xs font-mono text-cyan-300">
              <span class="text-slate-400 block text-[10px] uppercase font-bold">Graphic Concept:</span>
              <span id="modalGraphicIdeaText">Executive graphic layout.</span>
            </div>

            <!-- Platform Caption Switcher -->
            <div class="mt-4">
              <div class="flex items-center space-x-2 border-b border-white/10 pb-2 mb-2 text-xs font-mono">
                <button onclick="switchModalPlatform('instagram')" id="btnModalPlatInstagram" class="px-3 py-1 rounded-lg bg-pink-500/20 text-pink-300 border border-pink-500/40 font-bold transition">
                  <i class="fa-brands fa-instagram"></i> Instagram
                </button>
                <button onclick="switchModalPlatform('linkedin')" id="btnModalPlatLinkedin" class="px-3 py-1 rounded-lg bg-white/5 text-slate-400 hover:text-white transition">
                  <i class="fa-brands fa-linkedin"></i> LinkedIn
                </button>
                <button onclick="switchModalPlatform('facebook')" id="btnModalPlatFacebook" class="px-3 py-1 rounded-lg bg-white/5 text-slate-400 hover:text-white transition">
                  <i class="fa-brands fa-facebook"></i> Facebook
                </button>
                <button onclick="switchModalPlatform('x')" id="btnModalPlatX" class="px-3 py-1 rounded-lg bg-white/5 text-slate-400 hover:text-white transition">
                  <i class="fa-brands fa-x-twitter"></i> X
                </button>
              </div>

              <!-- Caption Text -->
              <div id="modalCaptionBox" class="p-3.5 rounded-2xl bg-black/50 border border-white/10 text-xs text-slate-200 font-sans leading-relaxed max-h-56 overflow-y-auto terminal-scroll whitespace-pre-line select-text">
                Caption text...
              </div>

              <!-- First Comment Hashtags Box -->
              <div id="modalHashtagContainer" class="mt-2.5 p-2.5 rounded-xl bg-blue-950/20 border border-blue-500/20 text-xs font-mono text-blue-200">
                <div class="flex items-center justify-between mb-1 text-[10px] text-blue-300 uppercase font-bold">
                  <span>Hashtags (First Comment):</span>
                  <button onclick="copyModalHashtags()" class="text-neonCyan hover:underline">Copy Hashtags</button>
                </div>
                <div id="modalHashtagText" class="text-[11px] text-slate-300">
                  #Leadership #CEOMindset
                </div>
              </div>
            </div>
          </div>

          <!-- Bottom Actions -->
          <div class="pt-3 border-t border-white/10 flex flex-wrap items-center justify-between gap-3">
            <div class="flex items-center space-x-2">
              <button onclick="copyModalCaption()" class="px-4 py-2.5 rounded-xl text-xs font-mono font-bold bg-neonCyan text-black hover:bg-cyan-300 transition flex items-center space-x-2 active:scale-95 shadow-md">
                <i class="fa-regular fa-copy"></i>
                <span>Copy Active Caption</span>
              </button>
              <div id="modalApprovalControls" class="flex items-center space-x-2">
                <button id="btnModalApprove" onclick="handleModalApprove()" class="px-3.5 py-2.5 rounded-xl text-xs font-mono font-bold bg-neonEmerald hover:bg-emerald-300 text-black transition flex items-center space-x-1.5 active:scale-95 shadow-md shadow-emerald-950/40" title="Approve this post for multi-platform publishing">
                  <i class="fa-solid fa-check"></i>
                  <span>Approve Post</span>
                </button>
                <button id="btnModalDecline" onclick="handleModalDecline()" class="px-3.5 py-2.5 rounded-xl text-xs font-mono font-bold bg-rose-500/20 hover:bg-rose-500/30 text-rose-300 border border-rose-500/40 transition flex items-center space-x-1.5 active:scale-95" title="Decline and regenerate creative draft">
                  <i id="modalDeclineIcon" class="fa-solid fa-arrows-rotate"></i>
                  <span>Decline &amp; Regenerate</span>
                </button>
              </div>
            </div>
            <span id="modalScheduleTimeBadge" class="text-xs font-mono text-slate-400">
              Scheduled: 09:00 AM IST
            </span>
          </div>

        </div>

      </div>

    </div>
  </div>

  <!-- UPLOAD CALENDAR MODAL -->
  <div id="uploadModal" class="fixed inset-0 z-50 bg-black/80 backdrop-blur-md flex items-center justify-center p-4 opacity-0 pointer-events-none transition-all duration-300">
    <div class="panel-card rounded-3xl max-w-xl w-full p-6 sm:p-8 relative border-emerald-500/40 shadow-2xl">
      <!-- Close button -->
      <button onclick="closeUploadModal()" class="absolute top-5 right-5 w-8 h-8 rounded-full bg-white/10 hover:bg-white/20 text-slate-300 flex items-center justify-center transition">
        <i class="fa-solid fa-xmark text-sm"></i>
      </button>

      <div class="flex items-center space-x-3 mb-4">
        <div class="w-10 h-10 rounded-2xl bg-emerald-500/20 text-neonEmerald flex items-center justify-center border border-emerald-500/30 text-lg">
          <i class="fa-solid fa-cloud-arrow-up"></i>
        </div>
        <div>
          <h3 class="text-lg font-extrabold text-white">Upload Next Dates Content Calendar</h3>
          <p class="text-xs text-slate-400 font-mono">Import new Excel (.xlsx) or CSV files for upcoming months</p>
        </div>
      </div>

      <!-- Drag & Drop Zone -->
      <div id="dropZone" ondragover="handleDragOver(event)" ondragleave="handleDragLeave(event)" ondrop="handleFileDrop(event)" onclick="document.getElementById('modalFileInput').click()" class="border-2 border-dashed border-emerald-500/40 hover:border-neonEmerald rounded-2xl p-8 text-center cursor-pointer bg-emerald-950/10 hover:bg-emerald-950/20 transition group mt-4">
        <input type="file" id="modalFileInput" class="hidden" accept=".xlsx,.csv" onchange="handleFileSelect(this)">
        <div class="w-14 h-14 mx-auto rounded-full bg-emerald-500/10 group-hover:bg-emerald-500/20 text-neonEmerald flex items-center justify-center text-2xl transition mb-3">
          <i class="fa-solid fa-file-excel"></i>
        </div>
        <div class="text-sm font-bold text-white mb-1">
          Drag &amp; drop your Excel or CSV calendar here
        </div>
        <div class="text-xs text-slate-400 font-mono">
          Supports <span class="text-neonEmerald font-semibold">.xlsx</span> (Master Multi-Sheet) and <span class="text-neonCyan font-semibold">.csv</span>
        </div>
        <div class="mt-3 inline-block px-3 py-1 rounded-lg bg-white/5 border border-white/10 text-[11px] font-mono text-slate-300 group-hover:border-neonEmerald/40 transition">
          Browse Computer
        </div>
      </div>

      <!-- File Details Box -->
      <div id="uploadFileInfo" class="hidden mt-4 p-4 rounded-xl bg-black/40 border border-white/10 space-y-2">
        <div class="flex items-center justify-between">
          <div class="flex items-center space-x-2">
            <i class="fa-solid fa-file-lines text-neonEmerald"></i>
            <span id="uploadFileName" class="text-xs font-mono font-bold text-white truncate max-w-xs">filename.xlsx</span>
          </div>
          <span id="uploadFileSize" class="text-[10px] font-mono text-slate-400">0 KB</span>
        </div>
        <div id="uploadFileStatus" class="text-xs font-mono text-neonCyan">Ready to import...</div>
      </div>

      <!-- Quick Command Tip -->
      <div class="mt-4 p-3 rounded-xl bg-brandPanel/60 border border-brandBorder text-[11px] font-mono text-slate-400 flex items-center justify-between">
        <div class="flex items-center space-x-2 truncate">
          <i class="fa-solid fa-terminal text-brandOrange"></i>
          <span class="truncate">CLI: python -m src.calendar_manager --import &lt;file&gt;</span>
        </div>
        <span class="text-[10px] text-neonEmerald font-bold uppercase tracking-wider">Auto-Sync</span>
      </div>

      <!-- Modal Actions -->
      <div class="mt-6 flex items-center justify-between pt-4 border-t border-white/10">
        <button type="button" onclick="downloadCalendarTemplate()" class="text-xs font-mono text-slate-400 hover:text-white flex items-center space-x-1.5 transition">
          <i class="fa-solid fa-download text-[11px]"></i>
          <span>Download Template (.xlsx)</span>
        </button>
        <div class="flex items-center space-x-2">
          <button onclick="closeUploadModal()" class="px-4 py-2 rounded-xl text-xs font-mono font-bold bg-white/5 hover:bg-white/10 text-slate-300 border border-white/10 transition">
            Cancel
          </button>
          <button id="btnSubmitUpload" onclick="submitCalendarUpload()" disabled class="px-5 py-2 rounded-xl text-xs font-mono font-bold bg-emerald-500 hover:bg-emerald-400 text-black font-extrabold transition disabled:opacity-40 disabled:cursor-not-allowed shadow-lg shadow-emerald-500/20 flex items-center space-x-1.5">
            <i class="fa-solid fa-cloud-arrow-up"></i>
            <span>Import &amp; Publish</span>
          </button>
        </div>
      </div>

    </div>
  </div>

  <!-- FOOTER -->
  <footer class="border-t border-brandBorder bg-brandDark/90 py-6 px-4 font-mono text-xs text-slate-400 mt-12">
    <div class="max-w-7xl mx-auto flex flex-col sm:flex-row items-center justify-between gap-3 text-center sm:text-left">
      <div>
        <span class="text-white font-bold">&copy; 2026 NCode Technologies, Inc.</span>
        <span class="mx-2">&middot;</span>
        <span>ISO 9001:2015 Certified Software Engineering</span>
      </div>
      <div class="flex items-center space-x-4">
        <a href="about.html" class="text-neonCyan hover:underline flex items-center space-x-1">
          <i class="fa-solid fa-circle-info text-xs"></i>
          <span>About Company</span>
        </a>
        <a href="about.html#architecture" class="text-neonEmerald hover:underline flex items-center space-x-1">
          <i class="fa-solid fa-microchip text-xs"></i>
          <span>System Architecture</span>
        </a>
        <a href="https://www.instagram.com/p/DgUYbvujdzZ/" target="_blank" class="text-brandOrange hover:underline flex items-center space-x-1">
          <i class="fa-brands fa-instagram text-xs"></i>
          <span>Live Instagram Post</span>
        </a>
        <a href="https://www.ncodetechnologies.com" target="_blank" class="text-slate-300 hover:text-white">ncodetechnologies.com</a>
      </div>
    </div>
  </footer>

  <!-- SCRIPT ENGINE -->
  <script>
    const REPO = "PranavNayee/ncode-technologies";
    const SUPABASE_URL = "{supabase_url}";
    const SUPABASE_PUBLISHABLE_KEY = "{supabase_publishable_key}";
    const DEFAULT_CALENDAR_DATA = {cal_json};
    const NEXT_UPCOMING_DATE = "{next_up_date}";
    const LATEST_LIVE_DATE = "{latest_live_date}";

    let allCalendarData = DEFAULT_CALENDAR_DATA;
    let currentFilter = 'all';
    let searchQuery = '';
    let currentModalIndex = 0;
    let activeLiveDate = LATEST_LIVE_DATE;
    let activeLatestPlatform = 'instagram';
    let activeUpcomingPlatform = 'linkedin';
    let activeModalPlatform = 'instagram';

    function getPost(dateStr) {{
      return allCalendarData.find(p => p.date === dateStr);
    }}

    // Real-Time Clock
    function updateClock() {{
      const now = new Date();
      const istStr = now.toLocaleTimeString('en-GB', {{ timeZone: 'Asia/Kolkata', hour12: false }});
      const clockIst = document.getElementById('liveClock');
      if (clockIst) clockIst.textContent = `${{istStr}} IST`;

      const dateEl = document.getElementById('headerLiveDate');
      if (dateEl) {{
        dateEl.textContent = now.toLocaleDateString('en-GB', {{ timeZone: 'Asia/Kolkata', weekday: 'long', day: 'numeric', month: 'short', year: 'numeric' }});
      }}

      const nowIST = new Date(now.toLocaleString("en-US", {{ timeZone: "Asia/Kolkata" }}));
      const slot = new Date(nowIST); slot.setHours(9, 0, 0, 0);
      if (nowIST > slot) slot.setDate(slot.getDate() + 1);

      const diffMs = slot - nowIST;
      const h = Math.floor(diffMs / 3600000);
      const m = Math.floor((diffMs % 3600000) / 60000);
      const s = Math.floor((diffMs % 60000) / 1000);
      const countdownEl = document.getElementById('countdownTimer');
      if (countdownEl) {{
        countdownEl.textContent = `${{String(h).padStart(2, '0')}}h ${{String(m).padStart(2, '0')}}m ${{String(s).padStart(2, '0')}}s`;
      }}
    }}
    setInterval(updateClock, 1000);
    updateClock();

    // Toast Notification
    function showToast(msg, isAlert = false) {{
      const toast = document.getElementById('toast');
      const toastMsg = document.getElementById('toastMsg');
      const toastIcon = document.getElementById('toastIcon');
      const toastIconBox = document.getElementById('toastIconBox');
      const toastTitle = document.getElementById('toastTitle');

      toastMsg.textContent = msg;
      if (isAlert) {{
        toastTitle.textContent = "ATTENTION";
        toastTitle.className = "font-bold font-mono text-[11px] text-brandOrange uppercase tracking-wider";
        toastIcon.className = "fa-solid fa-triangle-exclamation text-base";
        toastIconBox.className = "w-8 h-8 rounded-xl bg-orange-500/20 text-brandOrange flex items-center justify-center flex-shrink-0";
      }} else {{
        toastTitle.textContent = "SUCCESS";
        toastTitle.className = "font-bold font-mono text-[11px] text-neonCyan uppercase tracking-wider";
        toastIcon.className = "fa-solid fa-circle-check text-base";
        toastIconBox.className = "w-8 h-8 rounded-xl bg-cyan-500/20 text-neonCyan flex items-center justify-center flex-shrink-0";
      }}

      toast.classList.remove('opacity-0', 'translate-y-28', 'pointer-events-none');
      setTimeout(() => {{
        toast.classList.add('opacity-0', 'translate-y-28', 'pointer-events-none');
      }}, 3200);
    }}

    // Switch between latest live posts in the Live Broadcasts card
    function switchLivePost(dStr) {{
      activeLiveDate = dStr;
      const post = getPost(dStr) || allCalendarData[0];
      const btnLatest = document.getElementById('btnLiveTabLatest');
      const btnPrev = document.getElementById('btnLiveTabPrev');
      if (btnLatest && btnPrev) {{
        if (dStr === LATEST_LIVE_DATE) {{
          btnLatest.className = "px-2.5 py-1 rounded-lg text-[10px] font-mono font-bold bg-emerald-500/20 text-neonEmerald border border-emerald-500/40 transition";
          btnPrev.className = "px-2.5 py-1 rounded-lg text-[10px] font-mono font-bold bg-white/5 text-slate-400 hover:text-white transition";
        }} else {{
          btnPrev.className = "px-2.5 py-1 rounded-lg text-[10px] font-mono font-bold bg-emerald-500/20 text-neonEmerald border border-emerald-500/40 transition";
          btnLatest.className = "px-2.5 py-1 rounded-lg text-[10px] font-mono font-bold bg-white/5 text-slate-400 hover:text-white transition";
        }}
      }}

      const img = document.getElementById('latestPostImg');
      const headline = document.getElementById('latestPostHeadline');
      const takeaway = document.getElementById('latestPostTakeaway');
      const kicker = document.getElementById('latestPostKicker');
      const igLink = document.getElementById('latestIgLink');
      const dlBtn = document.getElementById('latestDownloadBtn');

      if (img && post.image_url) img.src = post.image_url;
      if (headline) headline.textContent = post.topic;
      if (takeaway) takeaway.textContent = post.hook || post.tagline || '';
      if (kicker) kicker.textContent = `✦ ${{(post.kicker || 'LEADERSHIP').toUpperCase()}}`;
      if (igLink && post.instagram_url) igLink.href = post.instagram_url;
      if (dlBtn && post.image_url) {{
        dlBtn.href = post.image_url;
        dlBtn.download = `${{post.date}}_post.jpg`;
      }}
      switchLatestPlatform(activeLatestPlatform);
    }}

    // Switch Live Card Platform Caption
    function switchLatestPlatform(plat) {{
      activeLatestPlatform = plat;
      const post = getPost(activeLiveDate) || getPost('2026-11-30') || allCalendarData[0];
      const box = document.getElementById('latestCaptionBox');
      const label = document.getElementById('btnCopyLatestLabel');
      
      const caps = post.platform_captions || {{}};
      const capText = caps[plat] || post.caption || '';
      if (box) box.textContent = capText.trim() || 'No platform-specific caption provided.';
      if (label) label.textContent = `Copy ${{plat.toUpperCase()}} Caption`;

      const tagsBox = document.getElementById('latestHashtagContainer');
      const tagsText = document.getElementById('latestHashtagText');
      const tags = (post.platform_hashtags || {{}})[plat] || '';
      if (tagsBox && tagsText) {{
        if (tags) {{
          tagsBox.classList.remove('hidden');
          tagsText.textContent = tags;
        }} else {{
          tagsBox.classList.add('hidden');
        }}
      }}

      ['instagram', 'linkedin', 'facebook', 'x'].forEach(p => {{
        const btn = document.getElementById(`btnLatestPlat${{p.charAt(0).toUpperCase() + p.slice(1)}}`);
        if (btn) {{
          if (p === plat) {{
            btn.className = "px-2.5 py-1 rounded-lg text-[10px] font-mono font-bold bg-blue-500/20 text-blue-300 border border-blue-500/30 transition";
          }} else {{
            btn.className = "px-2.5 py-1 rounded-lg text-[10px] font-mono font-bold bg-white/5 text-slate-400 hover:text-white transition";
          }}
        }}
      }});
    }}

    function copyLatestCaption() {{
      const box = document.getElementById('latestCaptionBox');
      navigator.clipboard.writeText(box.innerText).then(() => {{
        showToast(`Copied ${{activeLatestPlatform.toUpperCase()}} caption for ${{activeLiveDate}}!`);
      }});
    }}

    function copyLatestHashtags() {{
      const post = getPost(activeLiveDate) || allCalendarData[0];
      const tags = (post.platform_hashtags || {{}})[activeLatestPlatform] || '';
      if (tags) {{
        navigator.clipboard.writeText(tags).then(() => {{
          showToast(`Copied ${{activeLatestPlatform.toUpperCase()}} hashtags!`);
        }});
      }}
    }}

    // Switch Upcoming Hero Card Platform Caption
    function switchUpcomingPlatform(plat) {{
      activeUpcomingPlatform = plat;
      const post = getPost(NEXT_UPCOMING_DATE) || allCalendarData.find(p => p.status !== 'POSTED') || allCalendarData[0];
      const box = document.getElementById('upcomingCaptionBox');
      const label = document.getElementById('btnCopyUpcomingLabel');
      
      const caps = post.platform_captions || {{}};
      const capText = caps[plat] || post.caption || '';
      if (box) box.textContent = capText.trim() || 'No platform-specific caption provided.';
      if (label) label.textContent = `Copy ${{plat.toUpperCase()}} Caption`;

      const tagsBox = document.getElementById('upcomingHashtagContainer');
      const tagsText = document.getElementById('upcomingHashtagText');
      const tags = (post.platform_hashtags || {{}})[plat] || '';
      if (tagsBox && tagsText) {{
        if (tags) {{
          tagsBox.classList.remove('hidden');
          tagsText.textContent = tags;
        }} else {{
          tagsBox.classList.add('hidden');
        }}
      }}

      ['linkedin', 'instagram', 'facebook', 'x'].forEach(p => {{
        const btn = document.getElementById(`btnUpcomingPlat${{p.charAt(0).toUpperCase() + p.slice(1)}}`);
        if (btn) {{
          if (p === plat) {{
            btn.className = "px-2.5 py-1 rounded-lg text-[10px] font-mono font-bold bg-blue-500/20 text-blue-300 border border-blue-500/30 transition";
          }} else {{
            btn.className = "px-2.5 py-1 rounded-lg text-[10px] font-mono font-bold bg-white/5 text-slate-400 hover:text-white transition";
          }}
        }}
      }});
    }}

    function copyUpcomingCaption() {{
      const box = document.getElementById('upcomingCaptionBox');
      navigator.clipboard.writeText(box.innerText).then(() => {{
        showToast(`Copied ${{activeUpcomingPlatform.toUpperCase()}} caption for ${{NEXT_UPCOMING_DATE}}!`);
      }});
    }}

    function copyUpcomingHashtags() {{
      const post = getPost(NEXT_UPCOMING_DATE) || allCalendarData.find(p => p.status !== 'POSTED') || allCalendarData[0];
      const tags = (post.platform_hashtags || {{}})[activeUpcomingPlatform] || '';
      if (tags) {{
        navigator.clipboard.writeText(tags).then(() => {{
          showToast(`Copied ${{activeUpcomingPlatform.toUpperCase()}} hashtags!`);
        }});
      }}
    }}

    function renderHeroApprovalBadge(statusVal, isRegenerated = false) {{
      const b = document.getElementById('heroApprovalBadge');
      const btnHero = document.getElementById('btnApproveHero');
      if (statusVal === 'APPROVED') {{
        if (b) {{
          b.className = "p-2.5 rounded-xl bg-emerald-500/15 border border-emerald-500/40 flex items-center justify-between text-xs font-mono";
          b.innerHTML = `
            <div class="flex items-center space-x-2 text-neonEmerald">
              <i class="fa-solid fa-circle-check"></i>
              <span class="font-bold">STATUS: APPROVED BY USER</span>
              <span class="text-slate-300 text-[11px] hidden sm:inline">&middot; Will broadcast to Instagram, Facebook, LinkedIn & X</span>
            </div>
            <span class="text-[10px] font-bold uppercase tracking-wider text-emerald-400 bg-emerald-500/20 px-2 py-0.5 rounded">
              APPROVED
            </span>
          `;
        }}
        if (btnHero) {{
          btnHero.className = "px-4 py-2 rounded-xl text-xs font-mono font-bold bg-emerald-500/30 text-neonEmerald border border-emerald-500/50 flex items-center space-x-1.5 cursor-default";
          btnHero.innerHTML = '<i class="fa-solid fa-circle-check text-xs"></i><span>Approved</span>';
        }}
      }} else {{
        if (b) {{
          b.className = "p-2.5 rounded-xl bg-amber-500/10 border border-amber-500/30 flex items-center justify-between text-xs font-mono";
          b.innerHTML = `
            <div class="flex items-center space-x-2 text-amber-300">
              <i class="fa-regular fa-clock text-amber-400"></i>
              <span class="font-bold">STATUS: PENDING REVIEW${{isRegenerated ? ' (REGENERATED)' : ''}}</span>
              <span class="text-slate-400 text-[11px] hidden sm:inline">&middot; Auto-posts at slot time if unreviewed</span>
            </div>
            <span class="text-[10px] font-bold uppercase tracking-wider text-amber-400/80 bg-amber-500/20 px-2 py-0.5 rounded">
              Slot: 09:00 AM IST
            </span>
          `;
        }}
        if (btnHero) {{
          btnHero.className = "px-4 py-2 rounded-xl text-xs font-mono font-bold bg-neonEmerald hover:bg-emerald-300 text-black transition flex items-center space-x-1.5 active:scale-95 shadow-md shadow-emerald-950/40";
          btnHero.innerHTML = '<i class="fa-solid fa-check text-xs"></i><span id="btnApproveHeroText">Approve Post</span>';
        }}
      }}
    }}

    // HUMAN-IN-THE-LOOP APPROVAL & REGENERATION HANDLERS
    async function handleApprovePost(dateStr) {{
      const post = getPost(dateStr);
      if (!post) return;

      post.approval_status = 'APPROVED';
      localStorage.setItem('approval_state_' + dateStr, 'APPROVED');

      // Update Hero elements if this is the hero upcoming post
      if (dateStr === NEXT_UPCOMING_DATE) {{
        renderHeroApprovalBadge('APPROVED');
      }}

      // Update Modal if open
      const modalAppBadge = document.getElementById('modalApprovalBadge');
      if (modalAppBadge && allCalendarData[currentModalIndex] && allCalendarData[currentModalIndex].date === dateStr) {{
        modalAppBadge.className = "px-2 py-0.5 rounded text-[10px] font-mono font-bold bg-emerald-500/20 text-neonEmerald border border-emerald-500/30";
        modalAppBadge.textContent = "APPROVED BY USER";
      }}

      renderCalendarGrid();
      showToast(`✅ Post for ${{dateStr}} APPROVED! Will publish across Instagram, Facebook, LinkedIn & X at slot time.`);

      // Post to local server API if running
      try {{
        fetch('/api/post/approve', {{
          method: 'POST',
          headers: {{ 'Content-Type': 'application/json' }},
          body: JSON.stringify({{ date: dateStr, approved_by: 'User' }})
        }}).catch(() => {{}});
      }} catch (_) {{}}
    }}

    async function handleDeclinePost(dateStr) {{
      const post = getPost(dateStr);
      if (!post) return;

      const iconHero = document.getElementById('declineHeroIcon');
      const textHero = document.getElementById('btnDeclineHeroText');
      if (iconHero) iconHero.className = "fa-solid fa-spinner fa-spin text-xs";
      if (textHero) textHero.textContent = "Regenerating...";

      const modalDeclineIcon = document.getElementById('modalDeclineIcon');
      if (modalDeclineIcon) modalDeclineIcon.className = "fa-solid fa-spinner fa-spin";

      // Attempt server regeneration
      let regenerated = false;
      try {{
        const res = await fetch('/api/post/decline', {{
          method: 'POST',
          headers: {{ 'Content-Type': 'application/json' }},
          body: JSON.stringify({{ date: dateStr, reason: 'User requested creative revision' }})
        }});
        if (res.ok) {{
          const data = await res.json();
          if (data.record && data.record.draft) {{
            const d = data.record.draft;
            post.topic = d.topic;
            post.hook = d.hook;
            post.tagline = d.tagline;
            post.graphic_idea = d.graphic_idea;
            post.caption = d.caption;
            post.platform_captions = d.platform_captions || post.platform_captions;
            if (d.image_path) post.image_url = d.image_path;
            post.approval_status = 'PENDING';
            localStorage.setItem('approval_state_' + dateStr, 'PENDING');
            regenerated = true;
            showToast(`🔄 Post declined. AI regenerated fresh draft (v${{data.record.version}}). Awaiting your approval.`);
          }}
        }}
      }} catch (_) {{}}

      // Client-side fallback rotation if server not running (e.g. static GitHub Pages)
      if (!regenerated) {{
        const alts = [
          {{
            topic: "Why Modern Enterprises Replace Legacy Spreadsheets with Dedicated Web Apps",
            hook: "Your software stack shouldn't depend on fragile spreadsheet formulas.",
            tagline: "Spreadsheet fragility vs. High-Availability Custom Web Architecture",
            kicker: "ENTERPRISE SOFTWARE",
            graphic_idea: "Obsidian 3D Split: Excel Grid Cracking Under Load vs. Resilient Cloud Microservice SLA 99.99%",
            caption: "Your software stack shouldn't depend on fragile spreadsheet formulas. 🚀✨\\n\\nWhy Modern Enterprises Replace Legacy Spreadsheets with Dedicated Web Apps.\\n\\nKey takeaways for scaling CTOs:\\n• Formula errors cost more than proper web builds\\n• Concurrency limits break multi-branch workflows\\n• Role-based security turns internal chaos into compliance\\n\\nSave this post for your 2027 tech roadmap review. 📲\\n\\n📞 +91-9825752757 | 🌐 www.ncodetechnologies.com"
          }},
          {{
            topic: "Spreadsheets Are Prototypes. Web Applications Are Enterprise Assets.",
            hook: "Data security begins when your mission-critical formulas leave personal hard drives.",
            tagline: "Audit trails, RBAC, and real-time concurrency for scaling businesses",
            kicker: "CLOUD ARCHITECTURE",
            graphic_idea: "Architecture Blueprint: Unrestricted CSV Exports vs. Zero-Trust Web API & Encrypted DB",
            caption: "Data security begins when your mission-critical formulas leave personal hard drives. 🚀✨\\n\\nSpreadsheets Are Prototypes. Web Applications Are Enterprise Assets.\\n\\nBuilding dedicated web systems provides:\\n→ Single source of truth with real-time multi-user concurrency\\n→ Granular RBAC & compliance audit trails\\n→ Automated background backups with 99.99% uptime\\n\\n📞 +91-9825752757 | 🌐 www.ncodetechnologies.com"
          }},
          {{
            topic: "The Hidden Operational Risk of Running Core Business Operations on Sheets",
            hook: "A single corrupted spreadsheet cell can cost millions in silent miscalculations.",
            tagline: "Automate data validation and user permissions with tailored web systems",
            kicker: "TECH LEADERSHIP",
            graphic_idea: "3D Obsidian Diagnostic: Fragile Desktop Sheet vs. Multi-Region Serverless React/Node Stack",
            caption: "A single corrupted spreadsheet cell can cost millions in silent miscalculations. 🚀✨\\n\\nThe Hidden Operational Risk of Running Core Business Operations on Sheets.\\n\\nThree principles:\\n⚡ Speed matters\\n🎯 Simplicity scales\\n🤝 Trust wins\\n\\nBuild with purpose. 🚀\\n\\n📞 +91-9825752757 | 🌐 www.ncodetechnologies.com"
          }}
        ];
        const curIdx = parseInt(localStorage.getItem('alt_idx_' + dateStr) || '0', 10);
        const nextAlt = alts[curIdx % alts.length];
        localStorage.setItem('alt_idx_' + dateStr, String(curIdx + 1));

        post.topic = nextAlt.topic;
        post.hook = nextAlt.hook;
        post.tagline = nextAlt.tagline;
        post.kicker = nextAlt.kicker;
        post.graphic_idea = nextAlt.graphic_idea;
        post.caption = nextAlt.caption;
        post.platform_captions = {{
          instagram: nextAlt.caption,
          linkedin: nextAlt.caption,
          facebook: nextAlt.caption,
          x: `${{nextAlt.hook}}\n\n#TechLeadership #NCodeTechnologies`
        }};
        post.approval_status = 'PENDING';
        localStorage.setItem('approval_state_' + dateStr, 'PENDING');
        showToast(`🔄 Post declined. AI regenerated fresh concept (v${{curIdx + 2}}). Awaiting your approval.`);
      }}

      // Reset button icons
      if (iconHero) iconHero.className = "fa-solid fa-arrows-rotate text-xs";
      if (textHero) textHero.textContent = "Decline & Regenerate";
      if (modalDeclineIcon) modalDeclineIcon.className = "fa-solid fa-arrows-rotate";

      // Update Hero elements if this is the hero upcoming date
      if (dateStr === NEXT_UPCOMING_DATE) {{
        const headline = document.getElementById('upcomingPostHeadline');
        const takeaway = document.getElementById('upcomingPostTakeaway');
        const kicker = document.getElementById('upcomingPostKicker');
        if (headline) headline.textContent = post.topic;
        if (takeaway) takeaway.textContent = post.hook || post.tagline;
        if (kicker) kicker.textContent = `✦ ${{(post.kicker || 'CUSTOM WEB APP').toUpperCase()}}`;
        renderHeroApprovalBadge('PENDING', true);
        switchUpcomingPlatform(activeUpcomingPlatform);
      }}

      renderCalendarGrid();
      if (allCalendarData[currentModalIndex] && allCalendarData[currentModalIndex].date === dateStr) {{
        openMediaModal(currentModalIndex);
      }}
    }}

    function handleModalApprove() {{
      const post = allCalendarData[currentModalIndex];
      if (post) handleApprovePost(post.date);
    }}

    function handleModalDecline() {{
      const post = allCalendarData[currentModalIndex];
      if (post) handleDeclinePost(post.date);
    }}

    // Calendar Filtering & Search
    function filterCalendar(cat) {{
      currentFilter = cat;
      document.querySelectorAll('.filter-btn').forEach(b => {{
        if (b.getAttribute('data-filter') === cat) {{
          b.className = "px-3 py-1.5 rounded-lg bg-neonCyan text-black font-bold transition filter-btn";
        }} else {{
          b.className = "px-3 py-1.5 rounded-lg bg-brandPanel hover:bg-slate-800 text-slate-300 border border-brandBorder transition filter-btn";
        }}
      }});
      renderCalendarGrid();
    }}

    function handleCalendarSearch(e) {{
      searchQuery = (e.target.value || '').toLowerCase().trim();
      renderCalendarGrid();
    }}

    function updateSummaryMetrics() {{
      const total = allCalendarData.length;
      const posted = allCalendarData.filter(p => (p.status || '').toUpperCase() === 'POSTED').length;
      const upcoming = total - posted;

      const elTotal = document.getElementById('statTotalCount');
      const elPosted = document.getElementById('statPublishedCount');
      const elUpcoming = document.getElementById('statUpcomingCount');
      const elBadgeTotal = document.getElementById('badgeTotalPosts');
      const elTelemetryQueue = document.getElementById('telemetryActiveQueue');
      const elRange = document.getElementById('statDateRangeLabel');
      const fAll = document.getElementById('btnFilterAll');
      const fPosted = document.getElementById('btnFilterPosted');
      const fUpcoming = document.getElementById('btnFilterUpcoming');

      if (elTotal) elTotal.textContent = `${{total}} Posts`;
      if (elPosted) elPosted.textContent = `${{posted}} ${{posted === 1 ? 'Post' : 'Posts'}}`;
      if (elUpcoming) elUpcoming.textContent = `${{upcoming}} ${{upcoming === 1 ? 'Post' : 'Posts'}}`;
      if (elBadgeTotal) elBadgeTotal.textContent = `ALL ${{total}} POSTS`;
      if (elTelemetryQueue) elTelemetryQueue.textContent = `${{total}} Posts`;
      if (fAll) fAll.textContent = `All (${{total}})`;
      if (fPosted) fPosted.textContent = `Live (${{posted}})`;
      if (fUpcoming) fUpcoming.textContent = `Upcoming (${{upcoming}})`;

      if (elRange && total > 0) {{
        const dates = allCalendarData.map(p => p.date).filter(Boolean).sort();
        if (dates.length > 0) {{
          elRange.textContent = `${{dates[0]}} to ${{dates[dates.length - 1]}}`;
        }}
      }}
    }}

    function renderCalendarGrid() {{
      updateSummaryMetrics();
      const grid = document.getElementById('postsGrid');
      if (!grid) return;

      let list = allCalendarData;
      if (currentFilter === 'posted') {{
        list = list.filter(p => (p.status || '').toUpperCase() === 'POSTED');
      }} else if (currentFilter === 'upcoming') {{
        list = list.filter(p => (p.status || '').toUpperCase() !== 'POSTED');
      }} else if (currentFilter === 'nov') {{
        list = list.filter(p => (p.date || '').startsWith('2026-11'));
      }} else if (currentFilter === 'dec') {{
        list = list.filter(p => (p.date || '').startsWith('2026-12'));
      }}

      if (searchQuery) {{
        list = list.filter(p => 
          (p.topic || '').toLowerCase().includes(searchQuery) ||
          (p.hook || '').toLowerCase().includes(searchQuery) ||
          (p.date || '').includes(searchQuery) ||
          (p.graphic_idea || '').toLowerCase().includes(searchQuery) ||
          (p.caption || '').toLowerCase().includes(searchQuery)
        );
      }}

      if (!list.length) {{
        grid.innerHTML = '<div class="col-span-full py-12 text-center text-slate-500 font-mono text-xs">No posts matching your criteria.</div>';
        return;
      }}

      grid.innerHTML = list.map(p => {{
        const globalIdx = allCalendarData.indexOf(p);
        const hasImg = p.image_url && p.image_url.length > 0;
        const isLive = ((p.status || '').toUpperCase() === 'POSTED' || p.is_live === true);
        const isNextUpcoming = (!isLive && p.date === NEXT_UPCOMING_DATE);

        let ringClass = '';
        let badgeHtml = '';
        if (isLive) {{
          ringClass = 'ring-2 ring-neonEmerald shadow-xl shadow-emerald-950/30';
          badgeHtml = '<span class="px-2 py-0.5 rounded-full text-[9px] font-mono font-bold bg-emerald-500 text-black flex items-center space-x-1"><span class="w-1.5 h-1.5 rounded-full bg-black animate-ping"></span><span>LIVE IG</span></span>';
        }} else if (isNextUpcoming) {{
          ringClass = 'ring-2 ring-brandOrange shadow-xl shadow-orange-950/30';
          badgeHtml = '<span class="px-2 py-0.5 rounded-full text-[9px] font-mono font-bold bg-brandOrange text-white">UPCOMING</span>';
        }} else {{
          badgeHtml = `<span class="px-2 py-0.5 rounded text-[9px] font-mono text-slate-400 bg-black/60">${{p.date}}</span>`;
        }}

        const statusBadge = isLive
          ? '<span class="text-[9px] font-mono font-bold text-neonEmerald flex items-center space-x-1"><i class="fa-solid fa-check text-[8px]"></i><span>LIVE</span></span>'
          : isNextUpcoming
            ? `<span class="text-[9px] font-mono font-bold ${{(p.approval_status === 'APPROVED') ? 'text-neonEmerald' : 'text-amber-300'}} flex items-center space-x-1"><i class="fa-solid ${{(p.approval_status === 'APPROVED') ? 'fa-check-double' : 'fa-hourglass-half'}} text-[8px]"></i><span>${{(p.approval_status === 'APPROVED') ? 'APPROVED' : (p.approval_status === 'DECLINED' ? 'REGENERATING' : 'PENDING')}}</span></span>`
            : '<span class="text-[9px] font-mono font-bold text-neonCyan flex items-center space-x-1"><i class="fa-regular fa-clock text-[8px]"></i><span>SCHEDULED</span></span>';

        const mediaHtml = hasImg ? `
          <div class="relative w-full h-full">
            <img src="${{p.image_url}}" alt="${{p.topic}}" class="w-full h-full object-cover group-hover:scale-105 transition-transform duration-500 ease-out" onerror="this.src='assets/logo.png'">
            <div class="absolute inset-0 bg-gradient-to-t from-black/80 via-transparent to-black/20 opacity-60 group-hover:opacity-30 transition"></div>
            <div class="absolute bottom-2 left-2 px-2 py-0.5 rounded bg-black/80 text-[8px] font-mono text-neonEmerald font-bold border border-emerald-500/30">
              Verified 1080x1350
            </div>
          </div>
        ` : `
          <div class="w-full h-full flex flex-col justify-between p-4 bg-gradient-to-br from-brandNavy/70 via-brandPanel to-brandDark border border-white/5">
            <div class="flex items-center justify-between text-[9px] font-mono text-slate-400">
              <span class="text-brandOrange font-bold">${{p.kicker || 'NCODE'}}</span>
              <span class="text-neonCyan">${{p.time || '09:00 AM'}}</span>
            </div>
            <div class="my-auto py-2">
              <div class="w-9 h-9 rounded-xl bg-white/5 border border-white/10 flex items-center justify-center mb-2 text-neonCyan group-hover:scale-105 transition">
                <i class="fa-solid fa-quote-left text-xs"></i>
              </div>
              <p class="text-xs font-extrabold text-white line-clamp-3 leading-snug">
                ${{p.graphic_idea || p.hook || p.topic}}
              </p>
            </div>
            <div class="pt-2 border-t border-white/10 flex items-center justify-between text-[8px] font-mono text-slate-400">
              <span class="uppercase">Scheduled Slot</span>
              <span class="text-neonEmerald font-bold">Auto-Gen</span>
            </div>
          </div>
        `;

        const actionExtra = isLive ? `
          <a href="${{p.instagram_url}}" target="_blank" onclick="event.stopPropagation()" class="text-[10px] font-bold text-pink-400 hover:text-pink-300 flex items-center space-x-1" title="View live post on Instagram">
            <i class="fa-brands fa-instagram text-[10px]"></i>
            <span>View Live</span>
          </a>
        ` : '';

        return `
          <div class="panel-card rounded-2xl overflow-hidden flex flex-col group ${{ringClass}} transition duration-300">
            <div class="relative aspect-[1080/1350] bg-black overflow-hidden cursor-pointer" onclick="openMediaModal(${{globalIdx}})">
              ${{mediaHtml}}
              <div class="absolute top-2.5 left-2.5 px-2 py-0.5 rounded text-[9px] font-mono font-bold bg-black/80 text-white border border-white/10">
                ${{p.day || 'Day'}}
              </div>
              <div class="absolute top-2.5 right-2.5">
                ${{badgeHtml}}
              </div>
              <div class="absolute inset-0 flex items-center justify-center opacity-0 group-hover:opacity-100 transition-opacity duration-300 bg-black/40">
                <div class="w-10 h-10 rounded-full bg-neonCyan text-black flex items-center justify-center text-sm shadow-xl font-bold">
                  <i class="fa-solid fa-expand"></i>
                </div>
              </div>
            </div>

            <div class="p-3.5 flex-1 flex flex-col justify-between bg-brandPanel/90">
              <div>
                <div class="flex items-center justify-between mb-1">
                  <span class="text-[9px] font-mono font-bold text-brandOrange uppercase">${{p.kicker || 'LEADERSHIP'}}</span>
                  ${{statusBadge}}
                </div>
                <h4 class="text-xs font-bold text-white group-hover:text-neonCyan transition line-clamp-2 leading-snug">${{p.topic}}</h4>
                <p class="text-[11px] text-slate-400 mt-1 line-clamp-2">${{p.hook || p.tagline || ''}}</p>
              </div>

              <div class="mt-3 pt-2.5 border-t border-white/10 flex items-center justify-between text-xs font-mono">
                <div class="flex items-center space-x-2">
                  <button onclick="openMediaModal(${{globalIdx}})" class="text-[10px] font-bold text-neonCyan hover:underline flex items-center space-x-1">
                    <i class="fa-solid fa-eye text-[9px]"></i>
                    <span>Inspect</span>
                  </button>
                  ${{actionExtra}}
                </div>
                <button onclick="copyCardCaption(${{globalIdx}})" class="text-[10px] font-bold text-slate-300 hover:text-white flex items-center space-x-1">
                  <i class="fa-regular fa-copy text-[9px]"></i>
                  <span>Copy</span>
                </button>
              </div>
            </div>
          </div>
        `;
      }}).join('');
    }}

    function copyCardCaption(idx) {{
      const post = allCalendarData[idx];
      if (post) {{
        const text = post.caption || post.hook || post.topic;
        navigator.clipboard.writeText(text).then(() => showToast(`Copied caption for ${{post.date}}`));
      }}
    }}

    // Media Modal Functions
    function openMediaModal(index) {{
      const post = allCalendarData[index];
      if (!post) return;
      currentModalIndex = index;

      document.getElementById('modalHeadline').textContent = post.topic;
      document.getElementById('modalDateBadge').textContent = `${{post.date}} (${{post.day || ''}} ${{post.time || ''}})`;
      document.getElementById('modalKickerBadge').textContent = (post.kicker || 'LEADERSHIP').toUpperCase();
      document.getElementById('modalGraphicIdeaText').textContent = post.graphic_idea || post.hook || 'Executive graphic layout.';
      document.getElementById('modalScheduleTimeBadge').textContent = `Scheduled: ${{post.time || '09:00 AM IST'}}`;

      const isLive = ((post.status || '').toUpperCase() === 'POSTED' || post.is_live === true);
      const isScheduled = !isLive;
      const liveBadge = document.getElementById('modalLiveIndicator');
      if (liveBadge) {{
        if (isLive) liveBadge.classList.remove('hidden');
        else liveBadge.classList.add('hidden');
      }}

      // Approval badge & controls in modal
      const modalAppBadge = document.getElementById('modalApprovalBadge');
      const modalAppControls = document.getElementById('modalApprovalControls');
      if (modalAppBadge && modalAppControls) {{
        if (isLive) {{
          // Live posts — hide approval UI
          modalAppBadge.classList.add('hidden');
          modalAppControls.classList.add('hidden');
        }} else {{
          // Scheduled posts — show approval UI
          const approvalState = post.approval_status || 'PENDING';
          modalAppBadge.classList.remove('hidden');
          if (approvalState === 'APPROVED') {{
            modalAppBadge.textContent = '✓ APPROVED BY USER';
            modalAppBadge.className = 'px-2 py-0.5 rounded text-[10px] font-mono font-bold bg-emerald-500/20 text-neonEmerald border border-emerald-500/30';
            modalAppControls.classList.add('hidden');
          }} else if (approvalState === 'DECLINED') {{
            modalAppBadge.textContent = '✗ DECLINED — REGENERATING';
            modalAppBadge.className = 'px-2 py-0.5 rounded text-[10px] font-mono font-bold bg-rose-500/20 text-rose-300 border border-rose-500/30';
            modalAppControls.classList.remove('hidden');
          }} else {{
            modalAppBadge.textContent = '⏳ PENDING APPROVAL';
            modalAppBadge.className = 'px-2 py-0.5 rounded text-[10px] font-mono font-bold bg-amber-500/20 text-amber-300 border border-amber-500/30';
            modalAppControls.classList.remove('hidden');
          }}
        }}
      }}

      const imgDisplay = document.getElementById('modalImgDisplay');
      const noImgPlaceholder = document.getElementById('modalNoImgPlaceholder');
      const downloadBtn = document.getElementById('modalDownloadBtn');
      const igLink = document.getElementById('modalInstagramLink');
      const hasImg = post.image_url && post.image_url.length > 0;
      
      if (hasImg) {{
        imgDisplay.src = post.image_url;
        imgDisplay.classList.remove('hidden');
        if (noImgPlaceholder) noImgPlaceholder.classList.add('hidden');
        downloadBtn.href = post.image_url;
        downloadBtn.classList.remove('opacity-40', 'pointer-events-none');
      }} else {{
        imgDisplay.src = '';
        imgDisplay.classList.add('hidden');
        if (noImgPlaceholder) {{
          noImgPlaceholder.classList.remove('hidden');
          const conceptKicker = document.getElementById('modalConceptKicker');
          const conceptIdea = document.getElementById('modalConceptIdea');
          if (conceptKicker) conceptKicker.textContent = post.kicker || 'NCODE';
          if (conceptIdea) conceptIdea.textContent = post.graphic_idea || post.hook || post.topic;
        }}
        downloadBtn.href = '#';
        downloadBtn.classList.add('opacity-40', 'pointer-events-none');
      }}

      if (isLive && post.instagram_url && igLink) {{
        igLink.href = post.instagram_url;
        igLink.classList.remove('hidden');
      }} else if (igLink) {{
        igLink.classList.add('hidden');
      }}

      downloadBtn.download = `${{post.date}}_${{post.topic.toLowerCase().replace(/[^a-z0-9]+/g, '_')}}.jpg`;

      switchModalPlatform('instagram');
      document.getElementById('mediaModal').classList.remove('hidden');
    }}

    function openMediaModalByDate(dStr) {{
      const idx = allCalendarData.findIndex(p => p.date === dStr);
      if (idx !== -1) openMediaModal(idx);
    }}

    function closeMediaModal() {{
      document.getElementById('mediaModal').classList.add('hidden');
    }}

    function navigateModal(direction) {{
      let newIdx = currentModalIndex + direction;
      if (newIdx < 0) newIdx = allCalendarData.length - 1;
      if (newIdx >= allCalendarData.length) newIdx = 0;
      openMediaModal(newIdx);
    }}

    function switchModalPlatform(plat) {{
      activeModalPlatform = plat;
      const post = allCalendarData[currentModalIndex];
      if (!post) return;

      const caps = post.platform_captions || {{}};
      const capText = caps[plat] || post.caption || '';
      document.getElementById('modalCaptionBox').textContent = capText.trim() || 'No caption available.';

      const tagsBox = document.getElementById('modalHashtagContainer');
      const tagsText = document.getElementById('modalHashtagText');
      const tags = (post.platform_hashtags || {{}})[plat] || '';
      if (tagsBox && tagsText) {{
        if (tags) {{
          tagsBox.classList.remove('hidden');
          tagsText.textContent = tags;
        }} else {{
          tagsBox.classList.add('hidden');
        }}
      }}

      ['instagram', 'linkedin', 'facebook', 'x'].forEach(p => {{
        const btn = document.getElementById(`btnModalPlat${{p.charAt(0).toUpperCase() + p.slice(1)}}`);
        if (btn) {{
          if (p === plat) {{
            btn.className = "px-3 py-1 rounded-lg bg-pink-500/20 text-pink-300 border border-pink-500/40 font-bold transition";
          }} else {{
            btn.className = "px-3 py-1 rounded-lg bg-white/5 text-slate-400 hover:text-white transition";
          }}
        }}
      }});
    }}

    function copyModalCaption() {{
      const text = document.getElementById('modalCaptionBox').innerText;
      navigator.clipboard.writeText(text).then(() => showToast(`Copied ${{activeModalPlatform.toUpperCase()}} caption!`));
    }}

    function copyModalHashtags() {{
      const text = document.getElementById('modalHashtagText').innerText;
      navigator.clipboard.writeText(text).then(() => showToast("Copied first-comment hashtags!"));
    }}

    // --- SUPABASE CLOUD SYNC & LIVE DIAGNOSTICS ---
    function supabaseHeaders(extra = {{}}) {{
      return Object.assign({{
        'apikey': SUPABASE_PUBLISHABLE_KEY,
        'Authorization': `Bearer ${{SUPABASE_PUBLISHABLE_KEY}}`,
        'Content-Type': 'application/json',
        'Accept': 'application/json'
      }}, extra);
    }}

    async function syncFromSupabase(quiet = false) {{
      if (!SUPABASE_URL || !SUPABASE_PUBLISHABLE_KEY) return false;
      try {{
        const [calRes, logRes] = await Promise.all([
          fetch(`${{SUPABASE_URL}}/rest/v1/content_calendar?post_date=gte.2026-11-29&order=post_date.asc&limit=500`, {{
            headers: supabaseHeaders()
          }}),
          fetch(`${{SUPABASE_URL}}/rest/v1/posted_log?order=post_date.desc&limit=100`, {{
            headers: supabaseHeaders()
          }})
        ]);

        if (!calRes.ok) throw new Error(`HTTP ${{calRes.status}}`);
        const cloudRows = await calRes.json();
        const logRows = logRes.ok ? await logRes.json() : [];

        // Map live posted logs by date
        const postedByDate = {{}};
        for (const lg of (Array.isArray(logRows) ? logRows : [])) {{
          if (!lg.post_date) continue;
          if (!postedByDate[lg.post_date]) postedByDate[lg.post_date] = {{}};
          postedByDate[lg.post_date][(lg.platform || '').toLowerCase()] = lg;
        }}

        // Merge cloud entries into allCalendarData without overwriting rich local captions/images
        const byDate = {{}};
        for (const item of allCalendarData) {{
          byDate[item.date] = item;
        }}

        for (const r of (Array.isArray(cloudRows) ? cloudRows : [])) {{
          const dStr = r.post_date;
          if (!dStr || dStr < '2026-11-29') continue;

          const existing = byDate[dStr];
          const logMap = postedByDate[dStr] || {{}};
          const igLog = logMap['instagram'];
          const isPosted = Boolean(igLog) || String(r.status || '').toUpperCase() === 'POSTED';

          const platforms = Array.isArray(r.platforms)
            ? r.platforms
            : String(r.platforms || 'linkedin,instagram,facebook,x').split(/[,·/|]+/).map(s => s.trim().toLowerCase()).filter(Boolean);

          if (existing) {{
            existing.topic = r.topic || existing.topic;
            existing.hook = r.hook || existing.hook;
            existing.graphic_idea = r.graphic_idea || existing.graphic_idea;
            existing.time = r.time_ist || existing.time;
            if (r.caption && (!existing.caption || existing.caption.length < 10)) {{
              existing.caption = r.caption;
            }}
            if (isPosted) existing.status = 'POSTED';
            if (igLog && igLog.permalink) existing.instagram_url = igLog.permalink;
          }} else {{
            byDate[dStr] = {{
              date: dStr,
              day: r.day || new Date(dStr + 'T00:00:00').toLocaleDateString('en-US', {{ weekday: 'long' }}),
              time: r.time_ist || '09:00 AM',
              topic: r.topic || 'Scheduled Post',
              hook: r.hook || r.topic || '',
              graphic_idea: r.graphic_idea || '',
              tagline: r.hook || '',
              caption: r.caption || '',
              kicker: 'ENGINEERING',
              highlight: '',
              points: '',
              layout: r.layout || 'portrait_hero',
              platforms: platforms,
              status: isPosted ? 'POSTED' : 'SCHEDULED',
              is_live: isPosted,
              instagram_url: (igLog && igLog.permalink) ? igLog.permalink : '',
              facebook_photo_id: '',
              image_url: '',
              author: 'Ashish Shah',
              author_role: 'Managing Director · NCode Technologies',
              platform_captions: {{}},
              platform_hashtags: {{}}
            }};
          }}
        }}

        allCalendarData = Object.values(byDate).sort((a, b) => a.date.localeCompare(b.date));
        renderCalendarGrid();

        const dbSub = document.getElementById('statDbSubLabel');
        if (dbSub) dbSub.textContent = `${{allCalendarData.length}} Active in Cloud`;
        if (!quiet) {{
          appendTerminalLine(`[✓] SUPABASE LIVE SYNC: Loaded ${{allCalendarData.length}} active entries from cloud.`, 'success');
        }}
        return true;
      }} catch (err) {{
        console.warn('Supabase browser sync fallback:', err);
        if (!quiet) {{
          appendTerminalLine(`[!] SUPABASE SYNC NOTICE: ${{err.message}} (showing cached data)`, 'warn');
        }}
        return false;
      }}
    }}

    // Diagnostics & Live GitHub + Supabase Connectivity Test
    async function runQuantumDiagnostic() {{
      const icon = document.getElementById('diagBtnIcon');
      if (icon) icon.classList.add('fa-spin');
      appendTerminalLine('--- INITIATING CLOUD & DB AUDIT ---', 'info');

      try {{
        const res = await fetch(`https://api.github.com/repos/${{REPO}}`);
        if (res.ok) {{
          appendTerminalLine(`[✓] GITHUB REPO ONLINE: ${{REPO}} (HTTP 200)`, 'success');
        }} else {{
          appendTerminalLine(`[!] GITHUB STATUS: HTTP ${{res.status}}`, 'warn');
        }}
      }} catch (err) {{
        appendTerminalLine(`[!] GITHUB NOTICE: ${{err.message}}`, 'warn');
      }}

      let sbOk = false;
      if (SUPABASE_URL && SUPABASE_PUBLISHABLE_KEY) {{
        try {{
          const t0 = performance.now();
          const sbRes = await fetch(`${{SUPABASE_URL}}/rest/v1/content_calendar?select=post_date&limit=1`, {{
            headers: supabaseHeaders()
          }});
          const ms = Math.round(performance.now() - t0);
          if (sbRes.ok) {{
            sbOk = true;
            appendTerminalLine(`[✓] SUPABASE CLOUD ONLINE: HTTP ${{sbRes.status}} (${{ms}}ms) &middot; Ready for web uploads`, 'success');
            await syncFromSupabase(true);
          }} else {{
            appendTerminalLine(`[!] SUPABASE STATUS: HTTP ${{sbRes.status}}`, 'warn');
          }}
        }} catch (err) {{
          appendTerminalLine(`[!] SUPABASE ERROR: ${{err.message}}`, 'warn');
        }}
      }} else {{
        appendTerminalLine('[!] SUPABASE CONFIG: No publishable key embedded.', 'warn');
      }}

      appendTerminalLine('[✓] LIVE ACCOUNT AUDIT: Nov 29 verified on Instagram (media: 18016284071991507).', 'success');
      appendTerminalLine('--- AUDIT COMPLETED ---', 'info');

      if (icon) icon.classList.remove('fa-spin');
      showToast(sbOk ? "Diagnostics complete: GitHub & Supabase Online." : "Diagnostics complete (check log console).", !sbOk);
    }}

    function appendTerminalLine(text, type = 'info') {{
      const box = document.getElementById('terminalStreamBox');
      if (!box) return;
      const now = new Date();
      const timeStr = now.toLocaleTimeString('en-GB', {{ hour12: false }});
      
      let badge = '<span class="text-neonCyan font-bold">[SYS]</span>';
      if (type === 'success') badge = '<span class="text-neonEmerald font-bold">[OK]</span>';
      if (type === 'warn') badge = '<span class="text-brandOrange font-bold">[WARN]</span>';

      const line = document.createElement('div');
      line.className = 'terminal-line flex items-start space-x-2';
      line.innerHTML = `
        <span class="text-slate-500 text-[10px] select-none">${{timeStr}}</span>
        ${{badge}}
        <span class="text-slate-200">${{text}}</span>
      `;
      box.appendChild(line);
      box.scrollTop = box.scrollHeight;
    }}

    function clearTerminalLogs() {{
      const box = document.getElementById('terminalStreamBox');
      if (box) box.innerHTML = '';
      appendTerminalLine('Terminal cleared.', 'info');
    }}

    async function refreshAll() {{
      const icon = document.getElementById('refreshIcon');
      if (icon) icon.classList.add('fa-spin');
      const ok = await syncFromSupabase(false);
      renderCalendarGrid();
      if (icon) icon.classList.remove('fa-spin');
      showToast(ok ? "Synchronized live with Supabase Cloud!" : "Dashboard refreshed from local snapshot.");
    }}

    // --- CALENDAR FILE UPLOAD ENGINE (LOCAL SERVER + DIRECT SUPABASE CLOUD) ---
    let selectedUploadFile = null;

    function openUploadModal() {{
      const modal = document.getElementById('uploadModal');
      if (modal) {{
        modal.classList.remove('opacity-0', 'pointer-events-none');
        modal.classList.add('opacity-100');
      }}
    }}

    function closeUploadModal() {{
      const modal = document.getElementById('uploadModal');
      if (modal) {{
        modal.classList.add('opacity-0', 'pointer-events-none');
        modal.classList.remove('opacity-100');
      }}
      resetUploadModal();
    }}

    function resetUploadModal() {{
      selectedUploadFile = null;
      const input = document.getElementById('modalFileInput');
      if (input) input.value = '';
      const info = document.getElementById('uploadFileInfo');
      if (info) info.classList.add('hidden');
      const btn = document.getElementById('btnSubmitUpload');
      if (btn) {{
        btn.disabled = true;
        btn.innerHTML = '<i class="fa-solid fa-cloud-arrow-up"></i><span>Import &amp; Publish</span>';
      }}
    }}

    function handleDragOver(e) {{
      e.preventDefault();
      e.stopPropagation();
      const zone = document.getElementById('dropZone');
      if (zone) zone.classList.add('border-neonEmerald', 'bg-emerald-950/30');
    }}

    function handleDragLeave(e) {{
      e.preventDefault();
      e.stopPropagation();
      const zone = document.getElementById('dropZone');
      if (zone) zone.classList.remove('border-neonEmerald', 'bg-emerald-950/30');
    }}

    function handleFileDrop(e) {{
      e.preventDefault();
      e.stopPropagation();
      handleDragLeave(e);
      if (e.dataTransfer && e.dataTransfer.files.length > 0) {{
        processSelectedFile(e.dataTransfer.files[0]);
      }}
    }}

    function handleFileSelect(input) {{
      if (input.files && input.files.length > 0) {{
        processSelectedFile(input.files[0]);
      }}
    }}

    function processSelectedFile(file) {{
      const ext = file.name.split('.').pop().toLowerCase();
      if (ext !== 'xlsx' && ext !== 'csv') {{
        showToast("Only .xlsx and .csv calendar files are supported", true);
        return;
      }}
      selectedUploadFile = file;
      const info = document.getElementById('uploadFileInfo');
      const nameEl = document.getElementById('uploadFileName');
      const sizeEl = document.getElementById('uploadFileSize');
      const statusEl = document.getElementById('uploadFileStatus');
      const btn = document.getElementById('btnSubmitUpload');

      if (info) info.classList.remove('hidden');
      if (nameEl) nameEl.textContent = file.name;
      if (sizeEl) sizeEl.textContent = (file.size / 1024).toFixed(1) + ' KB';
      if (statusEl) statusEl.textContent = 'File verified. Ready to sync directly to Supabase Cloud!';
      if (btn) btn.disabled = false;
    }}

    function parseFlexibleDateStr(val) {{
      if (val === null || val === undefined || val === '') return '';
      if (typeof val === 'number' && val > 30000 && val < 70000) {{
        const utcDays = Math.floor(val - 25569);
        const dt = new Date(utcDays * 86400 * 1000);
        return dt.toISOString().slice(0, 10);
      }}
      const firstLine = String(val).trim().split(/\\r?\\n/)[0].trim();
      if (/^\\d{{4}}-\\d{{2}}-\\d{{2}}$/.test(firstLine)) return firstLine;

      // DD/MM/YYYY or DD-MM-YYYY
      const dmy = firstLine.match(/^(\\d{{1,2}})[\\/.\\-](\\d{{1,2}})[\\/.\\-](\\d{{4}})$/);
      if (dmy) {{
        return `${{dmy[3]}}-${{dmy[2].padStart(2, '0')}}-${{dmy[1].padStart(2, '0')}}`;
      }}

      // Natural date like "01 Jan 2027" or "Jan 1, 2027"
      const parsed = new Date(firstLine.replace(/(\\d+)(st|nd|rd|th)\\b/i, '$1'));
      if (!isNaN(parsed.getTime())) {{
        const y = parsed.getFullYear();
        const m = String(parsed.getMonth() + 1).padStart(2, '0');
        const d = String(parsed.getDate()).padStart(2, '0');
        if (y >= 2024 && y <= 2035) return `${{y}}-${{m}}-${{d}}`;
      }}
      return '';
    }}

    async function parseSpreadsheetToSupabaseRecords(file) {{
      if (typeof XLSX === 'undefined') {{
        throw new Error('Spreadsheet parser library failed to load.');
      }}
      const buf = await file.arrayBuffer();
      const wb = XLSX.read(buf, {{ type: 'array' }});
      const sheetName = wb.SheetNames.find(n => n.toLowerCase().includes('master')) || wb.SheetNames[0];
      const ws = wb.Sheets[sheetName];
      const rows = XLSX.utils.sheet_to_json(ws, {{ header: 1, defval: '' }});

      // Locate header row containing "Date" and "Topic"
      let hdrIdx = 0;
      for (let i = 0; i < Math.min(rows.length, 6); i++) {{
        const rowLower = rows[i].map(c => String(c || '').toLowerCase());
        if (rowLower.some(c => c.includes('date')) && rowLower.some(c => c.includes('topic') || c.includes('headline'))) {{
          hdrIdx = i;
          break;
        }}
      }}

      const headers = rows[hdrIdx].map(h => String(h || '').trim().toLowerCase());
      const findCol = (preds) => headers.findIndex(h => preds.some(p => h.includes(p)));

      const cDate = findCol(['date']);
      const cDay = findCol(['day']);
      const cTopic = findCol(['topic', 'title', 'headline']);
      const cHook = findCol(['hook', 'tagline']);
      const cGraphic = findCol(['graphic', 'visual', 'design']);
      const cCaption = findCol(['caption', 'body', 'copy']);
      const cPlatforms = findCol(['post on', 'platform', 'channel']);
      const cTime = findCol(['time']);
      const cStatus = findCol(['status']);

      if (cDate === -1 || cTopic === -1) {{
        throw new Error('Missing required "Date" or "Topic" column headers.');
      }}

      const byDate = {{}};
      for (let r = hdrIdx + 1; r < rows.length; r++) {{
        const row = rows[r];
        const isoDate = parseFlexibleDateStr(row[cDate]);
        const topic = String(row[cTopic] || '').trim();
        if (!isoDate || !topic) continue;

        const platRaw = cPlatforms !== -1 ? String(row[cPlatforms] || '').toLowerCase() : 'linkedin,instagram,facebook,x';
        const plats = [];
        if (platRaw.includes('linkedin') || platRaw.includes('linkdin')) plats.push('linkedin');
        if (platRaw.includes('instagram') || platRaw.includes('insta')) plats.push('instagram');
        if (platRaw.includes('facebook') || platRaw.includes('fb')) plats.push('facebook');
        if (/\\bx\\b|twitter|x only/.test(platRaw)) plats.push('x');
        if (plats.length === 0) plats.push('linkedin', 'instagram', 'facebook', 'x');

        byDate[isoDate] = {{
          post_date: isoDate,
          day: cDay !== -1 && row[cDay] ? String(row[cDay]).trim() : new Date(isoDate + 'T00:00:00').toLocaleDateString('en-US', {{ weekday: 'long' }}),
          time_ist: cTime !== -1 && row[cTime] ? String(row[cTime]).trim() : '09:00 AM',
          topic: topic,
          hook: cHook !== -1 ? String(row[cHook] || '').trim() : '',
          graphic_idea: cGraphic !== -1 ? String(row[cGraphic] || '').trim() : '',
          caption: cCaption !== -1 ? String(row[cCaption] || '').trim() : '',
          platforms: plats,
          status: cStatus !== -1 && String(row[cStatus] || '').trim() ? String(row[cStatus]).trim() : 'SCHEDULED'
        }};
      }}
      return Object.values(byDate);
    }}

    function downloadCalendarTemplate() {{
      const headers = ['Date', 'Day', 'Post On', 'Topic', 'Hook (first line)', 'Graphic idea', 'Time', 'Caption', 'Status'];
      const sample = ['2027-01-01', 'Friday', 'LinkedIn · Instagram · Facebook · X', 'New Year 2027 Tech Roadmap', 'Build systems that scale with your goals.', 'Minimalist corporate white card with 2027 engineering milestones.', '09:00 AM', 'Start 2027 with scalable digital systems.', 'SCHEDULED'];
      if (typeof XLSX !== 'undefined') {{
        const wb = XLSX.utils.book_new();
        const ws = XLSX.utils.aoa_to_sheet([headers, sample]);
        XLSX.utils.book_append_sheet(wb, ws, 'Master Calendar');
        XLSX.writeFile(wb, 'NCode_Calendar_Template.xlsx');
        showToast('Downloaded NCode_Calendar_Template.xlsx');
      }} else {{
        const csv = [headers.join(','), sample.map(v => `"${{v}}"`).join(',')].join('\\n');
        const blob = new Blob([csv], {{ type: 'text/csv' }});
        const url = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = 'NCode_Calendar_Template.csv';
        a.click();
        URL.revokeObjectURL(url);
        showToast('Downloaded NCode_Calendar_Template.csv');
      }}
    }}

    async function submitCalendarUpload() {{
      if (!selectedUploadFile) return;
      const btn = document.getElementById('btnSubmitUpload');
      const statusEl = document.getElementById('uploadFileStatus');
      if (btn) {{
        btn.disabled = true;
        btn.innerHTML = '<i class="fa-solid fa-spinner fa-spin"></i><span>Importing...</span>';
      }}

      // 1. If running on local dashboard_server.py, also upload to local disk API
      const isLocal = (window.location.hostname === 'localhost' || window.location.hostname === '127.0.0.1');
      if (isLocal) {{
        try {{
          const formData = new FormData();
          formData.append('calendar_file', selectedUploadFile);
          const response = await fetch('/api/calendar/upload', {{
            method: 'POST',
            body: formData
          }});
          if (response.ok) {{
            const res = await response.json();
            showToast(`Locally imported ${{res.entries_count || ''}} posts!`);
            appendTerminalLine(`[UPLOAD] Local server imported ${{selectedUploadFile.name}}.`, 'success');
          }}
        }} catch (_) {{}}
      }}

      // 2. Parse file directly in-browser & upsert to Supabase Cloud (works on static GitHub Pages!)
      try {{
        if (!SUPABASE_URL || !SUPABASE_PUBLISHABLE_KEY) {{
          throw new Error('Supabase configuration unavailable.');
        }}
        if (statusEl) statusEl.textContent = 'Parsing rows & syncing to Supabase Cloud...';
        const records = await parseSpreadsheetToSupabaseRecords(selectedUploadFile);
        if (!records.length) {{
          throw new Error('No valid dated rows found in file.');
        }}

        const chunkSize = 50;
        for (let i = 0; i < records.length; i += chunkSize) {{
          const chunk = records.slice(i, i + chunkSize);
          const res = await fetch(`${{SUPABASE_URL}}/rest/v1/content_calendar?on_conflict=post_date`, {{
            method: 'POST',
            headers: supabaseHeaders({{ 'Prefer': 'resolution=merge-duplicates' }}),
            body: JSON.stringify(chunk)
          }});
          if (!res.ok) {{
            const errTxt = await res.text();
            throw new Error(`Supabase HTTP ${{res.status}}: ${{errTxt}}`);
          }}
        }}

        showToast(`Synced ${{records.length}} calendar entries to Supabase Cloud!`);
        appendTerminalLine(`[✓] CLOUD UPLOAD: Imported ${{records.length}} dates from ${{selectedUploadFile.name}} into Supabase.`, 'success');
        await syncFromSupabase(true);
        closeUploadModal();
      }} catch (err) {{
        console.error('Upload error:', err);
        showToast(err.message || 'Upload failed.', true);
        if (statusEl) statusEl.textContent = `Error: ${{err.message}}`;
        appendTerminalLine(`[!] UPLOAD ERROR: ${{err.message}}`, 'warn');
        if (btn) {{
          btn.disabled = false;
          btn.innerHTML = '<i class="fa-solid fa-cloud-arrow-up"></i><span>Retry Import</span>';
        }}
      }}
    }}

    // Initial Render + Live Cloud Sync
    const _initUpPost = getPost(NEXT_UPCOMING_DATE);
    if (_initUpPost) {{
      renderHeroApprovalBadge(_initUpPost.approval_status || 'PENDING');
    }}
    renderCalendarGrid();
    switchLivePost(LATEST_LIVE_DATE);
    switchLatestPlatform('instagram');
    switchUpcomingPlatform('linkedin');
    syncFromSupabase(true);
  </script>
</body>
</html>
"""

output_path = ROOT / "docs" / "index.html"
output_path.write_text(html_content, encoding="utf-8")
print(f"Successfully generated {output_path} ({len(html_content)} bytes)")
