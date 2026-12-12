"""Drug catalog: loading the starter list, and search."""

from collections.abc import Iterable
from typing import Any

from django.contrib.postgres.search import TrigramWordSimilarity
from django.db.models import Q, QuerySet
from django.db.models.functions import Length

from apps.core.text import normalize_arabic

from .models import Drug, search_text

FIELDS = ("code", "generic_name", "name_ar", "form", "strength", "brands")


def read_tsv(text: str) -> list[dict[str, str]]:
    """Rows of the starter list; '#' lines are comments."""
    rows = []
    for line in text.splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        parts = [part.strip() for part in line.split("\t")]
        parts += [""] * (len(FIELDS) - len(parts))
        rows.append(dict(zip(FIELDS, parts[: len(FIELDS)], strict=True)))
    return rows


def load_rows(model: Any, rows: Iterable[dict[str, str]]) -> int:
    """Adds drugs that are missing; drugs already there (maybe edited by admins) are kept.

    Works with the historical model in migrations too, so search_text is computed here.
    """
    existing = set(model.objects.values_list("code", flat=True))
    new = []
    for row in rows:
        code = row["code"].upper()
        if code in existing:
            continue
        existing.add(code)
        new.append(
            model(
                code=code,
                generic_name=row["generic_name"],
                name_ar=row["name_ar"],
                form=row["form"],
                strength=row["strength"],
                brands=row["brands"],
                search_text=search_text(
                    code, row["name_ar"], row["generic_name"], row["brands"], row["strength"]
                ),
            )
        )
    model.objects.bulk_create(new)
    return len(new)


def search(q: str, *, include_inactive: bool = False) -> QuerySet[Drug]:
    qs = Drug.objects.all() if include_inactive else Drug.objects.filter(is_active=True)
    term = normalize_arabic(q)
    if not term:
        return qs.order_by("name_ar", "strength")
    return (
        qs.annotate(score=TrigramWordSimilarity(term, "search_text"))
        .filter(Q(score__gte=0.4) | Q(search_text__icontains=term) | Q(code__istartswith=term))
        .order_by("-score", Length("name_ar"), "name_ar", "strength")
    )
