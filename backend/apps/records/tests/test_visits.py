"""Visits, diagnoses, the 24-hour edit window, addenda, profile, templates and read audit."""

import json
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import timedelta
from typing import Any
from unittest import mock

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from apps.audit.models import AuditLog
from apps.booking.models import Appointment
from apps.patients.models import Patient
from apps.records import consents
from apps.records.models import MedicalProfile, Visit, VisitTemplate, VisitVersion
from apps.staff.models import StaffMembership
from conftest import add_member, client_for, make_facility, make_user

pytestmark = pytest.mark.django_db


@contextmanager
def later(delta: timedelta) -> Iterator[None]:
    moment = timezone.now() + delta
    with mock.patch("django.utils.timezone.now", return_value=moment):
        yield


class Clinic:
    def __init__(self) -> None:
        self.facility = make_facility()
        self.doctor_user = add_member(self.facility, "doctor")
        self.doctor = StaffMembership.objects.get(user=self.doctor_user)
        self.account = make_user(full_name="سعاد")
        self.patient = Patient.objects.create(
            user=self.account, full_name="سعاد", date_of_birth="1990-01-01", sex="female"
        )
        self.appointment = self.book(self.doctor, status=Appointment.Status.CALLED)

    def book(
        self, doctor: StaffMembership, *, status: str = "checked_in", days: int = 0
    ) -> Appointment:
        return Appointment.objects.create(
            patient=self.patient,
            facility_id=doctor.facility_id,
            doctor=doctor,
            date=timezone.localdate() + timedelta(days=days),
            kind=Appointment.Kind.QUEUE,
            source=Appointment.Source.DESK,
            status=status,
            booked_by=self.account,
        )

    def client(self, user: Any = None) -> APIClient:
        return client_for(user or self.doctor_user)

    def url(self, tail: str = "", facility_id: int | None = None) -> str:
        fid = facility_id or self.facility.pk
        return f"/api/v1/facilities/{fid}/patients/{self.patient.pk}/{tail}"

    def write(self, **body: Any) -> Any:
        payload = {
            "complaint": "سعال وحرارة منذ ثلاثة أيام",
            "examination": "احتقان في الحلق",
            "plan": "باراسيتامول وسوائل",
            "diagnoses": [{"code": "J06.9"}, {"code": "R50.9", "note": "38.5"}],
            **body,
        }
        return self.client().post(self.url("visits/"), payload, format="json")


@pytest.fixture
def c() -> Clinic:
    return Clinic()


# --- Writing ---------------------------------------------------------------------------------


def test_doctor_records_a_visit_with_diagnoses(c: Clinic) -> None:
    follow_up = (timezone.localdate() + timedelta(days=7)).isoformat()
    response = c.write(follow_up_date=follow_up)
    assert response.status_code == 201, response.data
    body = response.data
    assert body["complaint"].startswith("سعال") and body["follow_up_date"] == follow_up
    assert [d["code"] for d in body["diagnoses"]] == ["J06.9", "R50.9"]
    assert body["diagnoses"][0]["is_primary"] is True  # first one when none chosen
    assert body["diagnoses"][0]["label_ar"]
    assert body["editable"] is True and body["edited"] is False
    visit = Visit.objects.get(pk=body["id"])
    assert visit.appointment_id == c.appointment.pk and visit.facility_id == c.facility.pk
    c.appointment.refresh_from_db()
    assert c.appointment.status == Appointment.Status.CALLED  # not finished unless asked


def test_finishing_the_appointment_on_save(c: Clinic) -> None:
    response = c.write(finish_appointment=True)
    assert response.status_code == 201
    c.appointment.refresh_from_db()
    assert c.appointment.status == Appointment.Status.DONE


def test_primary_can_be_chosen(c: Clinic) -> None:
    response = c.write(diagnoses=[{"code": "J06.9"}, {"code": "E11.9", "is_primary": True}])
    assert [d["code"] for d in response.data["diagnoses"] if d["is_primary"]] == ["E11.9"]


@pytest.mark.parametrize(
    ("diagnoses", "code"),
    [
        ([{"code": "Q99.99"}], "unknown_code"),
        ([{"code": "J06.9"}, {"code": "j06.9"}], "duplicate_diagnosis"),
        (
            [{"code": "J06.9", "is_primary": True}, {"code": "R50.9", "is_primary": True}],
            "two_primary",
        ),
    ],
)
def test_bad_diagnoses_are_refused(c: Clinic, diagnoses: list[dict[str, Any]], code: str) -> None:
    response = c.write(diagnoses=diagnoses)
    assert response.status_code == 400 and response.data["code"] == code
    assert not Visit.objects.exists()


def test_inactive_code_cannot_be_used(c: Clinic) -> None:
    from apps.records.models import Icd10Code

    Icd10Code.objects.filter(code="J06.9").update(is_active=False)
    assert c.write(diagnoses=[{"code": "J06.9"}]).status_code == 400


def test_follow_up_must_be_in_the_future(c: Clinic) -> None:
    response = c.write(follow_up_date=timezone.localdate().isoformat())
    assert response.status_code == 400


@pytest.mark.parametrize(
    ("status", "days"),
    [("cancelled", 0), ("no_show", 0), ("booked", 1), ("booked", -1)],
)
def test_no_visit_without_an_appointment_today(c: Clinic, status: str, days: int) -> None:
    Appointment.objects.filter(pk=c.appointment.pk).update(
        status=status, date=timezone.localdate() + timedelta(days=days)
    )
    response = c.write()
    assert response.status_code == 403 and response.data["code"] == "no_appointment"


def test_appointment_with_another_doctor_does_not_count(c: Clinic) -> None:
    colleague_user = add_member(c.facility, "doctor")
    response = c.client(colleague_user).post(c.url("visits/"), {"complaint": "x"}, format="json")
    assert response.status_code == 403


def test_one_visit_per_appointment(c: Clinic) -> None:
    assert c.write().status_code == 201
    response = c.write()
    assert response.status_code == 409 and response.data["code"] == "exists"


# --- Editing and addenda -----------------------------------------------------------------------


def test_edit_within_24_hours_keeps_the_old_version(c: Clinic) -> None:
    vid = c.write().data["id"]
    response = c.client().patch(
        c.url(f"visits/{vid}/"),
        {"plan": "أموكسيسيلين 500", "diagnoses": [{"code": "J02.9"}]},
        format="json",
    )
    assert response.status_code == 200, response.data
    assert response.data["plan"] == "أموكسيسيلين 500" and response.data["edited"] is True
    assert response.data["complaint"].startswith("سعال")  # untouched fields stay
    assert [d["code"] for d in response.data["diagnoses"]] == ["J02.9"]
    version = VisitVersion.objects.get(visit_id=vid)
    old = json.loads(version.snapshot)
    assert old["plan"] == "باراسيتامول وسوائل"
    assert [d["code"] for d in old["diagnoses"]] == ["J06.9", "R50.9"]
    assert version.edited_by == c.doctor_user


def test_no_edits_after_24_hours_but_addenda_work(c: Clinic) -> None:
    vid = c.write().data["id"]
    with later(timedelta(hours=25)):
        response = c.client().patch(c.url(f"visits/{vid}/"), {"plan": "x"}, format="json")
        assert response.status_code == 409 and response.data["code"] == "locked"
        added = c.client().post(
            c.url(f"visits/{vid}/addenda/"), {"text": "نتيجة التحليل طبيعية"}, format="json"
        )
        assert added.status_code == 201
    record = c.client().get(c.url("record/")).data
    visit = next(v for v in record["visits"] if v["id"] == vid)
    assert visit["addenda"][0]["text"] == "نتيجة التحليل طبيعية"
    assert visit["plan"] == "باراسيتامول وسوائل"


def test_only_the_author_edits_or_adds(c: Clinic) -> None:
    vid = c.write().data["id"]
    colleague = c.client(add_member(c.facility, "doctor"))
    assert colleague.patch(c.url(f"visits/{vid}/"), {"plan": "x"}, format="json").status_code == 404
    assert (
        colleague.post(c.url(f"visits/{vid}/addenda/"), {"text": "x"}, format="json").status_code
        == 404
    )


def test_visit_of_another_patient_is_not_reachable(c: Clinic) -> None:
    vid = c.write().data["id"]
    other = Patient.objects.create(
        full_name="آخر", date_of_birth="1990-01-01", sex="male", registered_by_facility=c.facility
    )
    path = f"/api/v1/facilities/{c.facility.pk}/patients/{other.pk}/visits/{vid}/"
    assert c.client().patch(path, {"plan": "x"}, format="json").status_code == 404


# --- Reading ---------------------------------------------------------------------------------


def test_reads_are_audited_without_medical_text(c: Clinic) -> None:
    vid = c.write().data["id"]
    before = AuditLog.objects.filter(action=AuditLog.Action.READ).count()
    response = c.client().get(c.url("record/"))
    assert response.status_code == 200
    assert [v["id"] for v in response.data["visits"]] == [vid]
    row = AuditLog.objects.filter(action=AuditLog.Action.READ).latest("id")
    assert AuditLog.objects.filter(action=AuditLog.Action.READ).count() == before + 1
    assert row.patient_id == c.patient.pk and row.actor == c.doctor_user
    assert row.metadata["event"] == "record.viewed" and row.metadata["visits"] == [vid]
    everything = json.dumps(list(AuditLog.objects.values("metadata")), ensure_ascii=False)
    for text in ("سعال", "احتقان", "باراسيتامول", "38.5"):
        assert text not in everything


def test_other_facility_needs_consent(c: Clinic) -> None:
    c.write()
    other = make_facility()
    other_doctor_user = add_member(other, "doctor")
    other_doctor = StaffMembership.objects.get(user=other_doctor_user)
    path = c.url("record/", other.pk)
    client = c.client(other_doctor_user)
    # No relationship at all: nothing to see.
    assert client.get(path).status_code == 404
    # A booking there: the doctor may open the patient, but sees no visits from clinic A.
    c.book(other_doctor)
    data = client.get(path).data
    assert data["level"] == "facility" and data["visits"] == [] and data["profile"] is None
    consent = consents.grant(c.patient, other, by=c.account, method="app")
    data = client.get(path).data
    assert data["level"] == "full" and len(data["visits"]) == 1 and data["profile"] is not None
    consents.revoke(consent, by=c.account)
    assert client.get(path).data["visits"] == []


@pytest.mark.parametrize("role", ["owner", "receptionist", "lab_staff", "pharmacist"])
def test_non_doctors_never_read_the_record(c: Clinic, role: str) -> None:
    c.write()
    consents.grant(c.patient, c.facility, by=c.account, method="app")
    user = (
        StaffMembership.objects.get(facility=c.facility, role="owner").user
        if role == "owner"
        else add_member(c.facility, role)
    )
    assert c.client(user).get(c.url("record/")).status_code == 403


def test_admin_cannot_read_the_record(c: Clinic) -> None:
    admin = make_user(is_platform_admin=True)
    assert c.client(admin).get(c.url("record/")).status_code == 403


# --- Profile ---------------------------------------------------------------------------------


def test_profile_needs_consent(c: Clinic) -> None:
    response = c.client().put(c.url("profile/"), {"allergies": "بنسلين"}, format="json")
    assert response.status_code == 403 and response.data["code"] == "consent_required"
    consents.grant(c.patient, c.facility, by=c.account, method="app")
    response = c.client().put(
        c.url("profile/"), {"allergies": "بنسلين", "blood_type": "O+"}, format="json"
    )
    assert response.status_code == 200
    profile = MedicalProfile.objects.get(patient=c.patient)
    assert profile.allergies == "بنسلين" and profile.updated_by == c.doctor_user
    row = AuditLog.objects.filter(metadata__event="profile.updated").get()
    assert row.metadata["fields"] == ["allergies", "blood_type"]
    assert c.client().get(c.url("record/")).data["profile"]["allergies"] == "بنسلين"


def test_profile_rejects_unknown_blood_type(c: Clinic) -> None:
    consents.grant(c.patient, c.facility, by=c.account, method="app")
    assert c.client().put(c.url("profile/"), {"blood_type": "C+"}, format="json").status_code == 400


# --- Templates -------------------------------------------------------------------------------


def test_templates_are_private_to_each_doctor(c: Clinic) -> None:
    client = c.client()
    created = client.post(
        "/api/v1/me/visit-templates/",
        {"name": "التهاب الحلق عند الأطفال", "plan": "سوائل وراحة"},
        format="json",
    )
    assert created.status_code == 201
    duplicate = client.post(
        "/api/v1/me/visit-templates/", {"name": "التهاب الحلق عند الأطفال"}, format="json"
    )
    assert duplicate.status_code == 400
    colleague = c.client(add_member(c.facility, "doctor"))
    assert colleague.get("/api/v1/me/visit-templates/").data == []
    tid = created.data["id"]
    assert colleague.patch(f"/api/v1/me/visit-templates/{tid}/", {"plan": "x"}).status_code == 404
    assert client.patch(f"/api/v1/me/visit-templates/{tid}/", {"plan": "x"}).status_code == 200
    assert client.delete(f"/api/v1/me/visit-templates/{tid}/").status_code == 204
    assert not VisitTemplate.objects.exists()


def test_templates_are_for_doctors_only(c: Clinic) -> None:
    receptionist = add_member(c.facility, "receptionist")
    assert c.client(receptionist).get("/api/v1/me/visit-templates/").status_code == 403
    assert c.client(c.account).get("/api/v1/me/visit-templates/").status_code == 403
