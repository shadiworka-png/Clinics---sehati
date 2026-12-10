import re
from collections.abc import Iterator

import pytest
from django.core.cache import cache
from rest_framework.test import APIClient

from apps.accounts.sms import MemorySMSProvider


@pytest.fixture(autouse=True)
def _run_on_commit_immediately(monkeypatch: pytest.MonkeyPatch) -> None:
    """Tests run inside a transaction that never commits; run on_commit hooks right away."""
    from django.db import transaction

    monkeypatch.setattr(transaction, "on_commit", lambda func, *a, **k: func())


@pytest.fixture(autouse=True)
def _clean_cache_and_outbox() -> Iterator[None]:
    cache.clear()
    MemorySMSProvider.outbox.clear()
    yield
    cache.clear()


@pytest.fixture
def api_client() -> APIClient:
    return APIClient()


@pytest.fixture
def sms_outbox() -> list[tuple[str, str]]:
    return MemorySMSProvider.outbox


def last_code(phone: str) -> str:
    for sent_to, message in reversed(MemorySMSProvider.outbox):
        if sent_to == phone:
            match = re.search(r"\d{6}", message)
            if match:
                return match.group(0)
    raise AssertionError(f"no SMS sent to {phone}")
