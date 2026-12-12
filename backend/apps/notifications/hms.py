"""Huawei Push Kit (HMS) provider, for the AppGallery build of the patient app.

Huawei phones sold since 2019 have no Google services, so Firebase cannot reach them. Push Kit
uses the app's AppGallery Connect credentials: an OAuth client-credentials token (client id =
app id, client secret = app secret), cached until shortly before it expires, then one call per
device to the v1 send endpoint. Only the standard library is used.
"""

from __future__ import annotations

import json
import logging
import threading
import time
import urllib.parse
from collections.abc import Callable
from typing import Any

from django.conf import settings

from .fcm import Transport, _urllib_transport
from .push import InvalidToken

logger = logging.getLogger(__name__)

TOKEN_URL = "https://oauth-login.cloud.huawei.com/oauth2/v3/token"  # noqa: S105 - a URL
SEND_URL = "https://push-api.cloud.huawei.com/v1/{app_id}/messages:send"

SUCCESS = "80000000"
TOKEN_INVALID = "80300007"  # noqa: S105 - a result code
AUTH_FAILED = "80200001"
AUTH_EXPIRED = "80200003"


def open_intent(data: dict[str, str]) -> str:
    """Intent the notification opens: MainActivity (huawei build) with the message data as extras."""
    extras = "".join(
        f"S.{key}={urllib.parse.quote(value, safe='')};" for key, value in sorted(data.items())
    )
    return f"intent://push#Intent;scheme=sehati;launchFlags=0x4000000;{extras}end"


class HMSPushProvider:
    _lock = threading.Lock()
    _access_token: str | None = None
    _expires_at: float = 0.0

    def __init__(
        self,
        app_id: str | None = None,
        app_secret: str | None = None,
        transport: Transport | None = None,
        clock: Callable[[], float] = time.time,
    ) -> None:
        self.app_id = app_id if app_id is not None else settings.HMS_APP_ID
        self.app_secret = app_secret if app_secret is not None else settings.HMS_APP_SECRET
        if not self.app_id or not self.app_secret:
            raise ValueError("HMS_APP_ID and HMS_APP_SECRET must be set for Huawei push")
        self.transport = transport or _urllib_transport
        self.clock = clock

    def _token(self) -> str:
        with self._lock:
            cls = type(self)
            if cls._access_token and self.clock() < cls._expires_at - 60:
                return cls._access_token
            body = urllib.parse.urlencode(
                {
                    "grant_type": "client_credentials",
                    "client_id": self.app_id,
                    "client_secret": self.app_secret,
                }
            ).encode()
            status, payload = self.transport(
                "POST", TOKEN_URL, {"Content-Type": "application/x-www-form-urlencoded"}, body
            )
            if status != 200 or "access_token" not in payload:
                raise RuntimeError(f"HMS auth failed with HTTP {status}")
            cls._access_token = str(payload["access_token"])
            cls._expires_at = self.clock() + float(payload.get("expires_in", 3600))
            return cls._access_token

    @classmethod
    def reset_token_cache(cls) -> None:
        cls._access_token = None
        cls._expires_at = 0.0

    def send(self, token: str, title: str, body: str, data: dict[str, str]) -> bool:
        message: dict[str, Any] = {
            "validate_only": False,
            "message": {
                "token": [token],
                # Push Kit carries data as one JSON string.
                "data": json.dumps(data, ensure_ascii=False),
                "notification": {"title": title, "body": body},
                "android": {
                    "urgency": "HIGH",
                    "ttl": "3600s",
                    "notification": {
                        "title": title,
                        "body": body,
                        "default_sound": True,
                        "importance": "NORMAL",
                        "click_action": {"type": 1, "intent": open_intent(data)},
                    },
                },
            },
        }
        try:
            status, payload = self.transport(
                "POST",
                SEND_URL.format(app_id=self.app_id),
                {
                    "Authorization": f"Bearer {self._token()}",
                    "Content-Type": "application/json; charset=utf-8",
                },
                json.dumps(message, ensure_ascii=False).encode(),
            )
        except (OSError, RuntimeError, ValueError) as error:
            logger.warning("HMS send failed: %s", type(error).__name__)
            return False
        code = str(payload.get("code", ""))
        if status == 200 and code == SUCCESS:
            return True
        if code == TOKEN_INVALID:
            raise InvalidToken
        if status == 401 or code in (AUTH_FAILED, AUTH_EXPIRED):
            self.reset_token_cache()
        logger.warning("HMS rejected a message: HTTP %s code %s", status, code)
        return False
