"""Error reports must never carry medical or personal data."""

import json
from typing import Any

from apps.core.monitoring import init_sentry, scrub_event

SECRET_BITS = ("حساسية من البنسلين", "+967777123456", "سارة", "token=abc", "sessionid")


def _event() -> dict[str, Any]:
    return {
        "request": {
            "method": "POST",
            "url": "https://sehati.example/api/v1/patients/42/visits/7/?token=abc",
            "data": {"allergies": "حساسية من البنسلين"},
            "query_string": "token=abc",
            "cookies": {"sessionid": "x"},
            "headers": {"Authorization": "Bearer abc", "Cookie": "sessionid=x"},
            "env": {"REMOTE_ADDR": "10.0.0.1"},
        },
        "user": {"id": 5, "username": "+967777123456", "email": "", "ip_address": "10.0.0.1"},
        "extra": {"patient_name": "سارة"},
        "exception": {
            "values": [
                {
                    "type": "ValueError",
                    "stacktrace": {
                        "frames": [{"function": "f", "vars": {"phone": "+967777123456"}}]
                    },
                }
            ]
        },
        "logentry": {"message": "saving %s", "params": ["سارة"], "formatted": "saving سارة"},
        "breadcrumbs": {
            "values": [
                {
                    "category": "query",
                    "message": "SELECT ... 'حساسية من البنسلين'",
                    "data": {"phone": "+967777123456"},
                    "timestamp": 1,
                }
            ]
        },
    }


def test_scrubbed_event_has_no_medical_or_personal_data() -> None:
    event = scrub_event(_event())
    text = json.dumps(event, ensure_ascii=False)
    for bit in SECRET_BITS:
        assert bit not in text
    assert event["request"] == {
        "method": "POST",
        "url": "https://sehati.example/api/v1/patients/{id}/visits/{id}/",
    }
    assert event["user"] == {"id": 5}
    assert event["exception"]["values"][0]["type"] == "ValueError"
    assert event["logentry"] == {"message": "saving %s"}
    assert event["breadcrumbs"]["values"] == [{"category": "query", "timestamp": 1}]


def test_no_dsn_means_no_error_tracking() -> None:
    import sentry_sdk

    init_sentry("", environment="test", release="", traces_rate=0.0)
    assert sentry_sdk.get_client().is_active() is False


def test_dsn_turns_it_on_with_the_scrubber() -> None:
    import sentry_sdk

    try:
        init_sentry(
            "https://key@example.invalid/1", environment="test", release="r1", traces_rate=0.0
        )
        client = sentry_sdk.get_client()
        assert client.is_active()
        assert client.options["before_send"] is scrub_event
        collection = client.options["data_collection"]
        assert collection["user_info"] is False
        assert collection["http_bodies"] == []
        assert collection["stack_frame_variables"] is False
    finally:
        sentry_sdk.init()  # back to a disabled client
