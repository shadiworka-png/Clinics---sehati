import json
import urllib.parse
from typing import Any

import pytest
from django.test import override_settings

from apps.accounts.models import User
from apps.notifications import push
from apps.notifications.hms import HMSPushProvider, open_intent
from apps.notifications.models import DeviceToken
from apps.notifications.push import InvalidToken, MemoryPushProvider


class FakeHuawei:
    """Answers the OAuth and send endpoints and records what was sent."""

    def __init__(self, send_status: int = 200, code: str = "80000000") -> None:
        self.calls: list[tuple[str, dict[str, str], bytes]] = []
        self.send_status = send_status
        self.code = code

    def __call__(
        self, method: str, url: str, headers: dict[str, str], body: bytes
    ) -> tuple[int, dict[str, Any]]:
        self.calls.append((url, headers, body))
        if url.endswith("/token"):
            return 200, {"access_token": "hms.test", "expires_in": 3600}
        return self.send_status, {"code": self.code, "msg": "x"}


@pytest.fixture(autouse=True)
def fresh_token() -> None:
    HMSPushProvider.reset_token_cache()


def test_sends_a_push_kit_message_with_a_client_credentials_token() -> None:
    huawei = FakeHuawei()
    provider = HMSPushProvider("10123", "secret", transport=huawei)
    assert provider.send("hms-1", "صحتي", "حان دورك", {"appointment": "41", "kind": "your_turn"})

    token_url, _, token_body = huawei.calls[0]
    assert token_url == "https://oauth-login.cloud.huawei.com/oauth2/v3/token"
    form = urllib.parse.parse_qs(token_body.decode())
    assert form == {
        "grant_type": ["client_credentials"],
        "client_id": ["10123"],
        "client_secret": ["secret"],
    }

    send_url, headers, body = huawei.calls[1]
    assert send_url == "https://push-api.cloud.huawei.com/v1/10123/messages:send"
    assert headers["Authorization"] == "Bearer hms.test"
    message = json.loads(body)["message"]
    assert message["token"] == ["hms-1"]
    assert json.loads(message["data"]) == {"appointment": "41", "kind": "your_turn"}
    assert message["android"]["urgency"] == "HIGH"
    click = message["android"]["notification"]["click_action"]
    assert click["type"] == 1
    assert "S.appointment=41;" in click["intent"]
    assert click["intent"].startswith("intent://push#Intent;scheme=sehati;")


def test_intent_extras_are_escaped() -> None:
    assert "S.kind=a%3Bb;" in open_intent({"kind": "a;b"})


def test_token_is_reused() -> None:
    huawei = FakeHuawei()
    provider = HMSPushProvider("1", "s", transport=huawei)
    provider.send("a", "t", "b", {})
    provider.send("b", "t", "b", {})
    assert sum(url.endswith("/token") for url, _, _ in huawei.calls) == 1


def test_invalid_token_is_reported() -> None:
    provider = HMSPushProvider("1", "s", transport=FakeHuawei(200, "80300007"))
    with pytest.raises(InvalidToken):
        provider.send("old", "t", "b", {})


def test_other_failures_return_false_so_sms_takes_over() -> None:
    assert HMSPushProvider("1", "s", transport=FakeHuawei(503, "")).send("x", "t", "b", {}) is False

    def offline(*_: object) -> tuple[int, dict[str, Any]]:
        raise OSError("network down")

    assert HMSPushProvider("1", "s", transport=offline).send("x", "t", "b", {}) is False


def test_expired_auth_drops_the_cached_token() -> None:
    huawei = FakeHuawei(200, "80200003")
    provider = HMSPushProvider("1", "s", transport=huawei)
    assert provider.send("x", "t", "b", {}) is False
    assert HMSPushProvider._access_token is None


def test_needs_credentials() -> None:
    with override_settings(HMS_APP_ID="", HMS_APP_SECRET=""), pytest.raises(ValueError):
        HMSPushProvider()


class HuaweiOnly(MemoryPushProvider):
    sent: list[str] = []

    def send(self, token: str, title: str, body: str, data: dict[str, str]) -> bool:
        self.sent.append(token)
        return True


@pytest.mark.django_db
def test_each_device_goes_through_its_platforms_provider() -> None:
    from apps.notifications.service import push_to_account

    user = User.objects.create(phone="+967700009999")
    DeviceToken.objects.create(user=user, platform="android", token="fid-a")
    DeviceToken.objects.create(user=user, platform="huawei", token="hms-b")
    MemoryPushProvider.outbox.clear()
    HuaweiOnly.sent.clear()
    with override_settings(HUAWEI_PUSH_PROVIDER="apps.notifications.tests.test_hms.HuaweiOnly"):
        assert push_to_account(user, "t", "b", {})
    assert HuaweiOnly.sent == ["hms-b"]
    assert [token for token, _, _ in MemoryPushProvider.outbox] == ["fid-a"]
    assert isinstance(push.get_provider("ios"), MemoryPushProvider)
