"""Render the demo Diwali post using the real image pipeline (no API keys needed).

Run:  python demo/make_demo.py
Output: demo/demo_post.jpg and demo/demo_post.md
"""
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src.captions import pick_hashtags, validate_caption  # noqa: E402
from src.festivals import get_top_festival  # noqa: E402
from src.image_gen import verify_image  # noqa: E402
from src.templates.festival import render  # noqa: E402
from src.utils import load_brand  # noqa: E402

DAY = date(2026, 11, 8)
fest = get_top_festival(DAY)
brand = load_brand()

CAPTION = (
    "Wishing you a bright and joyful Diwali from all of us at NCode Technologies. \U0001FA94\n\n"
    "Diwali reminds us that one small light can brighten a whole room, "
    "and that is true for ideas too.\n\n"
    "May the year ahead bring your team fresh ideas, steady growth and products you are proud of.\n\n"
    "Thank you for building with us. Happy Diwali to you and your family! \u2728\n\n"
    "Share this with someone you want to wish. \U0001F4AC"
)
caption = validate_caption(CAPTION, brand["banned_words"])
tags = pick_hashtags("festival", n_total=7, festival=True, festival_id="diwali")
alt = ("Dark blue Diwali greeting card from NCode Technologies with a glowing golden diya inside a "
       "mandala and the text Happy Diwali in gold.")

img = render(
    headline="Happy Diwali!",
    subtext="May your year be bright with new ideas, growth and great code.",
    festival_name=fest.name if fest else "Diwali",
    tone="celebratory",
    festival_id=fest.id if fest else "diwali",
)
out = ROOT / "demo" / "demo_post.jpg"
img.save(out, "JPEG", quality=95, optimize=True)
assert verify_image(out)

(ROOT / "demo" / "demo_post.md").write_text(
    f"# Demo post: {DAY} (Diwali)\n\n## Caption\n\n{caption}\n\n"
    f"## Hashtags\n\n{' '.join(tags)}\n\n## Alt text\n\n{alt}\n",
    encoding="utf-8",
)
print("Wrote", out)
print(caption, "\n", " ".join(tags))
