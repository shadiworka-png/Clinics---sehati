import pytest

from apps.accounts.models import User
from apps.audit.models import AuditLog
from apps.facilities.models import Specialty
from apps.staff.models import Doctor, StaffMembership
from conftest import add_member, client_for, make_facility, make_user

pytestmark = pytest.mark.django_db


def test_owner_adds_doctor_with_new_account() -> None:
    owner = make_user()
    facility = make_facility(owner)
    specialty = Specialty.objects.get(name="طب الأطفال")
    response = client_for(owner).post(
        f"/api/v1/facilities/{facility.pk}/staff/",
        {
            "phone": "0771234567",
            "full_name": "د. خالد",
            "role": "doctor",
            "license_number": "YM-123",
            "specialties": [specialty.pk],
        },
        format="json",
    )
    assert response.status_code == 201
    user = User.objects.get(phone="+967771234567")
    assert user.full_name == "د. خالد"
    doctor = Doctor.objects.get(user=user)
    assert doctor.license_number == "YM-123"
    assert list(doctor.specialties.all()) == [specialty]
    assert AuditLog.objects.filter(action=AuditLog.Action.STAFF_ADDED).exists()


def test_owner_adds_existing_user_as_receptionist() -> None:
    owner = make_user()
    facility = make_facility(owner)
    existing = make_user(full_name="منى")
    client = client_for(owner)
    url = f"/api/v1/facilities/{facility.pk}/staff/"
    payload = {"phone": existing.phone, "full_name": "تجاهل", "role": "receptionist"}
    assert client.post(url, payload).status_code == 201
    existing.refresh_from_db()
    assert existing.full_name == "منى"  # owner cannot rename an existing account
    assert client.post(url, payload).status_code == 409


def test_role_must_fit_facility_kind() -> None:
    owner = make_user()
    pharmacy = make_facility(owner, kind="pharmacy")
    response = client_for(owner).post(
        f"/api/v1/facilities/{pharmacy.pk}/staff/",
        {"phone": "771111111", "full_name": "س", "role": "doctor"},
    )
    assert response.status_code == 400


def test_cannot_add_owner_role_or_staff_before_approval() -> None:
    owner = make_user()
    facility = make_facility(owner)
    client = client_for(owner)
    url = f"/api/v1/facilities/{facility.pk}/staff/"
    assert (
        client.post(url, {"phone": "771111112", "full_name": "س", "role": "owner"}).status_code
        == 400
    )
    pending = make_facility(owner, status="pending")
    response = client.post(
        f"/api/v1/facilities/{pending.pk}/staff/",
        {"phone": "771111113", "full_name": "س", "role": "receptionist"},
    )
    assert response.status_code == 403


def test_remove_staff_deactivates_and_revokes_access() -> None:
    owner = make_user()
    facility = make_facility(owner)
    receptionist = add_member(facility, "receptionist")
    membership = StaffMembership.objects.get(user=receptionist)
    rec_client = client_for(receptionist)
    assert rec_client.get(f"/api/v1/facilities/{facility.pk}/doctors/").status_code == 200
    assert (
        client_for(owner)
        .delete(f"/api/v1/facilities/{facility.pk}/staff/{membership.pk}/")
        .status_code
        == 204
    )
    assert rec_client.get(f"/api/v1/facilities/{facility.pk}/doctors/").status_code == 403


def test_owner_cannot_be_removed() -> None:
    owner = make_user()
    facility = make_facility(owner)
    membership = StaffMembership.objects.get(user=owner)
    response = client_for(owner).delete(f"/api/v1/facilities/{facility.pk}/staff/{membership.pk}/")
    assert response.status_code == 400


def test_working_hours_replace_and_validate() -> None:
    owner = make_user()
    facility = make_facility(owner)
    doctor = add_member(facility, "doctor")
    mid = StaffMembership.objects.get(user=doctor).pk
    url = f"/api/v1/facilities/{facility.pk}/doctors/{mid}/hours/"
    client = client_for(owner)
    week = [
        {"weekday": 0, "start_time": "08:00", "end_time": "12:00"},
        {"weekday": 0, "start_time": "16:00", "end_time": "20:00"},
        {"weekday": 2, "start_time": "09:00", "end_time": "13:00"},
    ]
    assert client.put(url, week, format="json").status_code == 200
    assert len(client.get(url).json()) == 3
    overlap = [*week, {"weekday": 0, "start_time": "11:00", "end_time": "17:00"}]
    assert client.put(url, overlap, format="json").status_code == 400
    backwards = [{"weekday": 1, "start_time": "12:00", "end_time": "08:00"}]
    assert client.put(url, backwards, format="json").status_code == 400
    assert len(client.get(url).json()) == 3


def test_doctor_edits_own_profile_but_not_colleagues() -> None:
    owner = make_user()
    facility = make_facility(owner)
    doc1 = add_member(facility, "doctor")
    doc2 = add_member(facility, "doctor")
    m1 = StaffMembership.objects.get(user=doc1).pk
    m2 = StaffMembership.objects.get(user=doc2).pk
    client = client_for(doc1, mfa=False)
    base = f"/api/v1/facilities/{facility.pk}/doctors/"
    assert client.patch(f"{base}{m1}/", {"bio": "خبرة 10 سنوات"}).status_code == 200
    assert client.patch(f"{base}{m2}/", {"bio": "x"}).status_code == 403
    listed = client.get(base).json()
    assert {d["id"] for d in listed} == {m1, m2}
