# NCode Technologies — Autonomous Social Media Manager & Creative Multi-Platform Publisher

Enterprise AI-powered social media management and creative publishing system engineered for **NCode Technologies**. Combines automated intelligent scheduling with full manual Excel/CSV content calendar control, a high-converting creative post engine (6 distinctive brand layouts + carousels), multi-platform publishing (Instagram, Facebook Page, YouTube Shorts), vertical AI Reels generation, and a live web Command Center dashboard.

---

## 🚀 Key Highlights & Capabilities

- 🎨 **Creative Design Engine (`creative_engine.py`):**
  - **Executive Quote (`urgent4.png` aesthetic):** Editorial typography in DM Serif Display and DM Sans, highlighted italic coral accents with amber underlines, founder/executive photo integration with smooth gradient fade, and high-res circular NCode Technologies emblem.
  - **Bento Cyber (`bento_grid`):** Ultra-modern glassmorphism cards with glowing atmospheric neon cyan and amber accents, micro-metric badges, and clean technical hierarchy.
  - **Tech Blueprint (`tech_blueprint`):** Architectural engineering grid with coordinates, HUD telemetry crosshairs, and monospaced technical indicators.
  - **Editorial Bold (`editorial_bold`):** High-impact modern editorial layout with index numbering and high-contrast typography.
  - **Stat Spotlight (`stat_spotlight`):** Giant glowing verified metric callouts with breakdown pill cards.
  - **Minimal Luxury (`minimal_luxury`):** Midnight dark elegance with gold/amber borders and spacious typography.
  - **Multi-Slide Carousel (`carousel`):** Cohesive multi-slide sequence with slide numbers and seamless branding.

- 📊 **18-Column Excel / CSV Content Calendar Control:**
  - Ingests campaign schedules directly from `data/content_calendar.xlsx` (or `.csv`).
  - Matches posts by scheduled date (supports all standard date formats: `YYYY-MM-DD`, `DD/MM/YYYY`, `26 Nov 2026`, etc.).
  - **Exact manual caption preservation:** If provided in the sheet, your custom caption is published verbatim without AI modification. If left blank, the AI crafts one for you.
  - **Strict column separation:** Internal `Notes` never leak into public taglines or headlines.
  - In-place status synchronization: Automatically marks published entries as `POSTED` with timestamp and post IDs.
  - Seamless fallback: If a date is not in the sheet, the bot falls back to verified company services, festivals, and weekly pillar rotations (or stops if `--calendar-mode strict` is set).

- 🌐 **Multi-Platform Publishing:**
  - **Instagram:** Feed Single Image, Carousels (up to 10 slides), Vertical Reels, Stories (9:16), First Comment CTA, token health monitoring.
  - **Facebook Page:** Feed Photos and Facebook Reels via Meta Graph API.
  - **YouTube:** Automated vertical Shorts uploads with metadata, titles, and tags.

- 🎛️ **Command Center & Management Suite:**
  - **Web Dashboard (`http://localhost:8080`):** Interactive browser dashboard with live calendar viewer, one-click dry-runs, post now triggers, live creative card rendering modal, log streamer, and calendar upload/export.
  - **Interactive CLI Menu:** `./quick-commands.sh` with 10+ operational shortcuts.
  - **Telegram Command Center:** Mobile control with `/schedule`, `/status`, `/postnow`, and `/skip`.

---

## ⚡ Quick Start

```bash
# 1. View upcoming scheduled posts from Excel calendar
python -m src.main --list-calendar

# 2. Test dry-run of today's post (previews image, caption, and platforms)
python -m src.main --dry-run

# 3. Test dry-run of vertical AI Reel (Hinglish/English voice + animation)
python -m src.main --reel --dry-run

# 4. Generate/Reset 18-column Excel content calendar template
python -m src.main --create-sample-calendar

# 5. Launch the Web Command Center Dashboard
./start_dashboard.sh
# Open http://localhost:8080 in your browser

# 6. Interactive Terminal Command Menu
./quick-commands.sh

# 7. Run test suite
pytest tests -v
```

---

## 📋 Master Excel Content Calendar Format

Place your Excel workbook at `data/content_calendar.xlsx` (or pass a custom path with `--sheet path/to/calendar.xlsx`).

| Column Name | Required | Description | Example Values |
|---|---|---|---|
| **Date** | Yes | Scheduled posting date (any standard format) | `2026-11-26`, `26/11/2026`, `Nov 26, 2026` |
| **Topic** | Yes | Main headline / Subject | `Why We Fix the Worry Before the Ticket` |
| **Tagline** | Optional | Secondary tagline (never falls back to internal notes) | `Culture & Engineering at NCode` |
| **Caption** | Optional | Exact manual caption to publish verbatim | *"Urgent usually means worried. Fix the worry first..."* |
| **Post_Type** | Optional | Format to render or publish | `single_image`, `carousel`, `reel`, `story` |
| **Layout** | Optional | Visual design layout | `executive_quote`, `bento_grid`, `tech_blueprint`, `editorial_bold`, `stat_spotlight`, `minimal_luxury` |
| **Kicker** | Optional | Small top pill / category badge | `CULTURE & LEADERSHIP`, `AI AUTOMATION` |
| **Highlight** | Optional | Word(s) in topic to emphasize with accent styling | `worried.`, `100% Autopilot` |
| **Points** | Optional | Semicolon-separated bullet points for cards | `99.98% Uptime; <50ms Latency; 14M+ Trans.` |
| **Author** | Optional | Speaker name for quote cards | `Ashish Shah`, `Enterprise Architect` |
| **Author_Role** | Optional | Title/role for quote cards | `Managing Director, NCode Technologies` |
| **Photo** | Optional | Path to author or featured photo | `assets/team/ashish_shah.png` |
| **Platforms** | Optional | Channels to publish to | `instagram`, `facebook`, `youtube`, or `all` |
| **Status** | Optional | Current publishing status | `PENDING`, `POSTED`, `DRAFT`, `SKIPPED` |
| **Image_Path** | Optional | Custom pre-designed media path | `assets/my_banner.png` (leave blank to auto-render) |
| **Hashtags** | Optional | Specific custom hashtags | `#NCodeTechnologies #Leadership #DevOps` |
| **First_Comment** | Optional | First comment CTA text | `Drop a comment or email sales@ncodetechnologies.com! 👇` |
| **Notes** | Optional | Internal developer notes (never appears in post) | `Executive thought leadership angle` |

---

## 🛠️ CLI Options Reference

| Flag | Purpose |
|---|---|
| `--sheet <path>` | Path to custom `.xlsx` or `.csv` calendar file |
| `--calendar-mode [auto\|strict]` | `auto` (default): falls back to festival/weekly schedule if date missing; `strict`: only posts scheduled entries |
| `--list-calendar` | Prints upcoming scheduled posts to terminal and exits |
| `--create-sample-calendar` | Generates sample 18-column `content_calendar.xlsx` and `content_calendar.csv` |
| `--dry-run` | Simulates generation and shows preview without publishing |
| `--date <YYYY-MM-DD>` | Overrides date (test specific past or future dates) |
| `--reel` | Generates vertical AI Reel with Edge/Gemini TTS voice and animation |
| `--platforms <ig,fb,yt>` | Overrides target social networks |
| `--listen-telegram` | Starts Telegram polling daemon for mobile bot control |
| `--approve` | Publishes pending post in approval mode |

---

## 🔑 Environment Secrets (.env)

```bash
# LLM Providers (free tiers)
GEMINI_API_KEY=your_gemini_key
GROQ_API_KEY=your_groq_key

# Meta / Instagram Graph API
IG_USER_ID=your_instagram_user_id
IG_ACCESS_TOKEN=your_meta_page_token

# Optional: Facebook Page Cross-Posting
FB_PAGE_ID=your_numeric_page_id

# Optional: YouTube Shorts Cross-Posting
YT_CLIENT_ID=your_google_client_id
YT_CLIENT_SECRET=your_google_client_secret
YT_REFRESH_TOKEN=your_google_refresh_token

# Optional: Telegram Mobile Reviews & Approvals
TELEGRAM_BOT_TOKEN=your_bot_token
TELEGRAM_CHAT_ID=your_chat_id

# Optional: Cloudflare / HuggingFace AI 3D Image Gen
CLOUDFLARE_ACCOUNT_ID=
CLOUDFLARE_API_TOKEN=
HF_TOKEN=
ENABLE_AI_IMAGE_GEN=true
```

---

## 🏛️ Architecture Overview

```
ncode-social-manager/
├── config/
│   ├── brand.yaml              # NCode Technologies facts, colors, fonts, services
│   ├── content_plan.yaml       # Weekly pillars & schedule configuration
│   └── schedule.yaml           # Best posting times & intervals (IST)
├── data/
│   ├── content_calendar.xlsx   # Master 18-column Excel schedule (user-editable)
│   ├── content_calendar.csv    # CSV fallback mirror
│   ├── festivals.json          # Lunar & gazetted festivals (2025–2027)
│   ├── hashtags.yaml           # Triple-tier reach engine hashtag pools
│   └── posted_log.json         # Deduplication & historical post log
├── assets/
│   ├── fonts/                  # DM Serif Display, DM Sans, Poppins, Inter
│   ├── logo.png                # Circular high-res NCode emblem
│   └── logo_dark_full.png      # Horizontal NCode logo lockup
├── src/
│   ├── calendar_manager.py     # 18-column Excel/CSV parser & updater
│   ├── content_planner.py      # Unified scheduler & calendar selector
│   ├── image_gen.py            # Image orchestrator for posts, carousels, stories
│   ├── templates/
│   │   ├── creative_engine.py  # 6 creative post layouts + carousel + story
│   │   └── social_photo_card.py# Bridge to creative rendering engine
│   ├── reels/                  # Motion-graphics vertical Reels generator
│   ├── multi_publisher.py      # Instagram, Facebook, YouTube dispatcher
│   └── main.py                 # CLI & automation orchestrator
├── dashboard_server.py         # Web Command Center with live creative preview
└── quick-commands.sh           # Interactive CLI menu
```
