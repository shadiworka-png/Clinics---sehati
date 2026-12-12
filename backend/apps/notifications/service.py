"""One way out for every patient message: push first, SMS as the fallback (owner decision 4).

- Push to every registered device of the account that holds the appointment (the patient, or
  the family account that manages them).
- SMS when no push got through, if SMS is allowed for that message and we have a phone.
- A facility cancellation always goes by SMS too.
- Each kind goes out once per appointment and channel.
"""

import logging

from django.db import IntegrityError, transaction

from apps.accounts.models import User
from apps.accounts.tasks import send_sms
from apps.booking.models import Appointment

from . import messages, push
from .models import DeviceToken, Notification

logger = logging.getLogger(__name__)


def _claim(appointment: Appointment, kind: str, channel: str) -> Notification | None:
    """Reserve the (appointment, kind, channel) slot; None when it was already used."""
    try:
        with transaction.atomic():
            return Notification.objects.create(
                appointment=appointment,
                user=appointment.patient.user or appointment.patient.manager,
                kind=kind,
                channel=channel,
                status=Notification.Status.SENT,
            )
    except IntegrityError:
        return None


def _finish(note: Notification, status: str, detail: str = "") -> None:
    note.status = status
    note.detail = detail[:200]
    note.save(update_fields=["status", "detail"])


def notify(appointment: Appointment, kind: str, *, sms_allowed: bool = True) -> list[Notification]:
    patient = appointment.patient
    account = patient.user or patient.manager
    phone = account.phone if account else patient.phone
    body = messages.text(kind, appointment)
    title = messages.TITLES[Notification.Kind(kind)]
    sent: list[Notification] = []

    pushed = False
    tokens = list(DeviceToken.objects.filter(user=account)) if account else []
    if tokens:
        note = _claim(appointment, kind, Notification.Channel.PUSH)
        if note is not None:
            providers = push.Providers()
            data = {"appointment": str(appointment.pk), "kind": kind}
            pushed = False
            for device in tokens:  # every device of the account, not just the first
                try:
                    provider = providers(device.platform)
                    pushed = provider.send(device.token, title, body, data) or pushed
                except push.InvalidToken:
                    device.delete()  # the app was removed or the token rotated
            _finish(note, Notification.Status.SENT if pushed else Notification.Status.FAILED)
            sent.append(note)
        else:
            pushed = Notification.objects.filter(
                appointment=appointment,
                kind=kind,
                channel=Notification.Channel.PUSH,
                status=Notification.Status.SENT,
            ).exists()

    always_sms = kind == Notification.Kind.FACILITY_CANCELLED
    if always_sms or (not pushed and sms_allowed):
        note = _claim(appointment, kind, Notification.Channel.SMS)
        if note is not None:
            if phone:
                send_sms.delay(phone, body)
            else:
                _finish(note, Notification.Status.SKIPPED, "no phone number")
            sent.append(note)
    return sent


def push_to_account(account: User, title: str, body: str, data: dict[str, str]) -> bool:
    """Push a message that is not about an appointment to every device of an account.

    Returns True when at least one device accepted it. The caller decides on SMS.
    """
    tokens = list(DeviceToken.objects.filter(user=account))
    providers = push.Providers()
    delivered = False
    for device in tokens:
        try:
            provider = providers(device.platform)
            delivered = provider.send(device.token, title, body, data) or delivered
        except push.InvalidToken:
            device.delete()
    return delivered
