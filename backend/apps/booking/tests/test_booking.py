import threading
from datetime import date, datetime, time, timedelta
from typing import Any

import pytest
from django.db import connection
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.booking import services, slots
from apps.booking.models import Appointment, FacilityPolicy
from apps.facilities.models import Facility, Service
from apps.patients.models import Patient
from apps.staff.models import StaffMembership, WorkingHours
from conftest import add_member, client_for, make_facility, make_user

pytestmark = pytest.mark.django_db

TOMORROW = timezone.localdate() + timedelta(days=1)


def make_patient(user: User | None = None, **extra: Any) -> Patient:
    return Patient.objects.create(
        user=user,
        full_name=extra.pop("full_name", "مريض تجريبي"),
        date_of_birth=date(1990, 1, 1),
        sex="male",
        **extra,
    )


def doctor_in(
    facility: Facility, hours: tuple[time, time] = (time(8), time(12))
) -> StaffMembership:
    user = add_member(facility, "doctor")
    member = StaffMembership.objects.get(user=user, facility=facility, role="doctor")
    for weekday in range(7):
        WorkingHours.objects.create(
            membership=member, weekday=weekday, start_time=hours[0], end_time=hours[1]
        )
    return member


@pytest.fixture
def clinic() -> Facility:
    return make_facility()


@pytest.fixture
def doctor(clinic: Facility) -> StaffMembership:
    return doctor_in(clinic)


@pytest.fixture
def patient_user() -> User:
    user = make_user(full_name="سعاد علي")
    make_patient(user, full_name="سعاد علي")
    return user


def book(client: APIClient, doctor: StaffMembership, start: str = "08:00", **extra: Any) -> Any:
    body = {"doctor": doctor.pk, "date": TOMORROW.isoformat(), "slot_start": start, **extra}
    return client.post("/api/v1/appointments/", body, format="json")


# --- Slots -----------------------------------------------------------------------------------


def test_slots_follow_hours_and_service_duration(clinic: Facility, doctor: StaffMembership) -> None:
    service = Service.objects.create(
        facility=clinic, name="كشف", price_yer=3000, duration_minutes=30
    )
    response = APIClient().get(
        f"/api/v1/public/doctors/{doctor.pk}/slots/",
        {"date": TOMORROW.isoformat(), "service": str(service.pk)},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["minutes"] == 30
    assert [s["start"] for s in data["slots"]] == [
        "08:00", "08:30", "09:00", "09:30", "10:00", "10:30", "11:00", "11:30"
    ]  # fmt: skip
    assert all(s["available"] for s in data["slots"])


def test_slots_default_to_15_minutes_and_mark_taken(
    doctor: StaffMembership, patient_user: User
) -> None:
    assert book(client_for(patient_user), doctor, "08:15").status_code == 201
    data = (
        APIClient()
        .get(f"/api/v1/public/doctors/{doctor.pk}/slots/", {"date": TOMORROW.isoformat()})
        .json()
    )
    assert len(data["slots"]) == 16
    taken = [s["start"] for s in data["slots"] if not s["available"]]
    assert taken == ["08:15"]


def test_slots_today_skip_times_already_passed(
    doctor: StaffMembership, monkeypatch: pytest.MonkeyPatch
) -> None:
    today = timezone.localdate()
    fake_now = timezone.make_aware(datetime.combine(today, time(10, 5)))
    monkeypatch.setattr("apps.booking.slots.timezone.localtime", lambda *a: fake_now)
    starts = [s.start for s in slots.generate(doctor, today, 30)]
    assert starts == [time(10, 30), time(11, 0), time(11, 30)]


def test_slots_respect_split_shifts(clinic: Facility) -> None:
    member = StaffMembership.objects.get(user=add_member(clinic, "doctor"), role="doctor")
    weekday = (TOMORROW.weekday() + 2) % 7
    WorkingHours.objects.create(
        membership=member, weekday=weekday, start_time=time(8), end_time=time(9)
    )
    WorkingHours.objects.create(
        membership=member, weekday=weekday, start_time=time(16), end_time=time(17)
    )
    starts = [s.start.hour for s in slots.generate(member, TOMORROW, 60)]
    assert starts == [8, 16]


def test_slots_refused_for_pending_facility_and_outside_window(doctor: StaffMembership) -> None:
    far = timezone.localdate() + timedelta(days=15)
    response = APIClient().get(
        f"/api/v1/public/doctors/{doctor.pk}/slots/", {"date": far.isoformat()}
    )
    assert response.status_code == 400
    assert response.json()["code"] == "outside_window"
    pending_doctor = doctor_in(make_facility(status="pending"))
    response = APIClient().get(
        f"/api/v1/public/doctors/{pending_doctor.pk}/slots/", {"date": TOMORROW.isoformat()}
    )
    assert response.json()["code"] == "doctor_unavailable"


# --- Booking ---------------------------------------------------------------------------------


def test_patient_books_a_slot_and_it_is_audited(
    doctor: StaffMembership, patient_user: User
) -> None:
    response = book(client_for(patient_user), doctor, "09:00")
    assert response.status_code == 201, response.json()
    body = response.json()
    assert body["status"] == "booked"
    assert body["kind"] == "scheduled"
    assert body["slot_start"] == "09:00"
    assert body["slot_end"] == "09:15"
    assert body["patient"]["full_name"] == "سعاد علي"
    assert body["can_cancel"] is True
    from apps.audit.models import AuditLog

    assert AuditLog.objects.filter(
        action="create", target_type="booking.appointment", target_id=str(body["id"])
    ).exists()


def test_same_slot_cannot_be_booked_twice(doctor: StaffMembership, patient_user: User) -> None:
    assert book(client_for(patient_user), doctor, "09:00").status_code == 201
    other = make_user()
    make_patient(other)
    response = book(client_for(other), doctor, "09:00")
    assert response.status_code == 400
    assert response.json()["code"] == "slot_taken"


def test_overlapping_slot_of_longer_service_is_refused(
    clinic: Facility, doctor: StaffMembership, patient_user: User
) -> None:
    assert book(client_for(patient_user), doctor, "09:15").status_code == 201
    long = Service.objects.create(
        facility=clinic, name="عملية صغرى", price_yer=1, duration_minutes=30
    )
    other = make_user()
    make_patient(other)
    response = book(client_for(other), doctor, "09:00", service=long.pk)
    assert response.json()["code"] == "slot_taken"


def test_one_active_booking_per_doctor_per_day(doctor: StaffMembership, patient_user: User) -> None:
    client = client_for(patient_user)
    assert book(client, doctor, "09:00").status_code == 201
    assert book(client, doctor, "10:00").json()["code"] == "already_booked"


@pytest.mark.parametrize(
    ("start", "code"),
    [
        ("07:45", "slot_outside_hours"),
        ("08:07", "slot_outside_hours"),
        ("11:50", "slot_outside_hours"),
    ],
)
def test_slot_must_match_working_hours(
    doctor: StaffMembership, patient_user: User, start: str, code: str
) -> None:
    response = book(client_for(patient_user), doctor, start)
    assert response.status_code == 400
    assert response.json()["code"] == code


def test_date_in_past_and_beyond_window(doctor: StaffMembership, patient_user: User) -> None:
    client = client_for(patient_user)
    yesterday = (timezone.localdate() - timedelta(days=1)).isoformat()
    response = client.post(
        "/api/v1/appointments/",
        {"doctor": doctor.pk, "date": yesterday, "slot_start": "08:00"},
        format="json",
    )
    assert response.json()["code"] == "date_in_past"
    FacilityPolicy.objects.create(facility=doctor.facility, booking_window_days=20)
    later = (timezone.localdate() + timedelta(days=20)).isoformat()
    response = client.post(
        "/api/v1/appointments/",
        {"doctor": doctor.pk, "date": later, "slot_start": "08:00"},
        format="json",
    )
    assert response.status_code == 201


def test_service_must_belong_to_the_doctors_facility(
    doctor: StaffMembership, patient_user: User
) -> None:
    elsewhere = Service.objects.create(facility=make_facility(), name="كشف", price_yer=1)
    response = book(client_for(patient_user), doctor, service=elsewhere.pk)
    assert response.json()["code"] == "service_unavailable"


def test_profile_required_before_booking(doctor: StaffMembership) -> None:
    response = book(client_for(make_user()), doctor)
    assert response.json()["code"] == "patient_profile_required"


def test_book_for_dependent_but_not_someone_elses(
    doctor: StaffMembership, patient_user: User
) -> None:
    child = make_patient(None, manager=patient_user, full_name="طفل", relationship="ابن")
    stranger_child = make_patient(None, manager=make_user(), full_name="غريب")
    client = client_for(patient_user)
    response = book(client, doctor, patient=child.pk)
    assert response.status_code == 201
    assert response.json()["patient"]["id"] == child.pk
    response = book(client, doctor, "10:00", patient=stranger_child.pk)
    assert response.json()["code"] == "patient_not_found"
    assert not Appointment.objects.filter(patient=stranger_child).exists()


def test_anonymous_cannot_book(doctor: StaffMembership) -> None:
    assert book(APIClient(), doctor).status_code == 401


# --- No-show pause ---------------------------------------------------------------------------


def _no_show(patient: Patient, doctor: StaffMembership, days_ago: int) -> None:
    Appointment.objects.create(
        patient=patient,
        facility=doctor.facility,
        doctor=doctor,
        kind="queue",
        date=timezone.localdate() - timedelta(days=days_ago),
        status="no_show",
        source="web",
    )


def test_three_no_shows_pause_online_booking_at_that_facility(
    doctor: StaffMembership, patient_user: User
) -> None:
    patient = patient_user.patient_profile
    for days_ago in (60, 30, 5):
        _no_show(patient, doctor, days_ago)
    response = book(client_for(patient_user), doctor)
    assert response.json()["code"] == "online_booking_paused"
    # Another facility is not affected.
    other = doctor_in(make_facility())
    assert book(client_for(patient_user), other).status_code == 201
    # The desk can still book (services layer with online=False).
    appointment = services.book_slot(
        patient=patient,
        doctor=doctor,
        service=None,
        day=TOMORROW,
        start=time(8),
        source="desk",
        booked_by=patient_user,
        online=False,
    )
    assert appointment.pk


@pytest.mark.parametrize(
    ("days_ago", "paused"),
    [
        ((60, 30), False),  # only two
        ((200, 100, 5), False),  # three, but not within 90 days of each other
        ((120, 100, 95), False),  # the 30-day pause after the third has ended
        ((80, 50, 25), True),  # third was 25 days ago: still paused
    ],
)
def test_no_show_rule_edges(
    doctor: StaffMembership, patient_user: User, days_ago: tuple[int, ...], paused: bool
) -> None:
    for d in days_ago:
        _no_show(patient_user.patient_profile, doctor, d)
    blocked = services.online_block_until(patient_user.patient_profile, doctor.facility)
    assert (blocked is not None) is paused


def test_pause_lasts_block_days_from_last_no_show(
    doctor: StaffMembership, patient_user: User
) -> None:
    for d in (40, 20, 10):
        _no_show(patient_user.patient_profile, doctor, d)
    until = services.online_block_until(patient_user.patient_profile, doctor.facility)
    assert until == timezone.localdate() + timedelta(days=20)


# --- Cancel and my appointments --------------------------------------------------------------


def test_cancel_own_booking(doctor: StaffMembership, patient_user: User) -> None:
    client = client_for(patient_user)
    appointment_id = book(client, doctor).json()["id"]
    response = client.post(f"/api/v1/appointments/{appointment_id}/cancel/", {"reason": "سفر"})
    assert response.status_code == 200
    assert response.json()["status"] == "cancelled"
    # The slot is free again.
    other = make_user()
    make_patient(other)
    assert book(client_for(other), doctor).status_code == 201
    # Cancelling twice fails.
    response = client.post(f"/api/v1/appointments/{appointment_id}/cancel/")
    assert response.json()["code"] == "not_cancellable"


def test_cancel_after_cutoff_is_refused(doctor: StaffMembership, patient_user: User) -> None:
    FacilityPolicy.objects.create(facility=doctor.facility, cancel_cutoff_minutes=48 * 60)
    client = client_for(patient_user)
    body = book(client, doctor).json()
    assert body["can_cancel"] is False
    response = client.post(f"/api/v1/appointments/{body['id']}/cancel/")
    assert response.json()["code"] == "cancel_cutoff_passed"


def test_others_cannot_see_or_cancel(doctor: StaffMembership, patient_user: User) -> None:
    appointment_id = book(client_for(patient_user), doctor).json()["id"]
    stranger = client_for(make_user())
    assert stranger.get(f"/api/v1/appointments/{appointment_id}/").status_code == 404
    assert stranger.post(f"/api/v1/appointments/{appointment_id}/cancel/").status_code == 404
    assert Appointment.objects.get(pk=appointment_id).status == "booked"


def test_my_appointments_include_dependents(doctor: StaffMembership, patient_user: User) -> None:
    child = make_patient(None, manager=patient_user, full_name="طفل")
    client = client_for(patient_user)
    mine = book(client, doctor, "08:00").json()["id"]
    childs = book(client, doctor, "08:30", patient=child.pk).json()["id"]
    book(client_for(make_user()), doctor, "09:00")  # no profile: refused, not listed
    upcoming = client.get("/api/v1/me/appointments/").json()
    assert {a["id"] for a in upcoming["results"]} == {mine, childs}
    client.post(f"/api/v1/appointments/{childs}/cancel/")
    upcoming = client.get("/api/v1/me/appointments/").json()
    past = client.get("/api/v1/me/appointments/", {"when": "past"}).json()
    assert [a["id"] for a in upcoming["results"]] == [mine]
    assert [a["id"] for a in past["results"]] == [childs]


# --- Policy ----------------------------------------------------------------------------------


def test_policy_defaults_and_owner_update(clinic: Facility) -> None:
    owner = StaffMembership.objects.get(facility=clinic, role="owner").user
    receptionist = add_member(clinic, "receptionist")
    url = f"/api/v1/facilities/{clinic.pk}/policy/"
    data = client_for(receptionist).get(url).json()
    assert data["booking_window_days"] == 14
    assert data["cancel_cutoff_minutes"] == 120
    assert data["max_no_shows"] == 3
    assert client_for(receptionist).put(url, data, format="json").status_code == 403
    data["booking_window_days"] = 30
    data["allow_remote_queue"] = False
    response = client_for(owner).put(url, data, format="json")
    assert response.status_code == 200
    policy = FacilityPolicy.objects.get(facility=clinic)
    assert policy.booking_window_days == 30
    assert policy.allow_remote_queue is False
    data["booking_window_days"] = 0
    assert client_for(owner).put(url, data, format="json").status_code == 400


# --- Concurrency -----------------------------------------------------------------------------


@pytest.mark.django_db(transaction=True, serialized_rollback=True)
@pytest.mark.usefixtures("concurrent_db")
def test_concurrent_bookings_of_one_slot_only_one_wins() -> None:
    clinic = make_facility()
    doctor = doctor_in(clinic)
    users = []
    for _ in range(6):
        user = make_user()
        make_patient(user)
        users.append(user)
    results: list[int] = []
    barrier = threading.Barrier(len(users))

    def attempt(user: User) -> None:
        try:
            barrier.wait()
            results.append(book(client_for(user), doctor, "10:00").status_code)
        finally:
            connection.close()

    threads = [threading.Thread(target=attempt, args=(u,)) for u in users]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert sorted(results) == [201, 400, 400, 400, 400, 400]
    assert Appointment.objects.filter(doctor=doctor, status="booked").count() == 1


def test_audit_table_still_refuses_truncate_after_concurrent_tests() -> None:
    from django.db import DatabaseError, transaction

    with pytest.raises(DatabaseError), transaction.atomic(), connection.cursor() as cursor:
        cursor.execute("TRUNCATE audit_auditlog CASCADE")
