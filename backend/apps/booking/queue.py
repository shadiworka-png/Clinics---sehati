"""The doctor's daily line: numbers, check-in, call, next, and the waiting-time estimate.

Ordering (owner decision 1): a patient who joins today's queue is placed by the time they
joined. A scheduled patient enters the line on check-in and is placed by their appointment time,
unless they arrive later than the grace period, in which case they go to the end.
"""

from contextvars import ContextVar
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from statistics import mean
from typing import Any, Final, Literal
from uuid import UUID

from django.db import transaction
from django.db.models import F, QuerySet
from django.utils import timezone

from apps.accounts.models import User
from apps.directory.search import our_weekday
from apps.patients.models import Patient
from apps.staff.models import StaffMembership

from .models import Appointment, DoctorQueue, FacilityPolicy, QueueEvent
from .services import BookingError, online_block_until, service_for, slot_minutes, starts_at

WAITING = (Appointment.Status.BOOKED, Appointment.Status.CHECKED_IN)
WITH_DOCTOR = (Appointment.Status.CALLED, Appointment.Status.IN_CONSULTATION)
AVERAGE_OVER = 20  # finished visits used for the rolling average


def get_queue(doctor: StaffMembership, day: date, *, lock: bool = False) -> DoctorQueue:
    queue, _ = DoctorQueue.objects.get_or_create(
        doctor=doctor, date=day, defaults={"facility_id": doctor.facility_id}
    )
    if lock:
        queue = DoctorQueue.objects.select_for_update().get(pk=queue.pk)
    return queue


def touch(queue: DoctorQueue) -> None:
    DoctorQueue.objects.filter(pk=queue.pk).update(version=F("version") + 1)
    queue.refresh_from_db(fields=["version", "current", "status", "last_number"])
    from apps.notifications.tasks import queue_alerts

    from . import live

    live.queue_changed(queue)
    queue_alerts.delay(queue.pk)


def notify_after_commit(appointment: Appointment, kind: str, *, sms_allowed: bool = True) -> None:
    from apps.notifications.tasks import notify

    transaction.on_commit(lambda: notify.delay(appointment.pk, kind, sms_allowed))


@dataclass
class SyncOp:
    """The offline operation being applied; its id is stored on the matching event only."""

    op_id: UUID
    action: str
    device_id: str
    client_ref: str = ""
    used: bool = False


current_op: ContextVar[SyncOp | None] = ContextVar("current_op", default=None)


def log(
    queue: DoctorQueue,
    action: str,
    actor: User | None,
    appointment: Appointment | None = None,
    *,
    at: datetime | None = None,
) -> QueueEvent:
    sync: dict[str, Any] = {}
    op = current_op.get()
    if op is not None and not op.used and op.action == action:
        op.used = True
        sync = {"device_id": op.device_id, "client_op_id": op.op_id, "client_ref": op.client_ref}
    return QueueEvent.objects.create(
        queue=queue,
        appointment=appointment,
        action=action,
        actor=actor,
        at=at or timezone.now(),
        **sync,
    )


def in_line(queue: DoctorQueue) -> QuerySet[Appointment]:
    """Patients waiting to be called, in order."""
    return Appointment.objects.filter(
        doctor_id=queue.doctor_id,
        date=queue.date,
        status__in=WAITING,
        queue_key__isnull=False,
    ).order_by("queue_key", "id")


def _assign_number(queue: DoctorQueue, appointment: Appointment) -> None:
    if appointment.queue_number is None:
        queue.last_number += 1
        queue.save(update_fields=["last_number"])
        appointment.queue_number = queue.last_number


def _works_now(doctor: StaffMembership, day: date) -> bool:
    now = timezone.localtime()
    if day != now.date():
        return False
    return doctor.working_hours.filter(weekday=our_weekday(day), end_time__gt=now.time()).exists()


# --- Joining ---------------------------------------------------------------------------------


def join(
    *,
    patient: Patient,
    doctor: StaffMembership,
    service_id: int | None,
    source: str,
    by: User,
    online: bool,
    at: datetime | None = None,
    from_sync: bool = False,
) -> Appointment:
    """Take a place in today's line (remote join by a patient, or a walk-in at the desk).

    `at` is when the patient arrived (offline desks send it later); `from_sync` applies a
    walk-in the desk already registered offline even if the queue was paused meanwhile.
    """
    day = timezone.localdate(at) if at else timezone.localdate()
    policy = FacilityPolicy.for_facility(doctor.facility)
    service = service_for(doctor, service_id)
    if online:
        if not policy.allow_remote_queue:
            raise BookingError("هذه المنشأة لا تتيح الانضمام للطابور عن بُعد", "remote_queue_off")
        until = online_block_until(patient, doctor.facility)
        if until is not None:
            raise BookingError(
                f"الحجز الإلكتروني موقوف في هذه المنشأة حتى {until.isoformat()} بسبب تكرار الغياب. "
                "يمكنك الحجز عبر الاستقبال.",
                "online_booking_paused",
            )
        if not _works_now(doctor, day):
            raise BookingError("الطبيب لا يستقبل مرضى الآن", "doctor_not_working")
    with transaction.atomic():
        queue = get_queue(doctor, day, lock=True)
        if queue.status != DoctorQueue.Status.OPEN and not from_sync:
            raise BookingError("الطابور غير مفتوح الآن", "queue_not_open")
        if Appointment.objects.filter(
            patient=patient, doctor=doctor, date=day, status__in=Appointment.ACTIVE
        ).exists():
            raise BookingError("لديك حجز قائم مع هذا الطبيب اليوم", "already_booked")
        now = at or timezone.now()
        appointment = Appointment(
            patient=patient,
            facility=doctor.facility,
            doctor=doctor,
            service=service,
            kind=Appointment.Kind.QUEUE,
            date=day,
            source=source,
            booked_by=by,
            queue_key=now,
        )
        if not online and source == Appointment.Source.DESK:
            # Standing at the desk: already arrived. Phone/WhatsApp callers are on their way.
            appointment.status = Appointment.Status.CHECKED_IN
            appointment.checked_in_at = now
        _assign_number(queue, appointment)
        appointment.save()
        log(queue, QueueEvent.Action.JOIN, by, appointment, at=now)
        not_arrived = appointment.status == Appointment.Status.BOOKED
        if not_arrived and in_line(queue).filter(queue_key__lt=now).count() <= 3:
            # Already near the front and the screen says so: no "your turn is near" later.
            from apps.notifications.models import Notification

            Notification.objects.create(
                appointment=appointment,
                user=by,
                kind=Notification.Kind.THREE_AHEAD,
                channel=Notification.Channel.PUSH,
                status=Notification.Status.SKIPPED,
                detail="near the front when joining",
            )
        transaction.on_commit(lambda: touch(queue))
    return appointment


# --- Desk actions on one appointment ---------------------------------------------------------


def _locked(appointment: Appointment) -> tuple[DoctorQueue, Appointment]:
    queue = get_queue(appointment.doctor, appointment.date, lock=True)
    fresh = Appointment.objects.select_for_update().get(pk=appointment.pk)
    return queue, fresh


def _refuse(message: str = "لا يمكن تنفيذ هذا الإجراء على هذا الحجز الآن") -> BookingError:
    return BookingError(message, "invalid_transition")


def check_in(appointment: Appointment, by: User, *, at: datetime | None = None) -> Appointment:
    at = at or timezone.now()
    with transaction.atomic():
        queue, appt = _locked(appointment)
        if appt.status != Appointment.Status.BOOKED:
            raise _refuse()
        if appt.date != timezone.localdate(at):
            raise _refuse("تسجيل الحضور متاح في يوم الموعد فقط")
        appt.status = Appointment.Status.CHECKED_IN
        appt.checked_in_at = at
        if appt.kind == Appointment.Kind.SCHEDULED:
            begins = starts_at(appt)
            policy = FacilityPolicy.for_facility(appt.facility)
            on_time = begins is not None and at <= begins + timedelta(
                minutes=policy.no_show_grace_minutes
            )
            appt.queue_key = begins if on_time else at
        _assign_number(queue, appt)
        appt.save()
        log(queue, QueueEvent.Action.CHECK_IN, by, appt, at=at)
        transaction.on_commit(lambda: touch(queue))
    return appt


def _finish_current(queue: DoctorQueue, by: User, at: datetime) -> None:
    if queue.current_id is None:
        return
    current = Appointment.objects.select_for_update().get(pk=queue.current_id)
    if current.status in WITH_DOCTOR:
        current.status = Appointment.Status.DONE
        current.finished_at = at
        current.started_at = current.started_at or current.called_at
        current.save(update_fields=["status", "finished_at", "started_at"])
        log(queue, QueueEvent.Action.DONE, by, current, at=at)
    queue.current = None


def call(appointment: Appointment, by: User, *, at: datetime | None = None) -> Appointment:
    """Call a specific waiting patient (out of order, e.g. an emergency)."""
    at = at or timezone.now()
    with transaction.atomic():
        queue, appt = _locked(appointment)
        if appt.status not in WAITING or appt.queue_key is None:
            raise _refuse("المريض ليس في الطابور")
        _finish_current(queue, by, at)
        _call(queue, appt, by, at)
        transaction.on_commit(lambda: touch(queue))
    return appt


def _call(queue: DoctorQueue, appt: Appointment, by: User, at: datetime) -> None:
    # Patients already in the waiting room see the screen; SMS only for those not arrived yet.
    notify_after_commit(appt, "your_turn", sms_allowed=appt.status == Appointment.Status.BOOKED)
    appt.status = Appointment.Status.CALLED
    appt.called_at = at
    appt.checked_in_at = appt.checked_in_at or at
    appt.save(update_fields=["status", "called_at", "checked_in_at"])
    queue.current = appt
    queue.save(update_fields=["current"])
    log(queue, QueueEvent.Action.CALL, by, appt, at=at)


def start(appointment: Appointment, by: User, *, at: datetime | None = None) -> Appointment:
    at = at or timezone.now()
    with transaction.atomic():
        queue, appt = _locked(appointment)
        if appt.status != Appointment.Status.CALLED:
            raise _refuse()
        appt.status = Appointment.Status.IN_CONSULTATION
        appt.started_at = at
        appt.save(update_fields=["status", "started_at"])
        log(queue, QueueEvent.Action.START, by, appt, at=at)
        transaction.on_commit(lambda: touch(queue))
    return appt


def done(appointment: Appointment, by: User, *, at: datetime | None = None) -> Appointment:
    at = at or timezone.now()
    with transaction.atomic():
        queue, appt = _locked(appointment)
        if appt.status not in WITH_DOCTOR:
            raise _refuse()
        appt.status = Appointment.Status.DONE
        appt.finished_at = at
        appt.started_at = appt.started_at or appt.called_at
        appt.save(update_fields=["status", "finished_at", "started_at"])
        if queue.current_id == appt.pk:
            queue.current = None
            queue.save(update_fields=["current"])
        log(queue, QueueEvent.Action.DONE, by, appt, at=at)
        transaction.on_commit(lambda: touch(queue))
    return appt


def no_show(
    appointment: Appointment, by: User | None, *, at: datetime | None = None
) -> Appointment:
    at = at or timezone.now()
    with transaction.atomic():
        queue, appt = _locked(appointment)
        if appt.status not in (Appointment.Status.BOOKED, Appointment.Status.CALLED):
            raise _refuse()
        appt.status = Appointment.Status.NO_SHOW
        appt.save(update_fields=["status"])
        if queue.current_id == appt.pk:
            queue.current = None
            queue.save(update_fields=["current"])
        log(queue, QueueEvent.Action.NO_SHOW, by, appt, at=at)
        transaction.on_commit(lambda: touch(queue))
    return appt


def desk_cancel(
    appointment: Appointment, by: User, reason: str = "", *, at: datetime | None = None
) -> Appointment:
    at = at or timezone.now()
    with transaction.atomic():
        queue, appt = _locked(appointment)
        if appt.status not in WAITING:
            raise _refuse()
        appt.status = Appointment.Status.CANCELLED
        appt.cancelled_by = by
        appt.cancelled_at = at
        appt.cancel_reason = reason[:200]
        appt.save(update_fields=["status", "cancelled_by", "cancelled_at", "cancel_reason"])
        log(queue, QueueEvent.Action.CANCEL, by, appt, at=at)
        notify_after_commit(appt, "facility_cancelled")
        transaction.on_commit(lambda: touch(queue))
    return appt


UNSET: Final = "unset"


def next_patient(
    queue: DoctorQueue,
    by: User,
    *,
    expected_current: int | Literal["unset"] | None = UNSET,
    at: datetime | None = None,
) -> Appointment | None:
    """One tap: finish whoever is with the doctor and call the first in line.

    `expected_current` is who the screen showed with the doctor (None for nobody). It protects
    against a double tap: if that is no longer true, nothing happens.
    """
    at = at or timezone.now()
    with transaction.atomic():
        locked = DoctorQueue.objects.select_for_update().get(pk=queue.pk)
        if expected_current != UNSET and locked.current_id != expected_current:
            return locked.current
        _finish_current(locked, by, at)
        first = in_line(locked).select_for_update().first()
        if first is None:
            locked.save(update_fields=["current"])
        else:
            _call(locked, first, by, at)
        transaction.on_commit(lambda: touch(locked))
    return first


def set_status(queue: DoctorQueue, status: str, by: User) -> DoctorQueue:
    action = {
        DoctorQueue.Status.OPEN: QueueEvent.Action.OPEN,
        DoctorQueue.Status.PAUSED: QueueEvent.Action.PAUSE,
        DoctorQueue.Status.CLOSED: QueueEvent.Action.CLOSE,
    }[DoctorQueue.Status(status)]
    with transaction.atomic():
        locked = DoctorQueue.objects.select_for_update().get(pk=queue.pk)
        locked.status = status
        locked.save(update_fields=["status"])
        log(locked, action, by)
        transaction.on_commit(lambda: touch(locked))
    return locked


# --- Position and waiting time ---------------------------------------------------------------


def average_consult_seconds(doctor: StaffMembership, fallback_minutes: int) -> float:
    durations = [
        (finished - started).total_seconds()
        for started, finished in Appointment.objects.filter(
            doctor=doctor,
            status=Appointment.Status.DONE,
            started_at__isnull=False,
            finished_at__isnull=False,
        )
        .order_by("-finished_at")
        .values_list("started_at", "finished_at")[:AVERAGE_OVER]
        if started is not None and finished is not None
    ]
    durations = [d for d in durations if 0 < d < 4 * 3600]
    if len(durations) < 5:
        return fallback_minutes * 60.0
    return mean(durations)


@dataclass(frozen=True)
class Position:
    queue_status: str
    status: str
    queue_number: int | None
    serving_number: int | None
    ahead: int | None
    wait_min: int | None
    wait_max: int | None


def _round5(minutes: float) -> int:
    return int(max(5, round(minutes / 5) * 5))


def position(appointment: Appointment) -> Position:
    queue = get_queue(appointment.doctor, appointment.date)
    serving = queue.current.queue_number if queue.current else None
    ahead: int | None = None
    wait_min = wait_max = None
    if appointment.status in WAITING and appointment.queue_key is not None:
        ahead = (
            in_line(queue).filter(queue_key__lt=appointment.queue_key).count()
            + in_line(queue).filter(queue_key=appointment.queue_key, id__lt=appointment.pk).count()
        )
        people = ahead + (1 if queue.current_id else 0)
        if people:
            avg_min = (
                average_consult_seconds(appointment.doctor, slot_minutes(appointment.service)) / 60
            )
            wait_min = _round5(people * avg_min * 0.75)
            wait_max = max(wait_min + 5, _round5(people * avg_min * 1.25))
        else:
            wait_min = wait_max = 0
    return Position(
        queue_status=queue.status,
        status=appointment.status,
        queue_number=appointment.queue_number,
        serving_number=serving,
        ahead=ahead,
        wait_min=wait_min,
        wait_max=wait_max,
    )
