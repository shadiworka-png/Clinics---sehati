"""Terms of use, privacy policy and the record-sharing explainer."""

import pytest
from django.test import override_settings
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.audit.models import AuditLog
from conftest import client_for, last_code, make_user

pytestmark = pytest.mark.django_db

PHONE = "+967777123456"


def test_legal_texts_are_public_and_versioned(api_client: APIClient) -> None:
    body = api_client.get("/api/v1/legal/").json()
    assert body["terms_version"] and body["record_consent_version"]
    for key in ("terms", "privacy", "record_consent"):
        assert body[key]["title"]
        assert all(s["heading"] and s["body"] for s in body[key]["sections"])


def test_new_user_has_not_accepted() -> None:
    user = make_user()
    me = client_for(user).get("/api/v1/me/").json()
    assert me["terms_current"] is False
    assert me["terms_version_accepted"] == ""
    assert me["record_consent_current"] is False


def test_sign_in_with_accept_terms_records_version_and_audits(api_client: APIClient) -> None:
    api_client.post("/api/v1/auth/otp/request/", {"phone": PHONE})
    response = api_client.post(
        "/api/v1/auth/otp/verify/",
        {"phone": PHONE, "code": last_code(PHONE), "accept_terms": True},
        format="json",
    )
    assert response.status_code == 200
    user = User.objects.get(phone=PHONE)
    assert user.terms_current and user.terms_accepted_at is not None
    log = AuditLog.objects.get(metadata__event="terms_accepted")
    assert log.actor == user and log.metadata["version"] == user.terms_version


def test_sign_in_without_accept_leaves_terms_unaccepted(api_client: APIClient) -> None:
    api_client.post("/api/v1/auth/otp/request/", {"phone": PHONE})
    api_client.post("/api/v1/auth/otp/verify/", {"phone": PHONE, "code": last_code(PHONE)})
    assert User.objects.get(phone=PHONE).terms_current is False


def test_wrong_code_never_records_acceptance(api_client: APIClient) -> None:
    user = User.objects.create_user(PHONE)
    api_client.post("/api/v1/auth/otp/request/", {"phone": PHONE})
    api_client.post(
        "/api/v1/auth/otp/verify/",
        {"phone": PHONE, "code": "000000", "accept_terms": True},
        format="json",
    )
    user.refresh_from_db()
    assert user.terms_version == ""


def test_accept_terms_endpoint_and_new_version_asks_again() -> None:
    user = make_user()
    client = client_for(user)
    assert client.post("/api/v1/me/terms/").json()["terms_current"] is True
    client.post("/api/v1/me/terms/")  # repeating does not log twice
    assert AuditLog.objects.filter(metadata__event="terms_accepted").count() == 1
    with override_settings(LEGAL_TERMS_VERSION="2099-01-01"):
        assert client.get("/api/v1/me/").json()["terms_current"] is False
        assert client.post("/api/v1/me/terms/").json()["terms_version_accepted"] == "2099-01-01"


def test_record_consent_is_stored_and_audited() -> None:
    user = make_user()
    body = client_for(user).post("/api/v1/me/record-consent/").json()
    assert body["record_consent_current"] is True
    user.refresh_from_db()
    assert user.record_consent_at is not None
    assert AuditLog.objects.filter(metadata__event="record_consent_accepted", actor=user).exists()


def test_accepting_needs_sign_in(api_client: APIClient) -> None:
    assert api_client.post("/api/v1/me/terms/").status_code == 401
    assert api_client.post("/api/v1/me/record-consent/").status_code == 401


def test_me_cannot_write_acceptance_fields() -> None:
    user = make_user()
    client_for(user).patch(
        "/api/v1/me/", {"terms_version_accepted": "x", "terms_current": True}, format="json"
    )
    user.refresh_from_db()
    assert user.terms_version == ""
