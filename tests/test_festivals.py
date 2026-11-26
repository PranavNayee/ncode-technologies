from datetime import date

from src.festivals import get_festivals_for_date, get_top_festival, resolve_festival_date


def test_diwali_2026_detected():
    top = get_top_festival(date(2026, 11, 8))
    assert top is not None and top.id == "diwali"
    assert not top.is_advance


def test_advance_wish_day_before_diwali():
    fests = get_festivals_for_date(date(2026, 11, 7))
    diwali = [f for f in fests if f.id == "diwali"]
    assert diwali and diwali[0].is_advance


def test_pi_day_fixed_date():
    top = get_top_festival(date(2026, 3, 14))
    assert top is not None and top.id == "pi_day"


def test_programmers_day_day_256():
    assert resolve_festival_date({"type": "fixed_doy", "day_of_year": 256}, 2026) == date(2026, 9, 13)


def test_floating_rule_second_tuesday_february():
    d = resolve_festival_date({"type": "floating", "rule": "second_tuesday_of_february"}, 2026)
    assert d == date(2026, 2, 10)


def test_ordinary_day_has_no_custom_festival():
    ids = {f.id for f in get_festivals_for_date(date(2026, 12, 8))}
    assert "diwali" not in ids and "holi" not in ids


def test_sorted_by_priority():
    fests = get_festivals_for_date(date(2026, 1, 26))
    assert [f.priority for f in fests] == sorted((f.priority for f in fests), reverse=True)
