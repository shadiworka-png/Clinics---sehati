"""Device tokens for push and a record of every notification sent (SPEC §8, decision 4)."""

import hashlib
from typing import ClassVar

from django.conf import settings
from django.db import models

from apps.core.fields import EncryptedTextField


def token_digest(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


class DeviceToken(models.Model):
    class Platform(models.TextChoices):
        ANDROID = "android", "Android"
        HUAWEI = "huawei", "Huawei (AppGallery)"
        IOS = "ios", "iOS"
        WEB = "web", "Web"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="device_tokens"
    )
    platform = models.CharField(max_length=8, choices=Platform.choices)
    token = EncryptedTextField()
    token_hash = models.CharField(max_length=64, unique=True, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)
    last_seen = models.DateTimeField(auto_now=True)

    def __str__(self) -> str:
        return f"{self.platform} token of {self.user_id}"

    def save(self, *args: object, **kwargs: object) -> None:
        self.token_hash = token_digest(self.token)
        super().save(*args, **kwargs)  # type: ignore[arg-type]


class Notification(models.Model):
    class Kind(models.TextChoices):
        BOOKED = "booked", "تأكيد الحجز"
        REMINDER = "reminder", "تذكير بالموعد"
        THREE_AHEAD = "three_ahead", "اقترب دورك"
        YOUR_TURN = "your_turn", "حان دورك"
        FACILITY_CANCELLED = "facility_cancelled", "ألغت المنشأة الحجز"

    class Channel(models.TextChoices):
        PUSH = "push", "إشعار"
        SMS = "sms", "رسالة نصية"

    class Status(models.TextChoices):
        SENT = "sent", "أُرسل"
        FAILED = "failed", "فشل"
        SKIPPED = "skipped", "لم يُرسل"

    appointment = models.ForeignKey(
        "booking.Appointment", on_delete=models.CASCADE, related_name="notifications"
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+"
    )
    kind = models.CharField(max_length=20, choices=Kind.choices)
    channel = models.CharField(max_length=4, choices=Channel.choices)
    status = models.CharField(max_length=8, choices=Status.choices)
    detail = models.CharField(max_length=200, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering: ClassVar[list[str]] = ["-created_at"]
        constraints: ClassVar[list[models.BaseConstraint]] = [
            # Each kind goes out at most once per appointment and channel ("3 ahead" once).
            models.UniqueConstraint(
                fields=["appointment", "kind", "channel"], name="notification_once"
            )
        ]

    def __str__(self) -> str:
        return f"{self.kind} via {self.channel} for {self.appointment_id}"
