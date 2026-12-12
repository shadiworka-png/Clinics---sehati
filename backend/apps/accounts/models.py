from typing import Any, ClassVar

from django.conf import settings
from django.contrib.auth.models import AbstractBaseUser, BaseUserManager, PermissionsMixin
from django.contrib.postgres.indexes import GinIndex
from django.db import models
from django.utils import timezone

from apps.core.fields import EncryptedTextField
from apps.core.text import normalize_arabic

from .phone import normalize_phone, validate_phone


class UserManager(BaseUserManager["User"]):
    use_in_migrations = True

    def create_user(
        self, phone: str, full_name: str = "", password: str | None = None, **extra: Any
    ) -> "User":
        user = self.model(phone=normalize_phone(phone), full_name=full_name, **extra)
        if password:
            user.set_password(password)
        else:
            user.set_unusable_password()
        user.save(using=self._db)
        return user

    def create_superuser(
        self, phone: str, password: str | None = None, full_name: str = "", **extra: Any
    ) -> "User":
        extra.update(is_staff=True, is_superuser=True, is_platform_admin=True)
        return self.create_user(phone, full_name=full_name, password=password, **extra)


class User(AbstractBaseUser, PermissionsMixin):
    """A person who can sign in. Identified by Yemeni mobile number (SMS OTP login)."""

    phone = models.CharField(max_length=16, unique=True, validators=[validate_phone])
    full_name = models.CharField(max_length=150, blank=True)
    name_normalized = models.CharField(max_length=150, blank=True, db_index=True, editable=False)
    is_platform_admin = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False, help_text="Can open the Django admin site.")
    date_joined = models.DateTimeField(default=timezone.now)

    # Second factor (TOTP). Secret is encrypted at rest.
    totp_secret = EncryptedTextField(blank=True, default="")
    totp_confirmed_at = models.DateTimeField(null=True, blank=True)

    # Versions of the terms/privacy and the record-sharing explainer this user accepted.
    terms_version = models.CharField(max_length=20, blank=True, default="")
    terms_accepted_at = models.DateTimeField(null=True, blank=True)
    record_consent_version = models.CharField(max_length=20, blank=True, default="")
    record_consent_at = models.DateTimeField(null=True, blank=True)

    objects: ClassVar[UserManager] = UserManager()

    USERNAME_FIELD = "phone"
    REQUIRED_FIELDS: ClassVar[list[str]] = []

    class Meta:
        ordering: ClassVar[list[str]] = ["id"]
        indexes: ClassVar[list[models.Index]] = [
            GinIndex(fields=["name_normalized"], name="user_name_trgm", opclasses=["gin_trgm_ops"])
        ]

    def save(self, *args: Any, **kwargs: Any) -> None:
        self.name_normalized = normalize_arabic(self.full_name)
        update_fields = kwargs.get("update_fields")
        if update_fields is not None and "full_name" in update_fields:
            kwargs["update_fields"] = {*update_fields, "name_normalized"}
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return self.full_name or self.phone

    @property
    def has_totp(self) -> bool:
        return self.totp_confirmed_at is not None

    @property
    def terms_current(self) -> bool:
        return self.terms_version == settings.LEGAL_TERMS_VERSION

    @property
    def record_consent_current(self) -> bool:
        return self.record_consent_version == settings.RECORD_CONSENT_VERSION


class OTPChallenge(models.Model):
    """A one-time SMS code. Only an HMAC of the code is stored."""

    phone = models.CharField(max_length=16, db_index=True)
    code_hash = models.CharField(max_length=64)
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField()
    attempts = models.PositiveSmallIntegerField(default=0)
    consumed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering: ClassVar[list[str]] = ["-created_at"]

    def __str__(self) -> str:
        return f"OTP {self.pk}"


class RecoveryCode(models.Model):
    """One-time backup codes for the second factor. Stored hashed."""

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="recovery_codes")
    code_hash = models.CharField(max_length=64)
    used_at = models.DateTimeField(null=True, blank=True)

    def __str__(self) -> str:
        return f"RecoveryCode {self.pk}"


class DeletionRequest(models.Model):
    """A user asked to delete their account from the app (Google Play and App Store rule).

    Signing in stops at once; staff then close the account within 30 days
    (docs/ops/account-deletion.md). Medical records that the law requires facilities to keep
    stay with those facilities.
    """

    class Status(models.TextChoices):
        PENDING = "pending", "بانتظار التنفيذ"
        DONE = "done", "نُفّذ"

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="deletion_requests")
    reason = models.CharField(max_length=300, blank=True)
    status = models.CharField(max_length=8, choices=Status.choices, default=Status.PENDING)
    created_at = models.DateTimeField(auto_now_add=True)
    handled_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering: ClassVar[list[str]] = ["-created_at"]

    def __str__(self) -> str:
        return f"Deletion request {self.pk} ({self.status})"
