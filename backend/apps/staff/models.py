from itertools import pairwise
from typing import ClassVar

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models

from apps.facilities.models import Facility, Specialty


class Role(models.TextChoices):
    OWNER = "owner", "مالك المنشأة"
    RECEPTIONIST = "receptionist", "موظف استقبال"
    DOCTOR = "doctor", "طبيب"
    LAB_STAFF = "lab_staff", "موظف مختبر"
    PHARMACIST = "pharmacist", "صيدلاني"


# Which staff roles each facility kind may have (owner is always allowed).
ROLES_BY_KIND: dict[str, set[str]] = {
    Facility.Kind.CLINIC: {Role.OWNER, Role.RECEPTIONIST, Role.DOCTOR},
    Facility.Kind.LAB: {Role.OWNER, Role.RECEPTIONIST, Role.LAB_STAFF},
    Facility.Kind.PHARMACY: {Role.OWNER, Role.PHARMACIST},
}


class StaffMembership(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="memberships"
    )
    facility = models.ForeignKey(Facility, on_delete=models.CASCADE, related_name="memberships")
    role = models.CharField(max_length=16, choices=Role.choices)
    is_active = models.BooleanField(default=True)
    added_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, on_delete=models.PROTECT, related_name="+"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering: ClassVar[list[str]] = ["facility_id", "role", "id"]
        constraints: ClassVar[list[models.BaseConstraint]] = [
            models.UniqueConstraint(
                fields=["user", "facility", "role"],
                condition=models.Q(is_active=True),
                name="unique_active_membership",
            )
        ]

    def __str__(self) -> str:
        return f"{self.user} @ {self.facility} ({self.role})"


class Doctor(models.Model):
    """Professional profile, shared across every facility the doctor works in."""

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="doctor_profile"
    )
    license_number = models.CharField(max_length=50, blank=True)
    bio = models.TextField(blank=True, max_length=1000)
    specialties = models.ManyToManyField(Specialty, blank=True, related_name="doctors")

    def __str__(self) -> str:
        return str(self.user)


class WorkingHours(models.Model):
    class Weekday(models.IntegerChoices):
        SATURDAY = 0, "السبت"
        SUNDAY = 1, "الأحد"
        MONDAY = 2, "الاثنين"
        TUESDAY = 3, "الثلاثاء"
        WEDNESDAY = 4, "الأربعاء"
        THURSDAY = 5, "الخميس"
        FRIDAY = 6, "الجمعة"

    membership = models.ForeignKey(
        StaffMembership, on_delete=models.CASCADE, related_name="working_hours"
    )
    weekday = models.PositiveSmallIntegerField(choices=Weekday.choices)
    start_time = models.TimeField()
    end_time = models.TimeField()

    class Meta:
        ordering: ClassVar[list[str]] = ["weekday", "start_time"]
        verbose_name_plural = "working hours"
        constraints: ClassVar[list[models.BaseConstraint]] = [
            models.CheckConstraint(
                condition=models.Q(end_time__gt=models.F("start_time")),
                name="working_hours_end_after_start",
            )
        ]

    def __str__(self) -> str:
        return f"{self.get_weekday_display()} {self.start_time}-{self.end_time}"


def validate_no_overlap(slots: list[tuple[int, object, object]]) -> None:
    """slots: (weekday, start, end). Raises ValidationError on overlap or end <= start."""
    by_day: dict[int, list[tuple[object, object]]] = {}
    for weekday, start, end in slots:
        if end <= start:  # type: ignore[operator]
            raise ValidationError("وقت النهاية يجب أن يكون بعد وقت البداية")
        by_day.setdefault(weekday, []).append((start, end))
    for ranges in by_day.values():
        ranges.sort(key=lambda r: r[0])  # type: ignore[arg-type,return-value]
        for (_, prev_end), (next_start, _) in pairwise(ranges):
            if next_start < prev_end:  # type: ignore[operator]
                raise ValidationError("فترات الدوام متداخلة")
