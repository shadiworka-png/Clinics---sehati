from datetime import time

import pytest

from apps.core.text import normalize_arabic, time_12h, to_ascii_digits


@pytest.mark.parametrize(
    ("a", "b"),
    [
        ("أحمد", "احمد"),
        ("إبراهيم", "ابراهيم"),
        ("آمنة", "امنه"),
        ("فاطمة", "فاطمه"),
        ("مصطفى", "مصطفي"),
        ("مُحَمَّد", "محمد"),
        ("عبـــدالله", "عبدالله"),
        ("مؤمن", "مومن"),
        ("هيئة", "هييه"),
        ("  علي   حسن ", "علي حسن"),
    ],
)
def test_equivalent_spellings_match(a: str, b: str) -> None:
    assert normalize_arabic(a) == normalize_arabic(b)


def test_digits_are_converted() -> None:
    assert to_ascii_digits("٧٧٧١٢٣٤٥٦") == "777123456"
    assert normalize_arabic("عيادة ٣") == "عياده 3"


def test_latin_is_lowercased() -> None:
    assert normalize_arabic("Dr Ali") == "dr ali"


@pytest.mark.parametrize(
    ("value", "text"),
    [
        (time(0, 0), "12:00 صباحاً"),
        (time(9, 30), "9:30 صباحاً"),
        (time(11, 59), "11:59 صباحاً"),
        (time(12, 0), "12:00 مساءً"),
        (time(16, 5), "4:05 مساءً"),
        (time(23, 45), "11:45 مساءً"),
    ],
)
def test_time_12h_uses_arabic_periods(value: time, text: str) -> None:
    assert time_12h(value) == text
