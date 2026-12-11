import pytest
from django.test import override_settings
from rest_framework.test import APIClient


@pytest.mark.django_db
@override_settings(APP_MIN_VERSION="0.2.0", APP_LATEST_VERSION="0.3.1", SUPPORT_PHONE="04210000")
def test_app_config_is_public_and_cacheable() -> None:
    response = APIClient().get("/api/v1/app/config/")
    assert response.status_code == 200
    assert response.json() == {
        "min_version": "0.2.0",
        "latest_version": "0.3.1",
        "download_url": "",
        "support_phone": "04210000",
    }
    assert "max-age=300" in response["Cache-Control"]
