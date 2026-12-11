"""Yemeni mobile phone numbers, stored in E.164 form (+9677XXXXXXXX)."""

import re

from django.core.exceptions import ValidationError
from django.utils.translation import gettext_lazy as _

from apps.core.text import to_ascii_digits

_LOCAL_MOBILE = re.compile(r"^7[01378]\d{7}$")


def normalize_phone(raw: str) -> str:
    """Accept common local formats and return +9677XXXXXXXX, or raise ValidationError."""
    digits = re.sub(r"[\s\-().]", "", to_ascii_digits(raw or ""))
    for prefix in ("+967", "00967", "967"):
        if digits.startswith(prefix):
            digits = digits[len(prefix) :]
            break
    if digits.startswith("0"):
        digits = digits[1:]
    if not _LOCAL_MOBILE.match(digits):
        raise ValidationError(_("رقم الجوال غير صحيح"), code="invalid_phone")
    return f"+967{digits}"


def validate_phone(value: str) -> None:
    normalize_phone(value)


def mask_phone(phone: str) -> str:
    """For logs and messages: +967 7** *** 456."""
    return f"{phone[:5]}****{phone[-3:]}" if len(phone) > 8 else "****"
