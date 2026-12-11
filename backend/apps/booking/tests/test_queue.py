import threading
from datetime import date, datetime, time, timedelta
from typing import Any

import pytest
from django.db import connection
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.booking import queue
from apps.booking.models import Appointment, DoctorQueue, FacilityPolicy, QueueEvent
from apps.facilities.models import Facility
from apps.patients.models import Patient
from apps.staff.models import StaffMembership, WorkingHours
from conftest import add_member, client_for, make_facility, make_user

pytestmark = pytest.mark.django_db

TODAY = timezone.localdate()


def at(hour: int, minute: int = 0) -> datetime:
    return timezone.make_aware(datetime.combine(TODAY, time(hour, minute)))


def make_patient(user: User | None = None, **extra: Any) -> Patient:
    return Patient.objects.create(
        user=user,
        full_name=extra.pop("full_name", "مريض"),
        date_of_birth=date(1990, 1, 1),
        sex="female",
        **extra,
    )


def all_day_doctor(facility: Facility) -> StaffMembership:
    member = StaffMembership.objects.get(user=add_member(facility, "doctor"), role="doctor")
    for weekday in range(7):
        WorkingHours.objects.create(
            membership=member, weekday=weekday, start_time=time(0), end_time=time(23, 59)
        )
    return member


@pytest.fixture
def clinic() -> Facility:
    return make_facility()


@pytest.fixture
def doctor(clinic: Facility) -> StaffMembership:
    return all_day_doctor(clinic)


@pytest.fixture
def desk(clinic: Facility) -> APIClient:
    return client_for(add_member(clinic, "receptionist"))


def patient_client(name: str = "مريض") -> tuple[User, APIClient]:
    user = make_user(full_name=name)
    make_patient(user, full_name=name)
    return user, client_for(user)


def join(client: APIClient, doctor: StaffMembership) -> Any:
    return client.post(
        "/api/v1/appointments/", {"kind": "queue", "doctor": doctor.pk}, format="json"
    )


def scheduled(doctor: StaffMembership, slot: time, name: str = "مجدول") -> Appointment:
    end = (datetime.combine(TODAY, slot) + timedelta(minutes=15)).time()
    return Appointment.objects.create(
        patient=make_patient(full_name=name),
        facility=doctor.facility,
        doctor=doctor,
        kind="scheduled",
        date=TODAY,
        slot_start=slot,
        slot_end=end,
        source="web",
    )


def walk_in(doctor: StaffMembership, joined: datetime, name: str = "حضوري") -> Appointment:
    q = queue.get_queue(doctor, TODAY)
    q.last_number += 1
    q.save()
    return Appointment.objects.create(
        patient=make_patient(full_name=name),
        facility=doctor.facility,
        doctor=doctor,
        kind="queue",
        date=TODAY,
        source="desk",
        status="checked_in",
        checked_in_at=joined,
        queue_key=joined,
        queue_number=q.last_number,
    )


def facility_url(doctor: StaffMembership, rest: str) -> str:
    return f"/api/v1/facilities/{doctor.facility_id}/{rest}"


# --- Joining ---------------------------------------------------------------------------------


def test_remote_join_gets_consecutive_numbers_and_position(doctor: StaffMembership) -> None:
    _, first = patient_client("أول")
    _, second = patient_client("ثاني")
    a = join(first, doctor)
    b = join(second, doctor)
    assert a.status_code == 201, a.json()
    assert (a.json()["queue_number"], b.json()["queue_number"]) == (1, 2)
    assert a.json()["status"] == "booked"
    live = second.get(f"/api/v1/appointments/{b.json()['id']}/live/").json()
    assert live["ahead"] == 1
    assert live["queue_number"] == 2
    assert 0 < live["wait_min"] < live["wait_max"]
    assert QueueEvent.objects.filter(action="join").count() == 2


def test_cannot_join_twice(doctor: StaffMembership) -> None:
    _, client = patient_client()
    assert join(client, doctor).status_code == 201
    assert join(client, doctor).json()["code"] == "already_booked"


def test_remote_join_rules(clinic: Facility, doctor: StaffMembership) -> None:
    _, client = patient_client()
    FacilityPolicy.objects.create(facility=clinic, allow_remote_queue=False)
    assert join(client, doctor).json()["code"] == "remote_queue_off"
    FacilityPolicy.objects.filter(facility=clinic).update(allow_remote_queue=True)
    clinic.refresh_from_db()
    q = queue.get_queue(doctor, TODAY)
    q.status = "paused"
    q.save()
    assert join(client, doctor).json()["code"] == "queue_not_open"
    off_duty = StaffMembership.objects.get(user=add_member(clinic, "doctor"), role="doctor")
    assert join(client, off_duty).json()["code"] == "doctor_not_working"


# --- Ordering --------------------------------------------------------------------------------


def test_scheduled_patients_are_placed_by_appointment_time(doctor: StaffMembership) -> None:
    user = make_user()
    early_walk_in = walk_in(doctor, at(8, 20), "حضوري مبكر")
    on_time = scheduled(doctor, time(8, 30), "في الموعد")
    later_walk_in = walk_in(doctor, at(8, 35), "حضوري لاحق")
    late = scheduled(doctor, time(8, 0), "متأخر")
    queue.check_in(on_time, user, at=at(8, 40))  # within 15 minutes of 08:30
    queue.check_in(late, user, at=at(9, 0))  # 60 minutes late: end of the line
    order = [a.pk for a in queue.in_line(queue.get_queue(doctor, TODAY))]
    assert order == [early_walk_in.pk, on_time.pk, later_walk_in.pk, late.pk]
    late.refresh_from_db()
    assert late.queue_number == 4


# --- Desk actions ----------------------------------------------------------------------------


def test_next_finishes_current_and_calls_first(doctor: StaffMembership, desk: APIClient) -> None:
    first = walk_in(doctor, at(8))
    second = walk_in(doctor, at(8, 5))
    q = queue.get_queue(doctor, TODAY)
    body = desk.post(facility_url(doctor, f"queues/{q.pk}/next/"), {}, format="json").json()
    assert body["queue"]["current"] == first.pk
    body = desk.post(
        facility_url(doctor, f"queues/{q.pk}/next/"), {"expected_current": first.pk}, format="json"
    ).json()
    assert body["queue"]["current"] == second.pk
    first.refresh_from_db()
    assert first.status == "done"
    assert first.finished_at is not None
    # A double tap still showing the first patient changes nothing.
    body = desk.post(
        facility_url(doctor, f"queues/{q.pk}/next/"), {"expected_current": first.pk}, format="json"
    ).json()
    assert body["queue"]["current"] == second.pk
    second.refresh_from_db()
    assert second.status == "called"
    # Empty line: current patient finished, nobody called.
    body = desk.post(facility_url(doctor, f"queues/{q.pk}/next/"), {}, format="json").json()
    assert body["queue"]["current"] is None


def test_single_appointment_actions(doctor: StaffMembership, desk: APIClient) -> None:
    appt = scheduled(doctor, time(23, 30))
    url = facility_url(doctor, f"appointments/{appt.pk}/")
    assert desk.post(url + "call/").json()["code"] == "invalid_transition"  # not checked in yet
    checked = desk.post(url + "check-in/").json()
    assert checked["status"] == "checked_in"
    assert checked["queue_number"] == 1
    assert desk.post(url + "call/").json()["status"] == "called"
    assert desk.post(url + "start/").json()["status"] == "in_consultation"
    assert desk.post(url + "done/").json()["status"] == "done"
    assert desk.post(url + "cancel/").json()["code"] == "invalid_transition"
    assert queue.get_queue(doctor, TODAY).current_id is None


def test_no_show_and_desk_cancel(doctor: StaffMembership, desk: APIClient) -> None:
    absent = scheduled(doctor, time(23, 0), "غائب")
    assert (
        desk.post(facility_url(doctor, f"appointments/{absent.pk}/no-show/")).json()["status"]
        == "no_show"
    )
    cancelled = walk_in(doctor, at(8))
    response = desk.post(
        facility_url(doctor, f"appointments/{cancelled.pk}/cancel/"), {"reason": "طلب المريض"}
    )
    assert response.json()["status"] == "cancelled"
    cancelled.refresh_from_db()
    assert cancelled.cancel_reason == "طلب المريض"


def test_queue_open_pause_close(doctor: StaffMembership, desk: APIClient) -> None:
    q = queue.get_queue(doctor, TODAY)
    for verb, value in (("pause", "paused"), ("close", "closed"), ("open", "open")):
        assert desk.post(facility_url(doctor, f"queues/{q.pk}/{verb}/")).json()["status"] == value
    assert QueueEvent.objects.filter(queue=q).count() == 3


def test_actions_are_scoped_to_the_facility(doctor: StaffMembership) -> None:
    appt = walk_in(doctor, at(8))
    other = make_facility()
    other_desk = client_for(add_member(other, "receptionist"))
    response = other_desk.post(f"/api/v1/facilities/{other.pk}/appointments/{appt.pk}/call/")
    assert response.status_code == 404
    q = queue.get_queue(doctor, TODAY)
    response = other_desk.post(f"/api/v1/facilities/{other.pk}/queues/{q.pk}/next/")
    assert response.status_code == 404


# --- Waiting time ----------------------------------------------------------------------------


def test_wait_estimate_uses_recent_consultations(doctor: StaffMembership) -> None:
    for i in range(6):
        Appointment.objects.create(
            patient=make_patient(),
            facility=doctor.facility,
            doctor=doctor,
            kind="queue",
            date=TODAY - timedelta(days=1),
            source="desk",
            status="done",
            started_at=at(8) - timedelta(days=1, minutes=-20 * i),
            finished_at=at(8) - timedelta(days=1, minutes=-20 * i - 10),
        )
    assert queue.average_consult_seconds(doctor, 15) == 600
    walk_in(doctor, at(8))
    walk_in(doctor, at(8, 1))
    mine = walk_in(doctor, at(8, 2))
    pos = queue.position(mine)
    assert pos.ahead == 2
    # Two people ahead at about 10 minutes each: 15 to 25 minutes.
    assert (pos.wait_min, pos.wait_max) == (15, 25)


def test_wait_falls_back_to_service_duration(doctor: StaffMembership) -> None:
    mine = walk_in(doctor, at(8))
    pos = queue.position(mine)
    assert (pos.ahead, pos.wait_min, pos.wait_max) == (0, 0, 0)


def test_live_is_only_for_the_patient(doctor: StaffMembership) -> None:
    _, client = patient_client()
    appointment_id = join(client, doctor).json()["id"]
    stranger = client_for(make_user())
    assert stranger.get(f"/api/v1/appointments/{appointment_id}/live/").status_code == 404


# --- Desk booking on behalf ------------------------------------------------------------------


def desk_book(desk: APIClient, doctor: StaffMembership, **body: Any) -> Any:
    payload = {"kind": "queue", "doctor": doctor.pk, "source": "phone", **body}
    return desk.post(facility_url(doctor, "appointments/"), payload, format="json")


def test_desk_booking_attaches_to_existing_account_by_phone_and_name(
    doctor: StaffMembership, desk: APIClient
) -> None:
    father = make_user(full_name="أحمد سعيد")
    make_patient(father, full_name="أحمد سعيد", phone=father.phone)
    child = make_patient(None, manager=father, full_name="ليلى أحمد")
    response = desk_book(desk, doctor, phone=father.phone, full_name="ليلى احمد")
    assert response.status_code == 201, response.json()
    body = response.json()
    assert body["patient"]["id"] == child.pk
    assert body["status"] == "booked"  # a phone caller is in line but not here yet
    assert body["source"] == "phone"
    # It shows in the family account.
    mine = client_for(father).get("/api/v1/me/appointments/").json()["results"]
    assert [a["id"] for a in mine] == [body["id"]]


def test_desk_booking_creates_facility_patient_when_no_match(
    doctor: StaffMembership, desk: APIClient
) -> None:
    owner_of_phone = make_user(full_name="صاحب الرقم")
    make_patient(owner_of_phone, full_name="صاحب الرقم")
    response = desk_book(desk, doctor, phone=owner_of_phone.phone, full_name="جارة")
    assert response.json()["code"] == "patient_details_required"
    response = desk_book(
        desk,
        doctor,
        phone=owner_of_phone.phone,
        full_name="جارة",
        date_of_birth="1980-05-05",
        sex="female",
    )
    assert response.status_code == 201
    created = Patient.objects.get(pk=response.json()["patient"]["id"])
    assert created.registered_by_facility_id == doctor.facility_id
    assert created.user_id is None
    assert created.manager_id is None
    # Second visit by the same phone and name reuses the record.
    Appointment.objects.filter(patient=created).update(status="done")
    again = desk_book(desk, doctor, phone=owner_of_phone.phone, full_name="جارة")
    assert again.json()["patient"]["id"] == created.pk


def test_desk_cannot_book_unknown_patient_id_or_other_doctor(
    doctor: StaffMembership, desk: APIClient
) -> None:
    stranger = make_patient(full_name="من منشأة أخرى", registered_by_facility=make_facility())
    assert desk_book(desk, doctor, patient=stranger.pk).json()["code"] == "patient_not_found"
    elsewhere = all_day_doctor(make_facility())
    response = desk.post(
        facility_url(doctor, "appointments/"),
        {"kind": "queue", "doctor": elsewhere.pk, "source": "desk", "full_name": "س"},
        format="json",
    )
    assert response.json().get("code") == "doctor_unavailable", response.json()


def test_desk_scheduled_booking_skips_online_pause(
    doctor: StaffMembership, desk: APIClient
) -> None:
    patient = make_patient(full_name="كثير الغياب", registered_by_facility=doctor.facility)
    for days_ago in (3, 2, 1):
        Appointment.objects.create(
            patient=patient,
            facility=doctor.facility,
            doctor=doctor,
            kind="queue",
            date=TODAY - timedelta(days=days_ago),
            status="no_show",
            source="desk",
        )
    tomorrow = (TODAY + timedelta(days=1)).isoformat()
    response = desk_book(
        desk, doctor, kind="scheduled", date=tomorrow, slot_start="10:00", patient=patient.pk
    )
    assert response.status_code == 201, response.json()


# --- Reading queues --------------------------------------------------------------------------


def test_front_desk_sees_all_queues_and_reads_are_audited(
    doctor: StaffMembership, desk: APIClient
) -> None:
    from apps.audit.models import AuditLog

    walk_in(doctor, at(8))
    data = desk.get(facility_url(doctor, "queues/")).json()
    assert len(data["queues"]) == 1
    assert data["queues"][0]["entries"][0]["patient"]["full_name"] == "حضوري"
    assert AuditLog.objects.filter(action="read", metadata__resource="queues").exists()


def test_doctor_sees_only_own_queue(clinic: Facility, doctor: StaffMembership) -> None:
    colleague = all_day_doctor(clinic)
    me = client_for(doctor.user)
    assert me.get(facility_url(doctor, f"doctors/{doctor.pk}/queue/")).status_code == 200
    assert me.get(facility_url(doctor, f"doctors/{colleague.pk}/queue/")).status_code == 403
    assert me.get(facility_url(doctor, "queues/")).status_code == 403


# --- Concurrency -----------------------------------------------------------------------------


@pytest.mark.django_db(transaction=True, serialized_rollback=True)
@pytest.mark.usefixtures("concurrent_db")
def test_parallel_joins_get_unique_numbers() -> None:
    doctor = all_day_doctor(make_facility())
    clients = [patient_client(f"مريض {i}")[1] for i in range(8)]
    codes: list[int] = []
    barrier = threading.Barrier(len(clients))

    def attempt(client: APIClient) -> None:
        try:
            barrier.wait()
            codes.append(join(client, doctor).status_code)
        finally:
            connection.close()

    threads = [threading.Thread(target=attempt, args=(c,)) for c in clients]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert codes == [201] * 8
    numbers = sorted(
        n
        for n in Appointment.objects.filter(doctor=doctor).values_list("queue_number", flat=True)
        if n is not None
    )
    assert numbers == list(range(1, 9))
    assert DoctorQueue.objects.get(doctor=doctor).last_number == 8


@pytest.mark.django_db(transaction=True, serialized_rollback=True)
@pytest.mark.usefixtures("concurrent_db")
def test_double_tap_next_calls_one_patient() -> None:
    clinic = make_facility()
    doctor = all_day_doctor(clinic)
    receptionist = add_member(clinic, "receptionist")
    first = walk_in(doctor, at(8))
    walk_in(doctor, at(8, 5))
    q = queue.get_queue(doctor, TODAY)
    barrier = threading.Barrier(2)

    def tap() -> None:
        try:
            barrier.wait()
            client_for(receptionist).post(
                facility_url(doctor, f"queues/{q.pk}/next/"),
                {"expected_current": None},
                format="json",
            )
        finally:
            connection.close()

    threads = [threading.Thread(target=tap) for _ in range(2)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    # Both taps say "the screen showed nobody with the doctor": only the first one acts.
    statuses = dict(Appointment.objects.filter(doctor=doctor).values_list("pk", "status"))
    assert statuses[first.pk] == "called"
    assert sorted(statuses.values()) == ["called", "checked_in"]


@pytest.mark.parametrize(
    ("who", "allowed"),
    [
        ("owner", True),
        ("receptionist", True),
        ("doctor", False),
        ("patient", False),
        ("anon", False),
    ],
)
def test_only_front_desk_runs_the_queue(doctor: StaffMembership, who: str, allowed: bool) -> None:
    clinic = doctor.facility
    users = {
        "owner": StaffMembership.objects.get(facility=clinic, role="owner").user,
        "receptionist": add_member(clinic, "receptionist"),
        "doctor": doctor.user,
        "patient": make_user(),
    }
    client = client_for(users.get(who))
    appt = walk_in(doctor, at(8))
    q = queue.get_queue(doctor, TODAY)
    responses = [
        client.post(facility_url(doctor, f"queues/{q.pk}/next/"), {}, format="json"),
        client.post(facility_url(doctor, f"queues/{q.pk}/pause/")),
        client.post(facility_url(doctor, f"appointments/{appt.pk}/no-show/")),
    ]
    for response in responses:
        assert (response.status_code not in (401, 403, 404)) is allowed, response.status_code


def test_owner_dashboard_counts_the_day(doctor: StaffMembership, desk: APIClient) -> None:
    first = walk_in(doctor, at(8))
    walk_in(doctor, at(8, 5))
    absent = scheduled(doctor, time(23, 0))
    q = queue.get_queue(doctor, TODAY)
    user = make_user()
    queue.next_patient(q, user, at=at(8, 20))
    queue.done(first, user, at=at(8, 30))
    queue.no_show(absent, user)
    owner = StaffMembership.objects.get(facility=doctor.facility, role="owner").user
    data = client_for(owner).get(facility_url(doctor, "dashboard/")).json()
    assert data["total"] == 3
    assert data["by_status"]["done"] == 1
    assert data["by_status"]["no_show"] == 1
    assert data["waiting_now"] == 1
    assert data["avg_wait_minutes"] == 20
    assert data["by_source"]["desk"] == 2
    assert data["doctors"][0]["total"] == 3
    assert desk.get(facility_url(doctor, "dashboard/")).status_code == 403
