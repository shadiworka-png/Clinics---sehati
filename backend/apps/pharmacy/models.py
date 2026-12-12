"""Drug catalog, pharmacy stock, prescriptions and dispensing (SPEC Phase 6, §12)."""

from typing import Any, ClassVar

from django.conf import settings
from django.contrib.postgres.indexes import GinIndex
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

from apps.core.fields import EncryptedTextField
from apps.core.text import normalize_arabic


class Drug(models.Model):
    """A medicine at generic level (name, form, strength), with a few common trade names."""

    code = models.CharField(max_length=20, unique=True)
    generic_name = models.CharField(max_length=150)
    name_ar = models.CharField(max_length=150)
    form = models.CharField(max_length=40, help_text="e.g. أقراص، شراب")
    strength = models.CharField(max_length=60, blank=True)
    brands = models.CharField(max_length=200, blank=True, help_text="Comma separated")
    search_text = models.CharField(max_length=600, editable=False, db_index=True)
    is_active = models.BooleanField(default=True)
    controlled = models.BooleanField(
        default=False,
        help_text="Narcotic or psychotropic: dispensed in one go, after checking the ID.",
    )

    class Meta:
        ordering = ("name_ar", "strength")
        indexes: ClassVar[list[models.Index]] = [
            GinIndex(fields=["search_text"], name="drug_search_trgm", opclasses=["gin_trgm_ops"])
        ]

    def __str__(self) -> str:
        return f"{self.code} {self.name_ar}"

    def save(self, *args: Any, **kwargs: Any) -> None:
        self.code = self.code.strip().upper()
        self.search_text = search_text(
            self.code, self.name_ar, self.generic_name, self.brands, self.strength
        )
        super().save(*args, **kwargs)


def search_text(*parts: str) -> str:
    return normalize_arabic(" ".join(p for p in parts if p))


class PharmacyStock(models.Model):
    """What a pharmacy says it has. Three states, no quantities (SPEC §12)."""

    class Status(models.TextChoices):
        AVAILABLE = "available", "متوفر"
        LIMITED = "limited", "كمية محدودة"
        UNAVAILABLE = "unavailable", "غير متوفر"

    pharmacy = models.ForeignKey(
        "facilities.Facility", on_delete=models.CASCADE, related_name="stock"
    )
    drug = models.ForeignKey(Drug, on_delete=models.PROTECT, related_name="stock")
    status = models.CharField(max_length=12, choices=Status.choices)
    updated_at = models.DateTimeField(auto_now=True)
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, related_name="+"
    )

    class Meta:
        ordering = ("drug__name_ar",)
        constraints: ClassVar[list[models.BaseConstraint]] = [
            models.UniqueConstraint(fields=["pharmacy", "drug"], name="pharmacy_stock_unique")
        ]

    def __str__(self) -> str:
        return f"Stock {self.pharmacy_id}/{self.drug_id}"


class Prescription(models.Model):
    class Status(models.TextChoices):
        ACTIVE = "active", "سارية"
        PARTLY_DISPENSED = "partly_dispensed", "صُرف جزء منها"
        DISPENSED = "dispensed", "صُرفت"
        CANCELLED = "cancelled", "ملغاة"
        EXPIRED = "expired", "منتهية"

    patient = models.ForeignKey(
        "patients.Patient", on_delete=models.PROTECT, related_name="prescriptions"
    )
    doctor = models.ForeignKey(
        "staff.StaffMembership", on_delete=models.PROTECT, related_name="prescriptions"
    )
    facility = models.ForeignKey("facilities.Facility", on_delete=models.PROTECT, related_name="+")
    visit = models.ForeignKey(
        "records.Visit", on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )
    note = EncryptedTextField(blank=True)
    code = models.CharField(max_length=8, unique=True)
    status = models.CharField(
        max_length=16, choices=Status.choices, default=Status.ACTIVE, db_index=True
    )
    issued_at = models.DateTimeField(auto_now_add=True)
    valid_until = models.DateTimeField()

    class Meta:
        ordering = ("-issued_at", "-id")

    def __str__(self) -> str:  # ids only, never medical text
        return f"Prescription {self.pk}"


class PrescriptionItem(models.Model):
    prescription = models.ForeignKey(Prescription, on_delete=models.CASCADE, related_name="items")
    drug = models.ForeignKey(Drug, on_delete=models.PROTECT, related_name="+")
    dose = models.CharField(max_length=60, help_text="e.g. قرص واحد")
    frequency = models.CharField(max_length=60, help_text="e.g. 3 مرات يوميًا")
    duration = models.CharField(max_length=60, blank=True, help_text="e.g. 5 أيام")
    quantity = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(99)]
    )
    instructions = EncryptedTextField(blank=True)
    dispensed = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ("id",)
        constraints: ClassVar[list[models.BaseConstraint]] = [
            models.CheckConstraint(
                condition=models.Q(dispensed__lte=models.F("quantity")),
                name="rx_item_not_over_dispensed",
            )
        ]

    def __str__(self) -> str:
        return f"PrescriptionItem {self.pk}"

    @property
    def due(self) -> int:
        return self.quantity - self.dispensed


class Dispense(models.Model):
    """One visit to a pharmacy: what was handed over, by whom, when."""

    prescription = models.ForeignKey(
        Prescription, on_delete=models.PROTECT, related_name="dispenses"
    )
    pharmacy = models.ForeignKey("facilities.Facility", on_delete=models.PROTECT, related_name="+")
    pharmacist = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+"
    )
    at = models.DateTimeField(auto_now_add=True)
    note = EncryptedTextField(blank=True)
    id_checked = models.BooleanField(
        default=False, help_text="The pharmacist checked the receiver's ID (controlled medicines)."
    )

    class Meta:
        ordering = ("-at", "-id")

    def __str__(self) -> str:
        return f"Dispense {self.pk}"


class DispenseLine(models.Model):
    dispense = models.ForeignKey(Dispense, on_delete=models.CASCADE, related_name="lines")
    item = models.ForeignKey(PrescriptionItem, on_delete=models.PROTECT, related_name="lines")
    quantity = models.PositiveSmallIntegerField(validators=[MinValueValidator(1)])

    class Meta:
        ordering = ("id",)

    def __str__(self) -> str:
        return f"DispenseLine {self.pk}"


class PrescriptionTemplate(models.Model):
    """A doctor's saved list of items. Holds no patient data."""

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="prescription_templates"
    )
    name = models.CharField(max_length=80)
    items = models.JSONField(default=list, help_text="[{drug, dose, frequency, duration, ...}]")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("name",)

    def __str__(self) -> str:
        return self.name


class PrescriptionLookup(models.Model):
    """A pharmacy found the prescription by code and phone. Lets it open the prescription
    for a while (SPEC §12); dispensing keeps access for the pharmacy's history."""

    prescription = models.ForeignKey(Prescription, on_delete=models.CASCADE, related_name="lookups")
    pharmacy = models.ForeignKey("facilities.Facility", on_delete=models.CASCADE, related_name="+")
    by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ("-at",)

    def __str__(self) -> str:
        return f"PrescriptionLookup {self.pk}"
