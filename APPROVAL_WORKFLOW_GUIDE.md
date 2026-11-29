# 🎯 Approval Workflow System - Complete Guide

## Overview

The new approval-based dashboard shows only:
1. **Currently Live Post** (if posted today)
2. **Pending Approval Post** (next post waiting for review)
3. **Next Scheduled Post** (after pending)

All other posts are accessible via "All Posts" page.

---

## 🔄 Workflow

### 1. **Dashboard View**

**Main Dashboard** (`index.html`):
- Shows current live post
- Shows next pending post with countdown timer
- Shows upcoming post
- **Action Buttons:**
  - ✅ **Approve & Post Now** - Posts immediately
  - ❌ **Decline & Regenerate** - Creates new content with AI

**All Posts View** (`all-posts.html`):
- Shows complete calendar (all 61 posts)
- Filter by status, search topics
- Full details for each post

### 2. **Approval Process**

```
┌─────────────────────────────────────────────────────────┐
│ POST SCHEDULED FOR 9:00 PM                              │
├─────────────────────────────────────────────────────────┤
│                                                         │
│  ⏱️  Countdown: 05:30:00 (5 hours 30 minutes)          │
│                                                         │
│  ✅ APPROVE → Post immediately to all platforms         │
│  ❌ DECLINE → Regenerate with different AI creativity   │
│                                                         │
│  ⚠️  If no action by 9:00 PM → AUTO-POSTS               │
│                                                         │
└─────────────────────────────────────────────────────────┘
```

### 3. **Decision Tree**

```
Post Scheduled
      │
      ├──→ User APPROVES
      │    └──→ Post immediately ✅
      │
      ├──→ User DECLINES
      │    └──→ AI regenerates caption
      │         └──→ Shows new version
      │              └──→ User approves/declines again
      │
      └──→ Deadline Reached (no action)
           └──→ AUTO-POST ⚡ (uses original content)
```

---

## 🚀 Setup & Installation

### 1. Install Dependencies

```bash
cd /Users/pranavdipakbhainayee/Desktop/zentora

# Install Python packages
pip3 install flask flask-cors python-dotenv requests google-generativeai groq
```

### 2. Start the Approval API Server

```bash
# Terminal 1 - Start API server
python3 approval_api.py
```

**Expected output:**
```
🚀 Zentora Approval API Server
============================================================
📡 Starting server on http://localhost:5000
📂 Approval file: data/approval_status.json
📅 Calendar file: docs/calendar_data.json
============================================================
 * Running on http://0.0.0.0:5000
```

### 3. Open Dashboard

```bash
# Open in browser
open docs/index.html

# Or serve with Python
python3 -m http.server 8000 --directory docs
# Then visit: http://localhost:8000
```

---

## 📋 Files Created

```
zentora/
├── docs/
│   ├── index.html              ← NEW: Approval-based dashboard
│   ├── all-posts.html          ← NEW: Complete calendar view
│   ├── admin.html              ← Existing: Add content
│   └── about.html              ← Existing: Documentation
│
├── data/
│   ├── approval_status.json    ← NEW: Track approvals
│   ├── posted_log.json         ← Existing: Posted tracking
│   └── backups/                ← Backups of original captions
│
├── approval_api.py             ← NEW: Flask API for approvals
├── post_single.py              ← NEW: Post single date content
├── regenerate_post.py          ← NEW: AI regeneration script
└── APPROVAL_WORKFLOW_GUIDE.md  ← This guide
```

---

## 🎮 Using the Dashboard

### Scenario 1: Approve Post

1. Open dashboard
2. See pending post with countdown
3. Review content, caption, image
4. Click **"Approve & Post Now"**
5. Post goes live immediately on all platforms
6. Dashboard refreshes showing next pending post

### Scenario 2: Decline & Regenerate

1. See pending post
2. Click **"Decline & Regenerate"**
3. AI generates new caption (different creativity)
4. Dashboard refreshes with new version
5. Review new content
6. Approve or decline again

### Scenario 3: Auto-Post (No Action)

1. Post scheduled for 9:00 PM
2. No approval/decline by deadline
3. At 9:00 PM, system auto-posts original content
4. Dashboard shows "AUTO-POSTED" status
5. Post is live with original caption

---

## 🤖 AI Regeneration

### Creativity Levels

The regeneration script uses different AI creativity levels:

| Level | Temperature | Use Case |
|-------|-------------|----------|
| `low` | 0.4 | Conservative, professional tone |
| `medium` | 0.7 | Balanced creativity |
| `high` | 1.0 | More creative, engaging |
| `very_high` | 1.2 | Maximum creativity, experimental |

### Manual Regeneration

```bash
# Regenerate with high creativity (default)
python3 regenerate_post.py 2026-11-01

# Regenerate with specific creativity
python3 regenerate_post.py 2026-11-01 very_high
```

**Output:**
```
============================================================
🔄 REGENERATING CONTENT FOR 2026-11-01
🎨 Creativity Level: very_high
============================================================
📝 Topic: Your team has a spreadsheet nobody is allowed to touch.
🎯 Original Hook: Your team has a spreadsheet nobody is allowed to touch.

📦 Backed up original to data/backups/caption_backup_2026-11-01.json
🤖 Generating new caption with AI...
✅ Generated with Gemini

📄 NEW CAPTION:
------------------------------------------------------------
Your team has a spreadsheet nobody is allowed to touch. 🔒

You know the one.
One person understands it.
Everyone depends on it.
It breaks the week they're on leave.

That's not a tool. That's a risk. ⚠️

A web application turns that file into a system:
→ Everyone sees the same data
→ Access is controlled, not guessed
→ Nothing breaks when one person is away

Which spreadsheet is your business quietly running on?

📞 +91-9825752757 | 🌐 www.ncodetechnologies.com

#CustomWebApp #WebDevelopment #NCodeTechnologies
------------------------------------------------------------

💾 Updated calendar with new caption
============================================================
✅ REGENERATION COMPLETE!
============================================================
```

---

## 📡 API Endpoints

### Health Check
```bash
curl http://localhost:5000/health
```

### Get Status
```bash
curl http://localhost:5000/api/status
```

### Approve & Post
```bash
curl -X POST http://localhost:5000/api/post \
  -H "Content-Type: application/json" \
  -d '{"date": "2026-11-01", "source": "approved"}'
```

### Regenerate Content
```bash
curl -X POST http://localhost:5000/api/regenerate \
  -H "Content-Type: application/json" \
  -d '{"date": "2026-11-01"}'
```

---

## 🔐 Data Structure

### approval_status.json

```json
{
  "pending_approvals": ["2026-11-02", "2026-11-03"],
  "approved": ["2026-11-01"],
  "declined": [],
  "auto_posted": [],
  "last_updated": "2024-11-29T17:30:00"
}
```

### Post Status Flow

```
Draft → Pending Approval → Approved → Posted ✅
                       ↓
                    Declined → Regenerated → Pending Again
                       ↓
              Deadline Reached → Auto-Posted ⚡
```

---

## ⏰ Auto-Post Scheduler

### Option 1: Manual Check (Current)

The dashboard checks every minute if deadline reached:
```javascript
setInterval(checkAutoPost, 60000); // Check every 60 seconds
```

### Option 2: Cron Job (Recommended for Production)

Create a cron job to check and auto-post:

```bash
# Edit crontab
crontab -e

# Add this line (checks every 5 minutes)
*/5 * * * * cd /Users/pranavdipakbhainayee/Desktop/zentora && /usr/bin/python3 auto_post_checker.py >> logs/autopost.log 2>&1
```

Create `auto_post_checker.py`:
```python
#!/usr/bin/env python3
"""Check for posts that need auto-posting"""

import json
from datetime import datetime

# Load calendar
with open('docs/calendar_data.json', 'r') as f:
    data = json.load(f)

# Load approvals
with open('data/approval_status.json', 'r') as f:
    approvals = json.load(f)

now = datetime.now()

for post in data['calendar']:
    post_time = datetime.strptime(f"{post['date']} {post['time']}", "%Y-%m-%d %I:%M %p")
    
    # Check if deadline passed and not approved/posted
    if post_time <= now and not post.get('is_live') and post['date'] not in approvals['approved']:
        print(f"⚡ Auto-posting {post['date']}: {post['topic']}")
        
        # Call posting script
        import subprocess
        subprocess.run(['python3', 'post_single.py', post['date']])
        
        # Mark as auto-posted
        approvals['auto_posted'].append(post['date'])

# Save approvals
with open('data/approval_status.json', 'w') as f:
    json.dump(approvals, f, indent=2)
```

---

## 🎨 Dashboard Features

### Countdown Timer

Shows time until auto-post in format: `HH:MM:SS`

```
⏱️  05:30:45  (5 hours, 30 minutes, 45 seconds)
```

When deadline reached:
```
⏱️  AUTO-POSTING NOW
```

### Status Badges

- 🟢 **LIVE NOW** - Currently posted
- 🟡 **PENDING APPROVAL** - Awaiting decision (pulsing animation)
- 🟣 **SCHEDULED** - Future post

### Real-time Updates

- Auto-refresh every 60 seconds
- Countdown updates every second
- Status changes reflect immediately

---

## 🔄 Deployment

### Local Development

```bash
# Terminal 1 - API Server
python3 approval_api.py

# Terminal 2 - Frontend Server
python3 -m http.server 8000 --directory docs

# Access:
# - Dashboard: http://localhost:8000
# - API: http://localhost:5000
```

### Production (GitHub Pages + Backend)

**Option 1: Deploy API to Heroku/Railway/Fly.io**

```bash
# Example for Railway
railway init
railway up
# Get live API URL: https://your-app.railway.app
```

Update dashboard API calls:
```javascript
const API_BASE = 'https://your-app.railway.app/api';
```

**Option 2: Use GitHub Actions for Auto-posting**

Create `.github/workflows/auto-post.yml`:
```yaml
name: Auto-Post Checker

on:
  schedule:
    - cron: '*/15 * * * *'  # Every 15 minutes

jobs:
  check-and-post:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v3
      - uses: actions/setup-python@v4
      - run: pip install -r requirements.txt
      - run: python3 auto_post_checker.py
      - run: |
          git config user.name "GitHub Actions"
          git config user.email "actions@github.com"
          git add data/approval_status.json
          git commit -m "Auto-post update" || exit 0
          git push
```

---

## 🐛 Troubleshooting

### Dashboard Not Showing Pending Post

**Check:**
1. Is `approval_status.json` created?
2. Are there future posts in calendar?
3. Is date/time format correct in calendar?

```bash
# Check approval file exists
cat data/approval_status.json

# Check calendar dates
grep '"date"' docs/calendar_data.json | head -5
```

### API Not Responding

```bash
# Check if API server running
curl http://localhost:5000/health

# Check logs
tail -f logs/approval_api.log
```

### Auto-Post Not Working

```bash
# Test manual post
python3 post_single.py 2026-11-01

# Check credentials
cat .env | grep TOKEN

# Check API credentials are valid
```

### Regeneration Failing

```bash
# Test regeneration manually
python3 regenerate_post.py 2026-11-01 high

# Check AI API keys
echo $GEMINI_API_KEY
echo $GROQ_API_KEY
```

---

## 📊 Monitoring

### Check Approval Status

```bash
# View current status
cat data/approval_status.json | jq

# Count pending
cat data/approval_status.json | jq '.pending_approvals | length'

# Count approved
cat data/approval_status.json | jq '.approved | length'
```

### Check Posting Logs

```bash
# View recent posts
cat data/posted_log.json | jq '.[-5:]'

# Count total posts
cat data/posted_log.json | jq 'length'
```

---

## 🎯 Best Practices

1. **Review Daily**
   - Check dashboard at least once per day
   - Review pending posts 2-3 hours before deadline

2. **Approve Early**
   - Don't wait for auto-post if content looks good
   - Early approval ensures immediate posting

3. **Use Regeneration Wisely**
   - Only decline if caption needs significant changes
   - Try different creativity levels
   - Keep original backup

4. **Monitor Auto-Posts**
   - Check `auto_posted` array in approval_status.json
   - Review auto-posted content for quality

5. **Backup Regularly**
   - Approval data backed up automatically
   - Original captions saved on regeneration

---

## 🚀 Next Steps

1. ✅ Start API server: `python3 approval_api.py`
2. ✅ Open dashboard: `http://localhost:8000`
3. ✅ Review pending post
4. ✅ Test approve/decline workflow
5. ✅ Monitor countdown timer
6. ✅ Check "All Posts" view

---

## 📞 Support

**Live URLs:**
- Dashboard: http://localhost:8000
- All Posts: http://localhost:8000/all-posts.html
- API: http://localhost:5000

**Logs:**
- API logs: Terminal output
- Post logs: `data/posted_log.json`
- Approval logs: `data/approval_status.json`

---

**Version:** 2.0.0  
**Date:** November 29, 2024  
**Status:** ✅ Ready for Testing
