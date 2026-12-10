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

    admin = get_user_model().objects.create_superuser("admin", "admin@example.test", "x-pass-123")
    api_client.force_authenticate(admin)
    response = api_client.get("/api/schema/", HTTP_ACCEPT_ENCODING="gzip")
    assert response.status_code == 200
    assert response["Content-Encoding"] == "gzip"
