import pytest

from apps.audit.models import AuditLog
from apps.patients.models import Patient, PossibleDuplicate
from conftest import add_member, client_for, make_facility, make_user

pytestmark = pytest.mark.django_db


def test_self_profile_create_and_update() -> None:
    user = make_user()
    client = client_for(user, mfa=False)
    assert client.get("/api/v1/me/patient/").status_code == 404
    payload = {"full_name": "علي سعيد", "date_of_birth": "1990-05-01", "sex": "male"}
    created = client.put("/api/v1/me/patient/", payload)
    assert created.status_code == 200
    assert created.json()["phone"] == user.phone
    updated = client.put("/api/v1/me/patient/", {**payload, "full_name": "علي سعيد محمد"})
    assert updated.json()["id"] == created.json()["id"]
    assert Patient.objects.count() == 1


def test_birth_date_in_future_rejected() -> None:
    client = client_for(make_user(), mfa=False)
    payload = {"full_name": "ع", "date_of_birth": "2999-01-01", "sex": "male"}
    assert client.put("/api/v1/me/patient/", payload).status_code == 400


def test_family_dependents_are_private_to_manager() -> None:
    parent = make_user()
    stranger = make_user()
    client = client_for(parent, mfa=False)
    created = client.post(
        "/api/v1/me/dependents/",
        {
            "full_name": "ريم",
            "date_of_birth": "2018-03-03",
            "sex": "female",
            "relationship": "ابنة",
        },
    )
    assert created.status_code == 201
    pid = created.json()["id"]
    assert [p["id"] for p in client.get("/api/v1/me/dependents/").json()] == [pid]
    assert (
        client.patch(f"/api/v1/me/dependents/{pid}/", {"full_name": "ريم علي"}).status_code == 200
    )
    other = client_for(stranger, mfa=False)
    assert other.get(f"/api/v1/me/dependents/{pid}/").status_code == 404
    assert other.get("/api/v1/me/dependents/").json() == []
    assert AuditLog.objects.filter(patient_id=pid).exists()


def test_elderly_parent_can_be_dependent() -> None:
    client = client_for(make_user(), mfa=False)
    response = client.post(
        "/api/v1/me/dependents/",
        {"full_name": "الوالد", "date_of_birth": "1940-01-01", "sex": "male", "relationship": "أب"},
    )
    assert response.status_code == 201


def test_receptionist_registers_walk_in_and_duplicates_are_flagged() -> None:
    facility = make_facility()
    receptionist = add_member(facility, "receptionist")
    client = client_for(receptionist, mfa=False)
    url = f"/api/v1/facilities/{facility.pk}/patients/"
    first = client.post(
        url,
        {
            "full_name": "فاطمة أحمد",
            "date_of_birth": "1985-02-02",
            "sex": "female",
            "phone": "0773333333",
        },
    )
    assert first.status_code == 201
    assert first.json()["possible_duplicates"] == []
    # Same person, different spelling and phone format.
    second = client.post(
        url,
        {
            "full_name": "فاطمه احمد",
            "date_of_birth": "1985-02-02",
            "sex": "female",
            "phone": "773333333",
        },
    )
    matches = second.json()["possible_duplicates"]
    assert len(matches) == 1
    assert set(matches[0]["reasons"]) == {"name", "date_of_birth", "phone"}
    assert PossibleDuplicate.objects.count() == 1


def test_different_people_with_same_name_not_flagged() -> None:
    facility = make_facility()
    client = client_for(add_member(facility, "receptionist"), mfa=False)
    url = f"/api/v1/facilities/{facility.pk}/patients/"
    client.post(url, {"full_name": "محمد علي", "date_of_birth": "1980-01-01", "sex": "male"})
    response = client.post(
        url, {"full_name": "محمد علي", "date_of_birth": "2001-07-07", "sex": "male"}
    )
    assert response.json()["possible_duplicates"] == []


def test_front_desk_search_needs_phone_and_is_facility_scoped() -> None:
    facility = make_facility()
    other = make_facility()
    rec = add_member(facility, "receptionist")
    Patient.objects.create(
        full_name="سعاد",
        date_of_birth="1970-01-01",
        sex="female",
        phone="+967774444444",
        registered_by_facility=other,
    )
    client = client_for(rec, mfa=False)
    url = f"/api/v1/facilities/{facility.pk}/patients/"
    assert client.get(url).status_code == 400
    assert client.get(url, {"phone": "774444444"}).json() == []


def test_admin_resolves_duplicate() -> None:
    a = Patient.objects.create(full_name="أ", date_of_birth="1990-01-01", sex="male")
    b = Patient.objects.create(full_name="ا", date_of_birth="1990-01-01", sex="male")
    dup = PossibleDuplicate.objects.create(patient_a=a, patient_b=b, reasons=["name"])
    admin = client_for(make_user(is_platform_admin=True))
    assert admin.get("/api/v1/admin/duplicates/?status=open").json()["count"] == 1
    url = f"/api/v1/admin/duplicates/{dup.pk}/resolve/"
    assert admin.post(url, {"resolution": "not_duplicate"}).status_code == 200
    assert admin.post(url, {"resolution": "confirmed"}).status_code == 404
