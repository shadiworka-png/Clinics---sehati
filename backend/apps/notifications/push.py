"""Push delivery behind an interface.

Production uses Firebase (`fcm.FCMPushProvider`) for Google Play Android and iOS phones, and
Huawei Push Kit (`hms.HMSPushProvider`) for the AppGallery build, chosen by each device's
platform.
"""

import logging
from typing import Protocol

from django.conf import settings
from django.utils.module_loading import import_string

logger = logging.getLogger(__name__)


class InvalidToken(Exception):  # noqa: N818 - reads as a condition
    """The push service says this device token is gone (app removed, token rotated)."""


class PushProvider(Protocol):
    def send(self, token: str, title: str, body: str, data: dict[str, str]) -> bool:
        """True when the push service accepted the message."""
        ...


class LogPushProvider:
    """Development provider: logs pushes instead of sending them."""

    def send(self, token: str, title: str, body: str, data: dict[str, str]) -> bool:
        logger.info("DEV PUSH %s: %s", title, body)
        return True


class MemoryPushProvider:
    """Test provider: keeps pushes in memory; tokens starting with "bad" fail and tokens
    starting with "gone" are reported as no longer valid."""

    outbox: list[tuple[str, str, str]] = []

    def send(self, token: str, title: str, body: str, data: dict[str, str]) -> bool:
        if token.startswith("gone"):
            raise InvalidToken
        if token.startswith("bad"):
            return False
        self.outbox.append((token, title, body))
        return True


def get_provider(platform: str = "android") -> PushProvider:
    """The provider for a device's platform: Huawei phones from AppGallery use Push Kit."""
    path = settings.HUAWEI_PUSH_PROVIDER if platform == "huawei" else settings.PUSH_PROVIDER
    provider: PushProvider = import_string(path)()
    return provider


class Providers:
    """Builds each platform's provider once per batch of sends."""

    def __init__(self) -> None:
        self._built: dict[str, PushProvider] = {}

    def __call__(self, platform: str) -> PushProvider:
        key = "huawei" if platform == "huawei" else "default"
        if key not in self._built:
            self._built[key] = get_provider(platform)
        return self._built[key]
