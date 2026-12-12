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


class ServiceType(models.TextChoices):
    """What an invoice is for; the platform's commission is set per type (SPEC §15)."""

    BOOKING = "booking", "الحجوزات والمواعيد"
    CLINIC_SERVICE = "clinic_service", "خدمات العيادات الأخرى"
    LAB = "lab", "المختبرات"
    PHARMACY = "pharmacy", "الصيدليات"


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
    service_type = models.CharField(
        max_length=16, choices=ServiceType.choices, default=ServiceType.CLINIC_SERVICE
    )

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
    is_platform_fee = models.BooleanField(
        default=False, help_text="The platform's fee, added when the patient bears the commission"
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


class CommissionRule(models.Model):
    """The platform's cut of one service type: a default (no facility) or one facility's override.

    A rule never changes once made, so past invoices keep their meaning. To change a rate,
    add a new rule from a later date; to stop one, end it.
    """

    class BorneBy(models.TextChoices):
        FACILITY = "facility", "المنشأة (تُخصم من دخلها)"
        PATIENT = "patient", "المريض (تُضاف إلى الفاتورة)"

    facility = models.ForeignKey(
        "facilities.Facility",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="commission_rules",
        help_text="Empty for the platform default",
    )
    service_type = models.CharField(max_length=16, choices=ServiceType.choices)
    percent = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        validators=[MinValueValidator(0), MaxValueValidator(100)],
    )
    fixed_fee = models.PositiveIntegerField(default=0, validators=[MaxValueValidator(MAX_YER)])
    max_fee = models.PositiveIntegerField(
        null=True, blank=True, validators=[MaxValueValidator(MAX_YER)], help_text="Cap; empty: none"
    )
    borne_by = models.CharField(max_length=10, choices=BorneBy.choices, default=BorneBy.FACILITY)
    effective_from = models.DateField()
    ends_on = models.DateField(null=True, blank=True)
    note = models.CharField(max_length=300, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("service_type", "-effective_from", "-id")
        constraints: ClassVar[list[models.BaseConstraint]] = [
            models.UniqueConstraint(
                fields=["facility", "service_type", "effective_from"],
                nulls_distinct=False,
                name="commission_rule_unique_start",
            ),
            models.CheckConstraint(
                condition=models.Q(ends_on__isnull=True)
                | models.Q(ends_on__gte=models.F("effective_from")),
                name="commission_rule_dates",
            ),
        ]

    def __str__(self) -> str:
        return f"CommissionRule {self.pk}"


class InvoiceCommission(models.Model):
    """The commission fixed when an invoice is issued: the rule's terms are copied, not linked."""

    invoice = models.OneToOneField(Invoice, on_delete=models.CASCADE, related_name="commission")
    facility = models.ForeignKey("facilities.Facility", on_delete=models.PROTECT, related_name="+")
    service_type = models.CharField(max_length=16, choices=ServiceType.choices)
    rule = models.ForeignKey(
        CommissionRule, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    base = models.IntegerField(help_text="Invoice amount the percent applies to (fee excluded)")
    percent = models.DecimalField(max_digits=5, decimal_places=2, default=0)
    fixed_fee = models.PositiveIntegerField(default=0)
    max_fee = models.PositiveIntegerField(null=True, blank=True)
    borne_by = models.CharField(max_length=10, choices=CommissionRule.BorneBy.choices)
    amount = models.PositiveIntegerField()
    created_at = models.DateTimeField(auto_now_add=True)
    statement = models.ForeignKey(
        "SettlementStatement",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="commissions",
    )

    class Meta:
        ordering = ("-created_at", "-id")

    def __str__(self) -> str:
        return f"InvoiceCommission {self.invoice_id}"


class SettlementMethod(models.TextChoices):
    CASH = "cash", "نقدًا"
    BANK = "bank_transfer", "تحويل بنكي"
    WALLET = "wallet", "محفظة إلكترونية"
    REMITTANCE = "remittance", "حوالة عبر صرافة"
    OFFSET = "offset", "خصم من مستحقات المنشأة"


class SettlementTerms(models.Model):
    """How a facility pays the platform its commission, as agreed with the owner of the platform."""

    class Period(models.TextChoices):
        WEEKLY = "weekly", "أسبوعيًا"
        MONTHLY = "monthly", "شهريًا"
        QUARTERLY = "quarterly", "كل ثلاثة أشهر"
        MANUAL = "manual", "حسب الاتفاق (يدويًا)"

    facility = models.OneToOneField(
        "facilities.Facility", on_delete=models.CASCADE, related_name="settlement_terms"
    )
    period = models.CharField(max_length=10, choices=Period.choices, default=Period.MONTHLY)
    method = models.CharField(
        max_length=14, choices=SettlementMethod.choices, default=SettlementMethod.CASH
    )
    due_days = models.PositiveSmallIntegerField(
        default=7, validators=[MaxValueValidator(90)], help_text="Days to pay after a statement"
    )
    payment_details = models.CharField(
        max_length=300, blank=True, help_text="Account, wallet number or agent, as agreed"
    )
    note = models.CharField(max_length=300, blank=True)
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+"
    )
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self) -> str:
        return f"SettlementTerms {self.facility_id}"


class SettlementStatement(models.Model):
    """What a facility owes the platform for invoices issued up to a day."""

    class Status(models.TextChoices):
        OPEN = "open", "غير مسدد"
        PARTLY_PAID = "partly_paid", "مسدد جزئيًا"
        PAID = "paid", "مسدد"

    facility = models.ForeignKey(
        "facilities.Facility", on_delete=models.PROTECT, related_name="settlements"
    )
    number = models.CharField(max_length=30, unique=True)
    period_start = models.DateField()
    period_end = models.DateField()
    invoices = models.PositiveIntegerField(default=0)
    billed = models.PositiveIntegerField(default=0)
    amount = models.PositiveIntegerField()
    paid = models.PositiveIntegerField(default=0)
    status = models.CharField(
        max_length=12, choices=Status.choices, default=Status.OPEN, db_index=True
    )
    method = models.CharField(max_length=14, choices=SettlementMethod.choices)
    due_on = models.DateField()
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-period_end", "-id")
        constraints: ClassVar[list[models.BaseConstraint]] = [
            models.CheckConstraint(
                condition=models.Q(paid__lte=models.F("amount")), name="settlement_not_overpaid"
            ),
        ]

    def __str__(self) -> str:
        return self.number

    @property
    def balance(self) -> int:
        return self.amount - self.paid


class SettlementPayment(models.Model):
    statement = models.ForeignKey(
        SettlementStatement, on_delete=models.PROTECT, related_name="payments"
    )
    amount = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    method = models.CharField(max_length=14, choices=SettlementMethod.choices)
    reference = models.CharField(max_length=64, blank=True)
    paid_on = models.DateField()
    note = models.CharField(max_length=300, blank=True)
    recorded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("paid_on", "id")

    def __str__(self) -> str:
        return f"SettlementPayment {self.pk}"
