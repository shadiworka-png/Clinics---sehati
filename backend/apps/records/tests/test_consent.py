"""Consent: grant, revoke, SMS-code and in-app requests, and the access level they give (SPEC §10)."""

from collections.abc import Iterator
from contextlib import contextmanager
from datetime import timedelta
from unittest import mock

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from apps.audit.models import AuditLog
from apps.facilities.models import Facility
from apps.patients.models import Patient
from apps.records import access, consents
from apps.records.models import Consent, ConsentRequest, Visit
from apps.staff.models import StaffMembership
from conftest import add_member, client_for, last_code, make_facility, make_user

pytestmark = pytest.mark.django_db


@contextmanager
def later(delta: timedelta) -> Iterator[None]:
    moment = timezone.now() + delta
    with mock.patch("django.utils.timezone.now", return_value=moment):
        yield


def _patient(**extra: object) -> Patient:
    fields: dict[str, object] = {
        "full_name": "سعاد أحمد",
        "date_of_birth": "1990-05-01",
        "sex": "female",
    }
    fields.update(extra)
    return Patient.objects.create(**fields)


class Setup:
    def __init__(self) -> None:
        self.facility = make_facility()
        self.other_facility = make_facility()
        self.doctor_user = add_member(self.facility, "doctor")
        self.doctor = StaffMembership.objects.get(user=self.doctor_user)
        self.other_doctor = StaffMembership.objects.get(
            user=add_member(self.other_facility, "doctor")
        )
        self.account = make_user(full_name="سعاد أحمد")
        self.patient = _patient(user=self.account, registered_by_facility=self.facility)
        self.child = _patient(
            manager=self.account, full_name="ليان", relationship="ابنة", date_of_birth="2018-01-01"
        )
        self.child.registered_by_facility = self.facility
        self.child.save()

    @property
    def doctor_client(self) -> APIClient:
        return client_for(self.doctor_user)

    @property
    def patient_client(self) -> APIClient:
        return client_for(self.account)

    def url(self, pid: int, tail: str = "") -> str:
        return f"/api/v1/facilities/{self.facility.pk}/patients/{pid}/{tail}"


@pytest.fixture
def s() -> Setup:
    return Setup()


def _visit_at(facility: Facility, doctor: StaffMembership, patient: Patient) -> Visit:
    return Visit.objects.create(
        patient=patient, facility=facility, doctor=doctor, visit_date=timezone.localdate()
    )


# --- Grant and revoke ------------------------------------------------------------------------


def test_patient_grants_and_revokes_facility_access(s: Setup) -> None:
    client = s.patient_client
    response = client.post("/api/v1/me/consents/", {"facility": s.other_facility.pk}, format="json")
    assert response.status_code == 201, response.data
    body = response.data
    assert body["active"] is True and body["doctor"] is None and body["ends_at"] is None
    assert access.doctor_access(s.other_doctor, s.patient).full is True

    listed = client.get("/api/v1/me/consents/").data
    assert [c["id"] for c in listed] == [body["id"]]

    revoked = client.post(f"/api/v1/me/consents/{body['id']}/revoke/")
    assert revoked.status_code == 200 and revoked.data["active"] is False
    # Takes effect at once.
    assert access.doctor_access(s.other_doctor, s.patient).full is False
    events = list(
        AuditLog.objects.filter(patient_id=s.patient.pk).values_list("metadata__event", flat=True)
    )
    assert "consent.granted" in events and "consent.revoked" in events


def test_grant_to_one_doctor_only(s: Setup) -> None:
    colleague = StaffMembership.objects.get(user=add_member(s.other_facility, "doctor"))
    response = s.patient_client.post(
        "/api/v1/me/consents/",
        {"facility": s.other_facility.pk, "doctor": s.other_doctor.pk},
        format="json",
    )
    assert response.status_code == 201
    assert access.doctor_access(s.other_doctor, s.patient).full is True
    assert access.doctor_access(colleague, s.patient).full is False


def test_visit_only_consent_ends_after_24_hours(s: Setup) -> None:
    response = s.patient_client.post(
        "/api/v1/me/consents/",
        {"facility": s.other_facility.pk, "duration": "visit"},
        format="json",
    )
    assert response.status_code == 201
    with later(timedelta(hours=23)):
        assert access.doctor_access(s.other_doctor, s.patient).full is True
    with later(timedelta(hours=25)):
        assert access.doctor_access(s.other_doctor, s.patient).full is False


def test_family_account_manages_a_dependent(s: Setup) -> None:
    response = s.patient_client.post(
        "/api/v1/me/consents/",
        {"facility": s.other_facility.pk, "patient": s.child.pk},
        format="json",
    )
    assert response.status_code == 201
    assert response.data["patient"]["id"] == s.child.pk
    assert len(s.patient_client.get(f"/api/v1/me/consents/?patient={s.child.pk}").data) == 1
    assert s.patient_client.get("/api/v1/me/consents/").data == []


def test_cannot_grant_or_revoke_for_someone_else(s: Setup) -> None:
    stranger = make_user()
    _patient(user=stranger)
    client = client_for(stranger)
    response = client.post(
        "/api/v1/me/consents/", {"facility": s.facility.pk, "patient": s.patient.pk}, format="json"
    )
    assert response.status_code == 404
    consent = consents.grant(s.patient, s.facility, by=s.account, method="app")
    assert client.post(f"/api/v1/me/consents/{consent.pk}/revoke/").status_code == 404
    assert client.get(f"/api/v1/me/consents/?patient={s.patient.pk}").status_code == 404


def test_cannot_grant_to_unapproved_facility_or_doctor_elsewhere(s: Setup) -> None:
    pending = make_facility(status="pending")
    client = s.patient_client
    assert (
        client.post("/api/v1/me/consents/", {"facility": pending.pk}, format="json").status_code
        == 404
    )
    response = client.post(
        "/api/v1/me/consents/",
        {"facility": s.facility.pk, "doctor": s.other_doctor.pk},
        format="json",
    )
    assert response.status_code == 404


# --- Doctor asks: SMS code -------------------------------------------------------------------


def test_sms_code_flow_gives_full_access(s: Setup, sms_outbox: list[tuple[str, str]]) -> None:
    client = s.doctor_client
    before = client.get(s.url(s.patient.pk, "access/")).data
    assert before["level"] == "facility" and before["consent"] is None

    response = client.post(s.url(s.patient.pk, "consent-request/"), {}, format="json")
    assert response.status_code == 201 and response.data["sms"] is True
    phone, text = sms_outbox[-1]
    assert phone == s.account.phone
    assert s.doctor_user.full_name in text and s.facility.name in text
    assert access.doctor_access(s.doctor, s.patient).full is False

    pending = client.get(s.url(s.patient.pk, "access/")).data["pending_request"]
    assert pending["id"] == response.data["id"]

    code = last_code(s.account.phone)
    verified = client.post(s.url(s.patient.pk, "consent-request/verify/"), {"code": code})
    assert verified.status_code == 201, verified.data
    assert verified.data["method"] == Consent.Method.SMS
    after = client.get(s.url(s.patient.pk, "access/")).data
    assert after["level"] == "full" and after["pending_request"] is None
    req = ConsentRequest.objects.get(pk=response.data["id"])
    assert req.status == ConsentRequest.Status.ACCEPTED and req.consent_id == verified.data["id"]


def test_code_for_a_dependent_goes_to_the_family_account(
    s: Setup, sms_outbox: list[tuple[str, str]]
) -> None:
    response = s.doctor_client.post(s.url(s.child.pk, "consent-request/"), {}, format="json")
    assert response.status_code == 201
    phone, text = sms_outbox[-1]
    assert phone == s.account.phone and "ليان" in text


def test_sms_does_not_carry_medical_information(
    s: Setup, sms_outbox: list[tuple[str, str]]
) -> None:
    _visit_at(s.facility, s.doctor, s.patient)
    s.doctor_client.post(s.url(s.patient.pk, "consent-request/"), {}, format="json")
    _, text = sms_outbox[-1]
    for word in ("تشخيص", "زيارة", "دواء", "حساسية"):
        assert word not in text


def test_wrong_codes_are_limited(s: Setup) -> None:
    client = s.doctor_client
    client.post(s.url(s.patient.pk, "consent-request/"), {}, format="json")
    good = last_code(s.account.phone)
    wrong = "000000" if good != "000000" else "111111"
    for _ in range(consents.MAX_ATTEMPTS):
        response = client.post(s.url(s.patient.pk, "consent-request/verify/"), {"code": wrong})
        assert response.status_code == 400
    # The request is closed: even the right code no longer works.
    response = client.post(s.url(s.patient.pk, "consent-request/verify/"), {"code": good})
    assert response.status_code == 400 and response.data["code"] == "request_closed"
    assert not Consent.objects.filter(patient=s.patient).exists()


def test_code_expires_after_ten_minutes(s: Setup) -> None:
    client = s.doctor_client
    client.post(s.url(s.patient.pk, "consent-request/"), {}, format="json")
    code = last_code(s.account.phone)
    with later(timedelta(minutes=11)):
        response = client.post(s.url(s.patient.pk, "consent-request/verify/"), {"code": code})
    assert response.status_code == 400 and response.data["code"] == "request_expired"


def test_a_new_request_replaces_the_old_code(s: Setup) -> None:
    client = s.doctor_client
    client.post(s.url(s.patient.pk, "consent-request/"), {}, format="json")
    old = last_code(s.account.phone)
    client.post(s.url(s.patient.pk, "consent-request/"), {}, format="json")
    new = last_code(s.account.phone)
    if old != new:
        response = client.post(s.url(s.patient.pk, "consent-request/verify/"), {"code": old})
        assert response.status_code == 400
    response = client.post(s.url(s.patient.pk, "consent-request/verify/"), {"code": new})
    assert response.status_code == 201


def test_requests_are_rate_limited(s: Setup) -> None:
    client = s.doctor_client
    for _ in range(consents.REQUESTS_PER_PATIENT):
        assert (
            client.post(s.url(s.patient.pk, "consent-request/"), {}, format="json").status_code
            == 201
        )
    response = client.post(s.url(s.patient.pk, "consent-request/"), {}, format="json")
    assert response.status_code == 429


def test_doctor_scope_request_gives_only_that_doctor(s: Setup) -> None:
    colleague = StaffMembership.objects.get(user=add_member(s.facility, "doctor"))
    s.doctor_client.post(
        s.url(s.patient.pk, "consent-request/"), {"scope": "doctor"}, format="json"
    )
    code = last_code(s.account.phone)
    s.doctor_client.post(s.url(s.patient.pk, "consent-request/verify/"), {"code": code})
    assert access.doctor_access(s.doctor, s.patient).full is True
    assert access.doctor_access(colleague, s.patient).full is False


def test_patient_without_phone_gets_no_sms(s: Setup, sms_outbox: list[tuple[str, str]]) -> None:
    walk_in = _patient(full_name="زائر", registered_by_facility=s.facility)
    count = len(sms_outbox)
    response = s.doctor_client.post(s.url(walk_in.pk, "consent-request/"), {}, format="json")
    assert response.status_code == 201 and response.data["sms"] is False
    assert len(sms_outbox) == count
    verify = s.doctor_client.post(s.url(walk_in.pk, "consent-request/verify/"), {"code": "123456"})
    assert verify.status_code == 400


# --- Patient answers in the app --------------------------------------------------------------


def test_patient_accepts_in_the_app(s: Setup) -> None:
    s.doctor_client.post(s.url(s.patient.pk, "consent-request/"), {}, format="json")
    client = s.patient_client
    waiting = client.get("/api/v1/me/consent-requests/").data
    assert len(waiting) == 1
    assert waiting[0]["doctor"]["full_name"] == s.doctor_user.full_name
    response = client.post(
        f"/api/v1/me/consent-requests/{waiting[0]['id']}/accept/", {"method": "app"}
    )
    assert response.status_code == 200 and response.data["status"] == "accepted"
    assert access.doctor_access(s.doctor, s.patient).full is True
    assert Consent.objects.get(patient=s.patient).method == Consent.Method.APP
    assert client.get("/api/v1/me/consent-requests/").data == []


def test_patient_declines_in_the_app(s: Setup) -> None:
    s.doctor_client.post(s.url(s.patient.pk, "consent-request/"), {}, format="json")
    req = ConsentRequest.objects.get(patient=s.patient)
    response = s.patient_client.post(f"/api/v1/me/consent-requests/{req.pk}/decline/")
    assert response.status_code == 200 and response.data["status"] == "declined"
    assert access.doctor_access(s.doctor, s.patient).full is False
    # The code no longer works either.
    code = last_code(s.account.phone)
    verify = s.doctor_client.post(s.url(s.patient.pk, "consent-request/verify/"), {"code": code})
    assert verify.status_code == 400


def test_dependent_requests_show_to_the_family_account(s: Setup) -> None:
    s.doctor_client.post(s.url(s.child.pk, "consent-request/"), {}, format="json")
    waiting = s.patient_client.get(f"/api/v1/me/consent-requests/?patient={s.child.pk}").data
    assert len(waiting) == 1 and waiting[0]["patient"]["id"] == s.child.pk


def test_others_cannot_answer(s: Setup) -> None:
    s.doctor_client.post(s.url(s.patient.pk, "consent-request/"), {}, format="json")
    req = ConsentRequest.objects.get(patient=s.patient)
    stranger = client_for(make_user())
    assert stranger.post(f"/api/v1/me/consent-requests/{req.pk}/accept/").status_code == 404
    assert stranger.get("/api/v1/me/consent-requests/").data == []


# --- Who may ask, and what each level shows --------------------------------------------------


def test_doctor_without_care_relationship_gets_404(s: Setup) -> None:
    stranger = _patient(full_name="غريب")
    client = s.doctor_client
    assert client.get(s.url(stranger.pk, "access/")).status_code == 404
    assert client.post(s.url(stranger.pk, "consent-request/"), {}, format="json").status_code == 404


@pytest.mark.parametrize("role", ["owner", "receptionist", "lab_staff", "pharmacist"])
def test_other_roles_cannot_ask(s: Setup, role: str) -> None:
    user = (
        StaffMembership.objects.get(facility=s.facility, role="owner").user
        if role == "owner"
        else add_member(s.facility, role)
    )
    client = client_for(user)
    assert client.get(s.url(s.patient.pk, "access/")).status_code == 403
    assert (
        client.post(s.url(s.patient.pk, "consent-request/"), {}, format="json").status_code == 403
    )


def test_doctor_from_another_facility_cannot_use_this_facility_path(s: Setup) -> None:
    client = client_for(s.other_doctor.user)
    assert client.get(s.url(s.patient.pk, "access/")).status_code == 403


def test_access_levels(s: Setup) -> None:
    own = _visit_at(s.facility, s.doctor, s.patient)
    elsewhere = _visit_at(s.other_facility, s.other_doctor, s.patient)
    # The facility's own doctor sees visits written there, not elsewhere.
    info = access.doctor_access(s.doctor, s.patient)
    assert info.level == "facility"
    assert list(access.visible_visits(s.doctor, s.patient)) == [own]
    # With consent, everything.
    consents.grant(s.patient, s.facility, by=s.account, method="app")
    assert access.doctor_access(s.doctor, s.patient).level == "full"
    assert set(access.visible_visits(s.doctor, s.patient)) == {own, elsewhere}
    # A doctor with no relationship and no consent sees nothing.
    third = make_facility()
    outsider = StaffMembership.objects.get(user=add_member(third, "doctor"))
    assert access.doctor_access(outsider, s.patient).level == "none"
    assert list(access.visible_visits(outsider, s.patient)) == []


def test_revoked_consent_drops_back_to_facility_level(s: Setup) -> None:
    consent = consents.grant(s.patient, s.facility, by=s.account, method="app")
    assert access.doctor_access(s.doctor, s.patient).level == "full"
    consents.revoke(consent, by=s.account)
    assert access.doctor_access(s.doctor, s.patient).level == "facility"


def test_can_write_only_with_todays_appointment(s: Setup) -> None:
    from apps.booking.models import Appointment

    data = s.doctor_client.get(s.url(s.patient.pk, "access/")).data
    assert data["can_write"] is False
    Appointment.objects.create(
        patient=s.patient,
        facility=s.facility,
        doctor=s.doctor,
        date=timezone.localdate(),
        status=Appointment.Status.CHECKED_IN,
        kind=Appointment.Kind.QUEUE,
        source=Appointment.Source.DESK,
        booked_by=s.account,
    )
    assert s.doctor_client.get(s.url(s.patient.pk, "access/")).data["can_write"] is True
