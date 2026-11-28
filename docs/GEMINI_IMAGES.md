# Gemini AI Image Generation & Multi-Tier Fallback

> **Module**: `src/ai_image.py`  
> **Primary Provider**: Google Gemini API (`gemini-2.5-flash-image`, `imagen-3.0-generate-002`)  
> **Last Updated**: 2026-11-28

---

## 1. Overview & Architecture

The NCode Social Autopilot includes a 5-tier resilient image generation architecture:

```
[Master Calendar Entry]
          │
          ▼
┌────────────────────────┐
│  build_image_prompt()  │  (Strict palette hexes, negative prompts, safe zones)
└─────────┬──────────────┘
          │
          ▼
┌────────────────────────────────────────────────────────┐
│               generate_ai_hero_image()                 │
│                                                        │
│  Tier 1: Gemini API (Multimodal Flash / Imagen 3)      │ ──[Quota/Billing/5xx]──► Failover
│  Tier 2: Cloudflare Workers AI (FLUX.1 schnell)        │ ──[Exhausted/Error]────► Failover
│  Tier 3: Hugging Face Inference (FLUX.1 / SDXL)        │ ──[Unavailable/503]────► Failover
│  Tier 4: Pollinations.ai (Community FLUX)              │ ──[Timeout/Error]──────► Failover
│  Tier 5: Pure Pillow Template Graphic Design           │ (100% reliable local rendering)
└────────────────────────────────────────────────────────┘
```

The system **never crashes or fails to produce a post** because an image provider is down, out of quota, or unbilled.

---

## 2. Google AI Studio Setup & Billing Reality

> [!IMPORTANT]
> **Billing Requirement**:  
> In Google AI Studio, image generation models (`gemini-2.5-flash-image` and `imagen-3.0-generate-002`) typically have a free-tier quota of **0 RPM** (`limit: 0`, HTTP 429 `RESOURCE_EXHAUSTED`).  
> To use Gemini image generation in production, your Google Cloud project linked to AI Studio must have **Pay-as-you-go billing enabled**.

### Automatic Quota & Billing Failover
If billing is not enabled or quota is exhausted:
1. The engine detects HTTP 429, `limit: 0`, `RESOURCE_EXHAUSTED`, or billing errors on the initial request.
2. It **aborts retrying Gemini immediately** (no endless retry loop).
3. It sends a one-time Telegram alert to the team:  
   `⚠️ Gemini image quota/billing issue detected, using fallback.`
4. It seamlessly hands off generation to Cloudflare Workers AI (or the next available tier).

---

## 3. Environment Variables & Configuration

All settings are configured via environment variables and GitHub Secrets:

| Variable | Default Value | Description |
| :--- | :--- | :--- |
| `GEMINI_API_KEY` | *(Required for Tier 1)* | Google AI Studio API key. Reused from text LLM. |
| `GEMINI_IMAGE_MODEL` | `gemini-2.5-flash-image,imagen-3.0-generate-002` | Comma-separated model IDs, tried in sequential order. |
| `AI_IMAGE_PROVIDERS` | `gemini,cloudflare,huggingface,pollinations` | Ordered fallback chain. Remove or reorder as needed. |
| `GEMINI_IMAGE_DAILY_CAP`| `12` | Hard cost guard. Max Gemini images allowed per IST calendar day. |
| `GEMINI_IMAGE_CANDIDATES`| `1` | Number of candidate images to generate per prompt (1 to 3). |
| `GEMINI_IMAGE_MODE` | `background` | `background` (default, no AI text) or `full_post` (experimental). |
| `ENABLE_AI_IMAGE_GEN` | `true` | Global toggle. Set `false` for 100% pure Pillow templates. |

---

## 4. Cost Guard & Persistent Quota Tracking

To prevent runaway API billing or accidental infinite loops:
- Usage is tracked in `data/ai_image_usage.json`.
- The counter automatically resets at **00:00 IST** (UTC+05:30) every day.
- Once the daily cap (`GEMINI_IMAGE_DAILY_CAP=12`) is reached:
  - Gemini is bypassed immediately.
  - The engine logs: `[AI Image] Daily cap reached (12/12). Falling back to Cloudflare.`
  - Zero additional cost is incurred on Gemini for that day.

### Caching
Generated images are cached deterministically by a SHA-256 hash of `(prompt, model, aspect_ratio, mode)` in:
`assets/generated/ai_cache/{hash}.jpg`
Re-running test suites or daily dry-runs will read from cache with zero API calls.

---

## 5. Composition & Text Separation (Zero Hallucination)

### `background` Mode (Default & Production Standard)
In standard mode:
1. The model generates **only** abstract backgrounds, objects, 3D scenes, or textures.
2. The prompt explicitly bans: `people, faces, hands, any text, letters, numbers, logos, watermarks`.
3. Safe areas (top-left 260×90 px for logo, left 60% for headline) are specified in the prompt as clean/low-contrast.
4. **All text, badges, and the authentic `assets/NCode-logo.png` are composited exclusively by Pillow**.
5. If text background contrast drops below 4.5:1, an automated soft gradient scrim is applied to guarantee WCAG readability.

### `full_post` Mode (Experimental, Config-Gated)
When `GEMINI_IMAGE_MODE=full_post`:
1. The model is asked to render typography inside the canvas.
2. The image is passed through an automated OCR verification check (via Tesseract).
3. If any required headline/hook words are missing or distorted, the render is **instantly rejected**, logged in `data/ai_image_usage.json`, and the system falls back to Pillow `background` compositing.

---

## 6. How to Turn Off or Reconfigure

- **Bypass Gemini (Use Cloudflare/HF only)**:
  ```bash
  AI_IMAGE_PROVIDERS=cloudflare,huggingface,pollinations
  ```
- **Disable All AI Image Generation (Pure Programmatic Pillow Design)**:
  ```bash
  ENABLE_AI_IMAGE_GEN=false
  ```
- **Clear Disk Cache**:
  ```bash
  rm -rf assets/generated/ai_cache/*
  ```

---

## 7. Troubleshooting

| Symptom | Cause | Solution |
| :--- | :--- | :--- |
| `HTTP 429 / RESOURCE_EXHAUSTED` | Free tier Google Cloud project has 0 quota for image models. | Enable billing on Google Cloud project or rely on automatic Cloudflare failover. |
| `Gemini returned no image part` | Model triggered safety filter or returned text only. | The engine automatically falls over to the next provider in the chain. |
| `Daily cap reached (12/12)` | Cap reached for today (IST). | Wait for IST midnight reset or increase `GEMINI_IMAGE_DAILY_CAP` in `.env`. |
| Image looks cropped | Aspect ratio reflow. | Model outputs closest standard ratio (`3:4`, `16:9`, `9:16`), which Pillow then center-crops to exact pixel dimensions with LANCZOS. |
