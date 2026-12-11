import re
from collections.abc import Iterator
from typing import TYPE_CHECKING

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
    from apps.notifications.push import MemoryPushProvider

    cache.clear()
    MemorySMSProvider.outbox.clear()
    MemoryPushProvider.outbox.clear()
    yield
    cache.clear()


@pytest.fixture
def concurrent_db(transactional_db: None) -> Iterator[None]:
    """Real commits, for tests that race several connections.

    Use with `@pytest.mark.django_db(transaction=True, serialized_rollback=True)` so the
    reference data seeded by migrations (districts, specialties) is restored afterwards.

    Transactional tests end by truncating every table, which the append-only audit table
    refuses. The trigger is switched off for that flush only; `pytest_runtest_teardown` below
    switches it back on once the flush is done.
    """
    yield
    from django.db import connection

    with connection.cursor() as cursor:
        cursor.execute("ALTER TABLE audit_auditlog DISABLE TRIGGER audit_auditlog_no_truncate")


@pytest.hookimpl(wrapper=True)
def pytest_runtest_teardown(item: pytest.Item) -> Iterator[None]:
    result = yield
    if "concurrent_db" in getattr(item, "fixturenames", ()):
        from django.db import connection
        from pytest_django.plugin import blocking_manager_key

        with item.config.stash[blocking_manager_key].unblock(), connection.cursor() as cursor:
            cursor.execute("ALTER TABLE audit_auditlog ENABLE TRIGGER audit_auditlog_no_truncate")
    return result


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


# --- Builders shared by API tests ---------------------------------------------------------------

_phone_counter = iter(range(1_000_000, 9_999_999))


def new_phone() -> str:
    return f"+96777{next(_phone_counter)}"


def make_user(**extra: object) -> "User":
    from apps.accounts.models import User

    full_name = str(extra.pop("full_name", "مستخدم"))
    return User.objects.create_user(new_phone(), full_name, None, **extra)


def client_for(user: "User | None", *, mfa: bool = True) -> APIClient:
    from apps.accounts.tokens import issue_tokens

    client = APIClient()
    if user is not None:
        access = issue_tokens(user, mfa=mfa)["access"]
        client.credentials(HTTP_AUTHORIZATION=f"Bearer {access}")
    return client


def make_facility(
    owner: "User | None" = None, *, status: str = "approved", kind: str = "clinic"
) -> "Facility":
    from apps.facilities.models import District, Facility
    from apps.staff.models import Role, StaffMembership

    owner = owner or make_user(full_name="مالك")
    facility = Facility.objects.create(
        kind=kind,
        name="عيادة الأمل",
        district=District.objects.get(name="المظفر"),
        address="شارع جمال",
        phone="04123456",
        status=status,
        created_by=owner,
    )
    StaffMembership.objects.create(user=owner, facility=facility, role=Role.OWNER)
    return facility


def add_member(facility: "Facility", role: str, user: "User | None" = None) -> "User":
    from apps.staff.models import Doctor, StaffMembership

    user = user or make_user(full_name=role)
    StaffMembership.objects.create(user=user, facility=facility, role=role)
    if role == "doctor":
        Doctor.objects.get_or_create(user=user)
    return user


if TYPE_CHECKING:
    from apps.accounts.models import User
    from apps.facilities.models import Facility
