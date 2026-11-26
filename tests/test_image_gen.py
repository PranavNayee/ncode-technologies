from datetime import date

from PIL import Image

from src import image_gen
from src.content_planner import ContentPlan
from src.llm import PostContent, SlideContent


def _content(**kw):
    base = dict(
        hook_line="Hook", caption="Caption", cta="Visit", alt_text="Alt",
        hashtags=["#a", "#b", "#c", "#d", "#e"], topic="t", content_pillar="education",
        image_headline="H " * 38, image_subtext="word " * 22,
    )
    base.update(kw)
    return PostContent(**base)


def _plan(pillar="education", carousel=False, data=None):
    return ContentPlan("single_image", pillar, "tid", "Title", data or {}, None, carousel)


def test_long_text_renders_inside_canvas_as_jpeg(tmp_path, monkeypatch):
    monkeypatch.setattr(image_gen, "GEN_DIR", tmp_path)
    for pillar in ["education", "service_spotlight", "portfolio", "trust", "culture", "engagement"]:
        paths = image_gen.generate_images(_plan(pillar), _content(), date(2026, 12, 7))
        assert len(paths) == 1
        img = Image.open(paths[0])
        assert img.format == "JPEG" and img.size == (1080, 1350)
        assert image_gen.verify_image(paths[0])


def test_festival_template_renders(tmp_path, monkeypatch):
    monkeypatch.setattr(image_gen, "GEN_DIR", tmp_path)
    paths = image_gen.generate_images(
        _plan("festival", data={"tone": "celebratory"}), _content(), date(2026, 11, 8))
    assert Image.open(paths[0]).size == (1080, 1350)


def test_carousel_generates_one_image_per_slide(tmp_path, monkeypatch):
    monkeypatch.setattr(image_gen, "GEN_DIR", tmp_path)
    slides = [SlideContent(headline=f"Slide {i}", body="Body text here") for i in range(5)]
    paths = image_gen.generate_images(_plan(carousel=True), _content(slides=slides), date(2026, 12, 7))
    assert len(paths) == 5 and len({p.name for p in paths}) == 5


def test_fit_text_shrinks_font_to_fit():
    from PIL import ImageDraw
    from src.templates.base import fit_text

    img = Image.new("RGB", (1080, 400), "white")
    d = ImageDraw.Draw(img)
    w, h = fit_text(d, "word " * 60, "Poppins-Bold.ttf", 80, 20, 900, 300, "#000000", 90, 20)
    assert w <= 900 and h <= 300


def test_verify_image_rejects_png(tmp_path):
    p = tmp_path / "x.png"
    Image.new("RGB", (10, 10)).save(p, "PNG")
    assert image_gen.verify_image(p) is False
    assert image_gen.verify_image(tmp_path / "missing.jpg") is False


# --- festival template themes -------------------------------------------------

def test_pick_theme_maps_ids_and_falls_back():
    from src.templates.festival import pick_theme
    assert pick_theme("diwali")["motif"] == "diya"
    assert pick_theme("festival_diwali")["key"] == "diwali"      # topic_id prefix is accepted
    assert pick_theme("eid_al_adha")["motif"] == "crescent"
    assert pick_theme("something_new")["key"] == "default"       # unknown id never breaks
    assert pick_theme("pi_day", "informational")["key"] == "tech"
    assert pick_theme("good_friday", "respectful")["sparkles"] < pick_theme("good_friday", "celebratory")["sparkles"]


def test_every_festival_in_data_renders(tmp_path):
    import json
    from src.templates.festival import render
    festivals = json.loads((image_gen.ROOT / "data" / "festivals.json").read_text(encoding="utf-8"))["festivals"]
    for f in festivals:
        img = render("Happy " + f["name"], "A short warm wish for you.", f["name"],
                     tone=f.get("tone", "celebratory"), festival_id=f["id"])
        assert img.size == (1080, 1350) and img.mode == "RGB"


def test_festival_render_is_deterministic():
    from src.templates.festival import render
    a = render("Happy Diwali!", "Bright wishes.", "Diwali", festival_id="diwali")
    b = render("Happy Diwali!", "Bright wishes.", "Diwali", festival_id="diwali")
    assert a.tobytes() == b.tobytes()   # sparkles and grain are seeded, so reruns are identical


def test_festival_template_survives_extreme_text():
    from src.templates.festival import render
    img = render("Supercalifragilisticexpialidocious " * 6, "word " * 80, "A Very Long Festival Name " * 5,
                 festival_id="diwali")
    assert img.size == (1080, 1350)
