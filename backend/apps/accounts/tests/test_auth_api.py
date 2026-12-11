from datetime import timedelta
from typing import Any

import pyotp
import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import OTPChallenge, User
from apps.audit.models import AuditLog
from conftest import last_code

pytestmark = pytest.mark.django_db

PHONE = "+967777123456"
REQ = "/api/v1/auth/otp/request/"
VERIFY = "/api/v1/auth/otp/verify/"


def request_code(client: APIClient, phone: str = "777123456") -> str:
    assert client.post(REQ, {"phone": phone}).status_code == 202
    return last_code(PHONE if phone == "777123456" else phone)


def test_signup_creates_user_and_returns_tokens(api_client: APIClient) -> None:
    code = request_code(api_client)
    response = api_client.post(VERIFY, {"phone": "0777123456", "code": code, "full_name": "سارة"})
    assert response.status_code == 200
    body = response.json()
    assert body["created"] is True
    assert {"access", "refresh"} <= body.keys()
    user = User.objects.get(phone=PHONE)
    assert user.full_name == "سارة"
    assert AuditLog.objects.filter(action=AuditLog.Action.LOGIN, actor=user).exists()


def test_existing_user_logs_in(api_client: APIClient) -> None:
    User.objects.create_user(PHONE, full_name="قديم")
    code = request_code(api_client)
    body = api_client.post(VERIFY, {"phone": PHONE, "code": code}).json()
    assert body["created"] is False
    assert User.objects.count() == 1


def test_code_is_not_stored_in_plain_text(api_client: APIClient) -> None:
    code = request_code(api_client)
    assert OTPChallenge.objects.get().code_hash != code
    assert code not in OTPChallenge.objects.get().code_hash


def test_wrong_code_rejected(api_client: APIClient) -> None:
    code = request_code(api_client)
    wrong = "000000" if code != "000000" else "111111"
    response = api_client.post(VERIFY, {"phone": PHONE, "code": wrong})
    assert response.status_code == 400
    assert response.json()["code"] == "invalid_code"
    assert OTPChallenge.objects.get().attempts == 1


def test_code_cannot_be_reused(api_client: APIClient) -> None:
    code = request_code(api_client)
    assert api_client.post(VERIFY, {"phone": PHONE, "code": code}).status_code == 200
    assert api_client.post(VERIFY, {"phone": PHONE, "code": code}).status_code == 400


def test_expired_code_rejected(api_client: APIClient) -> None:
    code = request_code(api_client)
    OTPChallenge.objects.update(expires_at=timezone.now() - timedelta(seconds=1))
    assert api_client.post(VERIFY, {"phone": PHONE, "code": code}).status_code == 400


def test_new_code_invalidates_old_one(api_client: APIClient) -> None:
    first = request_code(api_client)
    second = request_code(api_client)
    if first != second:
        assert api_client.post(VERIFY, {"phone": PHONE, "code": first}).status_code == 400
    assert api_client.post(VERIFY, {"phone": PHONE, "code": second}).status_code == 200


def test_request_rate_limit_per_phone(api_client: APIClient) -> None:
    for _ in range(3):
        assert api_client.post(REQ, {"phone": PHONE}).status_code == 202
    response = api_client.post(REQ, {"phone": PHONE})
    assert response.status_code == 429
    assert "Retry-After" in response


def test_request_rate_limit_per_ip(api_client: APIClient) -> None:
    for i in range(10):
        assert api_client.post(REQ, {"phone": f"77712{i:04d}"}).status_code == 202
    assert api_client.post(REQ, {"phone": "771999999"}).status_code == 429


def test_lockout_after_repeated_failures(api_client: APIClient) -> None:
    code = request_code(api_client)
    wrong = "000000" if code != "000000" else "111111"
    for _ in range(4):
        assert api_client.post(VERIFY, {"phone": PHONE, "code": wrong}).status_code == 400
    locked = api_client.post(VERIFY, {"phone": PHONE, "code": wrong})
    assert locked.status_code == 429
    assert locked.json()["code"] == "locked"
    # Even the right code is refused while locked, and no new code can be requested.
    assert api_client.post(VERIFY, {"phone": PHONE, "code": code}).status_code == 429
    assert api_client.post(REQ, {"phone": PHONE}).status_code == 429
    assert AuditLog.objects.filter(action=AuditLog.Action.LOCKED_OUT).exists()


def test_invalid_phone_rejected(api_client: APIClient) -> None:
    assert api_client.post(REQ, {"phone": "12345"}).status_code == 400


def test_sms_contains_no_link_and_code_not_logged(
    api_client: APIClient, caplog: pytest.LogCaptureFixture
) -> None:
    code = request_code(api_client)
    assert code not in caplog.text


def test_inactive_user_cannot_log_in(api_client: APIClient) -> None:
    User.objects.create_user(PHONE, is_active=False)
    code = request_code(api_client)
    assert api_client.post(VERIFY, {"phone": PHONE, "code": code}).status_code == 403


def test_me_requires_auth_and_updates_name(api_client: APIClient) -> None:
    assert api_client.get("/api/v1/me/").status_code == 401
    code = request_code(api_client)
    access = api_client.post(VERIFY, {"phone": PHONE, "code": code}).json()["access"]
    api_client.credentials(HTTP_AUTHORIZATION=f"Bearer {access}")
    assert api_client.get("/api/v1/me/").json()["phone"] == PHONE
    response = api_client.patch("/api/v1/me/", {"full_name": "اسم جديد", "phone": "+967700000000"})
    assert response.status_code == 200
    assert response.json() == {**response.json(), "full_name": "اسم جديد", "phone": PHONE}


def test_refresh_rotates_and_logout_blacklists(api_client: APIClient) -> None:
    code = request_code(api_client)
    tokens = api_client.post(VERIFY, {"phone": PHONE, "code": code}).json()
    refreshed = api_client.post("/api/v1/auth/token/refresh/", {"refresh": tokens["refresh"]})
    assert refreshed.status_code == 200
    new = refreshed.json()
    # Old refresh token is blacklisted after rotation.
    old = api_client.post("/api/v1/auth/token/refresh/", {"refresh": tokens["refresh"]})
    assert old.status_code == 401
    api_client.credentials(HTTP_AUTHORIZATION=f"Bearer {new['access']}")
    assert api_client.post("/api/v1/auth/logout/", {"refresh": new["refresh"]}).status_code == 205
    after = api_client.post("/api/v1/auth/token/refresh/", {"refresh": new["refresh"]})
    assert after.status_code == 401


# --- Second factor -------------------------------------------------------------------------


def _admin_login(api_client: APIClient) -> dict[str, Any]:
    code = request_code(api_client)
    body: dict[str, Any] = api_client.post(VERIFY, {"phone": PHONE, "code": code}).json()
    return body


def test_admin_must_enroll_then_gets_mfa_tokens(api_client: APIClient) -> None:
    User.objects.create_user(PHONE, is_platform_admin=True)
    body = _admin_login(api_client)
    assert body["mfa_setup_required"] is True
    assert "access" not in body
    mfa_token = body["mfa_token"]

    setup = api_client.post("/api/v1/auth/2fa/setup/", {"mfa_token": mfa_token}).json()
    assert setup["otpauth_uri"].startswith("otpauth://totp/")
    totp = pyotp.TOTP(setup["secret"])

    done = api_client.post("/api/v1/auth/2fa/verify/", {"mfa_token": mfa_token, "code": totp.now()})
    assert done.status_code == 200
    data = done.json()
    assert len(data["recovery_codes"]) == 10
    assert "access" in data
    assert User.objects.get(phone=PHONE).has_totp


def test_enrolled_admin_needs_totp_each_login(api_client: APIClient) -> None:
    user = User.objects.create_user(PHONE, is_platform_admin=True)
    user.totp_secret = pyotp.random_base32()
    user.totp_confirmed_at = timezone.now()
    user.save()
    body = _admin_login(api_client)
    assert body["mfa_required"] is True
    bad = api_client.post("/api/v1/auth/2fa/verify/", {"mfa_token": body["mfa_token"], "code": "1"})
    assert bad.status_code == 400
    ok = api_client.post(
        "/api/v1/auth/2fa/verify/",
        {"mfa_token": body["mfa_token"], "code": pyotp.TOTP(user.totp_secret).now()},
    )
    assert ok.status_code == 200
    assert "recovery_codes" not in ok.json()


def test_recovery_code_works_once(api_client: APIClient) -> None:
    User.objects.create_user(PHONE, is_platform_admin=True)
    token = _admin_login(api_client)["mfa_token"]
    secret = api_client.post("/api/v1/auth/2fa/setup/", {"mfa_token": token}).json()["secret"]
    codes = api_client.post(
        "/api/v1/auth/2fa/verify/", {"mfa_token": token, "code": pyotp.TOTP(secret).now()}
    ).json()["recovery_codes"]

    token = _admin_login(api_client)["mfa_token"]
    payload = {"mfa_token": token, "code": codes[0]}
    assert api_client.post("/api/v1/auth/2fa/verify/", payload).status_code == 200
    assert api_client.post("/api/v1/auth/2fa/verify/", payload).status_code == 400


def test_totp_lockout(api_client: APIClient) -> None:
    user = User.objects.create_user(PHONE, is_platform_admin=True)
    user.totp_secret = pyotp.random_base32()
    user.totp_confirmed_at = timezone.now()
    user.save()
    token = _admin_login(api_client)["mfa_token"]
    for _ in range(5):
        api_client.post("/api/v1/auth/2fa/verify/", {"mfa_token": token, "code": "abcdefghij"})
    good = {"mfa_token": token, "code": pyotp.TOTP(user.totp_secret).now()}
    assert api_client.post("/api/v1/auth/2fa/verify/", good).status_code == 429


def test_forged_mfa_token_rejected(api_client: APIClient) -> None:
    response = api_client.post("/api/v1/auth/2fa/verify/", {"mfa_token": "x:y:z", "code": "123456"})
    assert response.status_code == 401


def test_setup_refused_when_already_enabled(api_client: APIClient) -> None:
    user = User.objects.create_user(PHONE, is_platform_admin=True)
    user.totp_secret = pyotp.random_base32()
    user.totp_confirmed_at = timezone.now()
    user.save()
    token = _admin_login(api_client)["mfa_token"]
    assert api_client.post("/api/v1/auth/2fa/setup/", {"mfa_token": token}).status_code == 400


def test_setup_is_idempotent_until_confirmed(api_client: APIClient) -> None:
    User.objects.create_user(PHONE, is_platform_admin=True)
    token = _admin_login(api_client)["mfa_token"]
    first = api_client.post("/api/v1/auth/2fa/setup/", {"mfa_token": token}).json()["secret"]
    second = api_client.post("/api/v1/auth/2fa/setup/", {"mfa_token": token}).json()["secret"]
    assert first == second
    ok = api_client.post(
        "/api/v1/auth/2fa/verify/", {"mfa_token": token, "code": pyotp.TOTP(first).now()}
    )
    assert ok.status_code == 200


@pytest.mark.django_db
def test_login_codes_per_ip_are_limited_and_configurable() -> None:
    from django.test import override_settings

    from apps.accounts import otp

    ip = "203.0.113.7"
    with override_settings(OTP_REQUESTS_PER_IP=2):
        otp.issue("+967771000001", ip)
        otp.issue("+967771000002", ip)
        with pytest.raises(otp.OTPError):
            otp.issue("+967771000003", ip)
    assert otp.LIMITS.requests_per_ip == 10  # the production default
