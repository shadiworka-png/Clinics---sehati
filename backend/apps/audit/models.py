from typing import ClassVar

from django.conf import settings
from django.db import models


class AuditLog(models.Model):
    """Append-only record of security-relevant and medical-data events.

    UPDATE and DELETE are blocked by a database trigger (see migration 0002).
    Never store medical content or OTP codes in `metadata`: only identifiers and outcomes.
    """

    class Action(models.TextChoices):
        LOGIN = "auth.login"
        LOGIN_FAILED = "auth.login_failed"
        LOGOUT = "auth.logout"
        OTP_REQUESTED = "auth.otp_requested"
        LOCKED_OUT = "auth.locked_out"
        TOTP_ENABLED = "auth.totp_enabled"
        TOTP_FAILED = "auth.totp_failed"
        RECOVERY_CODE_USED = "auth.recovery_code_used"
        CREATE = "create"
        READ = "read"
        UPDATE = "update"
        DELETE = "delete"
        FACILITY_SUBMITTED = "facility.submitted"
        FACILITY_APPROVED = "facility.approved"
        FACILITY_REJECTED = "facility.rejected"
        FACILITY_INFO_REQUESTED = "facility.info_requested"
        STAFF_ADDED = "staff.added"
        STAFF_REMOVED = "staff.removed"
        USER_DEACTIVATED = "user.deactivated"
        USER_ACTIVATED = "user.activated"
        DELETION_REQUESTED = "user.deletion_requested"

    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    action = models.CharField(max_length=40, choices=Action.choices, db_index=True)
    target_type = models.CharField(max_length=60, blank=True)
    target_id = models.CharField(max_length=40, blank=True)
    facility_id = models.BigIntegerField(null=True, blank=True, db_index=True)
    patient_id = models.BigIntegerField(
        null=True, blank=True, db_index=True, help_text="Patient whose data was touched."
    )
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    request_id = models.CharField(max_length=64, blank=True)
    metadata = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering: ClassVar[list[str]] = ["-created_at", "-id"]
        indexes: ClassVar[list[models.Index]] = [
            models.Index(fields=["target_type", "target_id"]),
        ]

    def __str__(self) -> str:
        return f"{self.created_at:%Y-%m-%d %H:%M} {self.action} {self.target_type}:{self.target_id}"
