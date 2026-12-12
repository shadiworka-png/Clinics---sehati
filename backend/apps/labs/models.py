"""Lab tests, lab prices, and orders from doctors to labs (SPEC Phase 5, §11)."""

from decimal import Decimal
from typing import Any, ClassVar

from django.conf import settings
from django.contrib.postgres.indexes import GinIndex
from django.core.validators import MinValueValidator
from django.db import models

from apps.core.fields import EncryptedTextField
from apps.core.text import normalize_arabic


class LabTest(models.Model):
    """A test in the catalog. Admins can add and edit; labs choose which ones they offer."""

    class ResultKind(models.TextChoices):
        NUMBER = "number", "رقم"
        TEXT = "text", "نص"
        FILE = "file", "ملف"

    code = models.CharField(max_length=20, unique=True)
    name_ar = models.CharField(max_length=150)
    name_en = models.CharField(max_length=150)
    sample = models.CharField(max_length=60, help_text="e.g. دم، بول")
    unit = models.CharField(max_length=30, blank=True)
    result_kind = models.CharField(
        max_length=6, choices=ResultKind.choices, default=ResultKind.NUMBER
    )
    low = models.DecimalField(max_digits=12, decimal_places=3, null=True, blank=True)
    high = models.DecimalField(max_digits=12, decimal_places=3, null=True, blank=True)
    normal_text = models.CharField(
        max_length=120, blank=True, help_text="Reference shown as text, e.g. سلبي"
    )
    search_text = models.CharField(max_length=500, editable=False, db_index=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ("name_ar",)
        indexes: ClassVar[list[models.Index]] = [
            GinIndex(fields=["search_text"], name="labtest_search_trgm", opclasses=["gin_trgm_ops"])
        ]

    def __str__(self) -> str:
        return f"{self.code} {self.name_ar}"

    def save(self, *args: Any, **kwargs: Any) -> None:
        self.code = self.code.strip().upper()
        self.search_text = normalize_arabic(f"{self.code} {self.name_ar} {self.name_en}")
        super().save(*args, **kwargs)


class LabOffer(models.Model):
    """A test a lab performs, with its price in YER."""

    lab = models.ForeignKey(
        "facilities.Facility", on_delete=models.CASCADE, related_name="lab_offers"
    )
    test = models.ForeignKey(LabTest, on_delete=models.PROTECT, related_name="offers")
    price = models.DecimalField(
        max_digits=12, decimal_places=0, validators=[MinValueValidator(Decimal(0))]
    )
    turnaround_hours = models.PositiveIntegerField(default=24)
    is_available = models.BooleanField(default=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("test__name_ar",)
        constraints: ClassVar[list[models.BaseConstraint]] = [
            models.UniqueConstraint(fields=["lab", "test"], name="lab_offer_unique")
        ]

    def __str__(self) -> str:
        return f"Offer {self.lab_id}/{self.test_id}"


class LabOrder(models.Model):
    """Tests a doctor asked for. The patient takes it to any lab that offers them."""

    class Status(models.TextChoices):
        ORDERED = "ordered", "بانتظار المختبر"
        RECEIVED = "received", "استلمه المختبر"
        SAMPLE_TAKEN = "sample_taken", "أُخذت العينة"
        IN_PROGRESS = "in_progress", "قيد التحليل"
        READY = "ready", "النتائج جاهزة"
        CANCELLED = "cancelled", "ملغى"
        EXPIRED = "expired", "منتهي"

    class Priority(models.TextChoices):
        ROUTINE = "routine", "عادي"
        URGENT = "urgent", "عاجل"

    patient = models.ForeignKey(
        "patients.Patient", on_delete=models.PROTECT, related_name="lab_orders"
    )
    doctor = models.ForeignKey(
        "staff.StaffMembership", on_delete=models.PROTECT, related_name="lab_orders"
    )
    facility = models.ForeignKey("facilities.Facility", on_delete=models.PROTECT, related_name="+")
    visit = models.ForeignKey(
        "records.Visit", on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )
    note = EncryptedTextField(blank=True)
    priority = models.CharField(max_length=8, choices=Priority.choices, default=Priority.ROUTINE)
    lab = models.ForeignKey(
        "facilities.Facility",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="received_lab_orders",
    )
    code = models.CharField(max_length=8, unique=True)
    status = models.CharField(
        max_length=12, choices=Status.choices, default=Status.ORDERED, db_index=True
    )
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField()
    received_at = models.DateTimeField(null=True, blank=True)
    ready_at = models.DateTimeField(null=True, blank=True)
    corrected_at = models.DateTimeField(null=True, blank=True)
    report = models.ForeignKey(
        "records.Attachment", on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )

    class Meta:
        ordering = ("-created_at", "-id")

    def __str__(self) -> str:  # ids only, never medical text
        return f"LabOrder {self.pk}"


class LabOrderItem(models.Model):
    """One test in an order, and its result once the lab enters it."""

    class Flag(models.TextChoices):
        LOW = "low", "منخفض"
        NORMAL = "normal", "طبيعي"
        HIGH = "high", "مرتفع"
        NONE = "", "—"

    order = models.ForeignKey(LabOrder, on_delete=models.CASCADE, related_name="items")
    test = models.ForeignKey(LabTest, on_delete=models.PROTECT, related_name="+")
    price = models.DecimalField(max_digits=12, decimal_places=0, null=True, blank=True)
    value = EncryptedTextField(blank=True)
    flag = models.CharField(max_length=6, choices=Flag.choices, blank=True, default="")
    entered_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )
    entered_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ("id",)
        constraints: ClassVar[list[models.BaseConstraint]] = [
            models.UniqueConstraint(fields=["order", "test"], name="lab_order_item_unique")
        ]

    def __str__(self) -> str:
        return f"LabOrderItem {self.pk}"


class LabOrderEvent(models.Model):
    """Status history of an order, including result corrections (old values kept here)."""

    order = models.ForeignKey(LabOrder, on_delete=models.CASCADE, related_name="events")
    status = models.CharField(max_length=12, choices=LabOrder.Status.choices)
    kind = models.CharField(max_length=20, default="status", help_text="status or correction")
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )
    note = EncryptedTextField(blank=True)
    previous = EncryptedTextField(blank=True, help_text="JSON of corrected values")
    at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("at", "id")

    def __str__(self) -> str:
        return f"LabOrderEvent {self.pk}"
