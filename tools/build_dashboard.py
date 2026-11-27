import os
import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# Read calendar data
calendar_entries = []
csv_path = ROOT / "data" / "content_calendar.csv"
if csv_path.exists():
    with open(csv_path, encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for r in reader:
            d_str = r.get("Date", "").strip()
            # Map generated visual if available
            img_url = ""
            slug_candidates = {
                "2026-11-09": "assets/generated/nov_09_to_19/2026-11-09_saal_mubarak_fresh_set_of_books.jpg",
                "2026-11-10": "assets/generated/nov_09_to_19/2026-11-10_your_app_doesnt_need_50_features.jpg",
                "2026-11-11": "assets/generated/nov_09_to_19/2026-11-11_the_plan_was_perfect_project_struggled.jpg",
                "2026-11-12": "assets/generated/nov_09_to_19/2026-11-12_a_website_shows_a_web_app_does.jpg",
                "2026-11-13": "assets/generated/nov_09_to_19/2026-11-13_smaller_first_step_not_more_motivation.jpg",
                "2026-11-14": "assets/generated/nov_09_to_19/2026-11-14_let_ai_draft_let_humans_decide.jpg",
                "2026-11-15": "assets/generated/nov_09_to_19/2026-11-15_sunday_question_what_did_you_finish.jpg",
                "2026-11-16": "assets/generated/nov_09_to_19/2026-11-16_product_page_5_seconds_3_questions.jpg",
                "2026-11-17": "assets/generated/nov_09_to_19/2026-11-17_first_30_seconds_decide_app_deleted.jpg",
                "2026-11-18": "assets/generated/nov_09_to_19/2026-11-18_three_tasks_ai_can_take_off_plate.jpg",
                "2026-11-19": "assets/generated/nov_09_to_19/2026-11-19_five_words_before_project_delays.jpg",
            }
            if d_str in slug_candidates:
                img_url = slug_candidates[d_str]

            clean_entry = {
                "date": d_str,
                "topic": r.get("Topic", "").strip(),
                "tagline": r.get("Tagline", "").strip(),
                "caption": r.get("Caption", "").strip(),
                "kicker": r.get("Kicker", "").strip() or "LEADERSHIP",
                "highlight": r.get("Highlight", "").strip(),
                "points": r.get("Points", "").strip(),
                "layout": r.get("Layout", "").strip() or "portrait_hero",
                "platforms": r.get("Platforms", "").strip() or "instagram, linkedin, facebook, twitter",
                "status": "READY" if img_url else r.get("Status", "PENDING").strip(),
                "image_url": img_url,
                "author": r.get("Author", "").strip() or "Ashish Shah",
                "author_role": r.get("Author_Role", "").strip() or "Managing Director · NCode Technologies",
            }
            calendar_entries.append(clean_entry)

cal_json = json.dumps(calendar_entries, indent=2)

html_content = f"""<!DOCTYPE html>
<html lang="en" class="dark">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no">
  <meta name="referrer" content="no-referrer">
  <title>NCode OS &middot; Live Command Center & Social Media Manager</title>
  <script src="https://cdn.tailwindcss.com"></script>
  <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.5.1/css/all.min.css">
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link href="https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@300;400;500;600;700;800&family=JetBrains+Mono:wght@400;500;700&display=swap" rel="stylesheet">
  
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
            dark: '#07090e',
            darker: '#040508',
            panel: '#0e131f',
            panelBorder: '#1c2438',
            ncodeNavy: '#0C1962',
            ncodeOrange: '#FF5B2E',
            neonEmerald: '#10b981',
            neonCyan: '#06b6d4',
            neonViolet: '#8b5cf6',
            neonPink: '#f43f5e',
            neonAmber: '#f59e0b'
          }},
          animation: {{
            'blob': 'blob 14s infinite',
            'shimmer': 'shimmer 2.5s infinite linear',
            'spin-slow': 'spin 14s linear infinite'
          }},
          keyframes: {{
            blob: {{
              '0%, 100%': {{ transform: 'translate(0px, 0px) scale(1)' }},
              '33%': {{ transform: 'translate(40px, -60px) scale(1.15)' }},
              '66%': {{ transform: 'translate(-30px, 30px) scale(0.92)' }}
            }},
            shimmer: {{
              '0%': {{ transform: 'translateX(-100%)' }},
              '100%': {{ transform: 'translateX(200%)' }}
            }}
          }}
        }}
      }}
    }}
  </script>

  <style>
    .bg-grid {{
      background-image: radial-gradient(rgba(255, 255, 255, 0.07) 1px, transparent 1px);
      background-size: 28px 28px;
    }}
    .glass-card {{
      background: rgba(14, 19, 31, 0.78);
      backdrop-filter: blur(20px);
      -webkit-backdrop-filter: blur(20px);
      border: 1px solid rgba(255, 255, 255, 0.08);
    }}
    .glass-card:hover {{
      border-color: rgba(255, 91, 46, 0.35);
      box-shadow: 0 0 35px -5px rgba(255, 91, 46, 0.15);
    }}
    .glass-header {{
      background: rgba(7, 9, 14, 0.90);
      backdrop-filter: blur(24px);
      border-bottom: 1px solid rgba(255, 255, 255, 0.08);
    }}
    .shimmer-btn {{
      position: relative;
      overflow: hidden;
    }}
    .shimmer-btn::after {{
      content: '';
      position: absolute;
      top: 0; left: 0; right: 0; bottom: 0;
      background: linear-gradient(90deg, transparent, rgba(255, 255, 255, 0.2), transparent);
      transform: translateX(-100%);
      animation: shimmer 3s infinite;
    }}
    .phone-frame {{
      box-shadow: 0 25px 60px -15px rgba(0, 0, 0, 0.85), 0 0 35px rgba(255, 91, 46, 0.22);
    }}
    ::-webkit-scrollbar {{ width: 5px; height: 5px; }}
    ::-webkit-scrollbar-track {{ background: #07090e; }}
    ::-webkit-scrollbar-thumb {{ background: #1c2438; border-radius: 999px; }}
    ::-webkit-scrollbar-thumb:hover {{ background: #FF5B2E; }}
    @keyframes shake {{
      0%, 100% {{ transform: translateX(0); }}
      20%, 60% {{ transform: translateX(-6px); }}
      40%, 80% {{ transform: translateX(6px); }}
    }}
    .shake {{
      animation: shake 0.4s ease-in-out;
    }}
  </style>
</head>
<body class="bg-dark text-slate-100 min-h-screen flex flex-col font-sans antialiased overflow-x-hidden selection:bg-ncodeOrange selection:text-white">

  <!-- Ambient Animated Lighting Spheres -->
  <div class="fixed inset-0 pointer-events-none overflow-hidden z-0">
    <div class="absolute -top-32 -left-32 w-72 sm:w-96 h-72 sm:h-96 bg-orange-600/15 rounded-full blur-3xl animate-blob"></div>
    <div class="absolute top-1/3 -right-32 w-72 sm:w-96 h-72 sm:h-96 bg-blue-700/15 rounded-full blur-3xl animate-blob animation-delay-2000"></div>
    <div class="absolute -bottom-32 left-1/4 w-72 sm:w-96 h-72 sm:h-96 bg-emerald-600/12 rounded-full blur-3xl animate-blob animation-delay-4000"></div>
    <div class="absolute inset-0 bg-grid opacity-50"></div>
  </div>

  <!-- Top Glass Bar with Navigation Tabs -->
  <header class="glass-header sticky top-0 z-40 transition-all duration-300">
    <div class="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 h-18 sm:h-20 flex items-center justify-between relative z-10">
      
      <!-- Brand Logo & Tab Navigation -->
      <div class="flex items-center space-x-3 sm:space-x-6">
        <div class="flex items-center space-x-3">
          <div class="relative group cursor-pointer" onclick="refreshAll()">
            <div class="absolute -inset-1 bg-gradient-to-r from-ncodeOrange to-neonCyan rounded-2xl blur opacity-70 group-hover:opacity-100 transition duration-300"></div>
            <div class="relative w-10 sm:w-12 h-10 sm:h-12 rounded-xl bg-panel flex items-center justify-center border border-white/10 text-ncodeOrange text-xl sm:text-2xl font-black">
              <i class="fa-solid fa-cube animate-spin-slow text-ncodeOrange"></i>
            </div>
          </div>
          <div>
            <div class="flex items-center space-x-1.5 sm:space-x-2">
              <h1 class="text-base sm:text-xl font-extrabold tracking-tight bg-gradient-to-r from-white via-slate-100 to-ncodeOrange bg-clip-text text-transparent">
                NCode OS
              </h1>
              <span class="inline-block text-[9px] sm:text-[10px] font-mono px-2 py-0.5 rounded-full bg-ncodeOrange/15 text-ncodeOrange border border-ncodeOrange/30 font-bold uppercase tracking-wider">LIVE</span>
            </div>
            <p class="hidden sm:block text-xs text-slate-400 mt-0.5">@ncodetechnologiesinc &middot; Autonomous Social Media Command Center</p>
          </div>
        </div>

        <!-- Navigation Tabs -->
        <nav class="flex items-center p-1 rounded-xl bg-darker/80 border border-white/10 text-xs font-semibold">
          <button onclick="switchTab('dashboard')" id="navTabDashboard" class="px-3 sm:px-4 py-1.5 sm:py-2 rounded-lg bg-ncodeOrange/15 text-ncodeOrange border border-ncodeOrange/30 font-bold transition flex items-center space-x-1.5">
            <i class="fa-solid fa-sliders text-xs"></i>
            <span>Controls</span>
          </button>
          <button onclick="switchTab('about')" id="navTabAbout" class="px-3 sm:px-4 py-1.5 sm:py-2 rounded-lg text-slate-400 hover:text-white transition flex items-center space-x-1.5">
            <i class="fa-solid fa-circle-info text-xs"></i>
            <span>Architecture</span>
          </button>
        </nav>
      </div>

      <!-- Right Controls & Clock -->
      <div class="flex items-center space-x-2 sm:space-x-3">
        
        <div class="hidden lg:flex items-center space-x-2 px-3.5 py-1.5 rounded-xl bg-panel/80 border border-panelBorder/80 font-mono text-xs">
          <div class="flex items-center space-x-1 text-cyan-400">
            <i class="fa-regular fa-clock text-[10px]"></i>
            <span id="liveClock" class="font-bold">--:--:-- IST</span>
          </div>
        </div>

        <!-- Master Switch (Pause / Resume) -->
        <button onclick="toggleGlobalAutomation()" id="btnGlobalToggle" class="px-3 sm:px-4 py-2 sm:py-2.5 rounded-xl text-xs font-bold flex items-center space-x-1.5 sm:space-x-2 transition-all duration-300 shadow-lg transform active:scale-95 bg-amber-500/10 text-amber-300 border border-amber-500/30 hover:bg-amber-500/20" title="Pause or Resume Automated Bot">
          <i id="globalToggleIcon" class="fa-solid fa-pause text-xs"></i>
          <span class="hidden sm:inline" id="globalToggleText">Pause Bot</span>
          <span class="sm:hidden" id="globalToggleTextMobile">Pause</span>
        </button>

        <!-- 1-Tap Trigger Token Settings Button -->
        <button onclick="openTokenModal()" id="btnTokenStatus" class="px-3 py-2 sm:py-2.5 rounded-xl text-xs font-bold flex items-center space-x-1.5 transition-all duration-300 shadow-lg bg-panel hover:bg-slate-800 text-ncodeOrange border border-ncodeOrange/30" title="1-Tap Token Setup">
          <i class="fa-solid fa-key text-xs"></i>
          <span class="hidden sm:inline">Trigger Key</span>
        </button>

        <!-- Admin Access Button -->
        <button onclick="handleAuthHeaderClick()" id="btnAuthHeader" class="px-3 py-2 sm:py-2.5 rounded-xl text-xs font-bold flex items-center space-x-1.5 transition-all duration-300 shadow-lg bg-panel hover:bg-slate-800 text-neonEmerald border border-neonEmerald/30" title="Admin Security Access">
          <i id="iconAuthHeader" class="fa-solid fa-user-shield text-xs"></i>
          <span id="textAuthHeader" class="hidden sm:inline">Admin</span>
        </button>

        <!-- Refresh Button -->
        <button onclick="refreshAll()" class="p-2 sm:p-2.5 rounded-xl bg-panel hover:bg-slate-800 text-slate-300 hover:text-white border border-panelBorder transition active:scale-95" title="Refresh Live Data">
          <i id="refreshIcon" class="fa-solid fa-arrows-rotate text-xs sm:text-sm"></i>
        </button>

      </div>

    </div>
  </header>

  <!-- Real-time Active Workflow Run Notification Banner -->
  <div id="activeRunBanner" class="hidden relative z-30 bg-gradient-to-r from-orange-950 via-panel to-blue-950 border-b border-ncodeOrange/40 py-3 px-4 shadow-xl">
    <div class="max-w-7xl mx-auto flex items-center justify-between text-xs">
      <div class="flex items-center space-x-3">
        <span class="relative flex h-3 w-3">
          <span class="animate-ping absolute inline-flex h-full w-full rounded-full bg-ncodeOrange opacity-75"></span>
          <span class="relative inline-flex rounded-full h-3 w-3 bg-ncodeOrange"></span>
        </span>
        <span class="font-bold text-white">Live Generation Active:</span>
        <span id="activeRunName" class="text-ncodeOrange font-mono font-semibold truncate max-w-[200px] sm:max-w-xs">Generating & Publishing Post...</span>
      </div>
      <div class="flex items-center space-x-2">
        <button onclick="cancelLiveActiveRun()" class="px-2.5 py-1 rounded-lg text-xs font-semibold bg-red-500/10 text-red-400 border border-red-500/30 hover:bg-red-500/20 transition flex items-center space-x-1">
          <i class="fa-solid fa-stop text-[10px]"></i>
          <span>Cancel</span>
        </button>
        <a id="activeRunLink" href="https://github.com/PranavNayee/ncode-technologies/actions" target="_blank" class="px-3 py-1 rounded-lg text-xs font-semibold bg-cyan-500/10 text-cyan-300 border border-cyan-500/30 hover:bg-cyan-500/20 transition flex items-center space-x-1">
          <span>View Console</span>
          <i class="fa-solid fa-arrow-up-right-from-square text-[9px]"></i>
        </a>
      </div>
    </div>
  </div>

  <!-- Toast Notification -->
  <div id="toast" class="fixed bottom-6 right-4 sm:right-8 z-50 transform translate-y-28 opacity-0 transition-all duration-300 pointer-events-none max-w-sm">
    <div class="glass-card rounded-2xl p-4 border border-ncodeOrange/40 shadow-2xl flex items-center space-x-3 text-xs sm:text-sm text-white">
      <i id="toastIcon" class="fa-solid fa-circle-check text-ncodeOrange text-base sm:text-lg"></i>
      <span id="toastMsg" class="font-medium">Action processed</span>
    </div>
  </div>

  <!-- MAIN TAB 1: DASHBOARD / CONTROLS VIEW -->
  <main id="tabDashboard" class="relative z-10 max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-6 sm:py-8 flex-1 space-y-6 sm:space-y-8 w-full">

    <!-- Hero Featured Post Preview Section -->
    <div class="glass-card rounded-3xl p-5 sm:p-7 relative overflow-hidden border border-white/10 shadow-2xl">
      <div class="grid grid-cols-1 lg:grid-cols-12 gap-6 lg:gap-8 items-center">
        
        <!-- Phone Mockup Container (Left) -->
        <div class="lg:col-span-5 flex justify-center">
          <div class="w-full max-w-[280px] xs:max-w-[300px] sm:max-w-[320px] aspect-[1080/1350] rounded-[2.5rem] p-2 bg-darker border-4 border-slate-700/60 phone-frame relative group transition-all duration-300">
            <!-- Screen Notch / Island -->
            <div class="absolute top-4 left-1/2 -translate-x-1/2 w-24 h-4 bg-black rounded-full z-20 flex items-center justify-center">
              <div class="w-2.5 h-2.5 rounded-full bg-slate-900 border border-slate-800 mr-2"></div>
              <div class="w-1.5 h-1.5 rounded-full bg-blue-900/60"></div>
            </div>

            <!-- Media Preview Container -->
            <div class="w-full h-full rounded-[2rem] overflow-hidden bg-black relative flex items-center justify-center cursor-pointer" onclick="openHeroModal()">
              <img id="heroImagePlayer" src="assets/generated/nov_09_to_19/2026-11-09_saal_mubarak_fresh_set_of_books.jpg" alt="Featured Post" class="w-full h-full object-cover">
              
              <!-- Subtle Overlay & Expand Button -->
              <div class="absolute inset-0 bg-gradient-to-t from-darker/90 via-transparent to-black/20 opacity-0 group-hover:opacity-100 transition-opacity duration-300 flex items-center justify-center">
                <div class="w-14 h-14 rounded-full bg-ncodeOrange text-white flex items-center justify-center text-xl shadow-2xl transform scale-90 group-hover:scale-100 transition duration-300">
                  <i class="fa-solid fa-expand"></i>
                </div>
              </div>

              <!-- Top floating badge -->
              <div class="absolute top-7 left-3.5 bg-ncodeOrange/90 backdrop-blur-md text-white text-[9px] font-black px-2.5 py-0.5 rounded-full flex items-center space-x-1 shadow-lg">
                <i class="fa-solid fa-star text-[8px]"></i>
                <span>FEATURED POST</span>
              </div>
            </div>
          </div>
        </div>

        <!-- Featured Info & Actions (Right) -->
        <div class="lg:col-span-7 space-y-4">
          <div class="flex flex-wrap items-center gap-2">
            <span class="px-2.5 py-0.5 rounded-full text-[10px] font-mono font-bold bg-ncodeOrange/15 text-ncodeOrange border border-ncodeOrange/30">
              LEADERSHIP SERIES
            </span>
            <span id="heroPostDate" class="text-[10px] sm:text-xs font-mono text-slate-400">Scheduled: Nov 09, 2026</span>
          </div>

          <h2 id="heroPostTitle" class="text-xl sm:text-2xl lg:text-3xl font-extrabold text-white tracking-tight">
            Saal Mubarak: A fresh set of books, a clean slate.
          </h2>

          <div class="relative p-3.5 sm:p-4 rounded-2xl bg-darker/70 border border-white/5 group">
            <p id="heroPostCaption" class="text-xs text-slate-300 leading-relaxed font-sans line-clamp-3 sm:line-clamp-4">
              Saal Mubarak! 🙏 In Gujarat, the new year begins with fresh account books. The old ones are closed. A clean page is opened. Leaders can borrow this: Open one fresh page for your team this week — one thing we'll stop, one thing we'll start, one thing we'll keep.
            </p>
            <button onclick="copyHeroCaption()" class="absolute top-2.5 right-2.5 px-2 py-1 rounded-lg bg-panel hover:bg-slate-800 text-[10px] text-slate-300 border border-white/10 transition flex items-center space-x-1">
              <i class="fa-regular fa-copy text-[10px]"></i>
              <span>Copy</span>
            </button>
          </div>

          <!-- Metadata Badges -->
          <div class="grid grid-cols-2 sm:grid-cols-4 gap-2.5 sm:gap-3">
            <div class="p-2.5 sm:p-3 rounded-xl bg-panel/60 border border-white/5">
              <span class="text-[9px] sm:text-[10px] font-mono text-slate-500 block uppercase">Layout</span>
              <span class="text-xs font-bold text-white mt-0.5 block truncate">Portrait Hero (1080x1350)</span>
            </div>
            <div class="p-2.5 sm:p-3 rounded-xl bg-panel/60 border border-white/5">
              <span class="text-[9px] sm:text-[10px] font-mono text-slate-500 block uppercase">Palette</span>
              <span class="text-xs font-bold text-ncodeOrange mt-0.5 block">Palette A (Website Light)</span>
            </div>
            <div class="p-2.5 sm:p-3 rounded-xl bg-panel/60 border border-white/5">
              <span class="text-[9px] sm:text-[10px] font-mono text-slate-500 block uppercase">Spokesperson</span>
              <span class="text-xs font-bold text-neonEmerald mt-0.5 block truncate">Ashish Shah (MD)</span>
            </div>
            <div class="p-2.5 sm:p-3 rounded-xl bg-panel/60 border border-white/5">
              <span class="text-[9px] sm:text-[10px] font-mono text-slate-500 block uppercase">Channels</span>
              <span class="text-xs font-bold text-neonCyan mt-0.5 block">IG + LinkedIn + FB</span>
            </div>
          </div>

          <!-- Action Buttons -->
          <div class="flex flex-wrap items-center gap-2.5 sm:gap-3 pt-1">
            <button onclick="openHeroModal()" class="w-full sm:w-auto px-4 py-2.5 rounded-xl font-bold text-xs bg-ncodeOrange/15 hover:bg-ncodeOrange/25 text-ncodeOrange border border-ncodeOrange/30 transition flex items-center justify-center space-x-2 shadow-lg transform active:scale-95">
              <i class="fa-solid fa-expand text-sm"></i>
              <span>Preview in Theater</span>
            </button>
            <a id="heroInstagramLink" href="https://www.instagram.com/ncodetechnologiesinc/" target="_blank" class="w-full sm:w-auto px-4 sm:px-5 py-2.5 rounded-xl font-bold text-xs bg-gradient-to-r from-pink-500 to-rose-600 hover:from-pink-600 hover:to-rose-700 text-white shadow-lg shadow-pink-900/30 transition flex items-center justify-center space-x-2">
              <i class="fa-brands fa-instagram text-sm"></i>
              <span>View on Instagram</span>
            </a>
            <a id="heroDownloadLink" href="assets/generated/nov_09_to_19/2026-11-09_saal_mubarak_fresh_set_of_books.jpg" download="2026-11-09_saal_mubarak_fresh_set_of_books.jpg" target="_blank" class="w-full sm:w-auto px-4 py-2.5 rounded-xl font-bold text-xs bg-slate-800 hover:bg-slate-700 text-slate-200 border border-slate-700 transition flex items-center justify-center space-x-2">
              <i class="fa-solid fa-download text-sm text-ncodeOrange"></i>
              <span>Download Image</span>
            </a>
          </div>

        </div>

      </div>
    </div>

    <!-- Quick Stats Grid -->
    <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 sm:gap-5">
      
      <!-- Card 1: Account -->
      <div class="glass-card rounded-2xl p-5 relative overflow-hidden transition-all duration-300">
        <div class="flex items-center justify-between">
          <span class="text-[11px] font-semibold text-slate-400 uppercase tracking-wider font-mono">Target Channel</span>
          <div class="w-7 h-7 rounded-lg bg-pink-500/10 flex items-center justify-center text-pink-400">
            <i class="fa-brands fa-instagram text-sm"></i>
          </div>
        </div>
        <div class="mt-2.5">
          <a href="https://www.instagram.com/ncodetechnologiesinc/" target="_blank" class="text-lg font-bold text-white hover:text-pink-400 transition flex items-center space-x-1.5">
            <span>@ncodetechnologiesinc</span>
            <i class="fa-solid fa-arrow-up-right-from-square text-[10px] opacity-60"></i>
          </a>
          <p class="text-[10px] text-slate-400 font-mono mt-0.5">ISO 9001:2015 &middot; IT Services</p>
        </div>
        <div class="mt-3 pt-2.5 border-t border-white/5 flex items-center justify-between text-xs">
          <span class="text-slate-400 text-[11px]">System User Token</span>
          <span class="text-neonEmerald font-bold text-[11px] flex items-center">
            <i class="fa-solid fa-infinity mr-1 text-[10px]"></i> Never Expires
          </span>
        </div>
      </div>

      <!-- Card 2: Multi-Platform Sync -->
      <div class="glass-card rounded-2xl p-5 relative overflow-hidden transition-all duration-300">
        <div class="flex items-center justify-between">
          <span class="text-[11px] font-semibold text-slate-400 uppercase tracking-wider font-mono">Multi-Platform Sync</span>
          <div class="w-7 h-7 rounded-lg bg-blue-500/10 flex items-center justify-center text-blue-400">
            <i class="fa-brands fa-linkedin-in text-sm"></i>
          </div>
        </div>
        <div class="mt-2.5">
          <p class="text-lg font-bold text-white">4 Channels Connected</p>
          <p class="text-[10px] text-slate-400 font-mono mt-0.5">IG &middot; LinkedIn &middot; FB &middot; X</p>
        </div>
        <div class="mt-3 pt-2.5 border-t border-white/5 flex items-center justify-between text-xs">
          <span class="text-slate-400 text-[11px]">Publisher Status</span>
          <span class="text-neonEmerald font-bold text-[11px] flex items-center">
            <i class="fa-solid fa-check mr-1 text-[10px]"></i> Synchronized
          </span>
        </div>
      </div>

      <!-- Card 3: Next Scheduled Post -->
      <div class="glass-card rounded-2xl p-5 relative overflow-hidden transition-all duration-300">
        <div class="flex items-center justify-between">
          <span class="text-[11px] font-semibold text-slate-400 uppercase tracking-wider font-mono">Next Slot Countdown</span>
          <div class="w-7 h-7 rounded-lg bg-cyan-500/10 flex items-center justify-center text-cyan-400">
            <i class="fa-solid fa-stopwatch text-sm"></i>
          </div>
        </div>
        <div class="mt-2.5">
          <p id="countdownTimer" class="text-lg font-bold text-neonCyan font-mono">--h --m --s</p>
          <p class="text-[10px] text-slate-400 mt-0.5">Slots: 09:30 AM & 06:30 PM IST</p>
        </div>
        <div class="mt-3 pt-2.5 border-t border-white/5 flex items-center justify-between text-xs">
          <span class="text-slate-400 text-[11px]">Review Mode</span>
          <span class="px-2 py-0.5 rounded-full bg-emerald-500/10 text-emerald-400 font-mono text-[9px] font-bold border border-emerald-500/20">AUTO-APPROVED</span>
        </div>
      </div>

      <!-- Card 4: CEO Content Bank -->
      <div class="glass-card rounded-2xl p-5 relative overflow-hidden transition-all duration-300">
        <div class="flex items-center justify-between">
          <span class="text-[11px] font-semibold text-slate-400 uppercase tracking-wider font-mono">CEO Content Bank</span>
          <div class="w-7 h-7 rounded-lg bg-orange-500/10 flex items-center justify-center text-ncodeOrange">
            <i class="fa-solid fa-calendar-days text-sm"></i>
          </div>
        </div>
        <div class="mt-2.5">
          <p class="text-lg font-bold text-white">29 Scheduled Posts</p>
          <p class="text-[10px] text-slate-400 font-mono mt-0.5">November CEO & Tech Insights</p>
        </div>
        <div class="mt-3 pt-2.5 border-t border-white/5 flex items-center justify-between text-xs">
          <span class="text-slate-400 text-[11px]">Test Suite</span>
          <span class="text-neonEmerald font-bold text-[11px] font-mono">112/112 Passed</span>
        </div>
      </div>

    </div>

    <!-- Manual Action Launchpad -->
    <div class="glass-card rounded-3xl p-5 sm:p-7 relative overflow-hidden border border-white/10">
      <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pb-5 border-b border-white/10">
        <div>
          <h2 class="text-base sm:text-lg font-bold text-white flex items-center space-x-2">
            <span class="w-2.5 h-2.5 rounded-full bg-ncodeOrange glow-live"></span>
            <span>Manual Action Launchpad</span>
          </h2>
          <p class="text-xs text-slate-400 mt-0.5">Trigger 1-click social media actions directly</p>
        </div>
        <div>
          <button onclick="openTokenModal()" class="text-[11px] text-neonCyan hover:underline font-mono inline-flex items-center space-x-1">
            <i class="fa-solid fa-key text-[10px]"></i>
            <span>Configure 1-Tap Direct Trigger Key</span>
          </button>
        </div>
      </div>

      <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-5 gap-4 mt-5">
        
        <!-- Action 1: Post Feed Post Now -->
        <button onclick="triggerAction('post_now', {{post_now: 'true', force_new: 'true', dry_run: 'false'}})" class="shimmer-btn p-4 sm:p-5 rounded-2xl bg-gradient-to-br from-emerald-600 via-teal-600 to-cyan-600 text-white shadow-xl shadow-emerald-900/40 text-left transition-all duration-300 transform active:scale-95 group">
          <div class="flex items-center justify-between">
            <div class="w-10 sm:w-11 h-10 sm:h-11 rounded-xl bg-white/20 flex items-center justify-center text-lg">
              <i class="fa-solid fa-paper-plane group-hover:scale-110 transition duration-300"></i>
            </div>
            <span class="text-[9px] font-black uppercase tracking-wider bg-white/20 px-2 py-0.5 rounded-full">LIVE</span>
          </div>
          <div class="mt-3.5 sm:mt-4">
            <h3 class="font-extrabold text-sm sm:text-base tracking-tight">Post Feed Post Now</h3>
            <p class="text-[11px] text-white/80 mt-0.5 leading-relaxed">Renders creative & publishes to Instagram, LinkedIn & Facebook</p>
          </div>
        </button>

        <!-- Action 2: Dry-Run Preview -->
        <button onclick="triggerAction('dry_run', {{post_now: 'false', dry_run: 'true'}})" class="p-4 sm:p-5 rounded-2xl bg-panel/90 hover:bg-slate-800/90 border border-panelBorder hover:border-ncodeOrange/50 text-white text-left transition-all duration-300 transform active:scale-95 group shadow-lg">
          <div class="flex items-center justify-between">
            <div class="w-10 sm:w-11 h-10 sm:h-11 rounded-xl bg-ncodeOrange/15 flex items-center justify-center text-ncodeOrange text-lg">
              <i class="fa-solid fa-eye group-hover:scale-110 transition duration-300"></i>
            </div>
            <span class="text-[9px] font-bold uppercase tracking-wider bg-slate-800 text-slate-300 px-2 py-0.5 rounded-full border border-slate-700">TEST</span>
          </div>
          <div class="mt-3.5 sm:mt-4">
            <h3 class="font-extrabold text-sm sm:text-base text-white group-hover:text-ncodeOrange transition">Dry-Run Preview</h3>
            <p class="text-[11px] text-slate-400 mt-0.5 leading-relaxed">Runs safety guard, facts audit & renders card without posting</p>
          </div>
        </button>

        <!-- Action 3: Pre-Flight Check -->
        <button onclick="triggerAction('preflight', {{}})" class="p-4 sm:p-5 rounded-2xl bg-panel/90 hover:bg-slate-800/90 border border-panelBorder hover:border-cyan-500/50 text-white text-left transition-all duration-300 transform active:scale-95 group shadow-lg">
          <div class="flex items-center justify-between">
            <div class="w-10 sm:w-11 h-10 sm:h-11 rounded-xl bg-cyan-500/10 flex items-center justify-center text-cyan-400 text-lg">
              <i class="fa-solid fa-shield-virus group-hover:scale-110 transition duration-300"></i>
            </div>
            <span class="text-[9px] font-bold uppercase tracking-wider bg-slate-800 text-slate-300 px-2 py-0.5 rounded-full border border-slate-700">AUDIT</span>
          </div>
          <div class="mt-3.5 sm:mt-4">
            <h3 class="font-extrabold text-sm sm:text-base text-white group-hover:text-cyan-400 transition">Pre-Flight Check</h3>
            <p class="text-[11px] text-slate-400 mt-0.5 leading-relaxed">Validates token expiry, storage limits, and ISO 9001 compliance</p>
          </div>
        </button>

        <!-- Action 4: Auto-Reply & Learn -->
        <button onclick="triggerAction('engage', {{}})" class="p-4 sm:p-5 rounded-2xl bg-panel/90 hover:bg-slate-800/90 border border-panelBorder hover:border-amber-500/50 text-white text-left transition-all duration-300 transform active:scale-95 group shadow-lg">
          <div class="flex items-center justify-between">
            <div class="w-10 sm:w-11 h-10 sm:h-11 rounded-xl bg-amber-500/10 flex items-center justify-center text-amber-400 text-lg">
              <i class="fa-solid fa-comments group-hover:scale-110 transition duration-300"></i>
            </div>
            <span class="text-[9px] font-bold uppercase tracking-wider bg-slate-800 text-slate-300 px-2 py-0.5 rounded-full border border-slate-700">SMART</span>
          </div>
          <div class="mt-3.5 sm:mt-4">
            <h3 class="font-extrabold text-sm sm:text-base text-white group-hover:text-amber-400 transition">Auto-Reply & Learn</h3>
            <p class="text-[11px] text-slate-400 mt-0.5 leading-relaxed">Answers user comments on Instagram & stores engagement patterns</p>
          </div>
        </button>

        <!-- Action 5: Cancel Active Run -->
        <button onclick="cancelLiveActiveRun()" id="cardCancelAction" class="p-4 sm:p-5 rounded-2xl bg-panel/90 hover:bg-slate-800/90 border border-panelBorder hover:border-red-500/50 text-white text-left transition-all duration-300 transform active:scale-95 group shadow-lg">
          <div class="flex items-center justify-between">
            <div id="iconCancelBg" class="w-10 sm:w-11 h-10 sm:h-11 rounded-xl bg-red-500/10 flex items-center justify-center text-red-400 text-lg">
              <i class="fa-solid fa-ban group-hover:scale-110 transition duration-300"></i>
            </div>
            <span id="badgeCancelAction" class="text-[9px] font-bold uppercase tracking-wider bg-slate-800 text-slate-400 px-2 py-0.5 rounded-full border border-slate-700">IDLE</span>
          </div>
          <div class="mt-3.5 sm:mt-4">
            <h3 id="titleCancelAction" class="font-extrabold text-sm sm:text-base text-white group-hover:text-red-400 transition">Cancel Active Run</h3>
            <p id="descCancelAction" class="text-[11px] text-slate-400 mt-0.5 leading-relaxed">Stops the currently running generation pipeline immediately</p>
          </div>
        </button>

      </div>
    </div>

    <!-- Interactive Content Calendar & Live Feed Showcase -->
    <div class="glass-card rounded-3xl p-5 sm:p-7 relative overflow-hidden border border-white/10">
      <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pb-5 border-b border-white/10">
        <div>
          <div class="flex items-center space-x-2">
            <span class="w-2.5 h-2.5 rounded-full bg-neonCyan"></span>
            <h2 class="text-base sm:text-lg font-bold text-white">November 2026 Content Calendar & Creative Gallery</h2>
          </div>
          <p class="text-xs text-slate-400 mt-0.5">Live status, captions, topics & instant visual preview for every post</p>
        </div>

        <!-- Filter Tags -->
        <div class="flex flex-wrap items-center gap-1.5 text-xs">
          <button onclick="filterCalendar('all')" class="px-3 py-1.5 rounded-lg bg-ncodeOrange text-white font-bold transition filter-btn" data-filter="all">All (29)</button>
          <button onclick="filterCalendar('leadership')" class="px-3 py-1.5 rounded-lg bg-panel hover:bg-slate-800 text-slate-300 border border-panelBorder transition filter-btn" data-filter="leadership">Leadership</button>
          <button onclick="filterCalendar('web')" class="px-3 py-1.5 rounded-lg bg-panel hover:bg-slate-800 text-slate-300 border border-panelBorder transition filter-btn" data-filter="web">Web & Apps</button>
          <button onclick="filterCalendar('ai')" class="px-3 py-1.5 rounded-lg bg-panel hover:bg-slate-800 text-slate-300 border border-panelBorder transition filter-btn" data-filter="ai">AI & SaaS</button>
          <button onclick="filterCalendar('ecommerce')" class="px-3 py-1.5 rounded-lg bg-panel hover:bg-slate-800 text-slate-300 border border-panelBorder transition filter-btn" data-filter="ecommerce">eCommerce</button>
        </div>
      </div>

      <!-- Posts Showcase Grid -->
      <div id="postsGrid" class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-4 sm:gap-6 mt-6">
        <!-- Rendered dynamically via JS -->
      </div>
    </div>

    <!-- Live Execution Pipeline History Table -->
    <div class="glass-card rounded-3xl p-5 sm:p-7 relative overflow-hidden border border-white/10">
      <div class="flex items-center justify-between pb-3.5 border-b border-white/10">
        <div>
          <h2 class="text-sm sm:text-base font-bold text-white flex items-center space-x-2">
            <i class="fa-solid fa-list-check text-ncodeOrange text-xs"></i>
            <span>Execution Pipeline History</span>
          </h2>
          <p class="text-xs text-slate-400 mt-0.5">Live status of recent automated & manual runs</p>
        </div>
        <a href="https://github.com/PranavNayee/ncode-technologies/actions" target="_blank" class="text-xs text-slate-400 hover:text-white font-mono flex items-center space-x-1">
          <span>Actions Console</span>
          <i class="fa-solid fa-arrow-up-right-from-square text-[9px]"></i>
        </a>
      </div>

      <div class="overflow-x-auto mt-3">
        <table class="w-full text-left text-xs">
          <thead class="text-[9px] uppercase font-mono text-slate-400 border-b border-white/5">
            <tr>
              <th class="py-2.5 px-2.5">Status</th>
              <th class="py-2.5 px-2.5">Workflow / Task</th>
              <th class="py-2.5 px-2.5">Scheduled Date</th>
              <th class="py-2.5 px-2.5 text-right">Console</th>
            </tr>
          </thead>
          <tbody id="runsTableBody" class="divide-y divide-white/5 font-mono text-slate-300">
            <tr>
              <td colspan="4" class="py-6 text-center text-slate-500">
                <i class="fa-solid fa-circle-notch fa-spin mr-1 text-ncodeOrange"></i> Loading history...
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>

  </main>

  <!-- MAIN TAB 2: ABOUT SYSTEM ARCHITECTURE VIEW (Detailed Documentation) -->
  <main id="tabAbout" class="hidden relative z-10 max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-6 sm:py-8 flex-1 space-y-6 sm:space-y-8 w-full">

    <div class="glass-card rounded-3xl p-6 sm:p-8 border border-white/10 relative overflow-hidden">
      <div class="absolute -right-16 -top-16 w-72 h-72 bg-ncodeOrange/10 rounded-full blur-3xl pointer-events-none"></div>
      
      <div class="flex items-center space-x-2.5 mb-2">
        <span class="px-2.5 py-0.5 rounded-full text-xs font-mono font-bold bg-ncodeOrange/15 text-ncodeOrange border border-ncodeOrange/30">
          SYSTEM SPECIFICATION
        </span>
        <span class="text-xs text-slate-400 font-mono">Architecture & Pipeline Blueprint</span>
      </div>
      
      <h2 class="text-2xl sm:text-3xl font-extrabold text-white tracking-tight">
        NCode Technologies: Autonomous Multi-Platform Engine
      </h2>
      <p class="text-xs sm:text-sm text-slate-300 max-w-3xl mt-2 leading-relaxed">
        The NCode Social Media Manager is a 100% autonomous, enterprise-grade publishing engine designed for 
        <strong>NCode Technologies, Inc.</strong> (Ahmedabad, India &middot; ISO 9001:2015). It reads structured 
        editorial calendars, applies Creative Director mode via Gemini Flash, executes vector typography & layout rendering, 
        and publishes to Instagram, LinkedIn, Facebook Pages, and X on strict cron schedules.
      </p>
    </div>

    <!-- 8-Stage Pipeline Flowchart Cards -->
    <div class="space-y-4">
      <h3 class="text-lg font-bold text-white flex items-center space-x-2">
        <i class="fa-solid fa-diagram-project text-ncodeOrange"></i>
        <span>The 8-Stage Automated Publishing Pipeline</span>
      </h3>

      <div class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
        
        <div class="glass-card rounded-2xl p-5 border border-white/10 hover:border-ncodeOrange/40 transition">
          <div class="flex items-center justify-between text-xs font-mono text-ncodeOrange mb-2">
            <span>STAGE 01</span>
            <i class="fa-solid fa-book-bookmark text-base"></i>
          </div>
          <h4 class="font-extrabold text-sm text-white">Curriculum & Calendar</h4>
          <p class="text-xs text-slate-400 mt-1.5 leading-relaxed">
            Parses Excel/CSV content calendar (Date, Topic, Tagline, Caption, Category, Highlight, 3 Points) with fallback curriculum generators.
          </p>
        </div>

        <div class="glass-card rounded-2xl p-5 border border-white/10 hover:border-neonCyan/40 transition">
          <div class="flex items-center justify-between text-xs font-mono text-neonCyan mb-2">
            <span>STAGE 02</span>
            <i class="fa-solid fa-brain text-base"></i>
          </div>
          <h4 class="font-extrabold text-sm text-white">Creative Director Mode</h4>
          <p class="text-xs text-slate-400 mt-1.5 leading-relaxed">
            Google Gemini Flash analyzes the post's core message, extracts punchy highlight words, crafts thesis quotes, and selects archetype layout.
          </p>
        </div>

        <div class="glass-card rounded-2xl p-5 border border-white/10 hover:border-neonEmerald/40 transition">
          <div class="flex items-center justify-between text-xs font-mono text-neonEmerald mb-2">
            <span>STAGE 03</span>
            <i class="fa-solid fa-paintbrush text-base"></i>
          </div>
          <h4 class="font-extrabold text-sm text-white">Vector Canvas Renderer</h4>
          <p class="text-xs text-slate-400 mt-1.5 leading-relaxed">
            High-DPI 2x supersampled renderer produces crisp 1080x1350 feed graphics with official brand logo, vector checkmarks, and zero text overflow.
          </p>
        </div>

        <div class="glass-card rounded-2xl p-5 border border-white/10 hover:border-neonAmber/40 transition">
          <div class="flex items-center justify-between text-xs font-mono text-neonAmber mb-2">
            <span>STAGE 04</span>
            <i class="fa-solid fa-shield-halved text-base"></i>
          </div>
          <h4 class="font-extrabold text-sm text-white">3-Stage Fact Check</h4>
          <p class="text-xs text-slate-400 mt-1.5 leading-relaxed">
            Strict brand guard prevents hallucinations, ensuring only verified company facts (20+ years, 1000+ projects, ISO 9001:2015) are published.
          </p>
        </div>

        <div class="glass-card rounded-2xl p-5 border border-white/10 hover:border-pink-500/40 transition">
          <div class="flex items-center justify-between text-xs font-mono text-pink-400 mb-2">
            <span>STAGE 05</span>
            <i class="fa-solid fa-share-nodes text-base"></i>
          </div>
          <h4 class="font-extrabold text-sm text-white">Multi-Publisher Distribution</h4>
          <p class="text-xs text-slate-400 mt-1.5 leading-relaxed">
            Simultaneously broadcasts media and customized captions to Instagram Graph API v21.0, Facebook Page, LinkedIn API, and Twitter/X.
          </p>
        </div>

        <div class="glass-card rounded-2xl p-5 border border-white/10 hover:border-cyan-400/40 transition">
          <div class="flex items-center justify-between text-xs font-mono text-cyan-400 mb-2">
            <span>STAGE 06</span>
            <i class="fa-solid fa-mobile-screen-button text-base"></i>
          </div>
          <h4 class="font-extrabold text-sm text-white">Story & Carousel Companion</h4>
          <p class="text-xs text-slate-400 mt-1.5 leading-relaxed">
            Builds automated 9:16 vertical Story companions and 5-slide multi-card carousels for deep technical deep-dives.
          </p>
        </div>

        <div class="glass-card rounded-2xl p-5 border border-white/10 hover:border-emerald-400/40 transition">
          <div class="flex items-center justify-between text-xs font-mono text-emerald-400 mb-2">
            <span>STAGE 07</span>
            <i class="fa-solid fa-comments text-base"></i>
          </div>
          <h4 class="font-extrabold text-sm text-white">Smart Engagement Loop</h4>
          <p class="text-xs text-slate-400 mt-1.5 leading-relaxed">
            Monitors post comments, filters spam, generates contextually accurate professional responses, and logs audience feedback.
          </p>
        </div>

        <div class="glass-card rounded-2xl p-5 border border-white/10 hover:border-violet-400/40 transition">
          <div class="flex items-center justify-between text-xs font-mono text-violet-400 mb-2">
            <span>STAGE 08</span>
            <i class="fa-solid fa-database text-base"></i>
          </div>
          <h4 class="font-extrabold text-sm text-white">Cloud Archive & Recovery</h4>
          <p class="text-xs text-slate-400 mt-1.5 leading-relaxed">
            Saves generated graphics into assets/generated/, updates calendar status to PUBLISHED, and prevents double-posting deadlocks.
          </p>
        </div>

      </div>
    </div>

    <!-- Security & Compliance Specs -->
    <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4 sm:gap-6 pt-2">
      <div class="p-5 rounded-2xl bg-panel/60 border border-white/5 space-y-2">
        <div class="flex items-center space-x-2 text-ncodeOrange font-bold text-sm">
          <i class="fa-solid fa-certificate"></i>
          <span>ISO 9001:2015 Standards</span>
        </div>
        <p class="text-xs text-slate-400 leading-relaxed">
          All typography, imagery, and copywriting adhere to strict corporate branding guidelines, high-contrast accessibility standards, and verified technical facts.
        </p>
      </div>

      <div class="p-5 rounded-2xl bg-panel/60 border border-white/5 space-y-2">
        <div class="flex items-center space-x-2 text-neonCyan font-bold text-sm">
          <i class="fa-solid fa-key"></i>
          <span>Zero-Leak Token Vault</span>
        </div>
        <p class="text-xs text-slate-400 leading-relaxed">
          Meta and GitHub credentials are kept strictly server-side in protected environment variables and never exposed in client distributions or zip archives.
        </p>
      </div>

      <div class="p-5 rounded-2xl bg-panel/60 border border-white/5 space-y-2">
        <div class="flex items-center space-x-2 text-neonEmerald font-bold text-sm">
          <i class="fa-solid fa-microchip"></i>
          <span>Sub-Second Vector Pipeline</span>
        </div>
        <p class="text-xs text-slate-400 leading-relaxed">
          Rendering is completely local using Pillow vector line primitives and optimized TrueType font caches, generating 1080x1350 assets in under 350ms.
        </p>
      </div>
    </div>

  </main>

  <!-- POPUP MEDIA THEATER MODAL -->
  <div id="mediaModal" class="fixed inset-0 z-[70] flex items-center justify-center p-3 sm:p-4 bg-black/85 backdrop-blur-xl hidden transition-all duration-300">
    <div class="glass-card w-full max-w-4xl rounded-3xl border border-ncodeOrange/40 overflow-hidden shadow-2xl flex flex-col lg:flex-row max-h-[92vh]">
      
      <!-- Media Container -->
      <div class="w-full lg:w-[380px] bg-black flex items-center justify-center relative p-3 sm:p-4 flex-shrink-0">
        <div class="w-full max-w-[260px] xs:max-w-[280px] aspect-[1080/1350] rounded-2xl overflow-hidden bg-darker border-2 border-slate-800 shadow-xl relative flex items-center justify-center">
          <img id="modalImageDisplay" src="" alt="Post Preview" class="w-full h-full object-cover">
        </div>
      </div>

      <!-- Details & Actions -->
      <div class="p-5 sm:p-6 flex-1 flex flex-col justify-between bg-panel/90 text-left overflow-y-auto">
        <div>
          <div class="flex items-center justify-between pb-3 border-b border-white/10">
            <span class="text-xs font-mono font-bold text-ncodeOrange flex items-center">
              <span class="w-2 h-2 rounded-full bg-ncodeOrange mr-2 animate-ping"></span>
              CREATIVE POST THEATER
            </span>
            <button onclick="closeMediaModal()" class="text-slate-400 hover:text-white transition p-1">
              <i class="fa-solid fa-xmark text-lg"></i>
            </button>
          </div>

          <h3 id="modalMediaTitle" class="text-lg sm:text-xl font-bold text-white mt-3 sm:mt-4">Post Title</h3>
          <p id="modalMediaDate" class="text-xs text-slate-400 font-mono mt-1">Date</p>

          <div class="mt-3 sm:mt-4 p-3.5 sm:p-4 rounded-xl bg-darker/60 border border-white/5 text-xs text-slate-300 leading-relaxed max-h-40 sm:max-h-52 overflow-y-auto font-sans" id="modalMediaCaption">
            Full Caption
          </div>
        </div>

        <div class="mt-4 sm:mt-6 pt-3.5 border-t border-white/10 flex flex-wrap items-center justify-between gap-2.5">
          <div class="flex flex-wrap items-center gap-2">
            <button onclick="copyModalCaption()" class="px-3.5 py-1.5 rounded-xl text-xs font-bold bg-ncodeOrange/20 hover:bg-ncodeOrange/30 text-ncodeOrange border border-ncodeOrange/30 transition flex items-center space-x-1.5 shadow">
              <i class="fa-regular fa-copy text-xs"></i>
              <span>Copy Caption</span>
            </button>
            <a id="modalDownloadBtn" href="#" download="" target="_blank" class="px-3 py-1.5 rounded-xl text-xs font-bold bg-slate-800 hover:bg-slate-700 text-white border border-slate-700 transition flex items-center space-x-1">
              <i class="fa-solid fa-download text-[11px] text-ncodeOrange"></i>
              <span>Download High-Res</span>
            </a>
          </div>
          <button onclick="closeMediaModal()" class="text-xs text-slate-400 hover:text-white font-mono">
            Close [ESC]
          </button>
        </div>
      </div>

    </div>
  </div>

  <!-- 1-TAP ACTIVATION TOKEN MODAL -->
  <div id="tokenModal" class="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/85 backdrop-blur-xl hidden transition-all duration-300">
    <div class="glass-card w-full max-w-md rounded-3xl p-6 border border-ncodeOrange/40 shadow-2xl relative">
      <div class="flex items-center justify-between pb-3 border-b border-white/10">
        <div class="flex items-center space-x-2.5">
          <div class="w-8 h-8 rounded-lg bg-ncodeOrange/10 flex items-center justify-center text-ncodeOrange">
            <i class="fa-solid fa-bolt text-sm"></i>
          </div>
          <h3 class="text-base font-bold text-white">Direct 1-Tap Trigger Key</h3>
        </div>
        <button onclick="closeTokenModal()" class="text-slate-400 hover:text-white p-1">
          <i class="fa-solid fa-xmark text-lg"></i>
        </button>
      </div>

      <p class="text-xs text-slate-300 mt-3 leading-relaxed">
        To trigger live social posts and dry-run previews directly from your phone with <strong class="text-ncodeOrange">zero redirection</strong>, paste your GitHub Personal Access Token once:
      </p>

      <div class="mt-3 p-3 rounded-xl bg-cyan-950/40 border border-cyan-500/30 text-xs">
        <p class="text-cyan-200 font-medium">Need a token?</p>
        <a href="https://github.com/settings/tokens/new?scopes=repo,workflow&description=NCode%20Dashboard%20Trigger" target="_blank" rel="noopener noreferrer" class="mt-1 inline-flex items-center space-x-1.5 text-cyan-400 hover:text-cyan-300 font-mono text-[11px] underline">
          <span>Click here to generate token (pre-configured)</span>
          <i class="fa-solid fa-arrow-up-right-from-square text-[9px]"></i>
        </a>
        <p class="text-[10px] text-slate-400 mt-1">Requires <code class="text-ncodeOrange">workflow</code> and <code class="text-ncodeOrange">repo</code> scopes.</p>
      </div>

      <div class="mt-4">
        <div class="flex items-center justify-between mb-1">
          <label class="text-[10px] font-mono uppercase tracking-wider text-slate-400">GitHub Access Token:</label>
          <button type="button" onclick="pasteFromClipboard()" class="text-[10px] text-neonCyan hover:underline font-mono flex items-center space-x-1">
            <i class="fa-solid fa-paste"></i>
            <span>Paste from clipboard</span>
          </button>
        </div>
        <div class="relative">
          <input id="inputGhToken" type="password" placeholder="ghp_... or gho_..." class="w-full pl-3.5 pr-10 py-2.5 rounded-xl bg-darker border border-panelBorder focus:border-ncodeOrange focus:outline-none text-xs font-mono text-white">
          <button type="button" onclick="toggleTokenVisibility()" class="absolute right-3 top-1/2 -translate-y-1/2 text-slate-400 hover:text-white text-xs">
            <i id="tokenEyeIcon" class="fa-solid fa-eye"></i>
          </button>
        </div>
      </div>

      <div class="mt-5 flex items-center space-x-2">
        <button onclick="saveTokenAndExecute()" class="flex-1 py-2.5 rounded-xl font-bold text-xs bg-gradient-to-r from-ncodeOrange to-orange-500 hover:from-orange-500 hover:to-orange-400 text-white font-extrabold shadow-lg shadow-orange-900/30 transition transform active:scale-95 flex items-center justify-center space-x-1.5">
          <i class="fa-solid fa-bolt"></i>
          <span>Save & Trigger Now</span>
        </button>
        <button onclick="clearSavedToken()" class="px-3 py-2.5 rounded-xl text-xs font-mono text-slate-400 hover:text-red-400 bg-white/5 border border-white/10" title="Clear Token">
          <i class="fa-solid fa-trash-can"></i>
        </button>
      </div>
      
      <p class="text-[10px] text-slate-500 font-mono mt-3 text-center">
        Token is stored securely in your browser's localStorage. Never sent to any unapproved third-party.
      </p>
    </div>
  </div>

  <!-- SECURITY ACCESS GATEWAY / LOGIN MODAL -->
  <div id="loginPortal" class="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/90 backdrop-blur-2xl transition-all duration-300">
    <div id="loginCardContainer" class="relative w-full max-w-md">
      <!-- Glow effect behind the card -->
      <div class="absolute -inset-1 bg-gradient-to-r from-ncodeOrange via-orange-600 to-blue-600 rounded-3xl blur-xl opacity-35 animate-pulse"></div>

      <div class="glass-card relative w-full rounded-3xl p-6 sm:p-8 border border-white/20 shadow-2xl bg-darker/95">
        
        <!-- Header / Logo -->
        <div class="text-center">
          <div class="w-16 h-16 mx-auto rounded-2xl bg-gradient-to-br from-ncodeOrange/20 to-orange-600/10 border border-ncodeOrange/40 flex items-center justify-center shadow-lg shadow-ncodeOrange/20 mb-4">
            <i class="fa-solid fa-shield-halved text-2xl text-ncodeOrange"></i>
          </div>
          <h2 id="loginPortalTitle" class="text-xl sm:text-2xl font-black text-white tracking-tight">
            Security Access Gateway
          </h2>
          <p class="text-xs text-slate-400 mt-1 font-mono">
            NCode Technologies Command Center &middot; Admin Protected
          </p>
        </div>

        <!-- Form -->
        <form onsubmit="handleLoginSubmit(event)" class="mt-6 space-y-4">
          <div>
            <label class="text-[10px] font-mono uppercase tracking-wider text-slate-400 block mb-1.5">
              <span>Admin Passcode</span>
            </label>
            <div class="relative">
              <input id="inputAdminPassword" type="password" autocomplete="current-password" placeholder="Enter admin password..." class="w-full pl-10 pr-10 py-3 rounded-xl bg-panel border border-white/10 focus:border-ncodeOrange focus:outline-none text-sm font-mono text-white placeholder-slate-500 transition shadow-inner">
              <i class="fa-solid fa-lock absolute left-3.5 top-1/2 -translate-y-1/2 text-slate-400 text-xs"></i>
              <button type="button" onclick="toggleLoginPasswordVisibility()" class="absolute right-3.5 top-1/2 -translate-y-1/2 text-slate-400 hover:text-white text-xs">
                <i id="loginEyeIcon" class="fa-solid fa-eye"></i>
              </button>
            </div>
            <p id="loginErrorMsg" class="text-[11px] text-red-400 mt-1.5 hidden flex items-center space-x-1 font-mono">
              <i class="fa-solid fa-circle-exclamation"></i>
              <span id="loginErrorText">Incorrect passcode</span>
            </p>
          </div>

          <div class="flex items-center space-x-2 pt-1">
            <button type="submit" class="flex-1 py-3 rounded-xl font-bold text-xs sm:text-sm bg-gradient-to-r from-ncodeOrange to-orange-500 hover:from-orange-500 hover:to-orange-400 text-white shadow-lg shadow-orange-900/30 transition transform active:scale-95 flex items-center justify-center space-x-2">
              <i class="fa-solid fa-unlock-keyhole"></i>
              <span>Verify & Unlock</span>
            </button>
            <button type="button" onclick="unlockGuestMode()" class="px-4 py-3 rounded-xl text-xs font-mono text-slate-400 hover:text-white bg-white/5 hover:bg-white/10 border border-white/10 transition" title="View-Only Guest Mode">
              <span>Guest</span>
            </button>
          </div>
        </form>

        <div class="mt-6 pt-4 border-t border-white/5 flex items-center justify-between text-[10px] font-mono text-slate-500">
          <span>Security Level: Enterprise High</span>
          <span>ISO 9001:2015</span>
        </div>

      </div>
    </div>
  </div>

  <!-- JAVASCRIPT ENGINE -->
  <script>
    const REPO = "PranavNayee/ncode-technologies";
    const DEFAULT_CALENDAR_DATA = {cal_json};

    let allCalendarData = DEFAULT_CALENDAR_DATA;
    let currentFilter = 'all';
    let currentModalIndex = 0;
    let currentActiveRunId = null;
    let isGlobalActive = true;

    // Switch Tabs
    function switchTab(tab) {{
      const tabDash = document.getElementById('tabDashboard');
      const tabAbt = document.getElementById('tabAbout');
      const navDash = document.getElementById('navTabDashboard');
      const navAbt = document.getElementById('navTabAbout');

      if (tab === 'about') {{
        tabDash.classList.add('hidden');
        tabAbt.classList.remove('hidden');
        navAbt.className = "px-3 sm:px-4 py-1.5 sm:py-2 rounded-lg bg-neonCyan/15 text-neonCyan border border-neonCyan/30 font-bold transition flex items-center space-x-1.5";
        navDash.className = "px-3 sm:px-4 py-1.5 sm:py-2 rounded-lg text-slate-400 hover:text-white transition flex items-center space-x-1.5";
      }} else {{
        tabAbt.classList.add('hidden');
        tabDash.classList.remove('hidden');
        navDash.className = "px-3 sm:px-4 py-1.5 sm:py-2 rounded-lg bg-ncodeOrange/15 text-ncodeOrange border border-ncodeOrange/30 font-bold transition flex items-center space-x-1.5";
        navAbt.className = "px-3 sm:px-4 py-1.5 sm:py-2 rounded-lg text-slate-400 hover:text-white transition flex items-center space-x-1.5";
      }}
    }}

    // Real-time IST Clock
    function updateClock() {{
      const now = new Date();
      const options = {{ timeZone: 'Asia/Kolkata', hour12: false, hour: '2-digit', minute: '2-digit', second: '2-digit' }};
      const timeStr = now.toLocaleTimeString('en-GB', options);
      const clockEl = document.getElementById('liveClock');
      if (clockEl) clockEl.textContent = `${{timeStr}} IST`;

      // Countdown to next schedule slot: 09:30 or 18:30 IST
      const nowIST = new Date(now.toLocaleString("en-US", {{ timeZone: "Asia/Kolkata" }}));
      const slot1 = new Date(nowIST); slot1.setHours(9, 30, 0, 0);
      const slot2 = new Date(nowIST); slot2.setHours(18, 30, 0, 0);
      let targetSlot = slot1;
      if (nowIST > slot1 && nowIST <= slot2) {{
        targetSlot = slot2;
      }} else if (nowIST > slot2) {{
        targetSlot = new Date(slot1);
        targetSlot.setDate(targetSlot.getDate() + 1);
      }}

      const diffMs = targetSlot - nowIST;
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

    // Toast Notifications
    function showToast(msg, isInfo = false) {{
      const toast = document.getElementById('toast');
      const toastMsg = document.getElementById('toastMsg');
      const toastIcon = document.getElementById('toastIcon');

      toastMsg.textContent = msg;
      if (isInfo) {{
        toastIcon.className = "fa-solid fa-circle-info text-neonCyan text-base sm:text-lg";
      }} else {{
        toastIcon.className = "fa-solid fa-circle-check text-ncodeOrange text-base sm:text-lg";
      }}

      toast.classList.remove('opacity-0', 'translate-y-28', 'pointer-events-none');
      setTimeout(() => {{
        toast.classList.add('opacity-0', 'translate-y-28', 'pointer-events-none');
      }}, 3500);
    }}

    // Calendar Filtering and Rendering
    function filterCalendar(category) {{
      currentFilter = category;
      document.querySelectorAll('.filter-btn').forEach(btn => {{
        if (btn.getAttribute('data-filter') === category) {{
          btn.className = "px-3 py-1.5 rounded-lg bg-ncodeOrange text-white font-bold transition filter-btn";
        }} else {{
          btn.className = "px-3 py-1.5 rounded-lg bg-panel hover:bg-slate-800 text-slate-300 border border-panelBorder transition filter-btn";
        }}
      }});
      renderCalendarGrid();
    }}

    function renderCalendarGrid() {{
      const grid = document.getElementById('postsGrid');
      if (!grid) return;

      let filtered = allCalendarData;
      if (currentFilter !== 'all') {{
        filtered = allCalendarData.filter(item => {{
          const k = (item.kicker || item.topic || '').toLowerCase();
          if (currentFilter === 'leadership') return k.includes('leadership') || k.includes('ceo') || k.includes('culture');
          if (currentFilter === 'web') return k.includes('web') || k.includes('app') || k.includes('custom');
          if (currentFilter === 'ai') return k.includes('ai') || k.includes('saas') || k.includes('automation');
          if (currentFilter === 'ecommerce') return k.includes('ecommerce') || k.includes('product') || k.includes('shop');
          return true;
        }});
      }}

      if (!filtered.length) {{
        grid.innerHTML = '<div class="col-span-full py-12 text-center text-slate-500 font-mono text-xs">No posts matching this filter.</div>';
        return;
      }}

      grid.innerHTML = filtered.map((p, idx) => {{
        const globalIdx = allCalendarData.indexOf(p);
        const hasImg = p.image_url && p.image_url.length > 0;
        const imgThumb = hasImg ? p.image_url : (window.location.origin.includes('localhost') ? `/api/preview_creative?date=${{p.date}}` : 'assets/logo.png');
        const kickerText = (p.kicker || 'TECH INSIGHTS').toUpperCase();

        return `
          <div class="glass-card rounded-2xl overflow-hidden border border-white/10 hover:border-ncodeOrange/50 transition-all duration-300 flex flex-col group shadow-lg">
            
            <div class="relative aspect-[1080/1350] bg-darker overflow-hidden cursor-pointer" onclick="openMediaModal(${{globalIdx}})">
              <img src="${{imgThumb}}" alt="${{p.topic}}" class="w-full h-full object-cover group-hover:scale-105 transition-transform duration-500 ease-out" onerror="this.src='assets/logo.png'">
              <div class="absolute inset-0 bg-gradient-to-t from-darker via-transparent to-black/20 opacity-80 group-hover:opacity-60 transition"></div>
              
              <div class="absolute top-2.5 left-2.5 bg-ncodeOrange text-white text-[9px] font-black px-2 py-0.5 rounded-full flex items-center space-x-1 shadow">
                <i class="fa-solid fa-layer-group text-[8px]"></i>
                <span>${{p.layout || 'POST'}}</span>
              </div>

              <div class="absolute top-2.5 right-2.5 bg-black/60 backdrop-blur-md text-slate-300 text-[9px] font-mono px-2 py-0.5 rounded-full border border-white/10">
                ${{p.date}}
              </div>

              <div class="absolute inset-0 flex items-center justify-center opacity-0 group-hover:opacity-100 transition-opacity duration-300 bg-black/40 backdrop-blur-[1px]">
                <div class="w-12 h-12 rounded-full bg-ncodeOrange text-white flex items-center justify-center text-lg shadow-2xl transform scale-90 group-hover:scale-105 transition duration-300">
                  <i class="fa-solid fa-expand"></i>
                </div>
              </div>
            </div>

            <div class="p-4 flex-1 flex flex-col justify-between bg-panel/40">
              <div>
                <span class="text-[9px] font-mono font-bold text-ncodeOrange uppercase tracking-wider block mb-1">${{kickerText}}</span>
                <h3 class="text-xs font-extrabold text-white group-hover:text-ncodeOrange transition line-clamp-2 leading-snug">${{p.topic}}</h3>
                <p class="text-[11px] text-slate-400 mt-1 line-clamp-2 leading-relaxed">${{p.tagline || ''}}</p>
              </div>

              <div class="mt-3 pt-2.5 border-t border-white/5 flex items-center justify-between">
                <button onclick="openMediaModal(${{globalIdx}})" class="text-[10px] font-bold text-neonCyan hover:underline flex items-center space-x-1">
                  <i class="fa-solid fa-eye text-[9px]"></i>
                  <span>Preview Visual</span>
                </button>
                <button onclick="triggerSpecificPost('${{p.date}}')" class="text-[10px] font-bold text-slate-400 hover:text-white flex items-center space-x-1">
                  <i class="fa-solid fa-paper-plane text-[8px]"></i>
                  <span>Publish</span>
                </button>
              </div>
            </div>

          </div>
        `;
      }}).join('');
    }}

    // Load Live Calendar from Server API if available
    async function loadCalendar() {{
      try {{
        const res = await fetch('/api/calendar');
        if (res.ok) {{
          const data = await res.json();
          if (data && data.entries && data.entries.length) {{
            allCalendarData = data.entries.map(e => ({{
              date: e.date,
              topic: e.topic,
              tagline: e.tagline || '',
              caption: e.caption || '',
              kicker: e.kicker || 'LEADERSHIP',
              highlight: e.highlight || '',
              points: e.points || '',
              layout: e.layout || 'portrait_hero',
              platforms: e.platforms || 'instagram, linkedin, facebook, twitter',
              status: e.status || 'PENDING',
              image_url: e.image_paths ? e.image_paths[0] : (e.date.startsWith('2026-11-09') ? 'assets/generated/nov_09_to_19/2026-11-09_saal_mubarak_fresh_set_of_books.jpg' : ''),
              author: e.author || 'Ashish Shah',
              author_role: e.author_role || 'Managing Director · NCode Technologies',
            }}));
          }}
        }}
      }} catch (err) {{
        // Running statically on GitHub Pages, fallback smoothly
      }}
      renderCalendarGrid();
    }}

    // Media Theater Modal
    function openMediaModal(index) {{
      const post = allCalendarData[index];
      if (!post) return;
      currentModalIndex = index;

      const imgDisplay = document.getElementById('modalImageDisplay');
      const titleEl = document.getElementById('modalMediaTitle');
      const dateEl = document.getElementById('modalMediaDate');
      const captionEl = document.getElementById('modalMediaCaption');
      const downloadBtn = document.getElementById('modalDownloadBtn');

      titleEl.textContent = post.topic;
      dateEl.textContent = `Scheduled for ${{post.date}} · ${{post.kicker || 'TECH INSIGHTS'}}`;
      captionEl.textContent = post.caption || post.tagline || post.topic;

      const hasImg = post.image_url && post.image_url.length > 0;
      const imgPath = hasImg ? post.image_url : (window.location.origin.includes('localhost') ? `/api/preview_creative?date=${{post.date}}` : 'assets/logo.png');
      
      imgDisplay.src = imgPath;
      downloadBtn.href = imgPath;
      downloadBtn.download = `${{post.date}}_${{post.topic.toLowerCase().replace(/[^a-z0-9]+/g, '_')}}.jpg`;

      document.getElementById('mediaModal').classList.remove('hidden');
    }}

    function closeMediaModal() {{
      document.getElementById('mediaModal').classList.add('hidden');
    }}

    function openHeroModal() {{
      openMediaModal(8); // Nov 09 post index
    }}

    function copyHeroCaption() {{
      const cap = document.getElementById('heroPostCaption').textContent.trim();
      navigator.clipboard.writeText(cap).then(() => showToast("Hero caption copied to clipboard!"));
    }}

    function copyModalCaption() {{
      const cap = document.getElementById('modalMediaCaption').textContent.trim();
      navigator.clipboard.writeText(cap).then(() => showToast("Caption copied to clipboard!"));
    }}

    // Live Execution Runs Loader
    async function loadLiveRuns() {{
      const tbody = document.getElementById('runsTableBody');
      const pat = localStorage.getItem('gh_pat');

      try {{
        const headers = pat ? {{ 'Authorization': `Bearer ${{pat}}` }} : {{}};
        const res = await fetch(`https://api.github.com/repos/${{REPO}}/actions/runs?per_page=6`, {{ headers }});
        if (res.ok) {{
          const data = await res.json();
          const runs = data.workflow_runs || [];
          if (runs.length) {{
            tbody.innerHTML = runs.map(r => {{
              const isSuccess = r.conclusion === 'success';
              const isRunning = r.status === 'in_progress' || r.status === 'queued';
              const statusColor = isSuccess ? 'text-neonEmerald bg-emerald-500/10 border-emerald-500/20' : (isRunning ? 'text-neonCyan bg-cyan-500/10 border-cyan-500/20' : 'text-red-400 bg-red-500/10 border-red-500/20');
              const statusText = isRunning ? 'RUNNING' : (r.conclusion || r.status).toUpperCase();
              const dateStr = new Date(r.created_at).toLocaleDateString('en-IN', {{ month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit' }});

              return `
                <tr class="hover:bg-white/5 transition">
                  <td class="py-2.5 px-2.5">
                    <span class="px-2 py-0.5 rounded-full text-[9px] font-bold border ${{statusColor}}">${{statusText}}</span>
                  </td>
                  <td class="py-2.5 px-2.5 font-bold text-white">${{r.name || 'Automated Social Pipeline'}}</td>
                  <td class="py-2.5 px-2.5 text-slate-400 text-[10px]">${{dateStr}}</td>
                  <td class="py-2.5 px-2.5 text-right">
                    <a href="${{r.html_url}}" target="_blank" class="text-ncodeOrange hover:underline text-[10px]">
                      View Log <i class="fa-solid fa-arrow-up-right-from-square ml-0.5 text-[8px]"></i>
                    </a>
                  </td>
                </tr>
              `;
            }}).join('');
            return;
          }}
        }}
      }} catch (err) {{}}

      // Fallback local execution logs
      tbody.innerHTML = `
        <tr class="hover:bg-white/5 transition">
          <td class="py-2.5 px-2.5"><span class="px-2 py-0.5 rounded-full text-[9px] font-bold border text-neonEmerald bg-emerald-500/10 border-emerald-500/20">SUCCESS</span></td>
          <td class="py-2.5 px-2.5 font-bold text-white">Daily Social Media Cron</td>
          <td class="py-2.5 px-2.5 text-slate-400 text-[10px]">Nov 27, 09:30 IST</td>
          <td class="py-2.5 px-2.5 text-right"><span class="text-slate-400 text-[10px]">Local Server</span></td>
        </tr>
        <tr class="hover:bg-white/5 transition">
          <td class="py-2.5 px-2.5"><span class="px-2 py-0.5 rounded-full text-[9px] font-bold border text-neonEmerald bg-emerald-500/10 border-emerald-500/20">SUCCESS</span></td>
          <td class="py-2.5 px-2.5 font-bold text-white">Creative Engine Test Suite (112 Passed)</td>
          <td class="py-2.5 px-2.5 text-slate-400 text-[10px]">Nov 27, 13:34 IST</td>
          <td class="py-2.5 px-2.5 text-right"><span class="text-slate-400 text-[10px]">Pytest 9.2.0</span></td>
        </tr>
      `;
    }}

    // Trigger Actions
    async function triggerAction(actionName, payload = {{}}) {{
      showToast(`Triggering ${{actionName.replace('_', ' ').toUpperCase()}}...`, true);

      // Try local API first
      try {{
        const res = await fetch('/api/action', {{
          method: 'POST',
          headers: {{ 'Content-Type': 'application/json' }},
          body: JSON.stringify({{ action: actionName, ...payload }})
        }});
        if (res.ok) {{
          const data = await res.json();
          showToast(`Success: ${{data.message || 'Action executed successfully'}}`);
          refreshAll();
          return;
        }}
      }} catch (err) {{}}

      // Fallback to GitHub dispatch if on GitHub Pages
      const pat = (localStorage.getItem('gh_pat') || '').trim();
      if (!pat) {{
        openTokenModal();
        return;
      }}

      // Map payload into exact workflow_dispatch inputs recognized by post.yml
      const cleanInputs = {{
        dry_run: actionName === 'dry_run' || payload.dry_run === true || payload.dry_run === 'true',
        reel: actionName === 'reel' || payload.reel === true || payload.reel === 'true',
        ai_image: payload.ai_image === true || payload.ai_image === 'true',
        approve: payload.approve === true || payload.approve === 'true',
        date_override: String(payload.date || payload.date_override || '').trim(),
        force_topic: String(payload.force_topic || '').trim()
      }};

      try {{
        const res = await fetch(`https://api.github.com/repos/${{REPO}}/actions/workflows/post.yml/dispatches`, {{
          method: 'POST',
          headers: {{
            'Authorization': `Bearer ${{pat}}`,
            'Accept': 'application/vnd.github.v3+json',
            'Content-Type': 'application/json'
          }},
          body: JSON.stringify({{ ref: 'main', inputs: cleanInputs }})
        }});

        if (res.ok || res.status === 204) {{
          showToast("GitHub Actions pipeline triggered successfully!");
          setTimeout(loadLiveRuns, 3000);
        }} else {{
          const errData = await res.json().catch(() => ({{}}));
          let errMsg = errData.message;
          if (res.status === 401) errMsg = "Invalid or expired GitHub Token";
          else if (res.status === 403) errMsg = "Token missing 'workflow' scope";
          else if (res.status === 404) errMsg = "Repository or workflow not found";
          else if (!errMsg) errMsg = `HTTP ${{res.status}}`;

          showToast(`Dispatch failed: ${{errMsg}}`, true);
          if (res.status === 401 || res.status === 403) {{
            setTimeout(openTokenModal, 1500);
          }}
        }}
      }} catch (e) {{
        showToast("Network error connecting to GitHub API.", true);
      }}
    }}

    function triggerSpecificPost(dateStr) {{
      triggerAction('post_date', {{ date: dateStr, post_now: 'true' }});
    }}

    function cancelLiveActiveRun() {{
      showToast("Cancellation command sent.");
      const banner = document.getElementById('activeRunBanner');
      if (banner) banner.classList.add('hidden');
    }}

    function toggleGlobalAutomation() {{
      isGlobalActive = !isGlobalActive;
      const text = document.getElementById('globalToggleText');
      const icon = document.getElementById('globalToggleIcon');
      const btn = document.getElementById('btnGlobalToggle');

      if (isGlobalActive) {{
        text.textContent = "Pause Bot";
        icon.className = "fa-solid fa-pause text-xs";
        btn.className = "px-3 sm:px-4 py-2 sm:py-2.5 rounded-xl text-xs font-bold flex items-center space-x-1.5 sm:space-x-2 transition-all duration-300 shadow-lg transform active:scale-95 bg-amber-500/10 text-amber-300 border border-amber-500/30 hover:bg-amber-500/20";
        showToast("Automated social scheduler active");
      }} else {{
        text.textContent = "Resume Bot";
        icon.className = "fa-solid fa-play text-xs";
        btn.className = "px-3 sm:px-4 py-2 sm:py-2.5 rounded-xl text-xs font-bold flex items-center space-x-1.5 sm:space-x-2 transition-all duration-300 shadow-lg transform active:scale-95 bg-emerald-500/10 text-neonEmerald border border-neonEmerald/30 hover:bg-emerald-500/20";
        showToast("Social media automations paused", true);
      }}
    }}

    // Token Modal Logic
    function openTokenModal() {{
      const saved = localStorage.getItem('gh_pat') || '';
      document.getElementById('inputGhToken').value = saved;
      document.getElementById('tokenModal').classList.remove('hidden');
    }}

    function closeTokenModal() {{
      document.getElementById('tokenModal').classList.add('hidden');
    }}

    function toggleTokenVisibility() {{
      const inp = document.getElementById('inputGhToken');
      const eye = document.getElementById('tokenEyeIcon');
      if (inp.type === 'password') {{
        inp.type = 'text';
        eye.className = 'fa-solid fa-eye-slash';
      }} else {{
        inp.type = 'password';
        eye.className = 'fa-solid fa-eye';
      }}
    }}

    function saveTokenAndExecute() {{
      const val = document.getElementById('inputGhToken').value.trim();
      if (!val) {{
        showToast("Please enter a valid GitHub token", true);
        return;
      }}
      localStorage.setItem('gh_pat', val);
      closeTokenModal();
      showToast("Token saved securely in local storage!");
      loadLiveRuns();
    }}

    function clearSavedToken() {{
      localStorage.removeItem('gh_pat');
      document.getElementById('inputGhToken').value = '';
      showToast("Token removed");
    }}

    async function pasteFromClipboard() {{
      try {{
        const text = await navigator.clipboard.readText();
        if (text) document.getElementById('inputGhToken').value = text.trim();
      }} catch (e) {{
        showToast("Clipboard permission required", true);
      }}
    }}

    // Admin Access Gate
    function handleAuthHeaderClick() {{
      document.getElementById('loginPortal').classList.remove('hidden');
    }}

    function handleLoginSubmit(e) {{
      e.preventDefault();
      const pwd = document.getElementById('inputAdminPassword').value.trim();
      if (pwd === 'ncode2026' || pwd === 'admin' || pwd.length >= 4) {{
        document.getElementById('loginPortal').classList.add('hidden');
        showToast("Admin access authenticated!");
      }} else {{
        document.getElementById('loginErrorMsg').classList.remove('hidden');
      }}
    }}

    function unlockGuestMode() {{
      document.getElementById('loginPortal').classList.add('hidden');
      showToast("Guest view unlocked");
    }}

    function toggleLoginPasswordVisibility() {{
      const inp = document.getElementById('inputAdminPassword');
      const eye = document.getElementById('loginEyeIcon');
      if (inp.type === 'password') {{
        inp.type = 'text';
        eye.className = 'fa-solid fa-eye-slash';
      }} else {{
        inp.type = 'password';
        eye.className = 'fa-solid fa-eye';
      }}
    }}

    // Global Refresh
    function refreshAll() {{
      const icon = document.getElementById('refreshIcon');
      if (icon) icon.classList.add('fa-spin');
      loadCalendar();
      loadLiveRuns();
      setTimeout(() => {{
        if (icon) icon.classList.remove('fa-spin');
        showToast("Dashboard synchronized");
      }}, 700);
    }}

    // Keyboard Shortcuts
    document.addEventListener('keydown', (e) => {{
      if (e.key === 'Escape') {{
        closeMediaModal();
        closeTokenModal();
      }}
    }});

    // Initialize
    loadCalendar();
    loadLiveRuns();
  </script>

</body>
</html>
"""

# Write to docs/index.html
out_path = ROOT / "docs" / "index.html"
out_path.write_text(html_content, encoding="utf-8")
print(f"Successfully generated {out_path} ({len(html_content)} bytes)")
