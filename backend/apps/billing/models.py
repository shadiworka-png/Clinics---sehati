"""Invoices, payments, plans and subscriptions (SPEC Phase 7, §13). Amounts are whole YER."""

from typing import ClassVar

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

MAX_YER = 100_000_000


class InvoiceCounter(models.Model):
    """The last number used by a facility in a year. Locked while numbering: no gaps, no repeats."""

    facility = models.ForeignKey("facilities.Facility", on_delete=models.CASCADE, related_name="+")
    year = models.PositiveSmallIntegerField()
    last = models.PositiveIntegerField(default=0)

    class Meta:
        constraints: ClassVar[list[models.BaseConstraint]] = [
            models.UniqueConstraint(fields=["facility", "year"], name="invoice_counter_unique")
        ]

    def __str__(self) -> str:
        return f"{self.facility_id}-{self.year}: {self.last}"


class Invoice(models.Model):
    class Status(models.TextChoices):
        DRAFT = "draft", "مسودة"
        ISSUED = "issued", "صادرة"
        PARTLY_PAID = "partly_paid", "مدفوعة جزئيًا"
        PAID = "paid", "مدفوعة"
        VOID = "void", "ملغاة"

    facility = models.ForeignKey(
        "facilities.Facility", on_delete=models.PROTECT, related_name="invoices"
    )
    patient = models.ForeignKey(
        "patients.Patient", on_delete=models.PROTECT, null=True, blank=True, related_name="invoices"
    )
    customer_name = models.CharField(max_length=150)
    customer_phone = models.CharField(max_length=16, blank=True)
    number = models.CharField(max_length=30, blank=True, db_index=True)
    status = models.CharField(
        max_length=12, choices=Status.choices, default=Status.DRAFT, db_index=True
    )
    total = models.PositiveIntegerField(default=0)
    paid = models.IntegerField(default=0)
    appointment = models.ForeignKey(
        "booking.Appointment", on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )
    lab_order = models.ForeignKey(
        "labs.LabOrder", on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    issued_at = models.DateTimeField(null=True, blank=True, db_index=True)
    issued_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )
    void_reason = models.CharField(max_length=300, blank=True)

    class Meta:
        ordering = ("-created_at", "-id")
        constraints: ClassVar[list[models.BaseConstraint]] = [
            models.UniqueConstraint(
                fields=["facility", "number"],
                condition=~models.Q(number=""),
                name="invoice_number_unique",
            ),
            models.CheckConstraint(
                condition=models.Q(paid__lte=models.F("total")), name="invoice_not_overpaid"
            ),
        ]

    def __str__(self) -> str:
        return f"Invoice {self.number or self.pk}"

    @property
    def balance(self) -> int:
        return self.total - self.paid


class InvoiceLine(models.Model):
    invoice = models.ForeignKey(Invoice, on_delete=models.CASCADE, related_name="lines")
    description = models.CharField(max_length=200)
    quantity = models.PositiveSmallIntegerField(
        default=1, validators=[MinValueValidator(1), MaxValueValidator(999)]
    )
    unit_price = models.IntegerField(
        validators=[MinValueValidator(-MAX_YER), MaxValueValidator(MAX_YER)],
        help_text="Whole YER; negative only for an owner's discount line",
    )
    total = models.IntegerField()
    service = models.ForeignKey(
        "facilities.Service", on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )

    class Meta:
        ordering = ("id",)

    def __str__(self) -> str:
        return f"InvoiceLine {self.pk}"


class Payment(models.Model):
    class Method(models.TextChoices):
        CASH = "cash", "نقدًا"
        WALLET = "wallet", "محفظة إلكترونية"

    class Status(models.TextChoices):
        PENDING = "pending", "قيد الانتظار"
        SUCCEEDED = "succeeded", "ناجحة"
        FAILED = "failed", "فشلت"

    invoice = models.ForeignKey(Invoice, on_delete=models.PROTECT, related_name="payments")
    amount = models.IntegerField(help_text="Whole YER; negative for a refund")
    method = models.CharField(max_length=8, choices=Method.choices)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.SUCCEEDED)
    provider = models.CharField(max_length=30, blank=True)
    reference = models.CharField(max_length=64, blank=True)
    note = models.CharField(max_length=300, blank=True)
    receipt_number = models.CharField(max_length=40, blank=True)
    received_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ("created_at", "id")
        constraints: ClassVar[list[models.BaseConstraint]] = [
            models.UniqueConstraint(
                fields=["provider", "reference"],
                condition=~models.Q(reference=""),
                name="payment_reference_unique",
            )
        ]

    def __str__(self) -> str:
        return f"Payment {self.pk}"


class Plan(models.Model):
    name = models.CharField(max_length=80, unique=True)
    monthly_price = models.PositiveIntegerField(validators=[MaxValueValidator(MAX_YER)])
    max_doctors = models.PositiveSmallIntegerField(default=5)
    max_staff = models.PositiveSmallIntegerField(default=10)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ("monthly_price", "name")

    def __str__(self) -> str:
        return self.name


class Subscription(models.Model):
    facility = models.ForeignKey(
        "facilities.Facility", on_delete=models.CASCADE, related_name="subscriptions"
    )
    plan = models.ForeignKey(Plan, on_delete=models.PROTECT, related_name="subscriptions")
    starts_on = models.DateField()
    ends_on = models.DateField()
    monthly_price = models.PositiveIntegerField(help_text="Fixed when the subscription is made")
    note = models.CharField(max_length=300, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-starts_on", "-id")
        constraints: ClassVar[list[models.BaseConstraint]] = [
            models.CheckConstraint(
                condition=models.Q(ends_on__gte=models.F("starts_on")), name="subscription_dates"
            )
        ]

    def __str__(self) -> str:
        return f"Subscription {self.pk}"
