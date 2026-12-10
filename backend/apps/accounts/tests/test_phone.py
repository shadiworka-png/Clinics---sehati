import pytest
from django.core.exceptions import ValidationError

from apps.accounts.phone import mask_phone, normalize_phone


@pytest.mark.parametrize(
    "raw",
    ["777123456", "0777123456", "+967777123456", "00967777123456", "967 777 123 456", "٧٧٧١٢٣٤٥٦"],
)
def test_local_formats_normalize(raw: str) -> None:
    assert normalize_phone(raw) == "+967777123456"


@pytest.mark.parametrize("prefix", ["70", "71", "73", "77", "78"])
def test_yemeni_mobile_prefixes(prefix: str) -> None:
    assert normalize_phone(prefix + "1234567") == f"+967{prefix}1234567"


@pytest.mark.parametrize("raw", ["", "12345", "04123456", "+966512345678", "7771234567", "abc"])
def test_invalid_numbers_rejected(raw: str) -> None:
    with pytest.raises(ValidationError):
        normalize_phone(raw)


def test_mask_hides_middle_digits() -> None:
    assert mask_phone("+967777123456") == "+9677****456"
