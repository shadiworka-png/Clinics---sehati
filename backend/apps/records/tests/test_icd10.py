from pathlib import Path

import pytest
from django.db import connection

from apps.records import icd10
from apps.records.models import Icd10Code
from conftest import client_for, make_user

pytestmark = pytest.mark.django_db

DATA = Path(__file__).resolve().parent.parent / "data" / "icd10_starter.tsv"


def test_starter_list_is_loaded_and_well_formed() -> None:
    rows = icd10.read_tsv(DATA.read_text(encoding="utf-8"))
    assert len(rows) >= 400
    assert len({code for code, _, _ in rows}) == len(rows), "codes are unique"
    assert Icd10Code.objects.count() == len(rows)
    for code, en, ar in rows:
        assert code[0].isalpha() and en and ar


def test_loading_again_keeps_admin_edits() -> None:
    code = Icd10Code.objects.get(code="J06.9")
    code.label_ar = "تسمية عدّلها المدير"
    code.save()
    added = icd10.load_rows(Icd10Code, icd10.read_tsv(DATA.read_text(encoding="utf-8")))
    assert added == 0
    assert Icd10Code.objects.get(code="J06.9").label_ar == "تسمية عدّلها المدير"


@pytest.mark.parametrize(
    ("q", "expected"),
    [
        ("J06.9", "J06.9"),
        ("j06", "J06.9"),
        ("السكري من النوع الثاني", "E11.9"),
        ("السكرى", "E11.9"),  # alef maqsura spelling still matches
        ("ملاريا", "B54"),
        ("asthma", "J45.9"),
        ("الربو", "J45.9"),
    ],
)
def test_search_by_code_or_name(q: str, expected: str) -> None:
    codes = list(icd10.search(q).values_list("code", flat=True)[:20])
    assert expected in codes


def test_inactive_codes_are_hidden_from_doctors_but_not_admins() -> None:
    Icd10Code.objects.filter(code="A00.9").update(is_active=False)
    assert "A00.9" not in icd10.search("A00").values_list("code", flat=True)
    assert "A00.9" in icd10.search("A00", include_inactive=True).values_list("code", flat=True)


def test_search_text_is_indexed_for_fuzzy_search() -> None:
    with connection.cursor() as cursor:
        cursor.execute("SELECT indexdef FROM pg_indexes WHERE indexname = 'icd10_search_trgm'")
        assert "gin_trgm_ops" in cursor.fetchone()[0]


def test_api_search() -> None:
    client = client_for(make_user())
    response = client.get("/api/v1/icd10/", {"q": "التهاب البلعوم"})
    assert response.status_code == 200
    codes = [row["code"] for row in response.json()["results"]]
    assert "J02.9" in codes


def test_admin_adds_and_edits_codes() -> None:
    admin = client_for(make_user(is_platform_admin=True))
    response = admin.post(
        "/api/v1/admin/icd10/",
        {"code": "u07.1", "label_ar": "كوفيد-19", "label_en": "COVID-19, virus identified"},
        format="json",
    )
    assert response.status_code == 201, response.json()
    created = Icd10Code.objects.get(code="U07.1")
    assert "كوفيد" in created.search_text

    response = admin.patch(
        f"/api/v1/admin/icd10/{created.pk}/", {"is_active": False}, format="json"
    )
    assert response.status_code == 200
    assert Icd10Code.objects.get(pk=created.pk).is_active is False


@pytest.mark.parametrize("code", ["J6", "123", "J06.999", "سكر"])
def test_invalid_codes_are_refused(code: str) -> None:
    admin = client_for(make_user(is_platform_admin=True))
    response = admin.post(
        "/api/v1/admin/icd10/", {"code": code, "label_ar": "x", "label_en": "x"}, format="json"
    )
    assert response.status_code == 400
