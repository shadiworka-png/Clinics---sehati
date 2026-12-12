"""The patient's side: whole record, own uploads, downloads and 'who viewed my record'."""

import io

import pytest
from django.utils import timezone

from apps.audit.models import AuditLog
from apps.booking.models import Appointment
from apps.patients.models import Patient
from apps.records import consents, emergency
from apps.records.models import Attachment, MedicalProfile, Visit
from apps.staff.models import StaffMembership
from conftest import add_member, client_for, last_code, make_facility, make_user

pytestmark = pytest.mark.django_db

PDF = b"%PDF-1.4\n% old report\n"


class Family:
    def __init__(self) -> None:
        self.a = make_facility()
        self.b = make_facility()
        self.a_user = add_member(self.a, "doctor")
        self.b_user = add_member(self.b, "doctor")
        self.a_doc = StaffMembership.objects.get(user=self.a_user)
        self.b_doc = StaffMembership.objects.get(user=self.b_user)
        self.account = make_user(full_name="سعاد")
        self.me = Patient.objects.create(
            user=self.account, full_name="سعاد", date_of_birth="1990-01-01", sex="female"
        )
        self.child = Patient.objects.create(
            manager=self.account, full_name="ليان", date_of_birth="2018-01-01", sex="female"
        )
        for facility, doctor in ((self.a, self.a_doc), (self.b, self.b_doc)):
            Visit.objects.create(
                patient=self.me,
                facility=facility,
                doctor=doctor,
                visit_date=timezone.localdate(),
                complaint="صداع",
            )
        self.client = client_for(self.account)


@pytest.fixture
def f() -> Family:
    return Family()


def test_patient_sees_every_visit_from_every_facility(f: Family) -> None:
    MedicalProfile.objects.create(patient=f.me, allergies="بنسلين")
    data = f.client.get("/api/v1/me/record/").data
    assert len(data["visits"]) == 2 and data["profile"]["allergies"] == "بنسلين"
    assert {v["facility"]["id"] for v in data["visits"]} == {f.a.pk, f.b.pk}
    assert all(v["editable"] is False for v in data["visits"])


def test_family_account_reads_a_dependents_record(f: Family) -> None:
    Visit.objects.create(
        patient=f.child, facility=f.a, doctor=f.a_doc, visit_date=timezone.localdate()
    )
    data = f.client.get(f"/api/v1/me/record/?patient={f.child.pk}").data
    assert data["patient"]["id"] == f.child.pk and len(data["visits"]) == 1
    assert data["profile"]["allergies"] == ""


def test_nobody_else_reads_it(f: Family) -> None:
    stranger = make_user()
    Patient.objects.create(user=stranger, full_name="x", date_of_birth="1990-01-01", sex="male")
    client = client_for(stranger)
    assert client.get(f"/api/v1/me/record/?patient={f.me.pk}").status_code == 404
    assert client.get(f"/api/v1/me/record/access-log/?patient={f.me.pk}").status_code == 404
    assert client.get(f"/api/v1/me/record/attachments/?patient={f.child.pk}").status_code == 404


def test_patient_uploads_an_old_report(f: Family) -> None:
    upload = io.BytesIO(PDF)
    upload.name = "old.pdf"
    response = f.client.post(
        f"/api/v1/me/record/attachments/?patient={f.child.pk}",
        {"file": upload, "title": "تقرير قديم"},
        format="multipart",
    )
    assert response.status_code == 201, response.data
    assert response.data["by_patient"] is True and response.data["facility"] is None
    attachment = Attachment.objects.get(pk=response.data["id"])
    assert attachment.patient == f.child
    listed = f.client.get(f"/api/v1/me/record/attachments/?patient={f.child.pk}").data
    assert [a["id"] for a in listed] == [attachment.pk]
    download = f.client.get(f"/api/v1/me/record/attachments/{attachment.pk}/")
    assert download.status_code == 200 and download.content == PDF
    assert (
        client_for(make_user()).get(f"/api/v1/me/record/attachments/{attachment.pk}/").status_code
        == 404
    )


def test_patient_upload_is_hidden_from_doctors_without_consent(f: Family) -> None:
    upload = io.BytesIO(PDF)
    upload.name = "old.pdf"
    aid = f.client.post(
        "/api/v1/me/record/attachments/", {"file": upload, "title": "قديم"}, format="multipart"
    ).data["id"]
    url = f"/api/v1/facilities/{f.a.pk}/patients/{f.me.pk}/attachments/"
    doctor = client_for(f.a_user)
    assert doctor.get(url).data == []
    consents.grant(f.me, f.a, by=f.account, method="app")
    assert [a["id"] for a in doctor.get(url).data] == [aid]


def test_access_log_shows_who_did_what(f: Family) -> None:
    Appointment.objects.create(
        patient=f.me,
        facility=f.b,
        doctor=f.b_doc,
        date=timezone.localdate(),
        kind="queue",
        source="desk",
        status="booked",
        booked_by=f.account,
    )
    doctor_b = client_for(f.b_user)
    base = f"/api/v1/facilities/{f.b.pk}/patients/{f.me.pk}/"
    doctor_b.get(base + "record/")
    doctor_b.post(base + "consent-request/", {}, format="json")
    doctor_b.post(base + "consent-request/verify/", {"code": last_code(f.account.phone)})
    doctor_b.get(base + "record/")
    emergency.open_access(f.a_doc, f.me, "حالة طارئة تحتاج السجل كاملًا")
    f.client.get("/api/v1/me/record/")  # the patient's own reads are not listed

    rows = f.client.get("/api/v1/me/record/access-log/").data["results"]
    events = [r["event"] for r in rows]
    assert events == [
        "emergency.opened",
        "record.viewed",
        "consent.granted",
        "consent.requested",
        "record.viewed",
    ]
    assert rows[0]["emergency"] is True and rows[0]["facility"] == f.a.name
    assert rows[2]["by_sms_code"] is True and rows[2]["who"] == f.b_user.full_name
    assert rows[1]["who"] == f.b_user.full_name and rows[1]["label"] == "اطّلع على السجل الطبي"
    assert all(r["who"] != f.account.full_name for r in rows)


def test_patient_reads_are_audited(f: Family) -> None:
    f.client.get("/api/v1/me/record/")
    row = AuditLog.objects.filter(metadata__event="record.viewed").latest("id")
    assert row.actor == f.account and row.metadata["level"] == "owner"
