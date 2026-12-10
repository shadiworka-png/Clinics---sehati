"""Arabic text normalization for matching and search (SPEC §4.2)."""

import re
import unicodedata

_TASHKEEL = re.compile("[ؐ-ًؚ-ٰٟۖ-ۭ]")
_TATWEEL = "ـ"
_MAP = str.maketrans(
    {
        "أ": "ا",
        "إ": "ا",
        "آ": "ا",
        "ٱ": "ا",
        "ؤ": "و",
        "ئ": "ي",
        "ى": "ي",
        "ة": "ه",
    }
)
_SPACES = re.compile(r"\s+")

_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")


def to_ascii_digits(value: str) -> str:
    """Convert Arabic-Indic and Persian digits to ASCII digits."""
    return value.translate(_DIGITS)


def normalize_arabic(value: str) -> str:
    """Fold Arabic spelling variants so that equivalent names compare equal.

    Removes tashkeel and tatweel, unifies hamza forms, taa marbuta and alef maqsura,
    lowercases Latin letters and collapses whitespace.
    """
    text = unicodedata.normalize("NFKC", value)
    text = _TASHKEEL.sub("", text).replace(_TATWEEL, "")
    text = text.translate(_MAP)
    text = to_ascii_digits(text)
    return _SPACES.sub(" ", text).strip().lower()
