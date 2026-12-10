import pytest
from django.db import connection

from apps.accounts.models import User

pytestmark = pytest.mark.django_db


def test_create_user_normalizes_phone_and_has_no_password() -> None:
    user = User.objects.create_user("0777123456", full_name="علي")
    assert user.phone == "+967777123456"
    assert not user.has_usable_password()
    assert not user.is_platform_admin


def test_superuser_is_platform_admin() -> None:
    admin = User.objects.create_superuser("771234567", password="a-long-admin-pass")
    assert admin.is_platform_admin and admin.is_staff and admin.is_superuser


def test_totp_secret_is_encrypted_at_rest() -> None:
    user = User.objects.create_user("777000111")
    user.totp_secret = "JBSWY3DPEHPK3PXP"
    user.save()
    with connection.cursor() as cursor:
        cursor.execute("SELECT totp_secret FROM accounts_user WHERE id = %s", [user.pk])
        raw = cursor.fetchone()[0]
    assert "JBSWY3DPEHPK3PXP" not in raw
    user.refresh_from_db()
    assert user.totp_secret == "JBSWY3DPEHPK3PXP"
