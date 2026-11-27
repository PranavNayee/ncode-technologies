"""NCode Technologies Instagram Reels — Script Generator.

Generates high-retention, 20-35 second vertical video scripts across NCode Technologies' core pillars:
  1. AI & Automation Solutions
  2. Web Development & Scalable Cloud
  3. Mobile App Development
  4. Digital Marketing & Business Growth

Each script consists of 5 to 7 short, punchy scenes with spoken narration
and synchronized visual data (hook, stat, bullets, flow, compare, code, chat, cta).
"""
from __future__ import annotations

import json
import logging
import random
import re
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field

from src.llm import call_llm
from src.utils import load_brand

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Data Models
# ---------------------------------------------------------------------------

class ReelScene(BaseModel):
    kind: str = Field(description="hook | bullets | stat | flow | compare | code | chat | takeaway | cta")
    narration: str = Field(description="On-screen text and Roman caption, 6-14 words max per scene")
    speech: Optional[str] = Field(default=None, description="Mixed Devanagari+English spoken form for native TTS pronunciation")
    visual: Dict[str, Any] = Field(default_factory=dict, description="Visual drawer parameters")


class ReelScript(BaseModel):
    pillar: str
    topic_id: str
    title: str
    headline: str
    caption: str
    hashtags: List[str]
    scenes: List[ReelScene]
    target_duration: float = 24.0


# ---------------------------------------------------------------------------
# High-Quality Curated Fallback Scripts (100% Reliable Offline / Safe fallback)
# ---------------------------------------------------------------------------

FALLBACK_SCRIPTS: Dict[str, ReelScript] = {
    "automation_hinglish": ReelScript(
        pillar="automation",
        topic_id="ai_agents_hinglish",
        title="Delete Excel in 2026: AI Autopilot Blueprint",
        headline="Manual data entry band karo! 🤖",
        caption=(
            "Delete Excel right now! 💥\n\n"
            "2026 mein agar aapki team abhi bhi manual copy-pasting, emails ya data entry kar rahi hai, "
            "toh aap literally payroll pe aag laga rahe hain.\n\n"
            "NCode Technologies ke autonomous AI agents lead qualification, CRM updates aur client onboarding "
            "ko 100% autopilot pe chalate hain—sub-second speed aur zero mistakes ke saath.\n\n"
            "Comment karein 'AUTOMATE' aur paayein hamara exclusive 2026 AI Architecture Roadmap bilkul free! 👇\n\n"
            "#NCodeTechnologies #InnovateTransformScale #AIAgent #AutomationSolutions #TechFounders #ScaleFaster"
        ),
        hashtags=["#ncodetechnologies", "#aiautomation", "#businessgrowth", "#techsolutions", "#automation", "#futureofwork"],
        target_duration=25.0,
        scenes=[
            ReelScene(
                kind="hook",
                narration="Delete Excel right now! 2026 mein manual copy paste karna band karo!",
                speech="Delete Excel right now! दो हज़ार छब्बीस में manual copy paste करना बंद करो!",
                visual={"text": "Delete Excel in 2026", "tag": "🚨 10X SECRET", "emoji": "⚡"},
            ),
            ReelScene(
                kind="compare",
                narration="Purana tareeka slow aur expensive hai, jabki NCode AI agent 24/7 autopilot pe kaam karta hai.",
                speech="पुराना तरीका slow और expensive है, जबकि NCode AI agent चौबीस घंटे autopilot पे काम करता है।",
                visual={
                    "left_title": "Old Manual Trap",
                    "right_title": "NCode Autopilot",
                    "left": ["3 Team Members", "High Salary Burn", "Slow Output"],
                    "right": ["1 AI Agent", "0.4s Speed", "100% Autopilot"],
                },
            ),
            ReelScene(
                kind="stat",
                narration="Custom AI automation se companies ka operational overhead poore 60 percent drop ho jata hai.",
                speech="Custom AI automation से companies का operational overhead पूरे साठ percent drop हो जाता है।",
                visual={"big": "60%", "caption": "Instant Drop in Monthly Overhead", "emoji": "📉"},
            ),
            ReelScene(
                kind="chat",
                narration="Watch live: client query aati hai aur AI agent 12 seconds mein deal qualify karke call book karta hai.",
                speech="Watch live: client query आती है और AI agent बारह seconds में deal qualify करके call book करता है।",
                visual={
                    "user": "We need custom enterprise AI for 50 users.",
                    "ai": "Demo booked for Thursday 2 PM. Architecture roadmap sent!",
                },
            ),
            ReelScene(
                kind="takeaway",
                narration="Don't work FOR your business. Make AI work FOR you. Yahi hai NCode formula.",
                speech="Don't work FOR your business. Make AI work FOR you. यही है NCode formula.",
                visual={"text": "Don't Work For Your Business. Make AI Work For You.", "terms": ["AI Agents", "Automate", "10X Scale"]},
            ),
            ReelScene(
                kind="cta",
                narration="Abhi follow karein NCode Technologies aur comment karein AUTOMATE for our free blueprint.",
                speech="अभी follow करें NCode Technologies और comment करें AUTOMATE for our free blueprint.",
                visual={"text": "Comment 'AUTOMATE' for Free Blueprint", "brand": "NCODE TECHNOLOGIES"},
            ),
        ],
    ),
    "automation_agent": ReelScript(
        pillar="automation",
        topic_id="ai_agents_business",
        title="How AI Agents Run Businesses on Autopilot",
        headline="Still doing repetitive manual tasks in 2026? 🤖",
        caption=(
            "Most businesses waste 20+ hours a week on repetitive manual workflows: "
            "copying lead data, answering FAQs, and syncing databases.\n\n"
            "At NCode Technologies, we build custom autonomous AI agents that handle lead qualification, "
            "CRM updates, and instant client support 24/7 without breaking a sweat.\n\n"
            "Ready to automate your operations and scale faster? DM us 'AUTOMATE' or tap the link in bio.\n\n"
            "#NCodeTechnologies #InnovateTransformScale #AIAgent #Automation"
        ),
        hashtags=["#ncodetechnologies", "#aiautomation", "#businessautomation", "#techinnovation", "#futureofwork"],
        target_duration=22.0,
        scenes=[
            ReelScene(
                kind="hook",
                narration="Still wasting 20 hours every week doing manual repetitive data entry?",
                visual={"text": "Stop Doing Manual Work in 2026", "emoji": "⏳"},
            ),
            ReelScene(
                kind="compare",
                narration="Manual operations are slow, error-prone, and drain your team's energy.",
                visual={
                    "left_title": "Manual Way",
                    "right_title": "NCode AI",
                    "left": ["Slow copy-pasting", "Human errors", "High payroll burn"],
                    "right": ["Sub-second speed", "Zero mistakes", "24/7 Autopilot"],
                },
            ),
            ReelScene(
                kind="stat",
                narration="Custom AI automation cuts operational overhead by up to 60 percent.",
                visual={"big": "60%", "caption": "Reduction in Operational Overhead", "emoji": "⚡"},
            ),
            ReelScene(
                kind="chat",
                narration="Watch our AI agent instantly qualify leads and book client meetings.",
                visual={
                    "user": "Hi, we need custom ERP automation for 50 users.",
                    "ai": "Scheduled! Demo set for Thursday 2 PM. Proposal dispatched.",
                },
            ),
            ReelScene(
                kind="takeaway",
                narration="Innovate. Transform. Scale. That is the NCode formula.",
                visual={"text": "Innovate. Transform. Scale.", "terms": ["AI Agents", "Workflows", "Growth"]},
            ),
            ReelScene(
                kind="cta",
                narration="Follow NCode Technologies and DM us AUTOMATE to transform your business today.",
                visual={"text": "DM 'AUTOMATE' to Transform Your Business", "brand": "NCODE TECHNOLOGIES"},
            ),
        ],
    ),
    "web_speed": ReelScript(
        pillar="web",
        topic_id="web_speed_conversions",
        title="Why 1-Second Page Delay Kills 20% of Conversions",
        headline="Is your website silently losing you customers? 🚀",
        caption=(
            "Every single 100ms of latency costs you real revenue.\n\n"
            "Modern users don't wait for bloated websites to load. If your site takes longer than 2.5 seconds, "
            "over half of your visitors bounce straight to your competitors.\n\n"
            "NCode Technologies builds ultra-fast, high-converting websites engineered with Next.js, "
            "edge caching, and sleek micro-interactions that turn visitors into paying clients.\n\n"
            "#NCodeTechnologies #WebDevelopment #NextJS #ConversionOptimization"
        ),
        hashtags=["#ncodetechnologies", "#webdev", "#nextjs", "#techstartup", "#digitaltransformation"],
        target_duration=24.0,
        scenes=[
            ReelScene(
                kind="hook",
                narration="Did you know a single second of page delay kills 20 percent of conversions?",
                visual={"text": "1 Second Delay Kills 20% Sales", "emoji": "📉"},
            ),
            ReelScene(
                kind="flow",
                narration="Here is what happens when someone clicks your link.",
                visual={
                    "heading": "Visitor Journey",
                    "steps": [
                        {"label": "Clicks link", "emoji": "👆"},
                        {"label": "Site loads slow", "emoji": "⏳"},
                        {"label": "Visitor bounces", "emoji": "🚪"},
                    ],
                    "caption": "Lost sale to your competitor",
                },
            ),
            ReelScene(
                kind="stat",
                narration="Sub-second websites see over three times higher client conversion rates.",
                visual={"big": "3.2X", "caption": "Higher Conversion on Sub-Second Sites", "emoji": "🚀"},
            ),
            ReelScene(
                kind="bullets",
                narration="NCode optimizes 3 core pillars: edge caching, clean code, and reactive UI.",
                visual={
                    "heading": "The NCode Stack",
                    "items": ["Global Edge CDN Caching", "Zero Bloat Modern Frameworks", "High-Converting UX Design"],
                },
            ),
            ReelScene(
                kind="cta",
                narration="Build a website that actually prints revenue. Follow NCode Technologies today.",
                visual={"text": "Innovate. Transform. Scale.", "brand": "NCODE TECHNOLOGIES"},
            ),
        ],
    ),
    "app_flutter": ReelScript(
        pillar="app",
        topic_id="flutter_vs_native",
        title="How Smart Startups Ship Apps in Half the Time",
        headline="Native vs Cross-Platform: How to launch 2x faster 📱",
        caption=(
            "Should you build two separate codebases for iOS and Android, or ship one unified high-performance app?\n\n"
            "With modern Flutter & Kotlin Multiplatform, you get 60 FPS native performance, "
            "a unified codebase, and 50% lower maintenance costs.\n\n"
            "At NCode Technologies, we engineer enterprise-grade mobile applications from idea to App Store launch.\n\n"
            "#NCodeTechnologies #AppDevelopment #Flutter #MobileApps #TechSolutions"
        ),
        hashtags=["#ncodetechnologies", "#appdevelopment", "#flutterdev", "#mobileapp", "#softwareengineering"],
        target_duration=23.0,
        scenes=[
            ReelScene(
                kind="hook",
                narration="How are smart tech founders launching iOS and Android apps in half the time?",
                visual={"text": "Ship iOS & Android 2X Faster", "emoji": "📱"},
            ),
            ReelScene(
                kind="compare",
                narration="Building two separate native codebases doubles your cost and doubles your bugs.",
                visual={
                    "left_title": "Dual Native",
                    "right_title": "Unified Stack",
                    "left": ["2x dev team cost", "Desynced features", "Slow updates"],
                    "right": ["Single codebase", "Pixel-perfect UI", "Instant deployment"],
                },
            ),
            ReelScene(
                kind="code",
                narration="One clean reactive codebase compiles natively to both Apple and Google devices.",
                visual={
                    "heading": "NCode App Architecture",
                    "lines": [
                        "class NCodeApp extends StatelessWidget {",
                        "  Widget build(BuildContext context) {",
                        "    return CupertinoScaffold(",
                        "      speed: 60.fps,",
                        "      status: 'Ready to Scale',",
                        "    );",
                        "  }",
                        "}",
                    ],
                },
            ),
            ReelScene(
                kind="stat",
                narration="Cut your time to market by 50 percent and dominate your industry.",
                visual={"big": "50%", "caption": "Faster Time to App Store Market", "emoji": "🏆"},
            ),
            ReelScene(
                kind="cta",
                narration="Got an app idea? Follow NCode Technologies and let us engineer your vision.",
                visual={"text": "Launch Your Dream App with NCode", "brand": "NCODE TECHNOLOGIES"},
            ),
        ],
    ),
}


# ---------------------------------------------------------------------------
# Prompt Schema for LLM (Viral Tech Content Creator Standard)
# ---------------------------------------------------------------------------

REEL_PROMPT_SCHEMA = """Scene kinds and their "visual" fields (keep texts SHORT, high impact for mobile):
- hook:     {"text": "intriguing claim or question, max 6 words", "tag": "pattern interrupt tag, e.g. 🚨 10X SECRET or ⚡ STOP DOING THIS", "emoji": "one emoji"}
- bullets:  {"heading": "max 4 words", "items": ["max 5 words each", 2 to 3 items]}
- flow:     {"heading": "max 4 words", "steps": [{"label": "max 3 words", "emoji": "one emoji"}, 2 to 4 steps], "caption": "optional max 6 words"}
- compare:  {"left_title": "max 3 words", "right_title": "max 3 words", "left": ["max 4 words", 2 to 3 items], "right": ["max 4 words", 2 to 3 items]}
- code:     {"heading": "max 4 words", "lines": ["valid clean code, max 32 chars per line, max 6 lines"]}
- stat:     {"big": "bold number/metric, max 8 chars", "caption": "max 6 words", "emoji": "one emoji"}
- chat:     {"user": "client query, max 60 chars", "ai": "AI answer showing result, max 100 chars"}
- takeaway: {"text": "core business insight, max 10 words", "terms": ["term1", "term2", "term3"]}
- cta:      {"text": "Comment 'AUTOMATE' for Free Blueprint", "brand": "NCODE TECHNOLOGIES"}"""


REEL_SYSTEM_PROMPT = """You are an elite Tech Content Creator, Viral Video Producer & Creative Director for "NCode Technologies".
Brand Tagline: Transforming Ideas into Digital Realities
Brand Slogan: Innovate. Transform. Scale.
Company Services: Web Development, Mobile Apps, eCommerce, AI Automation, Digital Engineering.

Goal: Write a high-retention, viral 20-30 second Instagram Reel / Short script that stops the viewer's thumb in the first 1.5 seconds.
Creator Mindset: Think like top tech influencers (@levelsio, @sama, Hormozi, Vox). Confident, direct, energetic founder energy. No boring corporate brochures. No "Hello guys" or filler intros.

Rules for Viral Retention:
1. Pattern Interrupt (Scene 1): Call out a painful habit, shocking cost, or secret tool immediately (e.g. "Delete Excel right now!", "Why 95% of businesses fail in 2026").
2. High Contrast (Scene 2): Contrast the painful manual old way vs the automated unfair advantage.
3. Proof & Demonstration (Scene 3): Show a concrete 10x metric or live AI agent interaction.
4. Actionable Takeaway (Scene 4): One memorable mental model or principle.
5. Conversion CTA (Scene 5): High-value lead magnet offer (e.g. "Comment AUTOMATE for our free architecture roadmap").

Spoken Narration Rule: Punchy, spoken style. 6 to 14 words per scene.
Visual Rule: Keep on-screen text short, punchy, and formatted with emojis.

Return ONLY a valid JSON object matching this schema:
{
  "pillar": "automation|web|app|marketing",
  "topic_id": "topic_name",
  "title": "Short title",
  "headline": "Curiosity hook headline for caption, 1 emoji",
  "caption": "Full Instagram caption with hook, explanation, value proposition, and call to action",
  "hashtags": ["#ncodetechnologies", "#tech", "#ai", "#coding", "#businessgrowth"],
  "scenes": [
    {"kind": "hook", "narration": "...", "visual": {"text": "...", "tag": "...", "emoji": "..."}},
    {"kind": "compare", "narration": "...", "visual": {...}},
    {"kind": "stat", "narration": "...", "visual": {...}},
    {"kind": "takeaway", "narration": "...", "visual": {...}},
    {"kind": "cta", "narration": "...", "visual": {...}}
  ]
}
"""


def generate_reel_script(
    pillar: Optional[str] = None,
    topic: Optional[str] = None,
    brand: Optional[dict] = None,
    language: str = "hinglish",
) -> ReelScript:
    """Generate a structured ReelScript using LLM or robust curated fallback.
    
    language can be 'hinglish' (Hindi + English tech mix) or 'english'.
    """
    if brand is None:
        brand = load_brand()

    chosen_pillar = pillar or random.choice(["automation", "web", "app", "marketing"])
    
    # Try LLM generation first
    try:
        lang_note = (
            "LANGUAGE (CRITICAL): Write in natural, modern conversational HINGLISH (Hindi + English tech terms written in Latin/English alphabets). "
            "Example: 'Kya aapka business abhi bhi manual data entry mein ghanto waste kar raha hai?', 'NCode AI ke saath aapke operations 100% autopilot pe chalenge.' "
            if language == "hinglish"
            else "LANGUAGE: Professional and punchy spoken English."
        )
        user_prompt = (
            f"Write a viral Instagram Reel about: {topic or chosen_pillar} for NCode Technologies.\n"
            f"Pillar: {chosen_pillar}\n"
            f"{lang_note}\n\n"
            f"{REEL_PROMPT_SCHEMA}\n"
        )
        raw_response = call_llm(
            system_prompt=REEL_SYSTEM_PROMPT,
            user_prompt=user_prompt,
            response_format="json",
        )
        
        # Parse JSON
        data = json.loads(raw_response)
        scenes = [ReelScene(**sc) for sc in data.get("scenes", [])]
        if len(scenes) >= 3:
            script = ReelScript(
                pillar=data.get("pillar", chosen_pillar),
                topic_id=data.get("topic_id", f"{chosen_pillar}_reel"),
                title=data.get("title", f"NCode Technologies: {chosen_pillar.title()}"),
                headline=data.get("headline", "Enterprise Digital Solutions That Drive Real Growth 🚀"),
                caption=data.get("caption", "Innovate. Transform. Scale. with NCode Technologies."),
                hashtags=data.get("hashtags", ["#ncodetechnologies", "#techsolutions", "#innovation"]),
                scenes=scenes,
            )
            logger.info("Successfully generated Reel script via LLM: %s (%d scenes, lang=%s)", script.title, len(scenes), language)
            return script
    except Exception as e:
        logger.warning("LLM Reel script generation failed or offline (%s). Using curated fallback.", e)

    # Use curated fallback
    if language == "hinglish" and chosen_pillar in ("automation", "marketing"):
        fallback = FALLBACK_SCRIPTS["automation_hinglish"]
    elif chosen_pillar in ("automation", "marketing"):
        fallback = FALLBACK_SCRIPTS["automation_agent"]
    elif chosen_pillar == "app":
        fallback = FALLBACK_SCRIPTS["app_flutter"]
    else:
        fallback = FALLBACK_SCRIPTS["web_speed"]

    return fallback.model_copy(deep=True)
