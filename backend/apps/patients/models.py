from typing import ClassVar

from django.conf import settings
from django.db import models

from apps.accounts.phone import validate_phone
from apps.core.text import normalize_arabic


class Patient(models.Model):
    """A person who receives care.

    - Self profile: `user` is set (the person signs in with their own phone).
    - Dependent: `user` is empty and `manager` is the account that acts for them (family account).
    - Walk-in/phone patient registered by a receptionist: neither may be set yet.
    """

    class Sex(models.TextChoices):
        MALE = "male", "ذكر"
        FEMALE = "female", "أنثى"

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="patient_profile",
    )
    manager = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="dependents",
    )
    relationship = models.CharField(max_length=40, blank=True, help_text="e.g. ابن، أم")
    full_name = models.CharField(max_length=150)
    name_normalized = models.CharField(max_length=150, db_index=True, editable=False)
    date_of_birth = models.DateField()
    sex = models.CharField(max_length=6, choices=Sex.choices)
    phone = models.CharField(max_length=16, blank=True, db_index=True, validators=[validate_phone])
    registered_by_facility = models.ForeignKey(
        "facilities.Facility",
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="registered_patients",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering: ClassVar[list[str]] = ["id"]
        constraints: ClassVar[list[models.BaseConstraint]] = [
            models.CheckConstraint(
                condition=~(models.Q(user__isnull=False) & models.Q(manager__isnull=False)),
                name="patient_self_or_dependent",
            )
        ]

    def __str__(self) -> str:
        return self.full_name

    def save(self, *args: object, **kwargs: object) -> None:
        self.name_normalized = normalize_arabic(self.full_name)
        super().save(*args, **kwargs)  # type: ignore[arg-type]


class PossibleDuplicate(models.Model):
    class Status(models.TextChoices):
        OPEN = "open", "قيد المراجعة"
        NOT_DUPLICATE = "not_duplicate", "ليس مكررًا"
        CONFIRMED = "confirmed", "مكرر مؤكد"

    patient_a = models.ForeignKey(Patient, on_delete=models.CASCADE, related_name="+")
    patient_b = models.ForeignKey(Patient, on_delete=models.CASCADE, related_name="+")
    reasons = models.JSONField(default=list)
    status = models.CharField(
        max_length=14, choices=Status.choices, default=Status.OPEN, db_index=True
    )
    resolved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    resolved_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering: ClassVar[list[str]] = ["-created_at"]
        constraints: ClassVar[list[models.BaseConstraint]] = [
            models.UniqueConstraint(fields=["patient_a", "patient_b"], name="unique_duplicate_pair")
        ]

    def __str__(self) -> str:
        return f"{self.patient_a_id} ~ {self.patient_b_id}"
