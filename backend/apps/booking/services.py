"""Booking rules. Views stay thin; every rule lives here so the desk and the app share it."""

from datetime import date, datetime, time, timedelta
from typing import Any

from django.db import IntegrityError, models, transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from apps.accounts.models import User
from apps.facilities.models import Facility, Service
from apps.patients.models import Patient
from apps.staff.models import Role, StaffMembership

from . import slots
from .models import Appointment, FacilityPolicy


class BookingError(ValidationError):
    """A business-rule refusal (HTTP 400) with an Arabic message and a stable code."""

    def __init__(self, message: str, code: str) -> None:
        super().__init__({"detail": message, "code": code})


def bookable_doctor(doctor_id: int) -> StaffMembership:
    doctor = (
        StaffMembership.objects.select_related("facility", "user")
        .filter(
            pk=doctor_id,
            role=Role.DOCTOR,
            is_active=True,
            user__is_active=True,
            facility__status=Facility.Status.APPROVED,
        )
        .first()
    )
    if doctor is None:
        raise BookingError("الطبيب غير متاح للحجز", "doctor_unavailable")
    return doctor


def service_for(doctor: StaffMembership, service_id: int | None) -> Service | None:
    if service_id is None:
        return None
    service = Service.objects.filter(
        pk=service_id, facility_id=doctor.facility_id, is_active=True
    ).first()
    if service is None:
        raise BookingError("الخدمة غير متاحة في هذه المنشأة", "service_unavailable")
    return service


def slot_minutes(service: Service | None) -> int:
    return service.duration_minutes if service else slots.DEFAULT_SLOT_MINUTES


def online_block_until(patient: Patient, facility: Facility) -> date | None:
    """The day online booking reopens for this patient at this facility, or None if allowed.

    Rule (owner decision 3): `max_no_shows` no-shows within `no_show_period_days` pause online
    booking at that facility for `block_days` from the last of them. Desk bookings are not paused.
    """
    policy = FacilityPolicy.for_facility(facility)
    today = timezone.localdate()
    since = today - timedelta(days=policy.no_show_period_days + policy.block_days)
    days = list(
        Appointment.objects.filter(
            patient=patient,
            facility=facility,
            status=Appointment.Status.NO_SHOW,
            date__gte=since,
        )
        .order_by("date")
        .values_list("date", flat=True)
    )
    n = policy.max_no_shows
    until: date | None = None
    for i in range(n - 1, len(days)):
        if (days[i] - days[i - n + 1]).days < policy.no_show_period_days:
            candidate = days[i] + timedelta(days=policy.block_days)
            if candidate > today and (until is None or candidate > until):
                until = candidate
    return until


def check_window(facility: Facility, day: date) -> None:
    policy = FacilityPolicy.for_facility(facility)
    today = timezone.localdate()
    if day < today:
        raise BookingError("لا يمكن الحجز في تاريخ مضى", "date_in_past")
    if day > today + timedelta(days=policy.booking_window_days):
        raise BookingError(
            f"يمكن الحجز حتى {policy.booking_window_days} يومًا مقدمًا فقط", "outside_window"
        )


def book_slot(
    *,
    patient: Patient,
    doctor: StaffMembership,
    service: Service | None,
    day: date,
    start: time,
    source: str,
    booked_by: User,
    online: bool,
) -> Appointment:
    facility = doctor.facility
    check_window(facility, day)
    if online:
        until = online_block_until(patient, facility)
        if until is not None:
            raise BookingError(
                f"الحجز الإلكتروني موقوف في هذه المنشأة حتى {until.isoformat()} بسبب تكرار الغياب. "
                "يمكنك الحجز عبر الاستقبال.",
                "online_booking_paused",
            )
    minutes = slot_minutes(service)
    if not slots.fits_working_hours(doctor, day, start, minutes):
        raise BookingError("هذا الوقت خارج دوام الطبيب أو قد مضى", "slot_outside_hours")
    end = slots.add_minutes(start, minutes)
    if end is None:  # pragma: no cover - fits_working_hours already rules this out
        raise BookingError("هذا الوقت خارج دوام الطبيب أو قد مضى", "slot_outside_hours")
    try:
        with transaction.atomic():
            # Serialise bookings per doctor so overlapping slots of different lengths
            # cannot both pass the check below.
            StaffMembership.objects.select_for_update().filter(pk=doctor.pk).first()
            if slots.overlaps(start, end, slots.taken_ranges(doctor, day)):
                raise BookingError("هذا الموعد محجوز، اختر وقتًا آخر", "slot_taken")
            if Appointment.objects.filter(
                patient=patient, doctor=doctor, date=day, status__in=Appointment.ACTIVE
            ).exists():
                raise BookingError("لديك حجز قائم مع هذا الطبيب في هذا اليوم", "already_booked")
            appointment = Appointment.objects.create(
                patient=patient,
                facility=facility,
                doctor=doctor,
                service=service,
                kind=Appointment.Kind.SCHEDULED,
                date=day,
                slot_start=start,
                slot_end=end,
                source=source,
                booked_by=booked_by,
            )
            _notify_queue(appointment, "book", booked_by)
            return appointment
    except IntegrityError as exc:
        raise BookingError("هذا الموعد محجوز، اختر وقتًا آخر", "slot_taken") from exc


def starts_at(appointment: Appointment) -> datetime | None:
    if appointment.slot_start is None:
        return None
    return timezone.make_aware(datetime.combine(appointment.date, appointment.slot_start))


def patient_cancel(appointment: Appointment, user: User, reason: str = "") -> Appointment:
    """Cancellation by the patient (or the family account manager)."""
    if appointment.status != Appointment.Status.BOOKED:
        raise BookingError("لا يمكن إلغاء هذا الحجز الآن", "not_cancellable")
    begins = starts_at(appointment)
    if begins is not None:
        policy = FacilityPolicy.for_facility(appointment.facility)
        if timezone.now() > begins - timedelta(minutes=policy.cancel_cutoff_minutes):
            raise BookingError(
                "انتهت مهلة الإلغاء لهذا الموعد، تواصل مع المنشأة", "cancel_cutoff_passed"
            )
    return _cancel(appointment, user, reason)


def _cancel(appointment: Appointment, user: User, reason: str) -> Appointment:
    with transaction.atomic():
        appointment.status = Appointment.Status.CANCELLED
        appointment.cancelled_by = user
        appointment.cancelled_at = timezone.now()
        appointment.cancel_reason = reason[:200]
        appointment.save(update_fields=["status", "cancelled_by", "cancelled_at", "cancel_reason"])
        _notify_queue(appointment, "cancel", user)
    return appointment


def _notify_queue(appointment: Appointment, action: str, user: User) -> None:
    """Record the event on the day's queue and tell live screens once committed."""
    from . import queue

    day_queue = queue.get_queue(appointment.doctor, appointment.date)
    queue.log(day_queue, action, user, appointment)
    transaction.on_commit(lambda: queue.touch(day_queue))


def patients_managed_by(user: User) -> list[Patient]:
    """The user's own patient profile plus their dependents."""
    return list(Patient.objects.filter(user=user)) + list(Patient.objects.filter(manager=user))


def resolve_desk_patient(facility: Facility, data: dict[str, Any]) -> Patient:
    """Find or register the patient the front desk is booking for.

    1. A known patient id: only one this facility registered or has seen before.
    2. A phone that belongs to a Sehati account: the account holder or one of their family
       members whose name matches, so the booking shows in their account and they get the
       notifications. Families often share one phone, so the name decides who it is.
    3. A patient this facility registered earlier with the same phone and name.
    4. Otherwise a new facility patient (duplicate detection from Phase 1 applies).
    """
    from apps.core.text import normalize_arabic
    from apps.patients.duplicates import flag_duplicates

    patient_id = data.get("patient")
    if patient_id:
        known = Patient.objects.filter(pk=patient_id).filter(
            models.Q(registered_by_facility=facility) | models.Q(appointments__facility=facility)
        )
        found = known.distinct().first()
        if found is None:
            raise BookingError("المريض غير موجود في سجلات المنشأة", "patient_not_found")
        return found

    name = str(data["full_name"])
    wanted = normalize_arabic(name)
    phone = str(data.get("phone") or "")
    if phone:
        account = User.objects.filter(phone=phone, is_active=True).first()
        if account is not None:
            for candidate in patients_managed_by(account):
                if candidate.name_normalized == wanted:
                    return candidate
        earlier = Patient.objects.filter(
            registered_by_facility=facility, phone=phone, name_normalized=wanted
        ).first()
        if earlier is not None:
            return earlier
    if not data.get("date_of_birth") or not data.get("sex"):
        raise BookingError(
            "مريض جديد: أدخل تاريخ الميلاد والجنس لتسجيله", "patient_details_required"
        )
    patient = Patient.objects.create(
        full_name=name,
        phone=phone,
        date_of_birth=data["date_of_birth"],
        sex=data["sex"],
        registered_by_facility=facility,
    )
    flag_duplicates(patient)
    return patient
