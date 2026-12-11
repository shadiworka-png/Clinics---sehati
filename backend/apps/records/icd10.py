"""ICD-10 list loading and search."""

from collections.abc import Iterable
from typing import Any

from django.contrib.postgres.search import TrigramWordSimilarity
from django.db.models import Q, QuerySet

from apps.core.text import normalize_arabic

from .models import Icd10Code


def read_tsv(text: str) -> list[tuple[str, str, str]]:
    """Rows of (code, English label, Arabic label); '#' lines are comments."""
    rows = []
    for line in text.splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        code, label_en, label_ar = (part.strip() for part in line.split("\t"))
        rows.append((code, label_en, label_ar))
    return rows


def load_rows(model: Any, rows: Iterable[tuple[str, str, str]]) -> int:
    """Adds codes that are missing. Existing codes (possibly edited by admins) are left alone.

    Works with the historical model in migrations too, so search_text is computed here.
    """
    existing = set(model.objects.values_list("code", flat=True))
    new = [
        model(
            code=code.upper(),
            label_en=label_en,
            label_ar=label_ar,
            search_text=normalize_arabic(f"{code.upper()} {label_ar} {label_en}"),
        )
        for code, label_en, label_ar in rows
        if code.upper() not in existing
    ]
    model.objects.bulk_create(new)
    return len(new)


def search(q: str, *, include_inactive: bool = False) -> QuerySet[Icd10Code]:
    qs = Icd10Code.objects.all() if include_inactive else Icd10Code.objects.filter(is_active=True)
    term = normalize_arabic(q)
    if not term:
        return qs.order_by("code")
    return (
        qs.annotate(score=TrigramWordSimilarity(term, "search_text"))
        .filter(Q(score__gte=0.4) | Q(search_text__icontains=term) | Q(code__istartswith=term))
        .order_by("-score", "code")
    )
