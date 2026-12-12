"""Lab test catalog: loading the starter list, and search."""

from collections.abc import Iterable
from decimal import Decimal
from typing import Any

from django.contrib.postgres.search import TrigramWordSimilarity
from django.db.models import Q, QuerySet
from django.db.models.functions import Length

from apps.core.text import normalize_arabic

from .models import LabTest

FIELDS = (
    "code",
    "name_en",
    "name_ar",
    "sample",
    "unit",
    "result_kind",
    "low",
    "high",
    "normal_text",
)


def read_tsv(text: str) -> list[dict[str, str]]:
    """Rows of the starter list; '#' lines are comments."""
    rows = []
    for line in text.splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        parts = [part.strip() for part in line.split("\t")]
        parts += [""] * (len(FIELDS) - len(parts))
        rows.append(dict(zip(FIELDS, parts, strict=True)))
    return rows


def _decimal(value: str) -> Decimal | None:
    return Decimal(value) if value else None


def load_rows(model: Any, rows: Iterable[dict[str, str]]) -> int:
    """Adds tests that are missing; tests already there (maybe edited by admins) are kept.

    Works with the historical model in migrations too, so search_text is computed here.
    """
    existing = set(model.objects.values_list("code", flat=True))
    new = []
    for row in rows:
        code = row["code"].upper()
        if code in existing:
            continue
        new.append(
            model(
                code=code,
                name_en=row["name_en"],
                name_ar=row["name_ar"],
                sample=row["sample"],
                unit=row["unit"],
                result_kind=row["result_kind"] or "number",
                low=_decimal(row["low"]),
                high=_decimal(row["high"]),
                normal_text=row["normal_text"],
                search_text=normalize_arabic(f"{code} {row['name_ar']} {row['name_en']}"),
            )
        )
    model.objects.bulk_create(new)
    return len(new)


def search(q: str, *, include_inactive: bool = False) -> QuerySet[LabTest]:
    qs = LabTest.objects.all() if include_inactive else LabTest.objects.filter(is_active=True)
    term = normalize_arabic(q)
    if not term:
        return qs.order_by("name_ar")
    return (
        qs.annotate(score=TrigramWordSimilarity(term, "search_text"))
        .filter(Q(score__gte=0.4) | Q(search_text__icontains=term) | Q(code__istartswith=term))
        .order_by("-score", Length("name_ar"), "name_ar")
    )
