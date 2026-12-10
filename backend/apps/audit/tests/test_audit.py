import pytest
from django.db import DatabaseError, transaction

from apps.accounts.models import User
from apps.audit.models import AuditLog
from apps.audit.service import record

pytestmark = pytest.mark.django_db


def test_record_writes_one_row() -> None:
    user = User.objects.create_user("777123456")
    entry = record(AuditLog.Action.UPDATE, actor=user, target=user, facility_id=3, field="name")
    assert AuditLog.objects.count() == 1
    assert entry.target_type == "accounts.user"
    assert entry.target_id == str(user.pk)
    assert entry.metadata == {"field": "name"}


def test_audit_rows_cannot_be_updated() -> None:
    entry = record(AuditLog.Action.LOGIN)
    with pytest.raises(DatabaseError, match="append-only"), transaction.atomic():
        AuditLog.objects.filter(pk=entry.pk).update(action=AuditLog.Action.LOGOUT)


def test_audit_rows_cannot_be_deleted() -> None:
    entry = record(AuditLog.Action.LOGIN)
    with pytest.raises(DatabaseError, match="append-only"), transaction.atomic():
        AuditLog.objects.filter(pk=entry.pk).delete()
    assert AuditLog.objects.filter(pk=entry.pk).exists()
