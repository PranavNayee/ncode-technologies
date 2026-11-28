# NCode Social Autopilot — Operator & Engineering Manual

> **Production System Documentation for NCode Technologies, Inc.**  
> URL: [https://www.ncodetechnologies.com](https://www.ncodetechnologies.com)  
> System: Autonomous Multi-Platform Social Media Creative Engine & Publishing Pipeline.

---

## 1. System Architecture & Flow

```
Excel Workbook (Single Source of Truth)
   └─ src/calendar_loader.py (Month-Agnostic Ingestion)
        └─ src/creative_director.py (Gemini 2.5/Pro + 3 Metaphors Scored + 5-Post Anti-Repetition)
              └─ src/renderer.py (Pillow 2x Supersampled)
                    ├─ Portrait (1080x1350) → Instagram / LinkedIn / Facebook
                    ├─ Banner (1600x900)   → X (Twitter)
                    └─ Story (1080x1920)    → Instagram Story (Full-Post Days)
                          └─ src/qa_gate.py (Rules + OCR bounds + Vision Critique >= 8.0)
                                └─ src/scheduler.py (15-Min UTC/IST Cron)
                                      └─ Human Gate (✏️ / 📅 Confirm Rows Require Telegram /approve)
                                            └─ src/multi_publisher.py
                                                  ├─ Instagram Graph API (or Pack)
                                                  ├─ Facebook Page API (or Pack)
                                                  ├─ LinkedIn API (or Ready-to-Post Pack)
                                                  └─ X API v2 (or Ready-to-Post Pack)
                                                        └─ Non-Destructive Excel Write-Back
```

---

## 2. Environment Variables & Credentials

Set these in your local `.env` or in **GitHub Repository Secrets**:

### Core Switches
| Variable | Default | Purpose |
| :--- | :--- | :--- |
| `PUBLISH_ENABLED` | `false` | Master Safety Gate. When `false`, all commands run in Dry-Run simulation. Set `true` for live broadcasting. |
| `LINKEDIN_MODE` | `auto` | `auto` uses API if keys exist, else generates **Ready-to-Post Pack**. Can be explicitly set to `pack` or `api`. |
| `X_MODE` | `auto` | `auto` uses API if keys exist, else generates **Ready-to-Post Pack**. Can be explicitly set to `pack` or `api`. |
| `GEMINI_MODEL` | `gemini-2.5-flash` | Gemini model ID used for visual metaphor ideation and vision critique. |

### AI Credentials
| Variable | Description |
| :--- | :--- |
| `GEMINI_API_KEY` | Google Gemini API key for Creative Director and Vision Critique. |
| `GROQ_API_KEY` | Groq Llama-3.3 fallback API key if Gemini is temporarily unreachable. |

### Social Platform Credentials
| Platform | Required Keys |
| :--- | :--- |
| **LinkedIn** | `LINKEDIN_ACCESS_TOKEN`, `LINKEDIN_ORGANIZATION_URN` (e.g. `urn:li:organization:123456`) |
| **X (Twitter)** | `TWITTER_BEARER_TOKEN` (or `TWITTER_API_KEY` + `TWITTER_ACCESS_TOKEN`) |
| **Instagram** | `IG_USER_ID`, `IG_ACCESS_TOKEN` |
| **Facebook** | `FB_PAGE_ID`, `FB_PAGE_TOKEN` (or `IG_ACCESS_TOKEN`) |
| **Telegram** | `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID` |

---

## 3. Command Line Operations

### Full Month Preview & Quality Audit
Run all 30 rows of a month through ideation, rendering, anti-repetition check, and QA gate:
```bash
python -m src.main --month-preview 2026-11 --dry-run
```

### Month Rollover (Draft Next Month)
Generate a full 8-sheet Excel workbook for next month with topic rotation and platform captions:
```bash
python -m src.main --plan-month 2026-12
```

### 15-Minute Scheduler Cron Execution
Evaluate current IST time against scheduled row slots, check idempotency, and dispatch due posts:
```bash
python -m src.main --scheduler
```

### Run for a Specific Date
```bash
python -m src.main --date 2026-11-28 --dry-run
```

### Telegram Command Center Listener
```bash
python -m src.main --listen-telegram
```

---

## 4. Ready-to-Post Packs

When `LINKEDIN_MODE=pack` or `X_MODE=pack` (or when developer API access is pending), the system autonomously saves a complete posting package into `outputs/YYYY-MM-DD/`:

```
outputs/2026-11-28/
├── portrait_1080x1350.jpg
├── banner_1600x900.jpg
├── story_1080x1920.jpg
├── linkedin/
│   ├── linkedin_portrait_1080x1350.jpg
│   ├── caption.txt               # Verbatim body copy without hashtags
│   ├── first_comment_hashtags.txt # Hashtags to paste in 1st comment
│   └── manifest.json
└── x/
    ├── x_banner_1600x900.jpg
    ├── tweet_1.txt               # Main tweet <= 280 chars
    ├── thread_chain.txt          # Sequential replies on thread days
    └── manifest.json
```

---

## 5. Telegram Remote Controls

The bot sends a daily digest at **06:00 IST** with image preview and QA score. You can reply with:
- `/approve`: Authorize dispatch for the scheduled slot (clears ✏️ / 📅 human gate).
- `/postnow`: Publish immediately across all channels.
- `/regen`: Re-run Creative Director to select an alternative visual metaphor.
- `/skip`: Put today's post on hold.
- `/status`: Return system health and next scheduled post.
- `/week`: Send a 7-day schedule summary.

---

## 6. Pre-Commit Security Guard

A git pre-commit hook is active at `.git/hooks/pre-commit` (backed by `tools/check_secrets.py`). It automatically blocks any commit containing token patterns (Telegram, OpenAI, Gemini, AWS, GitHub PATs).
