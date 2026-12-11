"""Push delivery behind an interface. Firebase is wired in Phase 3 with the mobile app."""

import logging
from typing import Protocol

from django.conf import settings
from django.utils.module_loading import import_string

logger = logging.getLogger(__name__)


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
    """Test provider: keeps pushes in memory; tokens starting with "bad" fail."""

    outbox: list[tuple[str, str, str]] = []

    def send(self, token: str, title: str, body: str, data: dict[str, str]) -> bool:
        if token.startswith("bad"):
            return False
        self.outbox.append((token, title, body))
        return True


def get_provider() -> PushProvider:
    provider: PushProvider = import_string(settings.PUSH_PROVIDER)()
    return provider
