import base64
import json
from typing import Any

import pytest
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding, rsa
from django.test import override_settings

from apps.notifications.fcm import SCOPE, FCMPushProvider
from apps.notifications.push import InvalidToken

KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)
ACCOUNT = {
    "project_id": "sehati-test",
    "client_email": "push@sehati-test.iam.gserviceaccount.com",
    "token_uri": "https://oauth2.googleapis.com/token",
    "private_key": KEY.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,
        serialization.NoEncryption(),
    ).decode(),
}


def _unb64(part: str) -> bytes:
    return base64.urlsafe_b64decode(part + "=" * (-len(part) % 4))


class FakeGoogle:
    """Answers the token and send endpoints and records what was sent."""

    def __init__(self, send_status: int = 200, send_body: dict[str, Any] | None = None) -> None:
        self.calls: list[tuple[str, dict[str, str], bytes]] = []
        self.send_status = send_status
        self.send_body = send_body or {"name": "projects/sehati-test/messages/1"}

    def __call__(
        self, method: str, url: str, headers: dict[str, str], body: bytes
    ) -> tuple[int, dict[str, Any]]:
        self.calls.append((url, headers, body))
        if url.endswith("/token"):
            return 200, {"access_token": "ya29.test", "expires_in": 3600}
        return self.send_status, self.send_body


@pytest.fixture(autouse=True)
def fresh_token() -> None:
    FCMPushProvider.reset_token_cache()


def test_sends_a_v1_message_with_a_signed_service_account_token() -> None:
    google = FakeGoogle()
    provider = FCMPushProvider(ACCOUNT, transport=google, clock=lambda: 1_000_000.0)
    assert provider.send("device-1", "صحتي", "حان دورك", {"appointment": "41", "kind": "your_turn"})

    token_url, _, token_body = google.calls[0]
    assert token_url == "https://oauth2.googleapis.com/token"
    assertion = token_body.decode().split("assertion=")[1]
    header, claims, signature = assertion.split(".")
    payload = json.loads(_unb64(claims))
    assert payload["iss"] == ACCOUNT["client_email"]
    assert payload["scope"] == SCOPE
    assert payload["exp"] - payload["iat"] == 3600
    KEY.public_key().verify(
        _unb64(signature), f"{header}.{claims}".encode(), padding.PKCS1v15(), hashes.SHA256()
    )

    send_url, send_headers, send_body = google.calls[1]
    assert send_url == "https://fcm.googleapis.com/v1/projects/sehati-test/messages:send"
    assert send_headers["Authorization"] == "Bearer ya29.test"
    message = json.loads(send_body)["message"]
    assert message["fid"] == "device-1"
    assert message["notification"] == {"title": "صحتي", "body": "حان دورك"}
    assert message["data"] == {"appointment": "41", "kind": "your_turn"}
    assert message["android"]["priority"] == "high"


def test_access_token_is_reused_until_it_expires() -> None:
    google = FakeGoogle()
    now = [1_000_000.0]
    provider = FCMPushProvider(ACCOUNT, transport=google, clock=lambda: now[0])
    provider.send("a", "t", "b", {})
    provider.send("b", "t", "b", {})
    assert sum(url.endswith("/token") for url, _, _ in google.calls) == 1
    now[0] += 3600
    provider.send("c", "t", "b", {})
    assert sum(url.endswith("/token") for url, _, _ in google.calls) == 2


def test_unregistered_token_is_reported() -> None:
    google = FakeGoogle(
        404,
        {"error": {"status": "NOT_FOUND", "details": [{"errorCode": "UNREGISTERED"}]}},
    )
    provider = FCMPushProvider(ACCOUNT, transport=google)
    with pytest.raises(InvalidToken):
        provider.send("old", "t", "b", {})


def test_other_failures_return_false_so_sms_takes_over() -> None:
    provider = FCMPushProvider(
        ACCOUNT, transport=FakeGoogle(503, {"error": {"status": "UNAVAILABLE"}})
    )
    assert provider.send("x", "t", "b", {}) is False

    def offline(*_: object) -> tuple[int, dict[str, Any]]:
        raise OSError("network down")

    assert FCMPushProvider(ACCOUNT, transport=offline).send("x", "t", "b", {}) is False


def test_key_can_come_from_an_environment_variable() -> None:
    with override_settings(FCM_CREDENTIALS_JSON=json.dumps(ACCOUNT), FCM_PROJECT_ID=""):
        provider = FCMPushProvider(transport=FakeGoogle())
    assert provider.project == "sehati-test"
