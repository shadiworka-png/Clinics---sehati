"""Offline front desk: apply a batch of actions recorded on the device (docs/plans/phase-2.md §1.7).

Every action carries a unique id from the device, so sending the same batch twice changes
nothing. Actions are applied in the order sent, each on its own; one refused action does not
stop the rest.

Conflict rules:
- What happened at the desk wins: check-in, call, start, done and no-show recorded offline are
  kept even if the patient cancelled online meanwhile (the booking is reinstated first).
- Walk-ins registered offline carry a temporary id from the device; they get their real number
  here and the answer maps temporary id -> appointment id and number.
- Event times come from the device, limited to today and not later than now.
"""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any
from uuid import UUID

from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from apps.accounts.models import User
from apps.facilities.models import Facility
from apps.staff.models import Role, StaffMembership

from . import queue, services
from .models import Appointment, QueueEvent

DESK_ACTIONS = {
    "check_in": (queue.check_in, QueueEvent.Action.CHECK_IN),
    "call": (queue.call, QueueEvent.Action.CALL),
    "start": (queue.start, QueueEvent.Action.START),
    "done": (queue.done, QueueEvent.Action.DONE),
    "no_show": (queue.no_show, QueueEvent.Action.NO_SHOW),
    "cancel": (queue.desk_cancel, QueueEvent.Action.CANCEL),
}
# The state each action leads to: an action whose result is already there is a no-op.
RESULT_STATUS = {
    "check_in": Appointment.Status.CHECKED_IN,
    "call": Appointment.Status.CALLED,
    "start": Appointment.Status.IN_CONSULTATION,
    "done": Appointment.Status.DONE,
    "no_show": Appointment.Status.NO_SHOW,
    "cancel": Appointment.Status.CANCELLED,
}
MAX_OPS = 500


@dataclass
class Batch:
    facility: Facility
    user: User
    device_id: str
    temp_ids: dict[str, int] = field(default_factory=dict)


def _clamp(at: datetime | None) -> datetime:
    now = timezone.now()
    if at is None or at > now:
        return now
    start_of_day = timezone.make_aware(
        datetime.combine(timezone.localdate(now), datetime.min.time())
    )
    return max(at, start_of_day)


def _appointment(batch: Batch, ref: Any) -> Appointment:
    if isinstance(ref, str) and not ref.isdigit():
        appointment_id = batch.temp_ids.get(ref)
        if appointment_id is None:
            earlier = QueueEvent.objects.filter(
                device_id=batch.device_id, client_ref=ref, action=QueueEvent.Action.JOIN
            ).first()
            appointment_id = earlier.appointment_id if earlier else None
        if appointment_id is None:
            raise services.BookingError("مريض مؤقت غير معروف", "unknown_temp_id")
    else:
        appointment_id = int(ref)
    found = (
        Appointment.objects.select_related("doctor", "facility")
        .filter(pk=appointment_id, facility=batch.facility)
        .first()
    )
    if found is None:
        raise services.BookingError("الحجز غير موجود في هذه المنشأة", "not_found")
    return found


def _reinstate_if_cancelled_online(appointment: Appointment) -> bool:
    """Desk wins over an online cancellation made while the desk was offline."""
    if appointment.status != Appointment.Status.CANCELLED:
        return False
    canceller = appointment.cancelled_by_id
    patient = appointment.patient
    by_patient_side = canceller is not None and canceller in {patient.user_id, patient.manager_id}
    if not by_patient_side:
        return False
    Appointment.objects.filter(pk=appointment.pk).update(
        status=Appointment.Status.BOOKED, cancelled_at=None, cancelled_by=None, cancel_reason=""
    )
    appointment.refresh_from_db()
    return True


def _walk_in(batch: Batch, op: dict[str, Any], at: datetime) -> dict[str, Any]:
    data = op.get("patient") or {}
    doctor = StaffMembership.objects.filter(
        pk=int(op["doctor"]), facility=batch.facility, role=Role.DOCTOR, is_active=True
    ).first()
    if doctor is None:
        raise services.BookingError("الطبيب غير موجود في هذه المنشأة", "doctor_unavailable")
    if not data.get("patient") and not data.get("full_name"):
        raise services.BookingError("أدخل اسم المريض", "patient_details_required")
    patient = services.resolve_desk_patient(batch.facility, data)
    appointment = queue.join(
        patient=patient,
        doctor=doctor,
        service_id=op.get("service"),
        source=op.get("source") or Appointment.Source.DESK,
        by=batch.user,
        online=False,
        at=at,
        from_sync=True,
    )
    Appointment.objects.filter(pk=appointment.pk).update(client_op_id=op["op_id"])
    batch.temp_ids[str(op.get("temp_id"))] = appointment.pk
    return {
        "appointment": appointment.pk,
        "queue_number": appointment.queue_number,
        "temp_id": op.get("temp_id"),
    }


def apply_op(batch: Batch, op: dict[str, Any]) -> dict[str, Any]:
    op_id = UUID(str(op["op_id"]))
    action = op["action"]
    result: dict[str, Any] = {"op_id": str(op_id), "action": action}
    earlier = QueueEvent.objects.filter(client_op_id=op_id).first()
    if earlier is not None:
        if action == "walk_in" and earlier.appointment_id:
            batch.temp_ids[earlier.client_ref] = earlier.appointment_id
            result.update(
                appointment=earlier.appointment_id,
                temp_id=earlier.client_ref,
                queue_number=Appointment.objects.get(pk=earlier.appointment_id).queue_number,
            )
        return {**result, "status": "duplicate"}
    at = _clamp(op.get("at"))
    context = queue.SyncOp(
        op_id=op_id,
        action=QueueEvent.Action.JOIN if action == "walk_in" else DESK_ACTIONS[action][1],
        device_id=batch.device_id,
        client_ref=str(op.get("temp_id") or "")[:64],
    )
    token = queue.current_op.set(context)
    try:
        with transaction.atomic():
            if action == "walk_in":
                result.update(_walk_in(batch, op, at))
            else:
                appointment = _appointment(batch, op.get("appointment"))
                result["appointment"] = appointment.pk
                if appointment.status == RESULT_STATUS[action]:
                    return {**result, "status": "already"}
                if action != "cancel" and _reinstate_if_cancelled_online(appointment):
                    result["conflict"] = "desk_wins_over_online_cancel"
                    if action != "check_in" and appointment.queue_key is None:
                        queue.check_in(appointment, batch.user, at=at)
                if action == "cancel":
                    queue.desk_cancel(appointment, batch.user, str(op.get("reason") or ""), at=at)
                else:
                    DESK_ACTIONS[action][0](appointment, batch.user, at=at)
    except ValidationError as exc:
        raw: Any = exc.detail
        detail: dict[str, Any] = raw if isinstance(raw, dict) else {"detail": raw}
        return {
            **result,
            "status": "rejected",
            "code": str(detail.get("code", "invalid")),
            "message": str(detail.get("detail", detail)),
        }
    finally:
        queue.current_op.reset(token)
    return {**result, "status": "applied"}


def apply_batch(
    facility: Facility, user: User, device_id: str, ops: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    batch = Batch(facility=facility, user=user, device_id=device_id)
    return [apply_op(batch, op) for op in ops]
