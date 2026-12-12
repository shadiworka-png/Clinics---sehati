from typing import Any

from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers

from .models import User
from .phone import normalize_phone


class PhoneField(serializers.CharField):
    def to_internal_value(self, data: Any) -> str:
        value = super().to_internal_value(data)
        try:
            return normalize_phone(value)
        except DjangoValidationError as exc:
            raise serializers.ValidationError(exc.messages) from exc


class OTPRequestSerializer(serializers.Serializer[dict[str, Any]]):
    phone = PhoneField(max_length=20)


class OTPVerifySerializer(serializers.Serializer[dict[str, Any]]):
    phone = PhoneField(max_length=20)
    code = serializers.RegexField(r"^\d{6}$")
    full_name = serializers.CharField(max_length=150, required=False, allow_blank=True)
    # The sign-in screen states that continuing accepts the current terms and privacy policy.
    accept_terms = serializers.BooleanField(required=False, default=False)


class SecondFactorSerializer(serializers.Serializer[dict[str, Any]]):
    mfa_token = serializers.CharField(required=False)
    code = serializers.CharField(max_length=20)


class SetupSerializer(serializers.Serializer[dict[str, Any]]):
    mfa_token = serializers.CharField(required=False)


class LogoutSerializer(serializers.Serializer[dict[str, Any]]):
    refresh = serializers.CharField()


class MeSerializer(serializers.ModelSerializer[User]):
    has_totp = serializers.BooleanField(read_only=True)
    terms_version_accepted = serializers.CharField(source="terms_version", read_only=True)
    terms_current = serializers.BooleanField(read_only=True)
    record_consent_current = serializers.BooleanField(read_only=True)

    class Meta:
        model = User
        fields = (
            "id",
            "phone",
            "full_name",
            "is_platform_admin",
            "has_totp",
            "date_joined",
            "terms_version_accepted",
            "terms_current",
            "record_consent_current",
        )
        read_only_fields = ("id", "phone", "is_platform_admin", "has_totp", "date_joined")
