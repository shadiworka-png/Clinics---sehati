import uuid
from datetime import date, datetime, time, timedelta
from typing import Any

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from apps.booking import queue
from apps.booking.models import Appointment, QueueEvent
from apps.facilities.models import Facility
from apps.patients.models import Patient
from apps.staff.models import StaffMembership, WorkingHours
from conftest import add_member, client_for, make_facility, make_user

pytestmark = pytest.mark.django_db
TODAY = timezone.localdate()


def at(hour: int, minute: int = 0) -> str:
    return timezone.make_aware(datetime.combine(TODAY, time(hour, minute))).isoformat()


@pytest.fixture
def clinic() -> Facility:
    return make_facility()


@pytest.fixture
def doctor(clinic: Facility) -> StaffMembership:
    member = StaffMembership.objects.get(user=add_member(clinic, "doctor"), role="doctor")
    for weekday in range(7):
        WorkingHours.objects.create(
            membership=member, weekday=weekday, start_time=time(0), end_time=time(23, 59)
        )
    return member


@pytest.fixture
def desk(clinic: Facility) -> APIClient:
    return client_for(add_member(clinic, "receptionist"))


def op(action: str, **fields: Any) -> dict[str, Any]:
    return {"op_id": str(uuid.uuid4()), "action": action, **fields}


def walk_in(doctor: StaffMembership, temp: str, name: str, when: str) -> dict[str, Any]:
    return op(
        "walk_in",
        temp_id=temp,
        doctor=doctor.pk,
        at=when,
        patient={"full_name": name, "date_of_birth": "1990-01-01", "sex": "male"},
    )


def send(desk: APIClient, clinic: Facility, ops: list[dict[str, Any]]) -> list[dict[str, Any]]:
    response = desk.post(
        f"/api/v1/facilities/{clinic.pk}/sync/",
        {"device_id": "desk-tablet-1", "ops": ops},
        format="json",
    )
    assert response.status_code == 200, response.json()
    return list(response.json()["results"])


def test_offline_day_is_applied_in_order(
    clinic: Facility, doctor: StaffMembership, desk: APIClient
) -> None:
    ops = [
        walk_in(doctor, "tmp-1", "أول", at(0, 1)),
        walk_in(doctor, "tmp-2", "ثاني", at(0, 2)),
        op("call", appointment="tmp-1", at=at(0, 3)),
        op("done", appointment="tmp-1", at=at(0, 10)),
        op("call", appointment="tmp-2", at=at(0, 11)),
    ]
    results = send(desk, clinic, ops)
    assert [r["status"] for r in results] == ["applied"] * 5
    first, second = results[0], results[1]
    assert (first["temp_id"], first["queue_number"]) == ("tmp-1", 1)
    assert (second["temp_id"], second["queue_number"]) == ("tmp-2", 2)
    a = Appointment.objects.get(pk=first["appointment"])
    b = Appointment.objects.get(pk=second["appointment"])
    assert (a.status, b.status) == ("done", "called")
    assert a.finished_at is not None
    assert a.finished_at == datetime.fromisoformat(at(0, 10))  # device time kept
    assert queue.get_queue(doctor, TODAY).current_id == b.pk
    assert QueueEvent.objects.filter(device_id="desk-tablet-1").count() == 5


def test_resending_a_batch_changes_nothing(
    clinic: Facility, doctor: StaffMembership, desk: APIClient
) -> None:
    ops = [walk_in(doctor, "tmp-1", "أول", at(0, 1)), op("call", appointment="tmp-1")]
    first = send(desk, clinic, ops)
    again = send(desk, clinic, ops)
    assert [r["status"] for r in again] == ["duplicate", "duplicate"]
    assert again[0]["appointment"] == first[0]["appointment"]
    assert again[0]["queue_number"] == 1
    assert Appointment.objects.count() == 1
    assert queue.get_queue(doctor, TODAY).last_number == 1


def test_temp_id_resolves_in_a_later_batch(
    clinic: Facility, doctor: StaffMembership, desk: APIClient
) -> None:
    created = send(desk, clinic, [walk_in(doctor, "tmp-9", "لاحق", at(0, 1))])[0]
    result = send(desk, clinic, [op("call", appointment="tmp-9")])[0]
    assert result["status"] == "applied"
    assert result["appointment"] == created["appointment"]


def test_desk_wins_over_online_cancellation(
    clinic: Facility, doctor: StaffMembership, desk: APIClient
) -> None:
    user = make_user()
    patient = Patient.objects.create(
        user=user, full_name="ألغت", date_of_birth=date(1990, 1, 1), sex="female"
    )
    tomorrow_slot = Appointment.objects.create(
        patient=patient,
        facility=clinic,
        doctor=doctor,
        kind="scheduled",
        date=TODAY,
        slot_start=time(0, 0),
        slot_end=time(0, 15),
        source="app",
    )
    # The patient cancels online while the desk is offline...
    tomorrow_slot.status = "cancelled"
    tomorrow_slot.cancelled_by = user
    tomorrow_slot.cancelled_at = timezone.now()
    tomorrow_slot.save()
    # ...but the desk had already checked them in and called them.
    results = send(
        desk,
        clinic,
        [
            op("check_in", appointment=str(tomorrow_slot.pk), at=at(0, 5)),
            op("call", appointment=str(tomorrow_slot.pk), at=at(0, 6)),
        ],
    )
    assert results[0]["status"] == "applied"
    assert results[0]["conflict"] == "desk_wins_over_online_cancel"
    tomorrow_slot.refresh_from_db()
    assert tomorrow_slot.status == "called"
    assert tomorrow_slot.cancelled_at is None


def test_facility_cancellation_is_not_overridden(
    clinic: Facility, doctor: StaffMembership, desk: APIClient
) -> None:
    created = send(desk, clinic, [walk_in(doctor, "tmp-1", "أول", at(0, 1))])[0]
    appointment = Appointment.objects.get(pk=created["appointment"])
    queue.desk_cancel(appointment, StaffMembership.objects.get(role="owner").user)
    result = send(desk, clinic, [op("call", appointment=str(appointment.pk))])[0]
    assert result["status"] == "rejected"
    assert result["code"] == "invalid_transition"


def test_bad_ops_are_rejected_without_stopping_the_batch(
    clinic: Facility, doctor: StaffMembership, desk: APIClient
) -> None:
    elsewhere = make_facility()
    other_doctor = StaffMembership.objects.get(user=add_member(elsewhere, "doctor"), role="doctor")
    foreign = Appointment.objects.create(
        patient=Patient.objects.create(
            full_name="غريب", date_of_birth=date(1990, 1, 1), sex="male"
        ),
        facility=elsewhere,
        doctor=other_doctor,
        kind="queue",
        date=TODAY,
        source="desk",
    )
    results = send(
        desk,
        clinic,
        [
            op("call", appointment=str(foreign.pk)),
            op("call", appointment="tmp-unknown"),
            walk_in(other_doctor, "tmp-x", "خطأ", at(0, 1)),
            walk_in(doctor, "tmp-1", "صحيح", at(0, 2)),
        ],
    )
    assert [(r["status"], r.get("code")) for r in results] == [
        ("rejected", "not_found"),
        ("rejected", "unknown_temp_id"),
        ("rejected", "doctor_unavailable"),
        ("applied", None),
    ]
    foreign.refresh_from_db()
    assert foreign.status == "booked"


def test_future_device_times_are_clamped(
    clinic: Facility, doctor: StaffMembership, desk: APIClient
) -> None:
    future = (timezone.now() + timedelta(days=3)).isoformat()
    created = send(desk, clinic, [walk_in(doctor, "tmp-1", "مستقبل", future)])[0]
    appointment = Appointment.objects.get(pk=created["appointment"])
    assert appointment.date == TODAY
    assert appointment.checked_in_at is not None
    assert appointment.checked_in_at <= timezone.now()


def test_repeating_an_action_already_done_is_harmless(
    clinic: Facility, doctor: StaffMembership, desk: APIClient
) -> None:
    created = send(desk, clinic, [walk_in(doctor, "tmp-1", "أول", at(0, 1))])[0]
    pk = str(created["appointment"])
    send(desk, clinic, [op("call", appointment=pk)])
    result = send(desk, clinic, [op("call", appointment=pk)])[0]
    assert result["status"] == "already"


def test_sync_is_front_desk_only(clinic: Facility, doctor: StaffMembership) -> None:
    body = {"device_id": "x", "ops": [walk_in(doctor, "tmp-1", "أ", at(0, 1))]}
    url = f"/api/v1/facilities/{clinic.pk}/sync/"
    assert client_for(doctor.user).post(url, body, format="json").status_code == 403
    assert client_for(make_user()).post(url, body, format="json").status_code == 403
    assert Appointment.objects.count() == 0


def test_batch_validation(clinic: Facility, desk: APIClient) -> None:
    url = f"/api/v1/facilities/{clinic.pk}/sync/"
    bad = {"device_id": "x", "ops": [op("walk_in"), op("call")]}
    response = desk.post(url, bad, format="json")
    assert response.status_code == 400
    too_many = {"device_id": "x", "ops": [op("call", appointment="1")] * 501}
    assert desk.post(url, too_many, format="json").status_code == 400
