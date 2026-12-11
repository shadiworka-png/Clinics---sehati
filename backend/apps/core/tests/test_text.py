import pytest

from apps.core.text import normalize_arabic, to_ascii_digits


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
