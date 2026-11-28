# NCode Social Autopilot — Engineering Decisions & Audit Log

> **Document Status**: Living architecture log.  
> **Last Updated**: 2026-11-28 by Antigravity Autonomous Agent

---

## 1. Brand Fact Discrepancies & Resolution

During our audit of repository configuration files versus the live production website ([ncodetechnologies.com](https://www.ncodetechnologies.com)), several fact discrepancies were identified:

| Claim / Metric | Legacy `brand.yaml` | Live Website (`ncodetechnologies.com`) | Resolution in `config/facts.yaml` | Status |
| :--- | :--- | :--- | :--- | :--- |
| **Projects Delivered** | 1000+ projects | **1048+ Projects** | Use **1048+ projects** | ✅ Verified |
| **Engineering Team** | 70+ in-house engineers | **55+ Team Members** | Use **55+ engineers** | ✅ Verified |
| **Global Clients** | 500+ clients | **600+ Clients** | Use **600+ clients** | ✅ Verified |
| **Years in Industry** | 20+ years | **10+ Years** | Use **10+ years** | ✅ Verified |
| **Client Satisfaction** | 98% satisfaction | Not highlighted | Avoid specific %; focus on case studies | ⚠️ Unverified |
| **Code Sharing** | 90%+ code sharing | Not highlighted | Describe qualitatively ("reusable architecture") | ⚠️ Unverified |
| **Cost Savings** | "Cuts spend in half"| Not highlighted | Banned by editorial rule | ❌ Banned |

**Decision**: All automated image layouts and caption generators read strictly from `config/facts.yaml`. No numeric claim is rendered unless marked `verified: true`.

---

## 2. API Access & Ready-to-Post Pack Strategy

### LinkedIn Posts API
- **Official Docs**: LinkedIn requires a verified LinkedIn Page Administrator account, Developer App registration, and approved `w_member_social` or `w_organization_social` scopes under the LinkedIn Marketing Developer Platform.
- **First Comment Requirement**: The first-comment hashtags must be posted via the LinkedIn Social Metadata / Comments API immediately following post creation.
- **Operating Modes**:
  - `LINKEDIN_MODE=api`: Full autonomous publishing via LinkedIn REST API.
  - `LINKEDIN_MODE=pack` (Default / Fallback): Creates complete Ready-to-Post asset package in `outputs/YYYY-MM-DD/linkedin/` with `image.png`, `caption.txt`, `first_comment_hashtags.txt`, and schedule briefing.

### X (Twitter) API v2
- **Official Docs**: X API v2 Free tier provides write-only 1,500 tweets/month for user-level apps, but media upload requires OAuth 1.0a User Context or Basic tier ($100/month).
- **Thread Requirement**: Thread days (2, 5, 12, 23, 25 Nov) require sequential reply chains using `in_reply_to_tweet_id`.
- **Operating Modes**:
  - `X_MODE=api`: Direct tweet & thread publication via Tweepy / HTTP v2.
  - `X_MODE=pack` (Default / Fallback): Creates `outputs/YYYY-MM-DD/x/` containing `banner_1600x900.png`, `tweet_1.txt`, and `thread_chain.txt` numbered sequentially.

---

## 3. Security & Secret Rotation Notice

> [!CAUTION]
> **Credential Rotation Advisory**:  
> The original zip archive shared contained `.env` and active `.git` commit trees. Any API keys or bot tokens present in those legacy archives (e.g. Telegram tokens, Instagram Graph API tokens, Groq/OpenAI keys) should be immediately rotated in production and supplied strictly through environment variables or GitHub Repository Secrets.

A pre-commit secret detection scanner has been deployed at `tools/check_secrets.py` and linked to `.git/hooks/pre-commit` to prevent accidental staging or commit of secret token patterns.

---

## 4. Universal Month-Agnostic Design

All legacy date-specific hardcoded strings (such as `2026-11-27` and `Clarity beats volume` overrides) have been completely removed from:
- `src/calendar_manager.py`
- `src/llm.py`
- `src/main.py`
- `src/templates/creative_engine.py`

The system now parses any month's workbook (e.g. `CEO_December2026_Calendar.xlsx` or `CEO_January2027_Calendar.xlsx`) preserving exact layout and multi-platform extraction logic.

---

## 5. Gemini Image Generation Architecture & Quota Handling

### Supported Image Model IDs & Defaults
- **Primary Model**: `gemini-2.5-flash-image` (Google GenAI native multimodal image generation) or `gemini-2.0-flash-exp`.
- **Diffusion Alternate**: `imagen-3.0-generate-002` (Dedicated high-fidelity Imagen 3 text-to-image).
- **Configurable Env Var**: `GEMINI_IMAGE_MODEL` (comma-separated, tried in order, default: `gemini-2.5-flash-image,imagen-3.0-generate-002`).

### Request Shapes & Response Parsing
1. **Gemini Multimodal (`generateContent`)**:
   - **Endpoint**: `POST https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent`
   - **Payload**:
     ```json
     {
       "contents": [{"parts": [{"text": "<prompt>"}]}],
       "generationConfig": {
         "responseModalities": ["TEXT", "IMAGE"],
         "imageConfig": {
           "aspectRatio": "3:4"
         }
       }
     }
     ```
   - **Response Decoding**: Extracts `candidates[0].content.parts[...].inlineData.data` (Base64 JPEG/PNG), decoded to PIL Image.

2. **Imagen 3 (`:predict`)**:
   - **Endpoint**: `POST https://generativelanguage.googleapis.com/v1beta/models/{model}:predict`
   - **Payload**:
     ```json
     {
       "instances": [{"prompt": "<prompt>"}],
       "parameters": {
         "sampleCount": 1,
         "aspectRatio": "3:4",
         "outputMimeType": "image/jpeg"
       }
     }
     ```
   - **Response Decoding**: Extracts `predictions[0].bytesBase64Encoded`, decoded to PIL Image.

### Quota, Billing & Fallback Policy
- **Free Tier Reality**: Google's image generation models require a billing-enabled Google Cloud / AI Studio project; free tier projects typically have a quota of 0 RPM (`limit: 0`, HTTP 429 `RESOURCE_EXHAUSTED`).
- **Fast Failover**: When HTTP 429, `limit: 0`, or billing errors are returned, the engine **immediately aborts retrying Gemini**, logs a clear warning, sends a one-time Telegram warning, and falls back to the next provider:
  `Gemini Image → Cloudflare Workers AI (FLUX.1) → Hugging Face (SDXL) → Pollinations.ai → Pure Pillow Design`.
- **Cost Guard & Daily Cap**:
  - `GEMINI_IMAGE_DAILY_CAP` defaults to **12 images/day**.
  - Usage is tracked per IST calendar day in `data/ai_image_usage.json`.
  - When the cap is reached, Gemini is skipped and the chain proceeds directly to Cloudflare.
- **Prompt & Text Invariance**:
  - In default `background` mode, the model generates NO text, typography, human faces, or logos. All typography, branding, and graphics are composited strictly by Pillow.
  - `full_post` mode is experimental and OFF by default (`GEMINI_IMAGE_MODE=background`). When enabled, generated images must pass strict OCR verification matching all required words before acceptance.
