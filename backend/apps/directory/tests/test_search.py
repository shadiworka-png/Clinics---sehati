from datetime import time

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from apps.directory.search import our_weekday
from apps.facilities.models import District, Facility, Service, Specialty
from apps.staff.models import StaffMembership, WorkingHours
from conftest import add_member, make_facility, make_user

pytestmark = pytest.mark.django_db
client = APIClient


def _doctor(facility: Facility, name: str, specialty: str) -> StaffMembership:
    user = add_member(facility, "doctor", make_user(full_name=name))
    user.doctor_profile.specialties.add(Specialty.objects.get(name=specialty))
    return StaffMembership.objects.get(user=user, facility=facility, role="doctor")


@pytest.fixture
def world() -> dict[str, object]:
    clinic = make_facility()
    Facility.objects.filter(pk=clinic.pk).update(
        name="مستوصف الأمل", name_normalized="مستوصف الامل"
    )
    pending = make_facility(status="pending")
    return {
        "clinic": clinic,
        "mona": _doctor(clinic, "د. منى أحمد", "طب الأطفال"),
        "khaled": _doctor(clinic, "د. خالد عبدالله", "الباطنية"),
        "hidden": _doctor(pending, "د. مخفي", "طب الأطفال"),
    }


def ids(response: object) -> set[int]:
    return {d["id"] for d in response.json()["results"]}  # type: ignore[attr-defined]


def test_search_is_public_and_only_approved(world: dict[str, object]) -> None:
    response = APIClient().get("/api/v1/search/doctors/")
    assert response.status_code == 200
    assert ids(response) == {world["mona"].pk, world["khaled"].pk}  # type: ignore[attr-defined]


@pytest.mark.parametrize("q", ["منى احمد", "مني أحمد", "منى"])
def test_arabic_spelling_variants_match(world: dict[str, object], q: str) -> None:
    assert world["mona"].pk in ids(APIClient().get("/api/v1/search/doctors/", {"q": q}))  # type: ignore[attr-defined]


def test_space_variant_matches(world: dict[str, object]) -> None:
    found = ids(APIClient().get("/api/v1/search/doctors/", {"q": "عبد الله"}))
    assert world["khaled"].pk in found  # type: ignore[attr-defined]


def test_search_by_specialty_text_and_id(world: dict[str, object]) -> None:
    by_text = ids(APIClient().get("/api/v1/search/doctors/", {"q": "اطفال"}))
    assert by_text == {world["mona"].pk}  # type: ignore[attr-defined]
    sid = Specialty.objects.get(name="الباطنية").pk
    by_id = ids(APIClient().get("/api/v1/search/doctors/", {"specialty": sid}))
    assert by_id == {world["khaled"].pk}  # type: ignore[attr-defined]


def test_filter_by_district(world: dict[str, object]) -> None:
    other = District.objects.get(name="صالة").pk
    assert ids(APIClient().get("/api/v1/search/doctors/", {"district": other})) == set()


def test_available_today(world: dict[str, object]) -> None:
    WorkingHours.objects.create(
        membership=world["mona"],
        weekday=our_weekday(timezone.localdate()),  # type: ignore[misc]
        start_time=time(8),
        end_time=time(12),
    )
    found = ids(APIClient().get("/api/v1/search/doctors/", {"available_today": "1"}))
    assert found == {world["mona"].pk}  # type: ignore[attr-defined]


def test_doctor_with_two_specialties_listed_once(world: dict[str, object]) -> None:
    mona = world["mona"]
    assert isinstance(mona, StaffMembership)
    mona.user.doctor_profile.specialties.add(Specialty.objects.get(name="طب الأسرة"))
    results = APIClient().get("/api/v1/search/doctors/", {"q": "منى"}).json()["results"]
    assert [r["id"] for r in results].count(mona.pk) == 1


def test_bad_filter_rejected() -> None:
    assert APIClient().get("/api/v1/search/doctors/", {"district": "x"}).status_code == 400


def test_facility_search_and_profile(world: dict[str, object]) -> None:
    clinic = world["clinic"]
    Service.objects.create(facility=clinic, name="كشف", price_yer=2000)  # type: ignore[misc]
    Service.objects.create(facility=clinic, name="قديم", price_yer=1, is_active=False)  # type: ignore[misc]
    found = APIClient().get("/api/v1/search/facilities/", {"q": "الامل"}).json()["results"]
    assert [f["id"] for f in found] == [clinic.pk]  # type: ignore[attr-defined]
    profile = APIClient().get(f"/api/v1/public/facilities/{clinic.pk}/").json()  # type: ignore[attr-defined]
    assert [s["name"] for s in profile["services"]] == ["كشف"]
    assert len(profile["doctors"]) == 2
    assert "phone" not in profile["doctors"][0]


def test_unapproved_facility_profile_hidden() -> None:
    pending = make_facility(status="pending")
    assert APIClient().get(f"/api/v1/public/facilities/{pending.pk}/").status_code == 404


def test_doctor_profile_hides_private_data(world: dict[str, object]) -> None:
    body = APIClient().get(f"/api/v1/public/doctors/{world['mona'].pk}/").json()  # type: ignore[attr-defined]
    assert body["full_name"] == "د. منى أحمد"
    assert "phone" not in body and "license_number" not in body
    assert APIClient().get(f"/api/v1/public/doctors/{world['hidden'].pk}/").status_code == 404  # type: ignore[attr-defined]


def test_doctor_profile_today_block(world: dict[str, object]) -> None:
    from apps.booking.models import DoctorQueue

    mona = world["mona"]
    assert isinstance(mona, StaffMembership)
    url = f"/api/v1/public/doctors/{mona.pk}/"
    today = APIClient().get(url).json()["today"]
    assert today["works_today"] is False
    assert today["remote_queue"] is True
    assert today["queue_id"] is None and today["waiting"] == 0
    assert not DoctorQueue.objects.exists()  # reading never creates a queue

    WorkingHours.objects.create(
        membership=mona,
        weekday=our_weekday(timezone.localdate()),
        start_time=time(8),
        end_time=time(12),
    )
    queue = DoctorQueue.objects.create(
        doctor=mona, date=timezone.localdate(), facility_id=mona.facility_id, status="paused"
    )
    today = APIClient().get(url).json()["today"]
    assert today["works_today"] is True
    assert today["queue_id"] == queue.pk and today["queue_status"] == "paused"
