"""Real-Time Tech Trend Radar.

Monitors live developer communities (Hacker News API & tech feeds) to identify
high-velocity software, AI, mobile, and cloud trends matching NCode's capabilities.
Provides fallback curated trends when offline or sandboxed.
"""
from __future__ import annotations

import json
import logging
import re
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Optional

logger = logging.getLogger(__name__)

HN_TOP_URL = "https://hacker-news.firebaseio.com/v0/topstories.json"
HN_ITEM_URL = "https://hacker-news.firebaseio.com/v0/item/{}.json"

# Keywords matching NCode Technologies capabilities
TECH_KEYWORD_MAP = {
    "ai": [
        "ai", "llm", "agent", "gpt", "model", "neural", "machine learning",
        "deepseek", "gemini", "claude", "inference", "rag",
    ],
    "automation": [
        "automation", "workflow", "automate", "bot", "rpa", "pipeline",
        "integration", "zapier", "agentic",
    ],
    "cloud": [
        "aws", "cloud", "kubernetes", "docker", "devops", "serverless",
        "infrastructure", "microservices", "distributed",
    ],
    "mobile": [
        "flutter", "react native", "ios", "android", "mobile", "swift",
        "kotlin", "app development",
    ],
    "web": [
        "react", "python", "node", "typescript", "javascript", "fastapi",
        "django", "laravel", "next.js", "frontend", "backend", "api",
    ],
    "marketing": [
        "seo", "growth", "analytics", "conversion", "digital marketing",
        "traffic", "social media", "retention",
    ],
    "engineering": [
        "architecture", "performance", "security", "database", "postgres",
        "scale", "engineering", "system design",
    ],
}

# Fallback curated trending topics for offline / sandboxed execution
CURATED_TRENDS = [
    {
        "id": "trend_ai_agents_enterprise",
        "title": "Autonomous AI Agents in Enterprise Software: Production Patterns",
        "category": "ai",
        "service_tag": "custom-software",
        "summary": "How modern businesses are deploying autonomous AI agents to automate complex workflows and operations.",
    },
    {
        "id": "trend_flutter_cross_platform",
        "title": "Flutter in 2026: Why Startups Choose Cross-Platform Mobile",
        "category": "mobile",
        "service_tag": "mobile-apps",
        "summary": "Key performance benchmarks and code reusability advantages driving mobile development in 2026.",
    },
    {
        "id": "trend_cloud_cost_optimization",
        "title": "Cloud Architecture: Slashing AWS Infrastructure Costs Without Downtime",
        "category": "cloud",
        "service_tag": "devops",
        "summary": "Practical engineering strategies for rightsizing microservices, caching, and serverless compute.",
    },
    {
        "id": "trend_scalable_api_security",
        "title": "API Security & ISO 9001 Standards for High-Load Systems",
        "category": "engineering",
        "service_tag": "custom-software",
        "summary": "Essential authentication, rate-limiting, and distributed encryption practices for modern APIs.",
    },
]


@dataclass
class TrendStory:
    id: str
    title: str
    category: str
    service_tag: str
    summary: str
    source_url: str = ""
    score: int = 100

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "title": self.title,
            "category": self.category,
            "service_tag": self.service_tag,
            "summary": self.summary,
            "source_url": self.source_url,
            "score": self.score,
        }


def _match_category(title: str) -> Optional[tuple[str, str]]:
    """Determine category and service tag based on keywords in title."""
    lower = title.lower()
    for cat, keywords in TECH_KEYWORD_MAP.items():
        for kw in keywords:
            if re.search(r"\b" + re.escape(kw) + r"\b", lower):
                service_tag = {
                    "ai": "custom-software",
                    "cloud": "devops",
                    "mobile": "mobile-apps",
                    "web": "frontend",
                    "engineering": "custom-software",
                }.get(cat, "custom-software")
                return cat, service_tag
    return None


def fetch_live_tech_trends(limit: int = 20, timeout: int = 6) -> list[TrendStory]:
    """Fetch live top developer stories from Hacker News and filter by relevance."""
    stories: list[TrendStory] = []
    try:
        req = urllib.request.Request(HN_TOP_URL, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            top_ids = json.loads(resp.read().decode())[:limit]

        for sid in top_ids:
            try:
                s_url = HN_ITEM_URL.format(sid)
                s_req = urllib.request.Request(s_url, headers={"User-Agent": "Mozilla/5.0"})
                with urllib.request.urlopen(s_req, timeout=timeout) as s_resp:
                    item = json.loads(s_resp.read().decode())

                if not item or "title" not in item:
                    continue

                raw_title = item.get("title", "")
                cat_match = _match_category(raw_title)
                if not cat_match:
                    continue

                category, service_tag = cat_match
                clean_slug = re.sub(r"[^a-zA-Z0-9]+", "_", raw_title.lower()).strip("_")[:28]
                topic_id = f"trend_{clean_slug}"
                story = TrendStory(
                    id=topic_id,
                    title=raw_title,
                    category=category,
                    service_tag=service_tag,
                    summary=f"Trending industry discussion on {category.upper()}: {raw_title}",
                    source_url=item.get("url", f"https://news.ycombinator.com/item?id={sid}"),
                    score=item.get("score", 50),
                )
                stories.append(story)
                if len(stories) >= 5:
                    break
            except Exception as e:
                logger.debug("Failed to fetch HN item %s: %s", sid, e)
    except Exception as e:
        logger.info("Live trend fetch unavailable (offline/sandboxed): %s", e)

    return stories


def get_top_tech_trend(recent_topics: Optional[set[str]] = None) -> TrendStory:
    """Return the top matching tech trend, falling back to curated trends."""
    recent = recent_topics or set()

    # 1. Try live trends first
    live_stories = fetch_live_tech_trends()
    for s in live_stories:
        if s.id not in recent:
            logger.info("Found live trending tech story: %s (%s)", s.title, s.category)
            return s

    # 2. Fall back to curated rotating trends
    available = [t for t in CURATED_TRENDS if t["id"] not in recent]
    chosen = available[0] if available else CURATED_TRENDS[0]
    return TrendStory(
        id=chosen["id"],
        title=chosen["title"],
        category=chosen["category"],
        service_tag=chosen["service_tag"],
        summary=chosen["summary"],
    )
