from typing import ClassVar

from django.conf import settings
from django.contrib.postgres.indexes import GinIndex
from django.core.validators import MaxValueValidator, MinValueValidator, RegexValidator
from django.db import models

from apps.core.text import normalize_arabic


class District(models.Model):
    """Administrative district (مديرية). Seeded with the 23 districts of Taiz Governorate."""

    name = models.CharField(max_length=80, unique=True)
    governorate = models.CharField(max_length=80, default="تعز")

    class Meta:
        ordering: ClassVar[list[str]] = ["name"]

    def __str__(self) -> str:
        return self.name


class Specialty(models.Model):
    name = models.CharField(max_length=80, unique=True)
    name_normalized = models.CharField(max_length=80, db_index=True, editable=False)

    class Meta:
        ordering: ClassVar[list[str]] = ["name"]
        verbose_name_plural = "specialties"
        indexes: ClassVar[list[models.Index]] = [
            GinIndex(
                fields=["name_normalized"], name="specialty_name_trgm", opclasses=["gin_trgm_ops"]
            )
        ]

    def __str__(self) -> str:
        return self.name

    def save(self, *args: object, **kwargs: object) -> None:
        self.name_normalized = normalize_arabic(self.name)
        super().save(*args, **kwargs)  # type: ignore[arg-type]


landline_validator = RegexValidator(r"^\+?\d{6,15}$", "رقم الهاتف غير صحيح")


class Facility(models.Model):
    class Kind(models.TextChoices):
        CLINIC = "clinic", "عيادة"
        LAB = "lab", "مختبر"
        PHARMACY = "pharmacy", "صيدلية"

    class Status(models.TextChoices):
        PENDING = "pending", "قيد المراجعة"
        NEEDS_INFO = "needs_info", "مطلوب معلومات"
        APPROVED = "approved", "معتمدة"
        REJECTED = "rejected", "مرفوضة"
        SUSPENDED = "suspended", "موقوفة"

    kind = models.CharField(max_length=10, choices=Kind.choices)
    name = models.CharField(max_length=150)
    name_normalized = models.CharField(max_length=150, db_index=True, editable=False)
    district = models.ForeignKey(District, on_delete=models.PROTECT, related_name="facilities")
    address = models.CharField(max_length=255)
    landmark = models.CharField(
        max_length=150, blank=True, help_text="Nearby landmark, e.g. جوار مستشفى الثورة"
    )
    phone = models.CharField(max_length=16, validators=[landline_validator])
    description = models.TextField(blank=True, max_length=1000)
    status = models.CharField(
        max_length=12, choices=Status.choices, default=Status.PENDING, db_index=True
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="registered_facilities"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    approved_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering: ClassVar[list[str]] = ["-created_at"]
        verbose_name_plural = "facilities"
        indexes: ClassVar[list[models.Index]] = [
            GinIndex(
                fields=["name_normalized"], name="facility_name_trgm", opclasses=["gin_trgm_ops"]
            )
        ]

    def __str__(self) -> str:
        return self.name

    def save(self, *args: object, **kwargs: object) -> None:
        self.name_normalized = normalize_arabic(self.name)
        super().save(*args, **kwargs)  # type: ignore[arg-type]

    @property
    def is_approved(self) -> bool:
        return self.status == self.Status.APPROVED


class FacilityLicense(models.Model):
    """A license document. The file is stored encrypted (see apps.core.files)."""

    facility = models.ForeignKey(Facility, on_delete=models.CASCADE, related_name="licenses")
    storage_name = models.CharField(max_length=255, editable=False)
    original_name = models.CharField(max_length=255)
    content_type = models.CharField(max_length=40)
    size = models.PositiveIntegerField()
    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+"
    )
    uploaded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering: ClassVar[list[str]] = ["-uploaded_at"]

    def __str__(self) -> str:
        return self.original_name


class FacilityReview(models.Model):
    class Decision(models.TextChoices):
        APPROVED = "approved", "موافقة"
        REJECTED = "rejected", "رفض"
        INFO_REQUESTED = "info_requested", "طلب معلومات"

    facility = models.ForeignKey(Facility, on_delete=models.CASCADE, related_name="reviews")
    reviewer = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+"
    )
    decision = models.CharField(max_length=16, choices=Decision.choices)
    message = models.TextField(blank=True, max_length=1000)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering: ClassVar[list[str]] = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.facility_id} {self.decision}"


class Service(models.Model):
    """A priced service. Prices are whole Yemeni Rials; no currency conversion anywhere."""

    facility = models.ForeignKey(Facility, on_delete=models.CASCADE, related_name="services")
    name = models.CharField(max_length=120)
    specialty = models.ForeignKey(
        Specialty, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    price_yer = models.PositiveIntegerField(validators=[MaxValueValidator(100_000_000)])
    duration_minutes = models.PositiveSmallIntegerField(
        default=15, validators=[MinValueValidator(5), MaxValueValidator(480)]
    )
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering: ClassVar[list[str]] = ["name"]
        constraints: ClassVar[list[models.BaseConstraint]] = [
            models.UniqueConstraint(fields=["facility", "name"], name="unique_service_name"),
        ]

    def __str__(self) -> str:
        return self.name
