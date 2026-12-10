from typing import Any, ClassVar

from django.contrib.auth.models import AbstractBaseUser, BaseUserManager, PermissionsMixin
from django.db import models
from django.utils import timezone

from apps.core.fields import EncryptedTextField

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
    is_platform_admin = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False, help_text="Can open the Django admin site.")
    date_joined = models.DateTimeField(default=timezone.now)

    # Second factor (TOTP). Secret is encrypted at rest.
    totp_secret = EncryptedTextField(blank=True, default="")
    totp_confirmed_at = models.DateTimeField(null=True, blank=True)

    objects: ClassVar[UserManager] = UserManager()

    USERNAME_FIELD = "phone"
    REQUIRED_FIELDS: ClassVar[list[str]] = []

    class Meta:
        ordering: ClassVar[list[str]] = ["id"]

    def __str__(self) -> str:
        return self.full_name or self.phone

    @property
    def has_totp(self) -> bool:
        return self.totp_confirmed_at is not None
