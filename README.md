# NCode Technologies — Free Instagram Auto-Poster

Posts once a day to Instagram (@ncodetechnologiesinc) from GitHub Actions. If today is a festival or
tech awareness day it makes a greeting post; otherwise it follows a weekly content calendar.
Captions come from a free LLM (Gemini, then Groq, then built-in templates), images are drawn locally
with Pillow, and publishing uses the official Instagram Graph API. Cost: Rs 0.

> **Reach is not guaranteed by any tool.** The bot uses what helps on Instagram (strong hooks, 5–8 hashtags,
> carousels, alt text, consistent timing, a weekly insights loop). It never auto-likes, auto-follows or auto-comments,
> because that gets accounts restricted.

## Try it locally (no keys needed)

```bash
pip install -r requirements.txt
python -m src.main --dry-run --date 2026-11-08     # Diwali test: prints caption, saves image in assets/generated/
python demo/make_demo.py                           # rebuilds the demo post in demo/
pytest tests -q
```
Without API keys the bot uses its template captions. Add `GEMINI_API_KEY` to get AI-written ones.

## One-time setup

1. **Instagram account** → Settings → Account type → switch to **Business** or **Creator**.
2. **Facebook Page** → create one (or use the company Page) and link it to the Instagram account
   (Instagram → Edit profile → Page, or Page settings → Linked accounts).
3. **Meta app** → https://developers.facebook.com → My Apps → Create App → type **Business**.
   Note the **App ID** and **App Secret** (Settings → Basic). The app can stay in Development mode
   because you only post to your own account.
4. **Get a non-expiring Page token** (Graph API Explorer: https://developers.facebook.com/tools/explorer):
   1. Select your app, click *Generate Access Token*, tick: `instagram_basic`, `instagram_content_publish`,
      `pages_show_list`, `pages_read_engagement`, `instagram_manage_insights`, `instagram_manage_comments`
      (`business_management` too if the Page list comes back empty).
   2. Exchange it for a long-lived user token (open in a browser):
      `https://graph.facebook.com/v19.0/oauth/access_token?grant_type=fb_exchange_token&client_id=APP_ID&client_secret=APP_SECRET&fb_exchange_token=SHORT_TOKEN`
   3. Open `https://graph.facebook.com/v19.0/me/accounts?access_token=LONG_USER_TOKEN`.
      The `access_token` shown for your Page is a **Page token that does not expire** → this is `IG_ACCESS_TOKEN`.
      Copy the Page `id` too.
   4. Open `https://graph.facebook.com/v19.0/PAGE_ID?fields=instagram_business_account&access_token=PAGE_TOKEN`.
      The `instagram_business_account.id` is your `IG_USER_ID`.
5. **Free AI key** → https://aistudio.google.com/apikey → `GEMINI_API_KEY`. Optional fallback: https://console.groq.com → `GROQ_API_KEY`.
6. **Telegram (optional)** → message @BotFather → `/newbot` → `TELEGRAM_BOT_TOKEN`; message your bot, then open
   `https://api.telegram.org/bot<TOKEN>/getUpdates` to read your `TELEGRAM_CHAT_ID`.
7. **GitHub** → create a **public** repo (free unlimited Actions minutes, and the raw image URLs Instagram downloads from need
   a public repo) → push this folder.
   Settings → Secrets and variables → Actions → add: `IG_USER_ID`, `IG_ACCESS_TOKEN`, `GEMINI_API_KEY`
   (+ optional `GROQ_API_KEY`, `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`).
   Settings → Actions → General → Workflow permissions → **Read and write**.
8. **Dry run** → Actions → *Instagram Auto-Post* → Run workflow → tick **dry_run**. Check the run summary and the
   `dry-run-preview` artifact.
9. **Go live** → run it once without dry_run (use `date_override` / `force_topic` if you like). After that the cron
   runs daily at 11:00 AM IST with a backup run at 12:00 PM IST (it exits at once if the post already went out).

## Things you must keep an eye on

- **Gemini model names change.** Google retired `gemini-2.0-flash` on 2026-06-01. The bot tries
  `gemini-3.5-flash`, `gemini-3.1-flash-lite`, `gemini-2.5-flash` in order and skips any that return 404/403. If your key
  has access to a different free model, set the `GEMINI_MODEL` secret/env var (comma-separated). Check
  https://ai.google.dev/gemini-api/docs/models for what your free tier can use. If every model fails, the bot still posts
  using template captions — look for "template fallback" in the logs.
- **Lunar festival dates** (Holi, Eid, Navratri, Dussehra, Diwali, Easter) are in `data/festivals.json` for 2025–2027.
  Add next year's dates before January 2028 and double-check them each year.
- **GitHub pauses scheduled workflows after 60 days with no repo activity.** The bot's daily log commits keep it alive;
  if it ever stops, open the Actions tab and click *Enable workflow*.
- **Facebook/Instagram API versions** are pinned at `v19.0` in `src/instagram_api.py` and `src/insights.py`. If Meta retires
  it, bump the version string.
- **Website numbers disagree** (600+ clients vs "8,500 clients"). The bot only uses the numbers in `config/brand.yaml`.

## How it works

| File | Role |
|---|---|
| `src/main.py` | Orchestrator, safety checks, dry-run, approval mode (`--approve`) |
| `src/festivals.py` | `data/festivals.json` + `holidays` library (IN/US/GB), advance wishes, priorities |
| `src/content_planner.py` | Weekly calendar, 30-day no-repeat rotation |
| `src/llm.py` | Gemini → Groq → template fallback, pydantic-validated JSON, 3 retries |
| `src/image_gen.py`, `src/templates/` | 1080x1350 JPEG cards (festival, tip, service, portfolio, stat, hire, quote) + carousels |
| `src/instagram_api.py` | Graph API: single + carousel, status polling, retries, first comment |
| `src/insights.py` | Weekly insights → `data/insights.json` + `data/insights_report.md` |

Images are committed to `assets/generated/` **before** publishing, so Instagram can fetch them from
`raw.githubusercontent.com`; images older than 30 days are deleted.

Edit `config/brand.yaml` (voice, stats, banned words), `config/content_plan.yaml` (topics per weekday),
`data/hashtags.yaml` and `config/schedule.yaml`. To change the posting time, edit the two `cron` lines in
`.github/workflows/post.yml` (UTC; IST = UTC + 5:30).

**Approval mode:** set `approval_mode: true` in `config/schedule.yaml`. The bot sends the preview to Telegram and saves
it; run the workflow with **approve** ticked to publish it.

## Known limits

- The weekly insights job re-weights **hook styles** (used in the next day's prompt). Pillar scores are written to the
  report but do not yet change the weekday calendar.
- Reels are not generated (images and carousels only).
- Test coverage: the suite (65 tests) covers festival detection, the duplicate guard, caption/hashtag validation and rotation, image rendering/overflow, the LLM fallback chain, the planner, weekly insights calculation, HTML-safe Telegram notifications, approval mode, and the mocked Graph API flows.
