"""Medical files: type from content, 10 MB, encrypted at rest, served only after the access check."""

import io
from typing import Any

import pytest
from django.core.files.storage import default_storage
from django.utils import timezone
from rest_framework.test import APIClient

from apps.audit.models import AuditLog
from apps.booking.models import Appointment
from apps.patients.models import Patient
from apps.records import attachments, consents
from apps.records.models import Attachment, Visit
from apps.staff.models import StaffMembership
from conftest import add_member, client_for, make_facility, make_user

pytestmark = pytest.mark.django_db

PDF = b"%PDF-1.4\n% fake lab report for tests\n"
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64


def _file(data: bytes, name: str = "report.pdf") -> io.BytesIO:
    handle = io.BytesIO(data)
    handle.name = name
    return handle


class Clinic:
    def __init__(self) -> None:
        self.facility = make_facility()
        self.doctor_user = add_member(self.facility, "doctor")
        self.doctor = StaffMembership.objects.get(user=self.doctor_user)
        self.account = make_user()
        self.patient = Patient.objects.create(
            user=self.account, full_name="سعاد", date_of_birth="1990-01-01", sex="female"
        )
        Appointment.objects.create(
            patient=self.patient,
            facility=self.facility,
            doctor=self.doctor,
            date=timezone.localdate(),
            kind="queue",
            source="desk",
            status="in_consultation",
            booked_by=self.account,
        )

    def url(self, tail: str = "", facility_id: int | None = None) -> str:
        fid = facility_id or self.facility.pk
        return f"/api/v1/facilities/{fid}/patients/{self.patient.pk}/attachments/{tail}"

    def upload(self, data: bytes = PDF, client: APIClient | None = None, **extra: object) -> Any:
        client = client or client_for(self.doctor_user)
        body = {"file": _file(data), "title": "تحليل دم شامل", **extra}
        return client.post(self.url(), body, format="multipart")


@pytest.fixture
def c() -> Clinic:
    return Clinic()


def test_upload_is_encrypted_and_downloads_back(c: Clinic) -> None:
    response = c.upload()
    assert response.status_code == 201, response.data
    assert response.data["content_type"] == "application/pdf"
    assert response.data["size"] == len(PDF) and response.data["by_patient"] is False
    attachment = Attachment.objects.get(pk=response.data["id"])
    with default_storage.open(attachment.storage_key, "rb") as handle:
        stored = handle.read()
    assert b"fake lab report" not in stored and not stored.startswith(b"%PDF")

    download = client_for(c.doctor_user).get(c.url(f"{attachment.pk}/"))
    assert download.status_code == 200 and download.content == PDF
    assert download["Cache-Control"] == "private, no-store"
    assert AuditLog.objects.filter(
        metadata__event="attachment.downloaded", patient_id=c.patient.pk
    ).exists()


def test_type_comes_from_content_not_name(c: Clinic) -> None:
    assert c.upload(b"MZ\x90\x00 not a pdf").status_code == 400
    png = c.upload(PNG)
    assert png.status_code == 201 and png.data["content_type"] == "image/png"


def test_ten_megabytes_at_most(c: Clinic, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(attachments, "MAX_BYTES", 1024)
    response = c.upload(PDF + b"0" * 2000)
    assert response.status_code == 400
    assert attachments.MAX_BYTES == 1024 and Attachment.objects.count() == 0


def test_limit_is_ten_megabytes() -> None:
    assert attachments.MAX_BYTES == 10 * 1024 * 1024


def test_attach_to_own_visit_only(c: Clinic) -> None:
    mine = Visit.objects.create(
        patient=c.patient, facility=c.facility, doctor=c.doctor, visit_date=timezone.localdate()
    )
    assert c.upload(visit=mine.pk).status_code == 201
    colleague = StaffMembership.objects.get(user=add_member(c.facility, "doctor"))
    theirs = Visit.objects.create(
        patient=c.patient, facility=c.facility, doctor=colleague, visit_date=timezone.localdate()
    )
    assert c.upload(visit=theirs.pk).status_code == 404


def test_upload_needs_an_appointment_today(c: Clinic) -> None:
    Appointment.objects.update(status="cancelled")
    assert c.upload().status_code == 403


def test_other_facility_sees_files_only_with_consent(c: Clinic) -> None:
    aid = c.upload().data["id"]
    other = make_facility()
    other_user = add_member(other, "doctor")
    Appointment.objects.create(
        patient=c.patient,
        facility=other,
        doctor=StaffMembership.objects.get(user=other_user),
        date=timezone.localdate(),
        kind="queue",
        source="desk",
        status="booked",
        booked_by=c.account,
    )
    client = client_for(other_user)
    assert client.get(c.url("", other.pk)).data == []
    assert client.get(c.url(f"{aid}/", other.pk)).status_code == 404
    consents.grant(c.patient, other, by=c.account, method="app")
    assert [a["id"] for a in client.get(c.url("", other.pk)).data] == [aid]
    assert client.get(c.url(f"{aid}/", other.pk)).status_code == 200


@pytest.mark.parametrize("role", ["receptionist", "lab_staff", "pharmacist"])
def test_other_roles_cannot_download(c: Clinic, role: str) -> None:
    aid = c.upload().data["id"]
    client = client_for(add_member(c.facility, role))
    assert client.get(c.url(f"{aid}/")).status_code == 403


def test_title_is_encrypted(c: Clinic) -> None:
    from django.db import connection

    aid = c.upload().data["id"]
    with connection.cursor() as cursor:
        cursor.execute("SELECT title FROM records_attachment WHERE id = %s", [aid])
        assert "تحليل" not in str(cursor.fetchone()[0])
