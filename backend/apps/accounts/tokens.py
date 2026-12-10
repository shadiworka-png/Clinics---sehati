"""JWT issuing and the short-lived token that links the SMS step to the 2FA step."""

from typing import Any

from django.core import signing
from rest_framework_simplejwt.tokens import RefreshToken

from .models import User

MFA_SALT = "sehati.accounts.mfa"
MFA_MAX_AGE = 300  # seconds


def issue_tokens(user: User, *, mfa: bool) -> dict[str, Any]:
    refresh = RefreshToken.for_user(user)
    refresh["mfa"] = mfa  # copied into every access token made from this refresh token
    return {"access": str(refresh.access_token), "refresh": str(refresh)}


def make_mfa_token(user: User) -> str:
    return signing.dumps({"uid": user.pk}, salt=MFA_SALT)


def read_mfa_token(token: str) -> User | None:
    try:
        data = signing.loads(token, salt=MFA_SALT, max_age=MFA_MAX_AGE)
    except signing.BadSignature:
        return None
    return User.objects.filter(pk=data.get("uid"), is_active=True).first()
