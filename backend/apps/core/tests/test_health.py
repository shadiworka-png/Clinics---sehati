from unittest.mock import patch

import pytest
from django.urls import reverse
from rest_framework.test import APIClient

pytestmark = pytest.mark.django_db


def test_health_ok(api_client: APIClient) -> None:
    response = api_client.get(reverse("core:health"))
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "checks": {"database": "ok", "cache": "ok"}}


def test_health_reports_database_failure(api_client: APIClient) -> None:
    with patch("apps.core.health.connection.cursor", side_effect=RuntimeError("db down")):
        response = api_client.get(reverse("core:health"))
    assert response.status_code == 503
    body = response.json()
    assert body["status"] == "degraded"
    assert body["checks"]["database"] == "fail"


def test_health_reports_cache_failure(api_client: APIClient) -> None:
    with patch("apps.core.health.cache.set", side_effect=RuntimeError("redis down")):
        response = api_client.get(reverse("core:health"))
    assert response.status_code == 503
    assert response.json()["checks"]["cache"] == "fail"


def test_liveness(api_client: APIClient) -> None:
    response = api_client.get(reverse("core:health-live"))
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_responses_carry_request_id(api_client: APIClient) -> None:
    response = api_client.get(reverse("core:health-live"))
    assert len(response["X-Request-ID"]) >= 8


def test_valid_incoming_request_id_is_kept(api_client: APIClient) -> None:
    response = api_client.get(reverse("core:health-live"), HTTP_X_REQUEST_ID="abc12345-trace")
    assert response["X-Request-ID"] == "abc12345-trace"


def test_malformed_incoming_request_id_is_replaced(api_client: APIClient) -> None:
    response = api_client.get(reverse("core:health-live"), HTTP_X_REQUEST_ID="<script>")
    assert response["X-Request-ID"] != "<script>"


def test_large_responses_are_gzip_compressed(api_client: APIClient) -> None:
    from django.contrib.auth import get_user_model

    admin = get_user_model().objects.create_superuser("771234567", password="x-pass-12345")
    api_client.force_authenticate(admin)
    response = api_client.get("/api/schema/", HTTP_ACCEPT_ENCODING="gzip")
    assert response.status_code == 200
    assert response["Content-Encoding"] == "gzip"


def test_scheduler_check_follows_the_heartbeat(api_client: APIClient) -> None:
    import time

    from django.core.cache import cache
    from django.test import override_settings

    from apps.core.health import HEARTBEAT_KEY
    from apps.core.tasks import heartbeat

    with override_settings(HEALTH_CHECK_SCHEDULER=True):
        response = api_client.get(reverse("core:health"))
        assert response.status_code == 503
        assert response.json()["checks"]["scheduler"] == "fail"
        heartbeat()
        assert api_client.get(reverse("core:health")).json()["checks"]["scheduler"] == "ok"
        cache.set(HEARTBEAT_KEY, time.time() - 600, timeout=None)  # beat or worker stopped
        assert api_client.get(reverse("core:health")).status_code == 503


def test_backup_check_needs_a_recent_success(api_client: APIClient, tmp_path) -> None:  # type: ignore[no-untyped-def]
    import time

    from django.test import override_settings

    status_file = tmp_path / "last-success"
    with override_settings(BACKUP_STATUS_FILE=str(status_file)):
        assert api_client.get(reverse("core:health")).json()["checks"]["backup"] == "fail"
        status_file.write_text(str(int(time.time())))
        response = api_client.get(reverse("core:health"))
        assert response.status_code == 200
        assert response.json()["checks"]["backup"] == "ok"
        status_file.write_text(str(int(time.time()) - 27 * 3600))
        assert api_client.get(reverse("core:health")).json()["checks"]["backup"] == "fail"
        status_file.write_text("not a time")
        assert api_client.get(reverse("core:health")).json()["checks"]["backup"] == "fail"
