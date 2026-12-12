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
