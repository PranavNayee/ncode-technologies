import pytest

from src.captions import CaptionValidationError, pick_hashtags, validate_caption, validate_hashtags


def test_valid_caption_passes():
    assert validate_caption("Hello founders", banned_words=["guaranteed"]) == "Hello founders"


def test_empty_caption_rejected():
    with pytest.raises(CaptionValidationError):
        validate_caption("   ", banned_words=[])


def test_banned_word_rejected():
    with pytest.raises(CaptionValidationError):
        validate_caption("Results are GUARANTEED", banned_words=["guaranteed"])


def test_long_caption_truncated_to_2200():
    assert len(validate_caption("a" * 3000, banned_words=[])) <= 2200


def test_hashtags_normalised_and_limited():
    tags = validate_hashtags(["a", "#b", "c", "d", "e", "f", "g", "h", "i", "j"], 5, 8)
    assert len(tags) == 8 and all(t.startswith("#") for t in tags)


def test_too_few_hashtags_rejected():
    with pytest.raises(CaptionValidationError):
        validate_hashtags(["#a", "#b"], 5, 8)


@pytest.mark.parametrize("pillar", ["education", "service_spotlight", "portfolio", "trust", "culture", "engagement"])
def test_pick_hashtags_has_brand_tag_and_count(pillar):
    tags = pick_hashtags(pillar, n_total=7)
    assert "#NCodeTechnologies" in tags and 5 <= len(tags) <= 8


def test_pick_hashtags_festival_pool():
    assert len(pick_hashtags("festival", n_total=7, festival=True)) >= 5


def test_festival_specific_tags_used_and_no_cross_festival_tags():
    tags = pick_hashtags("festival", n_total=7, festival=True, festival_id="festival_diwali")
    assert "#HappyDiwali" in tags and "#NCodeTechnologies" in tags
    assert "#HappyHoli" not in tags and "#ProgrammersDay" not in tags
    assert len(tags) <= 7
