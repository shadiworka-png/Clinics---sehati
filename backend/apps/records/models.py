"""Unified medical record and consent (SPEC Phase 4, decisions in §10).

All free text is encrypted at rest (EncryptedTextField). ICD-10 codes and dates stay plain so
records can be filtered and, in Phase 7, counted anonymously by district.
"""

from typing import Any, ClassVar

from django.conf import settings
from django.contrib.postgres.indexes import GinIndex
from django.db import models
from django.db.models import Q

from apps.core.fields import EncryptedTextField
from apps.core.text import normalize_arabic


class Icd10Code(models.Model):
    """An ICD-10 diagnosis with Arabic and English labels. Admins can add and edit codes."""

    code = models.CharField(max_length=8, unique=True)
    label_ar = models.CharField(max_length=200)
    label_en = models.CharField(max_length=200)
    search_text = models.CharField(max_length=500, editable=False, db_index=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ("code",)
        indexes: ClassVar[list[models.Index]] = [
            GinIndex(fields=["search_text"], name="icd10_search_trgm", opclasses=["gin_trgm_ops"])
        ]

    def __str__(self) -> str:
        return f"{self.code} {self.label_ar}"

    def save(self, *args: Any, **kwargs: Any) -> None:
        self.code = self.code.strip().upper()
        self.search_text = normalize_arabic(f"{self.code} {self.label_ar} {self.label_en}")
        super().save(*args, **kwargs)


class MedicalProfile(models.Model):
    """Lasting facts about a patient that every doctor should see first."""

    class BloodType(models.TextChoices):
        UNKNOWN = "", "غير معروف"
        A_POS = "A+", "A+"
        A_NEG = "A-", "A-"
        B_POS = "B+", "B+"
        B_NEG = "B-", "B-"
        AB_POS = "AB+", "AB+"
        AB_NEG = "AB-", "AB-"
        O_POS = "O+", "O+"
        O_NEG = "O-", "O-"

    patient = models.OneToOneField(
        "patients.Patient", on_delete=models.PROTECT, related_name="medical_profile"
    )
    blood_type = models.CharField(max_length=3, choices=BloodType.choices, blank=True)
    chronic_conditions = EncryptedTextField(blank=True)
    allergies = EncryptedTextField(blank=True)
    medications = EncryptedTextField(blank=True, help_text="Current long-term medicines")
    updated_at = models.DateTimeField(auto_now=True)
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, related_name="+"
    )

    def __str__(self) -> str:  # ids only, never medical text
        return f"MedicalProfile {self.pk}"


class Visit(models.Model):
    """One consultation, written by the doctor. Never deleted; edits are versioned."""

    patient = models.ForeignKey("patients.Patient", on_delete=models.PROTECT, related_name="visits")
    facility = models.ForeignKey("facilities.Facility", on_delete=models.PROTECT, related_name="+")
    doctor = models.ForeignKey("staff.StaffMembership", on_delete=models.PROTECT, related_name="+")
    appointment = models.ForeignKey(
        "booking.Appointment", on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    visit_date = models.DateField()
    complaint = EncryptedTextField(blank=True)
    examination = EncryptedTextField(blank=True)
    plan = EncryptedTextField(blank=True)
    follow_up_date = models.DateField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    edit_count = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ("-visit_date", "-id")
        indexes: ClassVar[list[models.Index]] = [
            models.Index(fields=["patient", "-visit_date"], name="visit_patient_date")
        ]

    def __str__(self) -> str:  # ids only, never medical text
        return f"Visit {self.pk}"


class VisitVersion(models.Model):
    """The visit as it was before an edit (encrypted JSON snapshot)."""

    visit = models.ForeignKey(Visit, on_delete=models.PROTECT, related_name="versions")
    snapshot = EncryptedTextField()
    edited_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self) -> str:  # ids only, never medical text
        return f"VisitVersion {self.pk}"


class Addendum(models.Model):
    """A note added to a visit after the 24-hour edit window."""

    visit = models.ForeignKey(Visit, on_delete=models.PROTECT, related_name="addenda")
    text = EncryptedTextField()
    doctor = models.ForeignKey("staff.StaffMembership", on_delete=models.PROTECT, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("created_at", "id")

    def __str__(self) -> str:  # ids only, never medical text
        return f"Addendum {self.pk}"


class Diagnosis(models.Model):
    visit = models.ForeignKey(Visit, on_delete=models.PROTECT, related_name="diagnoses")
    code = models.ForeignKey(Icd10Code, on_delete=models.PROTECT, related_name="+")
    is_primary = models.BooleanField(default=False)
    note = EncryptedTextField(blank=True)

    class Meta:
        ordering = ("-is_primary", "id")
        constraints: ClassVar[list[models.BaseConstraint]] = [
            models.UniqueConstraint(fields=["visit", "code"], name="diagnosis_once_per_visit"),
            models.UniqueConstraint(
                fields=["visit"], condition=Q(is_primary=True), name="one_primary_diagnosis"
            ),
        ]

    def __str__(self) -> str:  # ids only, never medical text
        return f"Diagnosis {self.pk}"


class Attachment(models.Model):
    """A medical file (report, image, scan), encrypted before storage."""

    patient = models.ForeignKey(
        "patients.Patient", on_delete=models.PROTECT, related_name="attachments"
    )
    visit = models.ForeignKey(
        Visit, on_delete=models.PROTECT, null=True, blank=True, related_name="attachments"
    )
    facility = models.ForeignKey(
        "facilities.Facility", on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )
    title = EncryptedTextField()
    storage_key = models.CharField(max_length=255)
    content_type = models.CharField(max_length=50)
    size = models.PositiveIntegerField()
    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+"
    )
    by_patient = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-created_at", "-id")

    def __str__(self) -> str:  # ids only, never medical text
        return f"Attachment {self.pk}"


class Consent(models.Model):
    """The patient lets one facility (all its doctors) or one doctor read the whole record."""

    class Method(models.TextChoices):
        APP = "app", "من التطبيق"
        WEB = "web", "من الموقع"
        SMS = "sms", "برمز رسالة نصية"

    patient = models.ForeignKey(
        "patients.Patient", on_delete=models.PROTECT, related_name="consents"
    )
    facility = models.ForeignKey("facilities.Facility", on_delete=models.PROTECT, related_name="+")
    doctor = models.ForeignKey(
        "staff.StaffMembership",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="+",
        help_text="Empty: every doctor of the facility",
    )
    method = models.CharField(max_length=3, choices=Method.choices)
    granted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="+",
        help_text="The patient's account; empty when given by SMS code at the clinic",
    )
    starts_at = models.DateTimeField()
    ends_at = models.DateTimeField(null=True, blank=True, help_text="Empty: until revoked")
    revoked_at = models.DateTimeField(null=True, blank=True)
    revoked_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )

    class Meta:
        ordering = ("-starts_at", "-id")
        indexes: ClassVar[list[models.Index]] = [
            models.Index(fields=["patient", "facility"], name="consent_patient_facility")
        ]

    def __str__(self) -> str:  # ids only, never medical text
        return f"Consent {self.pk}"


class ConsentRequest(models.Model):
    """A doctor asks to read the record; the patient answers in the app or with an SMS code."""

    class Scope(models.TextChoices):
        FACILITY = "facility", "هذه المنشأة"
        DOCTOR = "doctor", "هذا الطبيب فقط"

    class Duration(models.TextChoices):
        UNTIL_REVOKED = "until_revoked", "حتى ألغيها"
        VISIT = "visit", "لهذه الزيارة فقط (24 ساعة)"

    class Status(models.TextChoices):
        PENDING = "pending", "بانتظار الرد"
        ACCEPTED = "accepted", "قُبل"
        DECLINED = "declined", "رُفض"
        EXPIRED = "expired", "انتهت صلاحيته"

    patient = models.ForeignKey("patients.Patient", on_delete=models.PROTECT, related_name="+")
    facility = models.ForeignKey("facilities.Facility", on_delete=models.PROTECT, related_name="+")
    doctor = models.ForeignKey("staff.StaffMembership", on_delete=models.PROTECT, related_name="+")
    scope = models.CharField(max_length=8, choices=Scope.choices, default=Scope.FACILITY)
    duration = models.CharField(
        max_length=13, choices=Duration.choices, default=Duration.UNTIL_REVOKED
    )
    status = models.CharField(max_length=8, choices=Status.choices, default=Status.PENDING)
    code_hash = models.CharField(max_length=128, blank=True)
    attempts = models.PositiveSmallIntegerField(default=0)
    sent_to = models.CharField(max_length=16, blank=True)
    expires_at = models.DateTimeField()
    created_at = models.DateTimeField(auto_now_add=True)
    answered_at = models.DateTimeField(null=True, blank=True)
    consent = models.OneToOneField(
        Consent, on_delete=models.PROTECT, null=True, blank=True, related_name="request"
    )

    def __str__(self) -> str:  # ids only, never medical text
        return f"ConsentRequest {self.pk}"


class EmergencyAccess(models.Model):
    """'Break glass': read-only access for 24 hours with a written reason, always reviewed."""

    class Review(models.TextChoices):
        PENDING = "pending", "بانتظار المراجعة"
        JUSTIFIED = "justified", "مبرر"
        NOT_JUSTIFIED = "not_justified", "غير مبرر"

    patient = models.ForeignKey("patients.Patient", on_delete=models.PROTECT, related_name="+")
    facility = models.ForeignKey("facilities.Facility", on_delete=models.PROTECT, related_name="+")
    doctor = models.ForeignKey("staff.StaffMembership", on_delete=models.PROTECT, related_name="+")
    reason = EncryptedTextField()
    starts_at = models.DateTimeField()
    ends_at = models.DateTimeField()
    review = models.CharField(max_length=13, choices=Review.choices, default=Review.PENDING)
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)
    review_note = EncryptedTextField(blank=True)

    class Meta:
        ordering = ("-starts_at", "-id")

    def __str__(self) -> str:  # ids only, never medical text
        return f"EmergencyAccess {self.pk}"


class VisitTemplate(models.Model):
    """A doctor's own prefilled visit text. Holds no patient data."""

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="visit_templates"
    )
    name = models.CharField(max_length=100)
    complaint = models.TextField(blank=True)
    examination = models.TextField(blank=True)
    plan = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("name", "id")
        constraints: ClassVar[list[models.BaseConstraint]] = [
            models.UniqueConstraint(fields=["owner", "name"], name="template_name_per_doctor")
        ]

    def __str__(self) -> str:  # ids only, never medical text
        return f"VisitTemplate {self.pk}"
