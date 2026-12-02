# 🚀 NCode Technologies - Deployment Information

## 📍 Live Links

### 🌐 **Live Website (GitHub Pages)**
**URL:** https://pranavnayee.github.io/ncode-technologies/

**Dashboard:** https://pranavnayee.github.io/ncode-technologies/index.html
**About Page:** https://pranavnayee.github.io/ncode-technologies/about.html

### 📦 **GitHub Repository**
**URL:** https://github.com/PranavNayee/ncode-technologies

---

## ✅ Deployment Status

- **GitHub Pages:** ✅ Active and Built
- **Source Branch:** `main`
- **Publish Directory:** `/docs`
- **Last Push:** Up to date
- **HTTP Status:** 200 OK (Live)

---

## 🎯 What This Project Does

**NCode Technologies Social Autopilot** is an enterprise-grade autonomous social media management system featuring:

### Key Features:
- 🎨 **6 Creative Design Layouts** (Executive Quote, Bento Cyber, Tech Blueprint, Editorial Bold, Stat Spotlight, Minimal Luxury)
- 📊 **18-Column Excel Content Calendar** with automatic scheduling
- 📱 **Multi-Platform Publishing:** Instagram, Facebook, YouTube, LinkedIn, Twitter/X
- 🤖 **AI-Powered Content Generation** using Gemini & GROQ
- 🎬 **Vertical Reels Generator** with TTS and animation
- 🎛️ **Web Command Center Dashboard** (runs locally at http://localhost:8080)
- 📱 **Telegram Bot Control** for mobile management
- 🔄 **Automated Status Sync** with Excel sheets

---

## 🚀 Quick Start Commands

```bash
# View upcoming scheduled posts
python -m src.main --list-calendar

# Test dry-run (preview without publishing)
python -m src.main --dry-run

# Generate vertical AI Reel
python -m src.main --reel --dry-run

# Create sample content calendar
python -m src.main --create-sample-calendar

# Launch local dashboard
./start_dashboard.sh
# Then open http://localhost:8080

# Interactive menu
./quick-commands.sh

# Run tests
pytest tests -v
```

---

## 📂 Project Structure

```
ncode-technologies/
├── docs/               # GitHub Pages site (live at the URL above)
│   ├── index.html     # Command Center Dashboard
│   ├── about.html     # About page
│   └── assets/        # Generated social media content
├── src/               # Python application source
│   ├── main.py       # CLI orchestrator
│   ├── creative_engine.py    # Design renderer
│   ├── calendar_manager.py   # Excel parser
│   └── multi_publisher.py    # Platform publishers
├── config/            # Brand, content, schedule configs
├── data/             # Content calendar & logs
├── assets/           # Fonts, logos, source media
└── tests/            # Test suite
```

---

## 🔧 Local Development

### Prerequisites
```bash
pip install -r requirements.txt
```

### Environment Setup
Copy `.env.example` to `.env` and configure:
- API Keys: Gemini, GROQ
- Social Media: Instagram, Facebook, LinkedIn, Twitter
- YouTube: Google OAuth credentials
- Telegram: Bot token for mobile control

### Running Locally
```bash
# Start dashboard
./start_dashboard.sh

# Run specific date
python -m src.main --dry-run --date 2026-11-29

# Post immediately
python -m src.main --post-now
```

---

## 📱 Access Your Live Site

**Main Dashboard:** https://pranavnayee.github.io/ncode-technologies/

The dashboard features:
- 📅 Live calendar viewer with upcoming posts
- 🎨 Creative card preview modal
- 📊 Real-time status monitoring
- 🔄 One-click dry-run and post triggers
- 📤 Calendar upload/export functionality
- 📜 Live log streaming

---

## 🔄 Updating the Live Site

The site automatically updates when you push to the `main` branch:

```bash
# Make changes to files in docs/ folder
# Then commit and push
git add .
git commit -m "Update dashboard"
git push origin main

# GitHub Pages will rebuild automatically (takes 1-2 minutes)
```

---

## 📊 Latest Commits

```
c24bf15 - feat: add Supabase/db layer, 2026-11-29 post assets
c645441 - feat(design): upgrade retention flywheel graphics
7a13e9e - docs: purge old photos from dashboard assets
9a03f7e - feat(today): regenerate high-craft assets for 2026-11-28
8f79b6b - docs: generate complete platform post packages
```

---

## 🎉 You're All Set!

Your NCode Technologies social media management system is now:
✅ Pushed to GitHub
✅ Live on GitHub Pages
✅ Ready for use

**Live URL:** https://pranavnayee.github.io/ncode-technologies/

---

*Generated on: 2024-11-29*
*Repository: https://github.com/PranavNayee/ncode-technologies*
