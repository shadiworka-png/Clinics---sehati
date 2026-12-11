"""Background jobs: notifications and the scheduled (Celery beat) housekeeping."""

from datetime import datetime, timedelta

from celery import shared_task
from django.conf import settings
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from apps.booking import queue
from apps.booking.models import Appointment, DoctorQueue, QueueEvent

from . import service
from .models import Notification


@shared_task
def notify(appointment_id: int, kind: str, sms_allowed: bool = True) -> None:
    appointment = (
        Appointment.objects.select_related("patient", "doctor__user", "facility")
        .filter(pk=appointment_id)
        .first()
    )
    if appointment is not None:
        service.notify(appointment, kind, sms_allowed=sms_allowed)


@shared_task
def queue_alerts(queue_id: int) -> None:
    """Tell patients who are not at the facility yet that three or fewer are ahead of them."""
    q = DoctorQueue.objects.filter(pk=queue_id).first()
    if q is None or q.status == DoctorQueue.Status.CLOSED:
        return
    for ahead, appointment in enumerate(queue.in_line(q)[:4]):
        if ahead <= 3 and appointment.status == Appointment.Status.BOOKED:
            already = Notification.objects.filter(
                appointment=appointment, kind=Notification.Kind.THREE_AHEAD
            ).exists()
            if not already:
                notify.delay(appointment.pk, Notification.Kind.THREE_AHEAD)


@shared_task
def send_reminders() -> int:
    """One reminder for scheduled visits starting within the next REMINDER_HOURS_BEFORE hours."""
    now = timezone.localtime()
    horizon = now + timedelta(hours=settings.REMINDER_HOURS_BEFORE)
    candidates = Appointment.objects.filter(
        kind=Appointment.Kind.SCHEDULED,
        status=Appointment.Status.BOOKED,
        date__in={now.date(), horizon.date()},
        created_at__lt=now - timedelta(hours=settings.REMINDER_HOURS_BEFORE),
    ).exclude(notifications__kind=Notification.Kind.REMINDER)
    count = 0
    for appointment in candidates:
        if appointment.slot_start is None:
            continue
        starts = timezone.make_aware(datetime.combine(appointment.date, appointment.slot_start))
        if now < starts <= horizon:
            notify.delay(appointment.pk, Notification.Kind.REMINDER)
            count += 1
    return count


@shared_task
def close_past_days() -> int:
    """After midnight: bookings nobody checked in become no-shows; old queues close."""
    today = timezone.localdate()
    count = 0
    for appointment in Appointment.objects.filter(
        date__lt=today, status=Appointment.Status.BOOKED
    ).select_related("doctor"):
        with transaction.atomic():
            updated = Appointment.objects.filter(
                pk=appointment.pk, status=Appointment.Status.BOOKED
            ).update(status=Appointment.Status.NO_SHOW)
            if updated:
                day_queue = queue.get_queue(appointment.doctor, appointment.date)
                queue.log(day_queue, QueueEvent.Action.NO_SHOW, None, appointment)
                count += 1
    DoctorQueue.objects.filter(Q(date__lt=today), ~Q(status=DoctorQueue.Status.CLOSED)).update(
        status=DoctorQueue.Status.CLOSED, current=None
    )
    return count
