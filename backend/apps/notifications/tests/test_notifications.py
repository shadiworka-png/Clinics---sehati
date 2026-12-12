from datetime import date, datetime, time, timedelta
from typing import Any

import pytest
from django.utils import timezone

from apps.accounts.models import User
from apps.accounts.sms import MemorySMSProvider
from apps.booking import queue
from apps.booking.models import Appointment, DoctorQueue
from apps.notifications import tasks
from apps.notifications.models import DeviceToken, Notification, token_digest
from apps.notifications.push import MemoryPushProvider
from apps.patients.models import Patient
from apps.staff.models import StaffMembership, WorkingHours
from conftest import add_member, client_for, make_facility, make_user

pytestmark = pytest.mark.django_db
TODAY = timezone.localdate()


@pytest.fixture
def world() -> dict[str, Any]:
    clinic = make_facility()
    doctor = StaffMembership.objects.get(user=add_member(clinic, "doctor"), role="doctor")
    for weekday in range(7):
        WorkingHours.objects.create(
            membership=doctor, weekday=weekday, start_time=time(0), end_time=time(23, 59)
        )
    return {"clinic": clinic, "doctor": doctor, "desk": add_member(clinic, "receptionist")}


GOOD_TOKEN = "good-token"  # fake push token


def app_user(name: str = "مستخدم", *, token: str | None = GOOD_TOKEN) -> tuple[User, Patient]:
    user = make_user(full_name=name)
    patient = Patient.objects.create(
        user=user, full_name=name, date_of_birth=date(1990, 1, 1), sex="male"
    )
    if token:
        DeviceToken.objects.create(user=user, platform="android", token=token)
    return user, patient


def remote_join(world: dict[str, Any], user: User, patient: Patient) -> Appointment:
    return queue.join(
        patient=patient,
        doctor=world["doctor"],
        service_id=None,
        source="app",
        by=user,
        online=True,
    )


def sms_to(phone: str) -> list[str]:
    return [m for p, m in MemorySMSProvider.outbox if p == phone]


# --- Device tokens ---------------------------------------------------------------------------


def test_register_and_remove_device_token() -> None:
    user = make_user()
    client = client_for(user)
    body = {"platform": "android", "token": "fcm-abc"}
    assert client.post("/api/v1/me/devices/", body).status_code == 201
    assert client.post("/api/v1/me/devices/", body).status_code == 201  # idempotent
    stored = DeviceToken.objects.get(user=user)
    assert stored.token == "fcm-abc"
    # Encrypted at rest.
    from django.db import connection

    with connection.cursor() as cursor:
        cursor.execute("SELECT token FROM notifications_devicetoken WHERE id = %s", [stored.pk])
        assert "fcm-abc" not in cursor.fetchone()[0]
    # Another account signing in on the same phone takes the token over.
    other = make_user()
    client_for(other).post("/api/v1/me/devices/", body)
    assert DeviceToken.objects.get().user == other
    # Only the owner can remove it.
    client.delete("/api/v1/me/devices/", {"token": "fcm-abc"})
    assert DeviceToken.objects.count() == 1
    client_for(other).delete("/api/v1/me/devices/", {"token": "fcm-abc"})
    assert DeviceToken.objects.count() == 0


# --- Push first, SMS fallback ----------------------------------------------------------------


def test_your_turn_goes_by_push_when_the_app_is_installed(world: dict[str, Any]) -> None:
    user, patient = app_user()
    appointment = remote_join(world, user, patient)
    queue.next_patient(queue.get_queue(world["doctor"], TODAY), world["desk"])
    assert any("حان دورك" in body for _, _, body in MemoryPushProvider.outbox)
    assert sms_to(user.phone) == []
    note = Notification.objects.get(appointment=appointment, kind="your_turn")
    assert (note.channel, note.status) == ("push", "sent")


def test_sms_when_there_is_no_app(world: dict[str, Any]) -> None:
    user, patient = app_user(token=None)
    remote_join(world, user, patient)
    queue.next_patient(queue.get_queue(world["doctor"], TODAY), world["desk"])
    assert len(sms_to(user.phone)) == 1
    assert "حان دورك" in sms_to(user.phone)[0]


def test_sms_when_push_fails(world: dict[str, Any]) -> None:
    user, patient = app_user(token="bad-token")
    appointment = remote_join(world, user, patient)
    queue.next_patient(queue.get_queue(world["doctor"], TODAY), world["desk"])
    assert len(sms_to(user.phone)) == 1
    statuses = dict(
        Notification.objects.filter(appointment=appointment, kind="your_turn").values_list(
            "channel", "status"
        )
    )
    assert statuses == {"push": "failed", "sms": "sent"}


def test_every_device_gets_the_push_and_dead_tokens_are_removed(world: dict[str, Any]) -> None:
    user, patient = app_user(token="phone-a")
    DeviceToken.objects.create(user=user, platform="android", token="gone-old-phone")
    DeviceToken.objects.create(user=user, platform="android", token="phone-b")
    remote_join(world, user, patient)
    queue.next_patient(queue.get_queue(world["doctor"], TODAY), world["desk"])
    tokens = {token for token, _, body in MemoryPushProvider.outbox if "حان دورك" in body}
    assert tokens == {"phone-a", "phone-b"}
    assert not DeviceToken.objects.filter(token_hash=token_digest("gone-old-phone")).exists()
    assert sms_to(user.phone) == []


def test_no_sms_for_patients_already_in_the_waiting_room(world: dict[str, Any]) -> None:
    patient = Patient.objects.create(
        full_name="حضوري", date_of_birth=date(1990, 1, 1), sex="male", phone="+967771112223"
    )
    queue.join(
        patient=patient,
        doctor=world["doctor"],
        service_id=None,
        source="desk",
        by=world["desk"],
        online=False,
    )
    queue.next_patient(queue.get_queue(world["doctor"], TODAY), world["desk"])
    assert MemorySMSProvider.outbox == []


def test_three_ahead_is_sent_once(world: dict[str, Any]) -> None:
    for i in range(4):
        u, p = app_user(f"قبل {i}", token=None)
        remote_join(world, u, p)
    user, patient = app_user("أنا")
    mine = remote_join(world, user, patient)  # four ahead: nothing yet
    assert not Notification.objects.filter(appointment=mine, kind="three_ahead").exists()
    q = queue.get_queue(world["doctor"], TODAY)
    queue.next_patient(q, world["desk"])  # three ahead in line now
    queue.next_patient(q, world["desk"])
    queue.next_patient(q, world["desk"])
    notes = Notification.objects.filter(appointment=mine, kind="three_ahead")
    assert notes.count() == 1
    assert len([b for _, t, b in MemoryPushProvider.outbox if t == "اقترب دورك"]) == 1


def test_no_near_alert_when_joining_close_to_the_front(world: dict[str, Any]) -> None:
    user, patient = app_user()
    mine = remote_join(world, user, patient)
    note = Notification.objects.get(appointment=mine, kind="three_ahead")
    assert note.status == "skipped"
    assert MemoryPushProvider.outbox == []


def test_facility_cancellation_always_goes_by_sms_too(world: dict[str, Any]) -> None:
    user, patient = app_user()
    appointment = remote_join(world, user, patient)
    queue.desk_cancel(appointment, world["desk"], "الطبيب في إجازة")
    assert len(sms_to(user.phone)) == 1
    assert any(t == "أُلغي حجزك" for _, t, _ in MemoryPushProvider.outbox)


def test_family_account_gets_the_dependents_messages(world: dict[str, Any]) -> None:
    mother, _ = app_user("الأم", token=None)
    child = Patient.objects.create(
        manager=mother, full_name="الطفل", date_of_birth=date(2020, 1, 1), sex="male"
    )
    remote_join(world, mother, child)
    queue.next_patient(queue.get_queue(world["doctor"], TODAY), world["desk"])
    assert len(sms_to(mother.phone)) == 1


def test_desk_phone_booking_confirmed_but_walk_in_not(world: dict[str, Any]) -> None:
    desk = client_for(world["desk"])
    url = f"/api/v1/facilities/{world['clinic'].pk}/appointments/"
    phone_booking = {
        "kind": "queue",
        "doctor": world["doctor"].pk,
        "source": "phone",
        "phone": "771234567",
        "full_name": "متصل",
        "date_of_birth": "1985-01-01",
        "sex": "male",
    }
    assert desk.post(url, phone_booking, format="json").status_code == 201
    assert len(sms_to("+967771234567")) == 1
    assert "تم حجزك" in sms_to("+967771234567")[0]
    walk_in = {**phone_booking, "source": "desk", "phone": "771234568", "full_name": "حاضر"}
    assert desk.post(url, walk_in, format="json").status_code == 201
    assert sms_to("+967771234568") == []


def test_patient_without_any_phone_is_skipped(world: dict[str, Any]) -> None:
    patient = Patient.objects.create(
        full_name="بلا رقم", date_of_birth=date(1990, 1, 1), sex="male"
    )
    appointment = queue.join(
        patient=patient,
        doctor=world["doctor"],
        service_id=None,
        source="desk",
        by=world["desk"],
        online=False,
    )
    tasks.notify(appointment.pk, "booked")
    note = Notification.objects.get(appointment=appointment)
    assert (note.channel, note.status) == ("sms", "skipped")


# --- Scheduled jobs --------------------------------------------------------------------------


def test_reminder_sent_once_inside_the_window(
    world: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    _, patient = app_user()
    tomorrow = TODAY + timedelta(days=1)
    appointment = Appointment.objects.create(
        patient=patient,
        facility=world["clinic"],
        doctor=world["doctor"],
        kind="scheduled",
        date=tomorrow,
        slot_start=time(10),
        slot_end=time(10, 15),
        source="app",
    )
    Appointment.objects.filter(pk=appointment.pk).update(
        created_at=timezone.now() - timedelta(days=2)
    )
    early = timezone.make_aware(datetime.combine(tomorrow, time(6)))
    monkeypatch.setattr("apps.notifications.tasks.timezone.localtime", lambda *a: early)
    assert tasks.send_reminders() == 0  # 4 hours before: too early
    in_window = timezone.make_aware(datetime.combine(tomorrow, time(7, 30)))
    monkeypatch.setattr("apps.notifications.tasks.timezone.localtime", lambda *a: in_window)
    assert tasks.send_reminders() == 1
    assert tasks.send_reminders() == 0
    assert any("تذكير" in b for _, _, b in MemoryPushProvider.outbox)
    assert any("الساعة 10:00 صباحاً" in b for _, _, b in MemoryPushProvider.outbox)


def test_close_past_days_marks_no_shows_and_closes_queues(world: dict[str, Any]) -> None:
    user, patient = app_user()
    yesterday = TODAY - timedelta(days=1)
    absent = Appointment.objects.create(
        patient=patient,
        facility=world["clinic"],
        doctor=world["doctor"],
        kind="scheduled",
        date=yesterday,
        slot_start=time(10),
        slot_end=time(10, 15),
        source="app",
    )
    seen = Appointment.objects.create(
        patient=Patient.objects.create(full_name="ب", date_of_birth=date(1990, 1, 1), sex="male"),
        facility=world["clinic"],
        doctor=world["doctor"],
        kind="queue",
        date=yesterday,
        source="desk",
        status="done",
    )
    today_booking = remote_join(world, user, patient)
    old_queue = queue.get_queue(world["doctor"], yesterday)
    assert tasks.close_past_days() == 1
    absent.refresh_from_db()
    seen.refresh_from_db()
    today_booking.refresh_from_db()
    assert (absent.status, seen.status, today_booking.status) == ("no_show", "done", "booked")
    old_queue.refresh_from_db()
    assert old_queue.status == DoctorQueue.Status.CLOSED
    assert queue.get_queue(world["doctor"], TODAY).status == "open"
