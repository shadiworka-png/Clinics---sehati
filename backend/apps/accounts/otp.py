"""SMS one-time codes: issuing, verifying, rate limits and lockout (SPEC §4.1)."""

import hashlib
import hmac
import secrets
from dataclasses import dataclass
from datetime import timedelta

from django.conf import settings
from django.core.cache import cache
from django.db import transaction
from django.utils import timezone

from .models import OTPChallenge, User
from .tasks import send_sms


def hash_code(value: str) -> str:
    key = settings.SECRET_KEY.encode()
    return hmac.new(key, value.encode(), hashlib.sha256).hexdigest()


class OTPError(Exception):
    def __init__(self, code: str, retry_after: int | None = None) -> None:
        super().__init__(code)
        self.code = code
        self.retry_after = retry_after


@dataclass(frozen=True)
class Limits:
    ttl = timedelta(minutes=5)
    max_attempts_per_code = 5
    requests_per_phone = 3
    requests_window = 600  # seconds
    requests_per_ip = 10
    failures_before_lockout = 5
    lockout_seconds = 900


LIMITS = Limits()


def _lock_key(phone: str) -> str:
    return f"otp:lock:{phone}"


def lockout_remaining(phone: str) -> int:
    until = cache.get(_lock_key(phone))
    if until is None:
        return 0
    return max(0, int(until - timezone.now().timestamp()))


def _hit(key: str, window: int) -> int:
    cache.add(key, 0, timeout=window)
    try:
        return cache.incr(key)
    except ValueError:  # expired between add and incr
        cache.set(key, 1, timeout=window)
        return 1


def register_failure(phone: str) -> bool:
    """Count a failed verification. Returns True when this failure triggered a lockout."""
    failures = _hit(f"otp:fail:{phone}", LIMITS.lockout_seconds)
    if failures >= LIMITS.failures_before_lockout:
        until = timezone.now().timestamp() + LIMITS.lockout_seconds
        cache.set(_lock_key(phone), until, timeout=LIMITS.lockout_seconds)
        cache.delete(f"otp:fail:{phone}")
        return True
    return False


def clear_failures(phone: str) -> None:
    cache.delete_many([f"otp:fail:{phone}", _lock_key(phone)])


def issue(phone: str, ip: str | None) -> None:
    """Create and send a new code, enforcing per-phone and per-IP limits."""
    remaining = lockout_remaining(phone)
    if remaining:
        raise OTPError("locked", retry_after=remaining)
    if _hit(f"otp:req:{phone}", LIMITS.requests_window) > LIMITS.requests_per_phone:
        raise OTPError("too_many_requests", retry_after=LIMITS.requests_window)
    per_ip = getattr(settings, "OTP_REQUESTS_PER_IP", LIMITS.requests_per_ip)
    if ip and _hit(f"otp:req-ip:{ip}", LIMITS.requests_window) > per_ip:
        raise OTPError("too_many_requests", retry_after=LIMITS.requests_window)

    review = _store_review_code(phone)
    code = review or f"{secrets.randbelow(1_000_000):06d}"
    now = timezone.now()
    with transaction.atomic():
        # Only the newest code is valid.
        OTPChallenge.objects.filter(phone=phone, consumed_at__isnull=True).update(consumed_at=now)
        OTPChallenge.objects.create(
            phone=phone, code_hash=hash_code(code), expires_at=now + LIMITS.ttl
        )
    if review:
        return  # the store reviewer already has the code; no SMS
    message = f"رمز الدخول إلى صحتي: {code}\nلا تشاركه مع أحد. صالح لمدة 5 دقائق."
    transaction.on_commit(lambda: send_sms.delay(phone, message))


def _store_review_code(phone: str) -> str | None:
    """Fixed code for the app store reviewers' demo patient (STORE_REVIEW_PHONE/CODE).

    Apple and Google reviewers cannot receive Yemeni SMS, so they get one patient account with
    a fixed code given in the store's review notes. Never for staff, owners or admins; off
    unless both settings are set; lockout and rate limits still apply.
    """
    review_phone = getattr(settings, "STORE_REVIEW_PHONE", "")
    review_code = getattr(settings, "STORE_REVIEW_CODE", "")
    if not review_phone or phone != review_phone:
        return None
    if not (review_code.isdigit() and len(review_code) == 6):
        return None
    user = User.objects.filter(phone=phone).first()
    if user is not None and (user.is_platform_admin or user.is_staff or user.memberships.exists()):
        return None
    return review_code


def verify(phone: str, code: str) -> None:
    """Consume a valid code or raise OTPError. Failed attempts are saved, not rolled back."""
    remaining = lockout_remaining(phone)
    if remaining:
        raise OTPError("locked", retry_after=remaining)
    now = timezone.now()
    with transaction.atomic():
        challenge = (
            OTPChallenge.objects.select_for_update()
            .filter(phone=phone, consumed_at__isnull=True, expires_at__gt=now)
            .first()
        )
        ok = challenge is not None and hmac.compare_digest(challenge.code_hash, hash_code(code))
        if challenge is not None:
            if ok:
                challenge.consumed_at = now
            else:
                challenge.attempts += 1
                if challenge.attempts >= LIMITS.max_attempts_per_code:
                    challenge.consumed_at = now
            challenge.save(update_fields=["attempts", "consumed_at"])
    if ok:
        clear_failures(phone)
        return
    if register_failure(phone):
        raise OTPError("locked", retry_after=LIMITS.lockout_seconds)
    raise OTPError("invalid_code")
