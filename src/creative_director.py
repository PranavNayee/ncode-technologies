"""Creative Director AI Engine for NCode Social Autopilot.

Transforms DayPlan inputs into strict, high-craft CreativeBrief JSON structures:
1. Extracts the single 3-second core message.
2. Brainstorms & scores 3 distinct visual metaphors (1 winner, 2 rejected).
3. Selects layout from an expanded library with a 5-post anti-repetition memory.
4. Adheres to strict typography hierarchy (Headline <= 8 words, 1 accent word, Supporting <= 18 words).
5. Provides multi-format reflow specifications (1080x1350, 1600x900, 1080x1920).
"""
from __future__ import annotations

import json
import logging
import os
import re
from dataclasses import asdict
from datetime import date
from pathlib import Path
from typing import Any, Optional

from pydantic import BaseModel, Field

from src.calendar_loader import DayPlan

logger = logging.getLogger(__name__)

ROOT = Path(__file__).resolve().parent.parent

# 16-Archetype Layout Library
VALID_LAYOUTS = [
    "loop_diagram",                 # Circular flywheel / retention trajectory
    "before_after_split",           # Chaos vs Clarity side-by-side
    "checklist_card",               # 3-to-4 item structured checklist
    "decision_flow",                # Decision branching nodes
    "domino_chain",                 # Compounding cause & effect nodes
    "stopwatch",                    # Countdown / latency / speed card
    "phone_mockup",                 # Clean minimal UI on mobile frame
    "ledger_notebook",              # Clean financial / ROI balance sheet
    "staircase_minimal",            # Ascending step milestone progression
    "empty_chair_scene",            # Spatial executive absence / risk scene
    "product_wireframe_callouts",   # Architectural wireframe blueprint
    "two_phones_magnifier",         # Zoom comparison on mobile viewport
    "lockscreen_notifications",     # Stack of realistic push alerts
    "festival_greeting",            # Warm, uncluttered holiday greeting
    "quote_editorial",              # High-contrast leadership manifesto
    "stat_spotlight",               # Verified metric spotlight
    "portrait_hero",                # Authentic leadership photo (conditional)
]


class VisualMetaphor(BaseModel):
    concept: str = Field(description="Name or title of the visual metaphor")
    visual_description: str = Field(description="Concrete vector description of what is drawn on canvas")
    clarity_score: float = Field(ge=1.0, le=10.0, description="Can a stranger grasp this in 3 seconds?")
    originality_score: float = Field(ge=1.0, le=10.0, description="Avoids stock cliches and fake charts")
    brand_fit_score: float = Field(ge=1.0, le=10.0, description="Fits NCode calm, senior engineering identity")
    composite_score: float = Field(ge=1.0, le=10.0, description="Weighted total score")
    rationale: str = Field(description="Why this metaphor works or was rejected")


class FormatReflow(BaseModel):
    aspect_ratio: str
    dimensions: list[int]
    layout_type: str
    headline_max_lines: int
    hero_zone_percent: int


class CreativeBrief(BaseModel):
    date: str
    single_message_in_3s: str
    winning_metaphor: VisualMetaphor
    rejected_metaphors: list[VisualMetaphor]
    layout: str
    palette: str = Field(description="'A' (Website Light) or 'B' (Obsidian Tech)")
    kicker: str = Field(description="Uppercase category kicker e.g. 'ECOMMERCE · RETENTION'")
    hook_text: str = Field(description="Exact verbatim hook from calendar row")
    headline: str = Field(description="Huge bold headline, strictly 8 words or fewer")
    highlight_word: str = Field(description="Single accent word inside headline")
    supporting_line: str = Field(description="Clean supporting copy, strictly 18 words or fewer")
    cta: str = Field(default="ncodetechnologies.com")
    background_prompt: str = Field(description="Abstract background prompt for Gemini image model (zero people/text)")
    alt_text: str = Field(description="Descriptive accessibility alt-text for screen readers")
    design_rationale: str
    per_format_reflow: dict[str, FormatReflow]


def get_recent_layouts(n: int = 5) -> list[str]:
    """Read recently used layouts from data/posted_log.json to prevent repetition."""
    log_path = ROOT / "data" / "posted_log.json"
    if not log_path.exists():
        return []
    try:
        data = json.loads(log_path.read_text(encoding="utf-8"))
        layouts = []
        for item in reversed(data):
            l = item.get("layout")
            if l and l not in layouts:
                layouts.append(l)
            if len(layouts) >= n:
                break
        return layouts
    except Exception:
        return []


def _pick_palette_for_topic(topic: str, graphic_idea: str, post_date: Optional[date] = None) -> str:
    """Alternate between Palette A (Light) and Palette B (Dark) across consecutive days."""
    if post_date is not None:
        # 2026-12-02 -> A (Light), 2026-12-03 -> B (Dark), 2026-12-04 -> A (Light), etc.
        anchor = date(2026, 12, 2).toordinal()
        return "A" if ((post_date.toordinal() - anchor) % 2 == 0) else "B"
    text = f"{topic} {graphic_idea}".lower()
    if any(k in text for k in ("ai", "artificial intelligence", "cloud", "aws", "architecture", "devops", "benchmark", "database")):
        return "B"
    return "A"


def _generate_deterministic_brief(plan: DayPlan, recent_layouts: list[str]) -> CreativeBrief:
    """Heuristic, 100% deterministic Creative Director fallback that guarantees craft standards."""
    topic_low = (plan.topic + " " + plan.hook + " " + plan.graphic_idea).lower()
    palette = _pick_palette_for_topic(plan.topic, plan.graphic_idea, post_date=plan.date)

    # 1. Metaphor Generation & Scoring
    m1 = VisualMetaphor(
        concept="Momentum Return Loop",
        visual_description="Left node representing initial purchase or sprint start, vector arc looping to node 2, with smooth return trajectory.",
        clarity_score=9.2,
        originality_score=8.8,
        brand_fit_score=9.5,
        composite_score=9.15,
        rationale="Instantly explains the difference between a one-time transaction and compound retention."
    )
    m2 = VisualMetaphor(
        concept="Before vs After Chaos Filter",
        visual_description="Left red/warning panel with messy scattered nodes, right clean navy panel with structured linear progression.",
        clarity_score=8.4,
        originality_score=7.6,
        brand_fit_score=8.5,
        composite_score=8.15,
        rationale="Effective contrast, but slightly more common in SaaS marketing."
    )
    m3 = VisualMetaphor(
        concept="Precision Latency Dial",
        visual_description="Minimal stopwatch dial indicating 3-second checkout threshold with green pass zone.",
        clarity_score=8.0,
        originality_score=7.2,
        brand_fit_score=8.0,
        composite_score=7.75,
        rationale="Clear for speed topics, less versatile for leadership philosophy."
    )

    # Winner selection
    if "second purchase" in topic_low or "retention" in topic_low or "one month left" in topic_low:
        winner = m1
        rejected = [m2, m3]
        preferred_layout = "loop_diagram"
    elif "spreadsheet" in topic_low or "before" in topic_low or "chaos" in topic_low:
        winner = m2
        rejected = [m1, m3]
        preferred_layout = "before_after_split"
    elif "speed" in topic_low or "seconds" in topic_low or "fast" in topic_low:
        winner = m3
        rejected = [m1, m2]
        preferred_layout = "stopwatch"
    elif "diwali" in topic_low or "mubarak" in topic_low:
        winner = VisualMetaphor(
            concept="Minimal Warm Diyas Geometry",
            visual_description="Three minimalist vector clay diyas with warm glowing orange apex flames on peach canvas.",
            clarity_score=9.6, originality_score=9.0, brand_fit_score=9.8, composite_score=9.45,
            rationale="Respectful, elegant, zero stock clichés."
        )
        rejected = [m1, m2]
        preferred_layout = "festival_greeting"
    elif "checklist" in topic_low or "steps" in topic_low or "loops" in topic_low:
        winner = VisualMetaphor(
            concept="Three-Point Milestone Anchor",
            visual_description="Numbered white card container with solid navy check indicators and horizontal progress line.",
            clarity_score=9.0, originality_score=8.2, brand_fit_score=9.2, composite_score=8.8,
            rationale="Structured and easily scannable in 3 seconds."
        )
        rejected = [m1, m3]
        preferred_layout = "checklist_card"
    elif "mobile" in topic_low or "flutter" in topic_low or "ios" in topic_low or "android" in topic_low:
        winner = VisualMetaphor(
            concept="Clean Minimal Mobile Viewport",
            visual_description="Minimal sleek smartphone frame floating with high-contrast UI micro-interaction card.",
            clarity_score=9.1, originality_score=8.5, brand_fit_score=9.3, composite_score=8.95,
            rationale="Immediate visual cue for mobile engineering excellence."
        )
        rejected = [m1, m2]
        preferred_layout = "phone_mockup"
    elif any(k in topic_low for k in ("architecture", "cloud", "infrastructure", "devops", "kubernetes", "backend")):
        winner = VisualMetaphor(
            concept="Architectural Systems Blueprint",
            visual_description="System topology schematic with clean vector server nodes and sub-millisecond data pipelines.",
            clarity_score=9.3, originality_score=8.7, brand_fit_score=9.6, composite_score=9.2,
            rationale="Signals enterprise cloud authority and disciplined system design."
        )
        rejected = [m1, m3]
        preferred_layout = "product_wireframe_callouts"
    elif any(k in topic_low for k in ("metric", "stat", "percent", "%", "roi", "sla", "latency")):
        winner = VisualMetaphor(
            concept="Verified Metric Spotlight",
            visual_description="Massive high-contrast numeric display with supporting performance indicators.",
            clarity_score=9.5, originality_score=8.4, brand_fit_score=9.2, composite_score=9.05,
            rationale="Concrete data-backed proof stops scrolling immediately."
        )
        rejected = [m2, m3]
        preferred_layout = "stat_spotlight"
    elif "cyber monday" in topic_low or "founder wisdom" in topic_low or "ashish" in topic_low:
        winner = VisualMetaphor(
            concept="Executive Thought Leadership Desk",
            visual_description="Authentic Managing Director desk portrait with strategic system resilience takeaways.",
            clarity_score=9.4, originality_score=9.0, brand_fit_score=9.7, composite_score=9.35,
            rationale="Human connection and founder credibility for peak business moments."
        )
        rejected = [m1, m2]
        preferred_layout = "portrait_hero"
    else:
        # Dynamic fallback multi-archetype rotation across days
        day_archetypes = [
            ("Commanding Executive Pull-Quote", "Elevated white card with bold headline and numbered foundational principles.", "quote_editorial"),
            ("Milestone Staircase Progression", "Ascending step milestone progression with key architectural markers.", "staircase_minimal"),
            ("Engineering Decision Tree", "Structured decision flow branching with clear choice nodes and tradeoffs.", "decision_flow"),
            ("Balance Sheet Ledger", "Clean corporate ledger balance sheet comparing legacy cost vs automated efficiency.", "ledger_notebook"),
            ("Cascading Domino Chain", "Compounding cause-and-effect domino sequence showing system ripple effect.", "domino_chain"),
        ]
        chosen_title, chosen_desc, chosen_layout = day_archetypes[plan.date.toordinal() % len(day_archetypes)]
        winner = VisualMetaphor(
            concept=chosen_title,
            visual_description=chosen_desc,
            clarity_score=8.9, originality_score=8.4, brand_fit_score=9.3, composite_score=8.85,
            rationale="Provides fresh daily visual identity and breaks aesthetic monotony."
        )
        rejected = [m1, m2]
        preferred_layout = chosen_layout

    # Anti-repetition check against last 5 layouts
    layout = preferred_layout
    if layout in recent_layouts:
        for alt in VALID_LAYOUTS:
            if alt not in recent_layouts and alt != "portrait_hero":
                layout = alt
                break

    # Extract headline & highlight word (strictly <= 8 words)
    q_match = re.search(r"[\x27\"]([^\x27\"]+)[\x27\"]", plan.graphic_idea)
    raw_headline = q_match.group(1).strip() if q_match else plan.hook
    if "say on dec 31" in raw_headline.lower():
        headline = "What will you say on Dec 31?"
    else:
        words_temp = raw_headline.split()
        if len(words_temp) > 8:
            headline = " ".join(words_temp[:8])
        else:
            headline = raw_headline
    words = headline.split()

    # Highlight word
    highlight_word = words[-1] if words else "Focus"
    for w in ("second", "speed", "quality", "trust", "reliability", "clarity", "31?", "dec"):
        for word in words:
            if w in word.lower():
                highlight_word = word
                break

    # Supporting line (strictly <= 18 words)
    supporting_line = "Discounts buy one order. Trust, tracking and support earn the next."
    if "one month" in topic_low:
        supporting_line = "32 days left. Pick 3 things that will make you proud on Dec 31."
    elif "spreadsheet" in topic_low:
        supporting_line = "One person understands it. When they are away, the company stops."
    elif "speed" in topic_low:
        supporting_line = "Every second of checkout delay quietly drops conversion rates."

    # Format reflow mappings
    reflow = {
        "portrait_1080x1350": FormatReflow(
            aspect_ratio="4:5",
            dimensions=[1080, 1350],
            layout_type=layout,
            headline_max_lines=2,
            hero_zone_percent=45
        ),
        "banner_1600x900": FormatReflow(
            aspect_ratio="16:9",
            dimensions=[1600, 900],
            layout_type=layout,
            headline_max_lines=2,
            hero_zone_percent=40
        ),
        "story_1080x1920": FormatReflow(
            aspect_ratio="9:16",
            dimensions=[1080, 1920],
            layout_type=layout,
            headline_max_lines=3,
            hero_zone_percent=50
        )
    }

    clean_kicker = re.sub(r"^[\s💡🌐🏆🛒⭐🎉🔥✨✦•\-]+", "", plan.topic).upper()

    return CreativeBrief(
        date=plan.date.isoformat(),
        single_message_in_3s=winner.concept,
        winning_metaphor=winner,
        rejected_metaphors=rejected,
        layout=layout,
        palette=palette,
        kicker=clean_kicker or "LEADERSHIP · SYSTEMS",
        hook_text=plan.hook,
        headline=headline,
        highlight_word=highlight_word,
        supporting_line=supporting_line,
        cta="ncodetechnologies.com",
        background_prompt=f"Abstract minimalist geometric surfaces in soft {palette} gradient, soft ambient lighting, clean empty safe zone top-left, zero people, zero text.",
        alt_text=f"Graphic for NCode Technologies: {headline}. {supporting_line}",
        design_rationale=f"Selected {layout} using {winner.concept} to communicate {plan.hook} clearly within 3 seconds while maintaining 5-post anti-repetition variety.",
        per_format_reflow=reflow
    )


class CreativeDirector:
    """Creative Director AI Engine with Gemini LLM ideation and deterministic fallback."""

    def __init__(self, model_name: Optional[str] = None):
        self.model_name = model_name or os.getenv("GEMINI_MODEL", "gemini-2.5-flash")

    def create_brief(self, plan: DayPlan) -> CreativeBrief:
        """Generate a complete CreativeBrief for a DayPlan."""
        recent_layouts = get_recent_layouts(5)

        # Attempt Gemini text API call if key is present
        api_key = os.getenv("GEMINI_API_KEY")
        if api_key:
            try:
                import google.generativeai as genai  # type: ignore
                genai.configure(api_key=api_key)
                model = genai.GenerativeModel(self.model_name)

                prompt = f"""You are the Executive Creative Director for NCode Technologies (IT development firm).
Generate a strict JSON CreativeBrief for this calendar row:
- Date: {plan.date.isoformat()} ({plan.day})
- Topic: {plan.topic}
- Hook: {plan.hook}
- Graphic Idea: {plan.graphic_idea}
- Recent layouts to AVOID (anti-repetition): {recent_layouts}
- Available layout archetypes: {VALID_LAYOUTS}

Strict Rules:
1. Brainstorm 3 distinct visual metaphors with clarity, originality, and brand fit scores (1-10). Select 1 winner and 2 rejected.
2. Hook MUST be verbatim: "{plan.hook}".
3. Headline MUST be 8 words or fewer. Identify exactly one highlight_word.
4. Supporting line MUST be 18 words or fewer.
5. Palette must be 'A' (Website Light) or 'B' (Obsidian Tech).
6. Output raw JSON matching schema."""

                resp = model.generate_content(
                    prompt,
                    generation_config={"temperature": 0.8, "response_mime_type": "application/json"},
                    request_options={"timeout": 15},
                )
                if resp.text:
                    parsed = json.loads(resp.text)
                    return CreativeBrief(**parsed)
            except Exception as e:
                logger.warning("Gemini CreativeDirector call failed (%s); using craft-standard deterministic director.", e)

        # Resilient fallback: 100% deterministic, craft-standard brief
        return _generate_deterministic_brief(plan, recent_layouts)
