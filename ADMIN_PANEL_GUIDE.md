# 🎯 Admin Panel - Content Management Guide

## Overview
The Admin Panel provides a web-based interface to add next month's content without manual Git pushes. You can upload data in bulk or add posts one by one.

**Live URL:** https://pranavnayee.github.io/ncode-technologies/admin.html

---

## Features

### 1. **Bulk Upload** 📤
- Upload Excel (.xlsx) or CSV files
- Drag & drop support
- Real-time validation
- Preview before adding

### 2. **Single Entry Form** ✍️
- Add individual posts manually
- All fields with validation
- Multi-platform support
- Real-time preview

### 3. **Queue Preview** 👀
- See all added posts before download
- Edit or remove posts
- Review all details
- Export statistics

---

## Workflow

### Step 1: Add Content
Choose your method:

#### Method A: Bulk Upload
1. Open Admin Panel
2. Click "Bulk Upload" tab
3. Drag & drop your Excel/CSV file
4. Required columns:
   - Date (YYYY-MM-DD)
   - Day (Monday, Tuesday, etc.)
   - Time (HH:MM AM/PM)
   - Topic
   - Kicker
   - Hook
   - Highlight
   - Tagline
   - Author
   - Author Role
   - Platforms (comma-separated)
   - Layout
   - Status
   - Caption

#### Method B: Single Entry
1. Open Admin Panel
2. Click "Single Entry" tab
3. Fill in all fields
4. Click "Add to Queue"
5. Repeat for more posts

### Step 2: Preview & Review
1. Click "Preview Queue" tab
2. Review all added posts
3. Edit or remove if needed
4. Check the total count

### Step 3: Download
1. Choose format:
   - **JSON** (recommended)
   - **Excel** (for backup)
2. Click download button
3. File saves to your downloads folder

### Step 4: Import to System
1. Create `downloads/` folder in project root:
   ```bash
   cd /Users/pranavdipakbhainayee/Desktop/zentora
   mkdir downloads
   ```

2. Move downloaded file to `downloads/`:
   ```bash
   mv ~/Downloads/zentora_posts_*.json downloads/
   ```

3. Run import script:
   ```bash
   python3 import_admin_data.py
   ```

4. Script will:
   - ✅ Backup existing data
   - ✅ Import new posts
   - ✅ Merge with existing calendar
   - ✅ Update Excel and JSON
   - ✅ Preserve posted status

### Step 5: Push to GitHub
```bash
git add .
git commit -m "Added December 2024 content via admin panel"
git push origin main
```

**Dashboard updates automatically within 2-3 minutes!**

---

## File Structure

```
zentora/
├── docs/
│   ├── admin.html          ← Admin Panel (web interface)
│   ├── index.html          ← Dashboard (view posts)
│   ├── about.html          ← System documentation
│   └── calendar_data.json  ← Dashboard data
├── data/
│   ├── content_calendar.xlsx     ← Master Excel calendar
│   ├── posted_log.json           ← Posted posts tracking
│   └── backups/                  ← Auto backups
├── downloads/                     ← Place downloaded files here
├── import_admin_data.py          ← Import script
└── complete_system_rebuild.py    ← System rebuild (if needed)
```

---

## Data Format Reference

### JSON Format
```json
{
  "calendar": [
    {
      "date": "2024-12-01",
      "day": "Sunday",
      "time": "10:00 AM",
      "topic": "Your Topic",
      "kicker": "Engaging kicker text",
      "hook": "Hook to grab attention",
      "highlight": "Key highlight",
      "tagline": "Memorable tagline",
      "author": "Ashish Shah",
      "author_role": "Managing Director",
      "platforms": ["instagram", "facebook", "linkedin", "twitter"],
      "layout": "standard",
      "status": "Scheduled",
      "caption": "Main caption text...",
      "platform_captions": {
        "instagram": "IG-specific caption...",
        "facebook": "FB-specific caption...",
        "linkedin": "LI-specific caption...",
        "twitter": "X-specific caption..."
      },
      "platform_hashtags": {
        "instagram": "#hashtag1 #hashtag2",
        "facebook": "#hashtag1 #hashtag2",
        "linkedin": "#hashtag1 #hashtag2",
        "twitter": "#hashtag1 #hashtag2"
      }
    }
  ]
}
```

### Excel Columns
| Column | Type | Required | Example |
|--------|------|----------|---------|
| Date | Date | Yes | 2024-12-01 |
| Day | Text | Yes | Sunday |
| Time | Time | Yes | 10:00 AM |
| Topic | Text | Yes | AI Revolution 2024 |
| Kicker | Text | Yes | The Future is Here |
| Hook | Text | Yes | Did you know... |
| Highlight | Text | Yes | 90% improvement |
| Tagline | Text | Yes | Leading Innovation |
| Author | Text | Yes | Ashish Shah |
| Author Role | Text | Yes | Managing Director |
| Platforms | Text | Yes | instagram,facebook |
| Layout | Text | Yes | standard |
| Status | Text | Yes | Scheduled |
| Caption | Text | Yes | Full caption text... |
| Instagram_Caption | Text | No | IG caption... |
| Facebook_Caption | Text | No | FB caption... |
| LinkedIn_Caption | Text | No | LI caption... |
| Twitter_Caption | Text | No | X caption... |

---

## Validation Rules

✅ **Date:** Must be future date, format YYYY-MM-DD  
✅ **Time:** Format HH:MM AM/PM  
✅ **Topic:** Max 100 characters  
✅ **Platforms:** At least one platform selected  
✅ **Layout:** One of: standard, minimalist, bold, gradient, tech, professional  
✅ **Status:** One of: Draft, Scheduled, Posted  
✅ **Caption:** At least 50 characters recommended  

---

## Tips & Best Practices

### 📅 Planning
- Add content at least 1 week before publish date
- Batch similar topics together
- Review captions before publishing

### 🎨 Content Quality
- Use clear, engaging kickers
- Keep hooks attention-grabbing
- Highlight key metrics/benefits
- Use platform-specific captions for better engagement

### 🔄 Workflow
- Download both JSON and Excel for backup
- Always run import script after download
- Check dashboard before pushing
- Keep downloads/ folder clean

### ⚡ Automation
- Import script preserves posted status
- Automatic backups on each import
- Dashboard auto-updates after push
- Real-time sync with live posts

---

## Troubleshooting

### ❌ Upload Failed
- Check file format (Excel or CSV only)
- Verify all required columns exist
- Check date format (YYYY-MM-DD)
- Ensure file size < 5MB

### ❌ Import Failed
- Verify file is in downloads/ folder
- Check file isn't corrupted
- Run: `python3 -m pip install pandas openpyxl`
- Check backups in data/backups/

### ❌ Dashboard Not Updating
- Wait 2-3 minutes for GitHub Pages
- Clear browser cache (Ctrl+Shift+R)
- Verify git push succeeded
- Check calendar_data.json updated

### ❌ Data Merged Incorrectly
- Restore from backup: `data/backups/TIMESTAMP/`
- Re-run import with correct file
- Contact system admin if needed

---

## Support

**Dashboard:** https://pranavnayee.github.io/ncode-technologies/  
**Admin Panel:** https://pranavnayee.github.io/ncode-technologies/admin.html  
**About:** https://pranavnayee.github.io/ncode-technologies/about.html  

**System Documentation:** See `SYSTEM_PERFECT_FINAL.md`

---

## Version History

- **v1.0** (2024-11-29): Initial admin panel launch
  - Bulk upload (Excel/CSV)
  - Single entry form
  - Queue preview system
  - JSON/Excel download
  - Import script integration
