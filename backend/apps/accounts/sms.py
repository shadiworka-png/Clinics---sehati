"""SMS delivery behind a small interface so the Yemeni gateway can be plugged in later."""

import logging
from typing import Protocol

from django.conf import settings
from django.utils.module_loading import import_string

from .phone import mask_phone

logger = logging.getLogger(__name__)


class SMSProvider(Protocol):
    def send(self, phone: str, message: str) -> None: ...


class ConsoleSMSProvider:
    """Development provider: prints the message to the log. Refuses to run with DEBUG off."""

    def send(self, phone: str, message: str) -> None:
        if not settings.DEBUG:
            raise RuntimeError("ConsoleSMSProvider must not be used outside development")
        logger.warning("DEV SMS to %s: %s", mask_phone(phone), message)


class MemorySMSProvider:
    """Test provider: keeps sent messages in memory."""

    outbox: list[tuple[str, str]] = []

    def send(self, phone: str, message: str) -> None:
        self.outbox.append((phone, message))


def get_provider() -> SMSProvider:
    provider: SMSProvider = import_string(settings.SMS_PROVIDER)()
    return provider


class FileSMSProvider:
    """Development/E2E provider: appends messages as JSON lines to SMS_OUTBOX_FILE.

    Lets automated browser tests read login codes. Refuses to run with DEBUG off.
    """

    def send(self, phone: str, message: str) -> None:
        import json

        if not settings.DEBUG:
            raise RuntimeError("FileSMSProvider must not be used outside development")
        path = settings.SMS_OUTBOX_FILE
        with open(path, "a", encoding="utf-8") as handle:
            handle.write(json.dumps({"phone": phone, "message": message}, ensure_ascii=False))
            handle.write("\n")
