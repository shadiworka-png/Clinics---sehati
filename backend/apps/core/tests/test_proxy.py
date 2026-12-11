from typing import Any

import pytest
from django.test import override_settings
from rest_framework.test import APIClient

from apps.audit.models import AuditLog
from apps.core import proxy

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def _reset_cache() -> None:
    proxy._trusted.cache_clear()


def _otp_ip(client: APIClient, **headers: Any) -> str | None:
    client.post("/api/v1/auth/otp/request/", {"phone": "777000123"}, **headers)
    return AuditLog.objects.latest("id").ip_address


@override_settings(TRUSTED_PROXY_NETWORKS=["10.0.0.0/8"])
def test_forwarded_ip_used_only_from_trusted_proxy() -> None:
    client = APIClient(REMOTE_ADDR="10.1.2.3")
    assert _otp_ip(client, HTTP_X_FORWARDED_FOR="6.6.6.6, 203.0.113.9") == "203.0.113.9"


@override_settings(TRUSTED_PROXY_NETWORKS=["10.0.0.0/8"])
def test_untrusted_peer_cannot_spoof() -> None:
    client = APIClient(REMOTE_ADDR="198.51.100.7")
    assert _otp_ip(client, HTTP_X_FORWARDED_FOR="203.0.113.9") == "198.51.100.7"


@override_settings(TRUSTED_PROXY_NETWORKS=["10.0.0.0/8"])
def test_garbage_forwarded_value_ignored() -> None:
    client = APIClient(REMOTE_ADDR="10.1.2.3")
    assert _otp_ip(client, HTTP_X_FORWARDED_FOR="not-an-ip") == "10.1.2.3"


@override_settings(TRUSTED_PROXY_NETWORKS=["10.0.0.0/8"])
def test_per_ip_otp_limit_is_per_real_client() -> None:
    # Many users behind the same web server must not share one rate-limit bucket.
    for i in range(12):
        client = APIClient(REMOTE_ADDR="10.0.0.5")
        response = client.post(
            "/api/v1/auth/otp/request/",
            {"phone": f"77100{i:04d}"},
            HTTP_X_FORWARDED_FOR=f"203.0.113.{i}",
        )
        assert response.status_code == 202
