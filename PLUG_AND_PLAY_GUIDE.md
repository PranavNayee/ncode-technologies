# 🚀 NCode Quantum OS — Plug & Play Guide

> **Zero-configuration, autonomous multi-platform social media system.**  
> Drop in your Master Excel spreadsheet, configure optional credentials, and let the system generate graphics and publish automatically.

---

## ⚡ Quickstart in 60 Seconds

```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Run the interactive quickstart wizard
python quickstart.py
```

That's it! The system will automatically detect your Master Excel sheet (`CEO_November2026_Calendar (1).xlsx`), verify all sheets, and give you an interactive menu to batch-generate images or publish.

---

## 📊 Master Excel Sheet Architecture

Your Excel workbook acts as the **single source of truth** across 5 integrated sheets:

### 1. `Master Calendar` (The Master Controller)
| Column Header | Description | Example |
|---|---|---|
| `#` | Post index number | `28` |
| `Date` | Scheduled post date | `28 Nov 2026` |
| `Day` | Day of the week | `Saturday` |
| `Post On` | Target channels (comma or dot separated) | `LinkedIn · Instagram · Facebook · X` |
| `Topic` | Pillar or core topic | `🛒 eCommerce` |
| `Hook (first line)` | Opening hook for graphic and post | `A sale doesn't create customers.` |
| `Graphic idea` | Visual art direction and quote | `Quote card: 'Build for the second purchase.'` |
| `Time` | Scheduled posting time | `9:00 AM` |
| `Needs your input` | Editorial remarks or action items | `✏️ Optional: add client quote` |
| `Status` | Lifecycle status | `📅 Scheduled`, `✅ Posted`, `⏮️ Past — repurpose` |

### 2. `LinkedIn` (Platform-Specific Copy)
* **`Date / Day / Time`**: Date identifier used for automatic synchronization.
* **`Topic & Hook`**: Topic and hook reference.
* **`Caption — copy & post`**: Verbatim long-form B2B caption formatted for LinkedIn professionals.
* **`Hashtags — paste in FIRST COMMENT`**: Dedicated hashtags routed automatically to the first comment.

### 3. `Instagram` (Platform-Specific Copy)
* **`Date / Day / Time`**: Date identifier.
* **`Topic & Hook`**: Topic and hook reference.
* **`Caption — copy & post`**: Engaging mobile-first caption with call-to-actions and line breaks.

### 4. `Facebook` (Platform-Specific Copy)
* **`Date / Day / Time`**: Date identifier.
* **`Topic & Hook`**: Topic and hook reference.
* **`Caption — copy & post`**: High-conversion copy with links to official NCode case studies.

### 5. `X — Daily Tweets` / `X — Threads` (Platform-Specific Copy)
* **`Date / Day / Time`**: Date identifier.
* **`Topic & Hook`**: Topic and hook reference.
* **`Caption — copy & post`**: Concise 280-character tweet or numbered thread (`1/`, `2/`, `3/`).

---

## 🎨 Automated Generation Flow

When you run `--generate-all`:
1. The engine scans `Master Calendar` for all **remaining dates** (`Status` is not `POSTED`).
2. It extracts the **`Hook (first line)`** and **`Graphic idea`**.
3. It decomposes the graphic idea into:
   * **Headline & Subtitle**: Highlighting key phrases (e.g. "second purchase", "clarity beats volume").
   * **Layout Archetype**: Auto-detects `executive_quote`, `portrait_hero` (with MD Ashish Shah cutout and 3 step cards), `minimal_luxury`, or `stat_spotlight`.
   * **Actionable Step Cards**: Extracts 3 clean bullet points for cards `01`, `02`, and `03`.
   * **Free AI Quota**: Uses zero-auth Pollinations.ai FLUX or Cloudflare Workers AI (10,000 free neurons/day).
4. Renders with **2x Supersampling** (2160 × 2700 px canvas downsampled to 1080 × 1350 px via high-quality Lanczos interpolation) for crystal-sharp mobile displays.
5. Saves directly to `assets/generated/<date>_<slug>.jpg` and syncs with `docs/assets/generated/nov_all/` for the web dashboard.

---

## 📱 Multi-Platform Publishing Flow

When posting is triggered (`--post-today` or scheduled cron):
1. Loads the scheduled entry for the target date from `Master Calendar`.
2. Inspects `Post On` to identify target channels (Instagram, LinkedIn, Facebook, Twitter/X).
3. Pulls **platform-specific captions**:
   * Posts LinkedIn caption to LinkedIn + hashtags in first comment.
   * Posts Instagram caption to Instagram feed.
   * Posts Facebook caption to Facebook business page.
   * Posts Tweet to Twitter/X.
4. Updates the Master Excel sheet:
   * Stamped as **`✅ Posted`** in the `Status` column with ISO timestamp and social media post IDs.

---

## 🛠️ CLI Commands Cheat Sheet

| Command | Action |
|---|---|
| `python quickstart.py` | Open interactive menu with system diagnostic dashboard |
| `python quickstart.py --generate-all` | Batch generate graphics for all remaining dates |
| `python quickstart.py --dry-run` | Simulate today's post across all platforms (no credentials needed) |
| `python quickstart.py --dry-run --date 2026-11-27` | Simulate a specific date in dry-run mode |
| `python quickstart.py --post-today` | Publish today's scheduled post live |
| `python quickstart.py --status` | Print full diagnostic and token health report |
| `python quickstart.py --sheet custom.xlsx` | Point to any custom master Excel calendar |

---

## 🔑 Plug & Play Environment (.env)

Copy `.env.example` to `.env`:
```bash
cp .env.example .env
```

To run in **Dry-Run / Preview Mode**, no API keys are required!  
When you are ready to broadcast live, fill in your credentials in `.env`:
* **Instagram**: `IG_USER_ID`, `IG_ACCESS_TOKEN`
* **Facebook**: `FB_PAGE_ID`, `FB_PAGE_TOKEN`
* **LinkedIn**: `LINKEDIN_ACCESS_TOKEN`, `LINKEDIN_URN`
* **Twitter/X**: `TWITTER_BEARER_TOKEN`
* **Telegram**: `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`
