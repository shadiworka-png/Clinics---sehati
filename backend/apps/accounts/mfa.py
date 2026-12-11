"""TOTP second factor for platform admins and facility owners (SPEC §4.1)."""

import secrets

import pyotp
from django.apps import apps
from django.db import transaction
from django.utils import timezone

from .models import RecoveryCode, User
from .otp import LIMITS, hash_code, lockout_remaining, register_failure

ISSUER = "Sehati"
RECOVERY_CODES = 10


def requires_second_factor(user: User) -> bool:
    if user.is_platform_admin:
        return True
    if apps.is_installed("apps.staff"):
        membership = apps.get_model("staff", "StaffMembership")
        return bool(membership.objects.filter(user=user, role="owner", is_active=True).exists())
    return False


def start_setup(user: User) -> str:
    """Return the otpauth:// URI for the QR code, creating an unconfirmed secret if needed.

    Idempotent: repeated calls (page reloads, double renders) reuse the pending secret, so the
    QR code the person scanned stays valid.
    """
    if user.has_totp:
        raise ValueError("already_enabled")
    if not user.totp_secret:
        user.totp_secret = pyotp.random_base32()
        user.save(update_fields=["totp_secret"])
    return pyotp.TOTP(user.totp_secret).provisioning_uri(name=user.phone, issuer_name=ISSUER)


def _lock_id(user: User) -> str:
    return f"user:{user.pk}"


def verify(user: User, code: str) -> tuple[bool, list[str]]:
    """Check a TOTP or recovery code. Returns (ok, new_recovery_codes_if_just_enabled)."""
    if lockout_remaining(_lock_id(user)):
        return False, []
    code = code.replace(" ", "")
    ok = False
    if user.totp_secret and len(code) == 6 and code.isdigit():
        ok = pyotp.TOTP(user.totp_secret).verify(code, valid_window=1)
    elif user.has_totp:
        ok = _use_recovery_code(user, code)
    if not ok:
        register_failure(_lock_id(user))
        return False, []
    new_codes: list[str] = []
    if not user.has_totp:
        new_codes = _enable(user)
    return True, new_codes


def is_locked(user: User) -> int:
    return lockout_remaining(_lock_id(user))


def _use_recovery_code(user: User, code: str) -> bool:
    updated = RecoveryCode.objects.filter(
        user=user, code_hash=hash_code(code.lower()), used_at__isnull=True
    ).update(used_at=timezone.now())
    return updated == 1


@transaction.atomic
def _enable(user: User) -> list[str]:
    user.totp_confirmed_at = timezone.now()
    user.save(update_fields=["totp_confirmed_at"])
    user.recovery_codes.all().delete()
    codes = [secrets.token_hex(5) for _ in range(RECOVERY_CODES)]
    RecoveryCode.objects.bulk_create(
        [RecoveryCode(user=user, code_hash=hash_code(c)) for c in codes]
    )
    return codes


__all__ = ["LIMITS", "is_locked", "requires_second_factor", "start_setup", "verify"]
