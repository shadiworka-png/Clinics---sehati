from typing import Any

import pytest
from rest_framework.test import APIClient

from apps.accounts.models import DeletionRequest, User
from apps.audit.models import AuditLog
from apps.notifications.models import DeviceToken
from conftest import last_code

pytestmark = pytest.mark.django_db

PHONE = "+967777123456"
URL = "/api/v1/me/deletion-request/"


def sign_in(client: APIClient) -> dict[str, str]:
    client.post("/api/v1/auth/otp/request/", {"phone": PHONE})
    tokens: dict[str, str] = client.post(
        "/api/v1/auth/otp/verify/", {"phone": PHONE, "code": last_code(PHONE)}
    ).json()
    return tokens


def test_deleting_my_account_stops_sign_in_at_once(api_client: APIClient) -> None:
    tokens = sign_in(api_client)
    api_client.credentials(HTTP_AUTHORIZATION=f"Bearer {tokens['access']}")
    api_client.post("/api/v1/me/devices/", {"platform": "huawei", "token": "hms-1"})
    assert DeviceToken.objects.count() == 1

    assert api_client.post(URL, {"reason": "لم أعد أحتاجه"}).status_code == 202

    user = User.objects.get(phone=PHONE)
    assert not user.is_active
    request = DeletionRequest.objects.get(user=user)
    assert request.status == DeletionRequest.Status.PENDING
    assert request.reason == "لم أعد أحتاجه"
    assert DeviceToken.objects.count() == 0
    assert AuditLog.objects.filter(action=AuditLog.Action.DELETION_REQUESTED).exists()
    # The access token no longer works, and neither does the refresh token.
    assert api_client.get("/api/v1/me/").status_code == 401
    api_client.credentials()
    refresh = api_client.post("/api/v1/auth/token/refresh/", {"refresh": tokens["refresh"]})
    assert refresh.status_code == 401


def test_needs_sign_in(api_client: APIClient) -> None:
    assert api_client.post(URL, {}).status_code == 401


# --- Store reviewers' demo login -------------------------------------------------------------

REVIEW = "+967700000099"


def test_store_review_phone_uses_the_fixed_code_without_sms(
    api_client: APIClient, settings: Any
) -> None:
    from apps.accounts.sms import MemorySMSProvider

    settings.STORE_REVIEW_PHONE = REVIEW
    settings.STORE_REVIEW_CODE = "246810"
    assert api_client.post("/api/v1/auth/otp/request/", {"phone": REVIEW}).status_code == 202
    assert MemorySMSProvider.outbox == []
    body = api_client.post("/api/v1/auth/otp/verify/", {"phone": REVIEW, "code": "246810"})
    assert body.status_code == 200


def test_review_code_is_off_by_default_and_never_for_staff(
    api_client: APIClient, settings: Any
) -> None:
    from apps.accounts.sms import MemorySMSProvider

    settings.STORE_REVIEW_PHONE = REVIEW
    settings.STORE_REVIEW_CODE = ""
    api_client.post("/api/v1/auth/otp/request/", {"phone": REVIEW})
    assert len(MemorySMSProvider.outbox) == 1

    settings.STORE_REVIEW_CODE = "246810"
    User.objects.create_user(REVIEW, is_platform_admin=True)
    api_client.post("/api/v1/auth/otp/request/", {"phone": REVIEW})
    assert len(MemorySMSProvider.outbox) == 2
    wrong = api_client.post("/api/v1/auth/otp/verify/", {"phone": REVIEW, "code": "246810"})
    assert wrong.status_code != 200
