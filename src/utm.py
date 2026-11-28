"""UTM Parameter Generator for NCode Social Autopilot.

Appends clean, consistent UTM tracking parameters to website URLs for attribution.
"""
import re
from urllib.parse import urlencode, urlparse, parse_qs, urlunparse


def build_utm_url(
    base_url: str = "https://www.ncodetechnologies.com",
    platform: str = "linkedin",
    date_str: str = "2026-11-28",
    topic_slug: str = "retention",
) -> str:
    """Build URL with standard social UTM parameters."""
    clean_slug = re.sub(r"[^\w\-]", "_", topic_slug.lower())[:30].strip("_")
    params = {
        "utm_source": platform.lower(),
        "utm_medium": "social",
        "utm_campaign": f"{date_str}_{clean_slug}",
    }

    parsed = urlparse(base_url)
    query = parse_qs(parsed.query)
    query.update({k: [v] for k, v in params.items()})
    new_query = urlencode(query, doseq=True)

    return urlunparse((parsed.scheme, parsed.netloc, parsed.path, parsed.params, new_query, parsed.fragment))
