"""Emergency access: reason, 24 hours read-only, SMS at once, admin review, owner sees outcomes."""

from collections.abc import Iterator
from contextlib import contextmanager
from datetime import timedelta
from typing import Any
from unittest import mock

import pytest
from django.utils import timezone

from apps.audit.models import AuditLog
from apps.patients.models import Patient
from apps.records import access
from apps.records.models import EmergencyAccess, Visit
from apps.staff.models import StaffMembership
from conftest import add_member, client_for, make_facility, make_user

pytestmark = pytest.mark.django_db

REASON = "وصل فاقد الوعي بعد حادث سير، نحتاج معرفة الحساسية والأدوية"


@contextmanager
def later(delta: timedelta) -> Iterator[None]:
    moment = timezone.now() + delta
    with mock.patch("django.utils.timezone.now", return_value=moment):
        yield


class Er:
    def __init__(self) -> None:
        self.clinic = make_facility()
        self.clinic_doctor = StaffMembership.objects.get(user=add_member(self.clinic, "doctor"))
        self.er = make_facility()
        self.er_owner = StaffMembership.objects.get(facility=self.er, role="owner").user
        self.er_user = add_member(self.er, "doctor")
        self.er_doctor = StaffMembership.objects.get(user=self.er_user)
        self.account = make_user()
        self.patient = Patient.objects.create(
            user=self.account,
            full_name="سعاد",
            date_of_birth="1990-01-01",
            sex="female",
            registered_by_facility=self.er,  # the ER desk registered her on arrival
        )
        self.visit = Visit.objects.create(
            patient=self.patient,
            facility=self.clinic,
            doctor=self.clinic_doctor,
            visit_date=timezone.localdate(),
            complaint="ربو",
        )

    def url(self, tail: str) -> str:
        return f"/api/v1/facilities/{self.er.pk}/patients/{self.patient.pk}/{tail}"

    def open(self, reason: str = REASON) -> Any:
        return client_for(self.er_user).post(
            self.url("emergency-access/"), {"reason": reason}, format="json"
        )


@pytest.fixture
def e() -> Er:
    return Er()


def test_emergency_gives_read_access_for_24_hours(e: Er, sms_outbox: list[tuple[str, str]]) -> None:
    client = client_for(e.er_user)
    assert client.get(e.url("record/")).data["visits"] == []
    response = e.open()
    assert response.status_code == 201
    data = client.get(e.url("record/")).data
    assert data["level"] == "emergency" and [v["id"] for v in data["visits"]] == [e.visit.pk]
    assert data["profile"] is not None
    # SMS at once, without medical details.
    phone, text = sms_outbox[-1]
    assert phone == e.account.phone and "حالة طارئة" in text and "ربو" not in text
    assert "فاقد" not in text
    with later(timedelta(hours=25)):
        assert client.get(e.url("record/")).data["visits"] == []


def test_emergency_is_read_only(e: Er) -> None:
    e.open()
    response = client_for(e.er_user).put(e.url("profile/"), {"allergies": "x"}, format="json")
    assert response.status_code == 403


def test_reason_is_required(e: Er) -> None:
    response = e.open("طارئ")
    assert response.status_code == 400
    assert not EmergencyAccess.objects.exists()


def test_second_request_returns_the_running_access(e: Er) -> None:
    first = e.open()
    second = e.open()
    assert second.status_code == 200
    assert first.data["id"] == second.data["id"]
    assert EmergencyAccess.objects.count() == 1


def test_needs_a_care_relationship(e: Er) -> None:
    stranger = Patient.objects.create(full_name="غريب", date_of_birth="1990-01-01", sex="male")
    response = client_for(e.er_user).post(
        f"/api/v1/facilities/{e.er.pk}/patients/{stranger.pk}/emergency-access/",
        {"reason": REASON},
        format="json",
    )
    assert response.status_code == 404


@pytest.mark.parametrize("role", ["owner", "receptionist", "lab_staff", "pharmacist"])
def test_doctors_only(e: Er, role: str) -> None:
    user = e.er_owner if role == "owner" else add_member(e.er, role)
    response = client_for(user).post(e.url("emergency-access/"), {"reason": REASON})
    assert response.status_code == 403


def test_reads_during_emergency_are_audited_as_emergency(e: Er) -> None:
    e.open()
    client_for(e.er_user).get(e.url("record/"))
    row = AuditLog.objects.filter(metadata__event="record.viewed").latest("id")
    assert row.metadata["level"] == "emergency" and row.metadata["visits"] == [e.visit.pk]
    assert AuditLog.objects.filter(metadata__event="emergency.opened").exists()


def test_admin_reviews_and_owner_sees_not_justified(e: Er) -> None:
    eid = e.open().data["id"]
    admin = client_for(make_user(is_platform_admin=True))
    pending = admin.get("/api/v1/admin/emergency-access/?review=pending").data["results"]
    assert [p["id"] for p in pending] == [eid] and pending[0]["reason"] == REASON

    # Not justified needs a note.
    bad = admin.post(f"/api/v1/admin/emergency-access/{eid}/review/", {"outcome": "not_justified"})
    assert bad.status_code == 400
    done = admin.post(
        f"/api/v1/admin/emergency-access/{eid}/review/",
        {"outcome": "not_justified", "note": "لم تكن الحالة طارئة"},
    )
    assert done.status_code == 200 and done.data["review"] == "not_justified"
    assert admin.get("/api/v1/admin/emergency-access/?review=pending").data["results"] == []

    owner = client_for(e.er_owner)
    rows = owner.get(f"/api/v1/facilities/{e.er.pk}/emergency-access/").data["results"]
    assert len(rows) == 1 and rows[0]["review_note"] == "لم تكن الحالة طارئة"
    assert "reason" not in rows[0] and "patient" not in rows[0]
    # The other facility's owner sees nothing.
    clinic_owner = StaffMembership.objects.get(facility=e.clinic, role="owner").user
    other = client_for(clinic_owner).get(f"/api/v1/facilities/{e.clinic.pk}/emergency-access/")
    assert other.data["results"] == []


def test_justified_uses_are_not_shown_to_the_owner(e: Er) -> None:
    eid = e.open().data["id"]
    admin = client_for(make_user(is_platform_admin=True))
    admin.post(f"/api/v1/admin/emergency-access/{eid}/review/", {"outcome": "justified"})
    rows = client_for(e.er_owner).get(f"/api/v1/facilities/{e.er.pk}/emergency-access/")
    assert rows.data["results"] == []


def test_reason_is_encrypted(e: Er) -> None:
    from django.db import connection

    eid = e.open().data["id"]
    with connection.cursor() as cursor:
        cursor.execute("SELECT reason FROM records_emergencyaccess WHERE id = %s", [eid])
        assert "فاقد" not in str(cursor.fetchone()[0])


def test_access_helper_sees_emergency(e: Er) -> None:
    e.open()
    info = access.doctor_access(e.er_doctor, e.patient)
    assert info.level == "emergency" and info.emergency is not None
