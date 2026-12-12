import importlib

import pytest
from django.conf import settings

from apps.core.tasks import ping


def test_test_settings_are_safe() -> None:
    assert settings.DEBUG is False
    assert settings.LANGUAGE_CODE == "ar"
    assert settings.TIME_ZONE == "Asia/Aden"
    assert settings.USE_TZ is True


def test_api_requires_authentication_by_default() -> None:
    perms = settings.REST_FRAMEWORK["DEFAULT_PERMISSION_CLASSES"]
    assert perms == ["rest_framework.permissions.IsAuthenticated"]


def test_prod_settings_enforce_https(monkeypatch: pytest.MonkeyPatch) -> None:
    prod = importlib.import_module("config.settings.prod")
    assert prod.DEBUG is False
    assert prod.SECURE_SSL_REDIRECT is True
    assert prod.SESSION_COOKIE_SECURE is True
    assert prod.CSRF_COOKIE_SECURE is True
    assert prod.SECURE_HSTS_SECONDS >= 31536000
    assert prod.SECURE_REDIRECT_EXEMPT == [r"^api/health/"]  # only the probes


def test_base_settings_require_secret_key(monkeypatch: pytest.MonkeyPatch) -> None:
    import environ

    monkeypatch.delenv("DJANGO_SECRET_KEY", raising=False)
    monkeypatch.setattr(environ.Env, "read_env", staticmethod(lambda *a, **k: None))
    import config.settings.base as base

    with pytest.raises(environ.ImproperlyConfigured):
        importlib.reload(base)
    monkeypatch.setenv("DJANGO_SECRET_KEY", "test-only-insecure-key")
    importlib.reload(base)


def test_celery_task_runs_eagerly() -> None:
    assert ping.delay().get() == "pong"


@pytest.mark.django_db
def test_openapi_schema_is_admin_only(api_client) -> None:  # type: ignore[no-untyped-def]
    assert api_client.get("/api/schema/").status_code in (401, 403)
