"""The configurable HTTPS SMS gateway (HttpSMSProvider)."""

import json
from typing import Any
from unittest.mock import patch

import pytest
from django.test import override_settings

from apps.accounts.sms import HttpSMSProvider

GATEWAY = {
    "SMS_HTTP_URL": "https://sms.example/api/send",
    "SMS_HTTP_API_KEY": "secret-key",
    "SMS_HTTP_FIELDS": '{"to": "{phone}", "text": "{message}", "sender": "Sehati"}',
    "SMS_HTTP_HEADERS": '{"Authorization": "Bearer {api_key}"}',
}


class _Response:
    def __init__(self, status: int) -> None:
        self.status = status

    def __enter__(self) -> "_Response":
        return self

    def __exit__(self, *args: object) -> None:
        return None


def _send(status: int = 200, **settings: str) -> Any:
    with (
        override_settings(**{**GATEWAY, **settings}),
        patch("urllib.request.urlopen", return_value=_Response(status)) as urlopen,
    ):
        HttpSMSProvider().send("+967777123456", "رمز الدخول: 123456")
    return urlopen.call_args.args[0]


def test_json_post_with_fields_and_auth_header() -> None:
    request = _send()
    assert request.full_url == "https://sms.example/api/send"
    assert request.get_method() == "POST"
    assert request.get_header("Authorization") == "Bearer secret-key"
    body = json.loads(request.data)
    assert body == {"to": "+967777123456", "text": "رمز الدخول: 123456", "sender": "Sehati"}


def test_form_and_local_phone_style() -> None:
    request = _send(SMS_HTTP_FORMAT="form", SMS_HTTP_PHONE="local")
    assert request.get_header("Content-type") == "application/x-www-form-urlencoded"
    assert b"to=777123456" in request.data


def test_get_with_query_and_international_phone() -> None:
    request = _send(
        SMS_HTTP_METHOD="GET",
        SMS_HTTP_PHONE="intl",
        SMS_HTTP_FIELDS='{"key": "{api_key}", "mobile": "{phone}", "msg": "{message}"}',
    )
    assert request.get_method() == "GET" and request.data is None
    assert "mobile=967777123456" in request.full_url and "key=secret-key" in request.full_url


def test_gateway_error_is_raised_without_the_code() -> None:
    with pytest.raises(RuntimeError) as error:
        _send(status=500)
    assert "123456" not in str(error.value)
    assert "+967777123456" not in str(error.value)  # masked


def test_plain_http_gateway_is_refused() -> None:
    with pytest.raises(RuntimeError):
        _send(SMS_HTTP_URL="http://sms.example/api/send")
