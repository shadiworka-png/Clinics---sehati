"""Firebase Cloud Messaging (HTTP v1) push provider.

Uses a Firebase service-account key: a short-lived OAuth token is minted by signing a JWT with
the key (RS256) and exchanged at Google's token endpoint, then cached until shortly before it
expires. Only the standard library and `cryptography` are used.
"""

from __future__ import annotations

import base64
import json
import logging
import threading
import time
import urllib.error
import urllib.request
from collections.abc import Callable
from typing import Any

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding, rsa
from django.conf import settings

from .push import InvalidToken

logger = logging.getLogger(__name__)

SCOPE = "https://www.googleapis.com/auth/firebase.messaging"
TOKEN_URL = "https://oauth2.googleapis.com/token"  # noqa: S105 - a URL, not a secret
SEND_URL = "https://fcm.googleapis.com/v1/projects/{project}/messages:send"
TIMEOUT_SECONDS = 10

# (method, url, headers, body) -> (status, json body)
Transport = Callable[[str, str, dict[str, str], bytes], tuple[int, dict[str, Any]]]


def _urllib_transport(
    method: str, url: str, headers: dict[str, str], body: bytes
) -> tuple[int, dict[str, Any]]:
    request = urllib.request.Request(url, data=body, headers=headers, method=method)  # noqa: S310
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:  # noqa: S310
            return response.status, json.loads(response.read() or b"{}")
    except urllib.error.HTTPError as error:
        try:
            payload = json.loads(error.read() or b"{}")
        except ValueError:
            payload = {}
        return error.code, payload


def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def load_service_account() -> dict[str, Any]:
    """The key comes from FCM_CREDENTIALS_FILE (a path) or FCM_CREDENTIALS_JSON (the content)."""
    if settings.FCM_CREDENTIALS_JSON:
        return dict(json.loads(settings.FCM_CREDENTIALS_JSON))
    with open(settings.FCM_CREDENTIALS_FILE, encoding="utf-8") as handle:
        return dict(json.load(handle))


class FCMPushProvider:
    _lock = threading.Lock()
    _access_token: str | None = None
    _expires_at: float = 0.0

    def __init__(
        self,
        account: dict[str, Any] | None = None,
        transport: Transport | None = None,
        clock: Callable[[], float] = time.time,
    ) -> None:
        self.account = account if account is not None else load_service_account()
        self.project = settings.FCM_PROJECT_ID or self.account["project_id"]
        self.transport = transport or _urllib_transport
        self.clock = clock

    # --- OAuth -------------------------------------------------------------------------
    def _signed_assertion(self) -> str:
        now = int(self.clock())
        header = {"alg": "RS256", "typ": "JWT"}
        claims = {
            "iss": self.account["client_email"],
            "scope": SCOPE,
            "aud": self.account.get("token_uri", TOKEN_URL),
            "iat": now,
            "exp": now + 3600,
        }
        signing_input = f"{_b64(json.dumps(header).encode())}.{_b64(json.dumps(claims).encode())}"
        key = serialization.load_pem_private_key(self.account["private_key"].encode(), None)
        if not isinstance(key, rsa.RSAPrivateKey):
            raise ValueError("FCM service account key must be RSA")
        signature = key.sign(signing_input.encode(), padding.PKCS1v15(), hashes.SHA256())
        return f"{signing_input}.{_b64(signature)}"

    def _token(self) -> str:
        with self._lock:
            cls = type(self)
            if cls._access_token and self.clock() < cls._expires_at - 60:
                return cls._access_token
            body = (
                "grant_type=urn%3Aietf%3Aparams%3Aoauth%3Agrant-type%3Ajwt-bearer"
                f"&assertion={self._signed_assertion()}"
            ).encode()
            status, payload = self.transport(
                "POST",
                self.account.get("token_uri", TOKEN_URL),
                {"Content-Type": "application/x-www-form-urlencoded"},
                body,
            )
            if status != 200 or "access_token" not in payload:
                raise RuntimeError(f"FCM auth failed with HTTP {status}")
            cls._access_token = str(payload["access_token"])
            cls._expires_at = self.clock() + float(payload.get("expires_in", 3600))
            return cls._access_token

    @classmethod
    def reset_token_cache(cls) -> None:
        cls._access_token = None
        cls._expires_at = 0.0

    # --- Sending -----------------------------------------------------------------------
    def send(self, token: str, title: str, body: str, data: dict[str, str]) -> bool:
        message = {
            "message": {
                # Firebase Installation ID: FCM's current device id ("token" is deprecated).
                "fid": token,
                "notification": {"title": title, "body": body},
                "data": data,
                "android": {
                    "priority": "high",
                    "ttl": "3600s",
                    "notification": {"channel_id": "queue", "sound": "default"},
                },
                # iPhones (App Store build): deliver at once, with sound.
                "apns": {
                    "headers": {"apns-priority": "10"},
                    "payload": {"aps": {"sound": "default"}},
                },
            }
        }
        try:
            status, payload = self.transport(
                "POST",
                SEND_URL.format(project=self.project),
                {
                    "Authorization": f"Bearer {self._token()}",
                    "Content-Type": "application/json; charset=utf-8",
                },
                json.dumps(message, ensure_ascii=False).encode(),
            )
        except (OSError, RuntimeError, ValueError) as error:
            logger.warning("FCM send failed: %s", type(error).__name__)
            return False
        if status == 200:
            return True
        code = str(payload.get("error", {}).get("status", ""))
        details = json.dumps(payload.get("error", {}).get("details", []))
        if status == 404 or code == "NOT_FOUND" or "UNREGISTERED" in details:
            raise InvalidToken
        if status == 401:
            self.reset_token_cache()
        logger.warning("FCM rejected a message: HTTP %s %s", status, code)
        return False
