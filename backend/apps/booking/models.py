"""Appointments and per-facility booking rules (SPEC §8, docs/plans/phase-2.md)."""

from typing import ClassVar

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

from apps.facilities.models import Facility, Service
from apps.patients.models import Patient
from apps.staff.models import StaffMembership


class FacilityPolicy(models.Model):
    """Booking rules a facility owner can change. Defaults are the owner-approved values."""

    facility = models.OneToOneField(Facility, on_delete=models.CASCADE, related_name="policy")
    booking_window_days = models.PositiveSmallIntegerField(
        default=14, validators=[MinValueValidator(1), MaxValueValidator(90)]
    )
    cancel_cutoff_minutes = models.PositiveIntegerField(
        default=120, validators=[MaxValueValidator(7 * 24 * 60)]
    )
    no_show_grace_minutes = models.PositiveSmallIntegerField(
        default=15, validators=[MaxValueValidator(240)]
    )
    max_no_shows = models.PositiveSmallIntegerField(
        default=3, validators=[MinValueValidator(1), MaxValueValidator(50)]
    )
    no_show_period_days = models.PositiveSmallIntegerField(
        default=90, validators=[MinValueValidator(1), MaxValueValidator(365)]
    )
    block_days = models.PositiveSmallIntegerField(
        default=30, validators=[MinValueValidator(1), MaxValueValidator(365)]
    )
    allow_remote_queue = models.BooleanField(default=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name_plural = "facility policies"

    def __str__(self) -> str:
        return f"policy for {self.facility}"

    @classmethod
    def for_facility(cls, facility: Facility) -> "FacilityPolicy":
        """The saved policy, or an unsaved one holding the defaults (reads never write)."""
        try:
            return facility.policy
        except cls.DoesNotExist:
            return cls(facility=facility)


class Appointment(models.Model):
    class Kind(models.TextChoices):
        SCHEDULED = "scheduled", "موعد محدد"
        QUEUE = "queue", "دور اليوم"

    class Status(models.TextChoices):
        BOOKED = "booked", "محجوز"
        CHECKED_IN = "checked_in", "حاضر"
        CALLED = "called", "تم النداء"
        IN_CONSULTATION = "in_consultation", "عند الطبيب"
        DONE = "done", "انتهى"
        CANCELLED = "cancelled", "ملغى"
        NO_SHOW = "no_show", "لم يحضر"

    class Source(models.TextChoices):
        APP = "app", "التطبيق"
        WEB = "web", "الموقع"
        DESK = "desk", "الاستقبال"
        PHONE = "phone", "هاتف"
        WHATSAPP = "whatsapp", "واتساب"

    ACTIVE: ClassVar[tuple[str, ...]] = (
        Status.BOOKED,
        Status.CHECKED_IN,
        Status.CALLED,
        Status.IN_CONSULTATION,
    )

    patient = models.ForeignKey(Patient, on_delete=models.PROTECT, related_name="appointments")
    facility = models.ForeignKey(Facility, on_delete=models.PROTECT, related_name="appointments")
    doctor = models.ForeignKey(
        StaffMembership, on_delete=models.PROTECT, related_name="appointments"
    )
    service = models.ForeignKey(
        Service, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    kind = models.CharField(max_length=10, choices=Kind.choices)
    date = models.DateField()
    slot_start = models.TimeField(null=True, blank=True)
    slot_end = models.TimeField(null=True, blank=True)
    queue_number = models.PositiveIntegerField(null=True, blank=True)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.BOOKED)
    source = models.CharField(max_length=10, choices=Source.choices)
    booked_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, on_delete=models.PROTECT, related_name="+"
    )
    cancelled_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    cancel_reason = models.CharField(max_length=200, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    checked_in_at = models.DateTimeField(null=True, blank=True)
    called_at = models.DateTimeField(null=True, blank=True)
    started_at = models.DateTimeField(null=True, blank=True)
    finished_at = models.DateTimeField(null=True, blank=True)
    cancelled_at = models.DateTimeField(null=True, blank=True)
    client_op_id = models.UUIDField(null=True, blank=True, unique=True)
    # Place in the doctor's line for the day; set when the patient enters the line (on joining
    # today's queue, or on check-in for a scheduled visit). Lower goes first.
    queue_key = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering: ClassVar[list[str]] = ["date", "slot_start", "queue_number", "id"]
        indexes: ClassVar[list[models.Index]] = [
            models.Index(fields=["doctor", "date", "status"]),
            models.Index(fields=["facility", "date"]),
            models.Index(fields=["patient", "date"]),
        ]
        constraints: ClassVar[list[models.BaseConstraint]] = [
            # No double booking of one slot (overlaps of different lengths are checked under a
            # row lock in services.book_slot; this constraint is the last line of defence).
            models.UniqueConstraint(
                fields=["doctor", "date", "slot_start"],
                condition=models.Q(
                    kind="scheduled",
                    status__in=["booked", "checked_in", "called", "in_consultation"],
                ),
                name="one_active_booking_per_slot",
            ),
            # One active place per patient per doctor per day.
            models.UniqueConstraint(
                fields=["patient", "doctor", "date"],
                condition=models.Q(
                    status__in=["booked", "checked_in", "called", "in_consultation"]
                ),
                name="one_active_booking_per_patient_doctor_day",
            ),
            models.UniqueConstraint(
                fields=["doctor", "date", "queue_number"],
                condition=models.Q(queue_number__isnull=False),
                name="unique_queue_number",
            ),
            models.CheckConstraint(
                condition=models.Q(kind="queue")
                | models.Q(slot_start__isnull=False, slot_end__isnull=False),
                name="scheduled_has_slot",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.patient} with {self.doctor_id} on {self.date}"

    @property
    def is_active(self) -> bool:
        return self.status in self.ACTIVE


class DoctorQueue(models.Model):
    """One line per doctor per facility per day."""

    class Status(models.TextChoices):
        OPEN = "open", "مفتوح"
        PAUSED = "paused", "متوقف مؤقتًا"
        CLOSED = "closed", "مغلق"

    facility = models.ForeignKey(Facility, on_delete=models.CASCADE, related_name="queues")
    doctor = models.ForeignKey(StaffMembership, on_delete=models.CASCADE, related_name="queues")
    date = models.DateField()
    status = models.CharField(max_length=8, choices=Status.choices, default=Status.OPEN)
    last_number = models.PositiveIntegerField(default=0)
    current = models.ForeignKey(
        Appointment, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    version = models.PositiveIntegerField(default=0, help_text="Bumped on every change (ETag).")
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering: ClassVar[list[str]] = ["date", "doctor_id"]
        constraints: ClassVar[list[models.BaseConstraint]] = [
            models.UniqueConstraint(fields=["doctor", "date"], name="one_queue_per_doctor_day")
        ]

    def __str__(self) -> str:
        return f"queue {self.doctor_id} {self.date}"


class QueueEvent(models.Model):
    """History of every queue action; also makes offline sync idempotent (client_op_id)."""

    class Action(models.TextChoices):
        BOOK = "book", "حجز"
        JOIN = "join", "انضمام للطابور"
        CHECK_IN = "check_in", "تسجيل حضور"
        CALL = "call", "نداء"
        START = "start", "بدء الكشف"
        DONE = "done", "انتهاء"
        NO_SHOW = "no_show", "غياب"
        CANCEL = "cancel", "إلغاء"
        OPEN = "open", "فتح الطابور"
        PAUSE = "pause", "إيقاف مؤقت"
        CLOSE = "close", "إغلاق الطابور"

    queue = models.ForeignKey(DoctorQueue, on_delete=models.CASCADE, related_name="events")
    appointment = models.ForeignKey(
        Appointment, null=True, blank=True, on_delete=models.CASCADE, related_name="events"
    )
    action = models.CharField(max_length=10, choices=Action.choices)
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, on_delete=models.PROTECT, related_name="+"
    )
    at = models.DateTimeField()
    recorded_at = models.DateTimeField(auto_now_add=True)
    device_id = models.CharField(max_length=64, blank=True)
    client_op_id = models.UUIDField(null=True, blank=True, unique=True)
    client_ref = models.CharField(
        max_length=64, blank=True, help_text="Temporary id the offline device gave a walk-in."
    )

    class Meta:
        ordering: ClassVar[list[str]] = ["at", "id"]
        indexes: ClassVar[list[models.Index]] = [models.Index(fields=["device_id", "client_ref"])]

    def __str__(self) -> str:
        return f"{self.action} {self.appointment_id}"
