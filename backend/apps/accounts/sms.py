"""SMS delivery behind a small interface so the Yemeni gateway can be plugged in later."""

import logging
from typing import Protocol

from django.conf import settings
from django.utils.module_loading import import_string

from .phone import mask_phone

logger = logging.getLogger(__name__)


class SMSProvider(Protocol):
    def send(self, phone: str, message: str) -> None: ...


class ConsoleSMSProvider:
    """Development provider: prints the message to the log. Refuses to run with DEBUG off."""

    def send(self, phone: str, message: str) -> None:
        if not settings.DEBUG:
            raise RuntimeError("ConsoleSMSProvider must not be used outside development")
        logger.warning("DEV SMS to %s: %s", mask_phone(phone), message)


class MemorySMSProvider:
    """Test provider: keeps sent messages in memory."""

    outbox: list[tuple[str, str]] = []

    def send(self, phone: str, message: str) -> None:
        self.outbox.append((phone, message))


def get_provider() -> SMSProvider:
    provider: SMSProvider = import_string(settings.SMS_PROVIDER)()
    return provider


class FileSMSProvider:
    """Development/E2E provider: appends messages as JSON lines to SMS_OUTBOX_FILE.

    Lets automated browser tests read login codes. Refuses to run with DEBUG off.
    """

    def send(self, phone: str, message: str) -> None:
        import json

        if not settings.DEBUG:
            raise RuntimeError("FileSMSProvider must not be used outside development")
        path = settings.SMS_OUTBOX_FILE
        with open(path, "a", encoding="utf-8") as handle:
            handle.write(json.dumps({"phone": phone, "message": message}, ensure_ascii=False))
            handle.write("\n")


class HttpSMSProvider:
    """Any SMS gateway with an HTTPS API, set up by configuration only (docs/ops/providers.md).

    SMS_HTTP_URL       https endpoint of the gateway
    SMS_HTTP_METHOD    POST (default) or GET
    SMS_HTTP_FORMAT    json (default), form, or query (fields in the URL)
    SMS_HTTP_FIELDS    JSON object of fields; "{phone}", "{message}" and "{api_key}" are filled in
    SMS_HTTP_HEADERS   JSON object of extra headers, same placeholders (e.g. Authorization)
    SMS_HTTP_API_KEY   the secret, kept only in the environment
    SMS_HTTP_PHONE     e164 (+967...), intl (967...) or local (7xxxxxxxx)
    """

    TIMEOUT_SECONDS = 10

    def send(self, phone: str, message: str) -> None:
        import json
        import urllib.parse
        import urllib.request

        url = settings.SMS_HTTP_URL
        if not url.startswith("https://"):
            raise RuntimeError("SMS_HTTP_URL must be an https:// address")
        values = {
            "phone": _phone_for_gateway(phone, settings.SMS_HTTP_PHONE),
            "message": message,
            "api_key": settings.SMS_HTTP_API_KEY,
        }

        def fill(template: dict[str, str]) -> dict[str, str]:
            return {k: str(v).format(**values) for k, v in template.items()}

        fields = fill(json.loads(settings.SMS_HTTP_FIELDS or "{}"))
        headers = fill(json.loads(settings.SMS_HTTP_HEADERS or "{}"))
        method = settings.SMS_HTTP_METHOD.upper()
        body: bytes | None = None
        if settings.SMS_HTTP_FORMAT == "query" or method == "GET":
            url = url + ("&" if "?" in url else "?") + urllib.parse.urlencode(fields)
        elif settings.SMS_HTTP_FORMAT == "form":
            body = urllib.parse.urlencode(fields).encode()
            headers.setdefault("Content-Type", "application/x-www-form-urlencoded")
        else:
            body = json.dumps(fields, ensure_ascii=False).encode()
            headers.setdefault("Content-Type", "application/json")
        # https only (checked above): S310 is about file: and custom schemes.
        req = urllib.request.Request(url, body, headers, method=method)  # noqa: S310
        try:
            opened = urllib.request.urlopen(req, timeout=self.TIMEOUT_SECONDS)  # noqa: S310
            with opened as response:
                status = response.status
        except OSError as error:  # URLError, HTTPError and timeouts
            # Never log the message: it holds the sign-in code.
            raise RuntimeError(f"SMS gateway failed for {mask_phone(phone)}: {error}") from None
        if not 200 <= status < 300:
            raise RuntimeError(f"SMS gateway answered {status} for {mask_phone(phone)}")


def _phone_for_gateway(phone: str, style: str) -> str:
    """Our numbers are E.164 (+9677xxxxxxxx); gateways differ in what they expect."""
    if style == "intl":
        return phone.lstrip("+")
    if style == "local":
        return phone.removeprefix("+967")
    return phone
