from typing import Any

from django.conf import settings
from django.db import transaction
from django.utils import timezone
from drf_spectacular.utils import extend_schema
from rest_framework import generics, serializers, status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken, OutstandingToken
from rest_framework_simplejwt.tokens import RefreshToken

from apps.audit.models import AuditLog
from apps.audit.service import client_ip, record

from . import legal, mfa, otp
from .models import DeletionRequest, User
from .phone import mask_phone
from .serializers import (
    LogoutSerializer,
    MeSerializer,
    OTPRequestSerializer,
    OTPVerifySerializer,
    SecondFactorSerializer,
    SetupSerializer,
)
from .tokens import issue_tokens, make_mfa_token, read_mfa_token

MESSAGES = {
    "invalid_code": "الرمز غير صحيح أو منتهي الصلاحية",
    "locked": "تم إيقاف المحاولات مؤقتًا. حاول لاحقًا",
    "too_many_requests": "طلبات كثيرة. انتظر قليلًا ثم حاول مجددًا",
    "inactive": "هذا الحساب موقوف",
    "mfa_token_invalid": "انتهت الجلسة. سجّل الدخول من جديد",
    "already_enabled": "التحقق الثنائي مفعّل مسبقًا",
}


def error(code: str, http_status: int, retry_after: int | None = None) -> Response:
    response = Response({"code": code, "detail": MESSAGES[code]}, status=http_status)
    if retry_after:
        response["Retry-After"] = str(retry_after)
    return response


class AuthView(APIView):
    permission_classes = [AllowAny]
    authentication_classes: list[type] = []
    throttle_scope = "auth"


class OTPRequestView(AuthView):
    """Send a 6-digit code by SMS. Same response whether or not the phone is registered."""

    @extend_schema(request=OTPRequestSerializer, responses={202: None})
    def post(self, request: Request) -> Response:
        serializer = OTPRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        phone = serializer.validated_data["phone"]
        try:
            otp.issue(phone, client_ip(request))
        except otp.OTPError as exc:
            return error(exc.code, status.HTTP_429_TOO_MANY_REQUESTS, exc.retry_after)
        record(AuditLog.Action.OTP_REQUESTED, request=request, phone=mask_phone(phone))
        return Response({"detail": "تم إرسال الرمز"}, status=status.HTTP_202_ACCEPTED)


class OTPVerifyView(AuthView):
    """Log in or sign up with the SMS code.

    Returns tokens, or `mfa_required` / `mfa_setup_required` with an `mfa_token` for
    admins and facility owners.
    """

    @extend_schema(request=OTPVerifySerializer, responses={200: dict})
    def post(self, request: Request) -> Response:
        serializer = OTPVerifySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        phone = data["phone"]
        try:
            otp.verify(phone, data["code"])
        except otp.OTPError as exc:
            action = (
                AuditLog.Action.LOCKED_OUT if exc.code == "locked" else AuditLog.Action.LOGIN_FAILED
            )
            record(action, request=request, phone=mask_phone(phone))
            http = (
                status.HTTP_429_TOO_MANY_REQUESTS
                if exc.code == "locked"
                else status.HTTP_400_BAD_REQUEST
            )
            return error(exc.code, http, exc.retry_after)

        with transaction.atomic():
            user, created = User.objects.get_or_create(
                phone=phone, defaults={"full_name": data.get("full_name", "")}
            )
            if created:
                user.set_unusable_password()
                user.save(update_fields=["password"])
                record(AuditLog.Action.CREATE, request=request, actor=user, target=user)
        if not user.is_active:
            return error("inactive", status.HTTP_403_FORBIDDEN)
        if data.get("accept_terms") and not user.terms_current:
            accept_terms(user, request)

        if mfa.requires_second_factor(user):
            key = "mfa_required" if user.has_totp else "mfa_setup_required"
            return Response({key: True, "mfa_token": make_mfa_token(user), "created": created})

        record(AuditLog.Action.LOGIN, request=request, actor=user, target=user)
        return Response({**issue_tokens(user, mfa=False), "created": created})


def _second_factor_user(request: Request, mfa_token: str | None) -> User | None:
    """The user is either mid-login (mfa_token) or already signed in (step-up)."""
    if mfa_token:
        return read_mfa_token(mfa_token)
    user = request.user
    return user if isinstance(user, User) and user.is_authenticated else None


class SecondFactorBase(APIView):
    permission_classes = [AllowAny]
    throttle_scope = "auth"


class TOTPSetupView(SecondFactorBase):
    """Start authenticator-app enrollment. Returns the otpauth URI for a QR code."""

    @extend_schema(request=SetupSerializer, responses={200: dict})
    def post(self, request: Request) -> Response:
        serializer = SetupSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = _second_factor_user(request, serializer.validated_data.get("mfa_token"))
        if user is None:
            return error("mfa_token_invalid", status.HTTP_401_UNAUTHORIZED)
        try:
            uri = mfa.start_setup(user)
        except ValueError:
            return error("already_enabled", status.HTTP_400_BAD_REQUEST)
        return Response({"otpauth_uri": uri, "secret": user.totp_secret})


class TOTPVerifyView(SecondFactorBase):
    """Finish login (or enrollment) with an authenticator or recovery code."""

    @extend_schema(request=SecondFactorSerializer, responses={200: dict})
    def post(self, request: Request) -> Response:
        serializer = SecondFactorSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = _second_factor_user(request, serializer.validated_data.get("mfa_token"))
        if user is None:
            return error("mfa_token_invalid", status.HTTP_401_UNAUTHORIZED)
        locked = mfa.is_locked(user)
        if locked:
            return error("locked", status.HTTP_429_TOO_MANY_REQUESTS, locked)
        was_enabled = user.has_totp
        ok, recovery_codes = mfa.verify(user, serializer.validated_data["code"])
        if not ok:
            record(AuditLog.Action.TOTP_FAILED, request=request, actor=user, target=user)
            return error("invalid_code", status.HTTP_400_BAD_REQUEST)
        if not was_enabled:
            record(AuditLog.Action.TOTP_ENABLED, request=request, actor=user, target=user)
        record(AuditLog.Action.LOGIN, request=request, actor=user, target=user, mfa=True)
        body: dict[str, Any] = issue_tokens(user, mfa=True)
        if recovery_codes:
            body["recovery_codes"] = recovery_codes
        return Response(body)


class LogoutView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(request=LogoutSerializer, responses={205: None})
    def post(self, request: Request) -> Response:
        serializer = LogoutSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            token = RefreshToken(serializer.validated_data["refresh"])
            if str(token.get("user_id")) == str(request.user.pk):
                token.blacklist()
        except TokenError:
            pass
        record(AuditLog.Action.LOGOUT, request=request, target=request.user)  # type: ignore[arg-type]
        return Response(status=status.HTTP_205_RESET_CONTENT)


class MeView(generics.RetrieveUpdateAPIView[User]):
    serializer_class = MeSerializer
    permission_classes = [IsAuthenticated]
    http_method_names = ["get", "patch"]

    def get_object(self) -> User:
        user = self.request.user
        if not isinstance(user, User):  # IsAuthenticated guarantees this
            raise TypeError("expected an authenticated user")
        return user


def _signed_in(request: Request) -> User:
    user = request.user
    if not isinstance(user, User):  # IsAuthenticated guarantees this
        raise TypeError("expected an authenticated user")
    return user


def accept_terms(user: User, request: Request) -> None:
    user.terms_version = settings.LEGAL_TERMS_VERSION
    user.terms_accepted_at = timezone.now()
    user.save(update_fields=["terms_version", "terms_accepted_at"])
    record(
        AuditLog.Action.UPDATE,
        request=request,
        actor=user,
        target=user,
        event="terms_accepted",
        version=user.terms_version,
    )


class LegalView(APIView):
    """Current terms of use, privacy policy and record-sharing explainer (public)."""

    permission_classes = [AllowAny]

    @extend_schema(responses={200: dict})
    def get(self, request: Request) -> Response:
        return Response(legal.documents())


class AcceptTermsView(APIView):
    """Accept the current terms and privacy policy."""

    permission_classes = [IsAuthenticated]

    @extend_schema(request=None, responses={200: MeSerializer})
    def post(self, request: Request) -> Response:
        user = _signed_in(request)
        if not user.terms_current:
            accept_terms(user, request)
        return Response(MeSerializer(user).data)


class AcceptRecordConsentView(APIView):
    """The patient has read how their medical record is shared."""

    permission_classes = [IsAuthenticated]

    @extend_schema(request=None, responses={200: MeSerializer})
    def post(self, request: Request) -> Response:
        user = _signed_in(request)
        if not user.record_consent_current:
            user.record_consent_version = settings.RECORD_CONSENT_VERSION
            user.record_consent_at = timezone.now()
            user.save(update_fields=["record_consent_version", "record_consent_at"])
            record(
                AuditLog.Action.UPDATE,
                request=request,
                actor=user,
                target=user,
                event="record_consent_accepted",
                version=user.record_consent_version,
            )
        return Response(MeSerializer(user).data)


class DeletionRequestSerializer(serializers.Serializer[Any]):
    reason = serializers.CharField(max_length=300, required=False, allow_blank=True)


class DeletionRequestView(APIView):
    """Delete my account (asked from the app's account screen).

    Signing in stops at once: the account is deactivated, its refresh tokens are revoked and
    its phones stop getting push. Staff finish the deletion within 30 days.
    """

    permission_classes = [IsAuthenticated]

    @extend_schema(request=DeletionRequestSerializer, responses={202: None})
    def post(self, request: Request) -> Response:
        body = DeletionRequestSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        user = _signed_in(request)
        with transaction.atomic():
            DeletionRequest.objects.create(user=user, reason=body.validated_data.get("reason", ""))
            user.is_active = False
            user.save(update_fields=["is_active"])
            user.device_tokens.all().delete()
            for token in OutstandingToken.objects.filter(user=user):
                BlacklistedToken.objects.get_or_create(token=token)
        record(AuditLog.Action.DELETION_REQUESTED, request=request, target=user)
        return Response(status=status.HTTP_202_ACCEPTED)
