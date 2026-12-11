import re

from django.utils import timezone
from rest_framework import serializers

from .models import Consent, ConsentRequest, Icd10Code


class Icd10Serializer(serializers.ModelSerializer[Icd10Code]):
    class Meta:
        model = Icd10Code
        fields = ("id", "code", "label_ar", "label_en", "is_active")
        read_only_fields = ("id",)

    def validate_code(self, value: str) -> str:
        code = value.strip().upper()
        # A letter, two digits, optionally a dot and one or two more characters (WHO ICD-10).
        if not re.fullmatch(r"[A-Z][0-9]{2}(\.[0-9A-Z]{1,2})?", code):
            raise serializers.ValidationError("رمز ICD-10 غير صحيح، مثال: J06.9")
        return code


def _doctor(membership: object) -> dict[str, object] | None:
    if membership is None:
        return None
    return {"id": membership.pk, "full_name": membership.user.full_name}  # type: ignore[attr-defined]


class ConsentSerializer(serializers.ModelSerializer[Consent]):
    patient = serializers.SerializerMethodField()
    facility = serializers.SerializerMethodField()
    doctor = serializers.SerializerMethodField()
    active = serializers.SerializerMethodField()

    class Meta:
        model = Consent
        fields = (
            "id",
            "patient",
            "facility",
            "doctor",
            "method",
            "starts_at",
            "ends_at",
            "revoked_at",
            "active",
        )
        read_only_fields = fields

    def get_patient(self, obj: Consent) -> dict[str, object]:
        return {"id": obj.patient_id, "full_name": obj.patient.full_name}

    def get_facility(self, obj: Consent) -> dict[str, object]:
        return {"id": obj.facility_id, "name": obj.facility.name}

    def get_doctor(self, obj: Consent) -> dict[str, object] | None:
        return _doctor(obj.doctor)

    def get_active(self, obj: Consent) -> bool:
        now = timezone.now()
        return obj.revoked_at is None and (obj.ends_at is None or obj.ends_at > now)


class GrantSerializer(serializers.Serializer[dict[str, object]]):
    patient = serializers.IntegerField(required=False, allow_null=True)
    facility = serializers.IntegerField()
    doctor = serializers.IntegerField(required=False, allow_null=True)
    duration = serializers.ChoiceField(
        choices=ConsentRequest.Duration.choices, default=ConsentRequest.Duration.UNTIL_REVOKED
    )
    method = serializers.ChoiceField(
        choices=[Consent.Method.APP, Consent.Method.WEB], default=Consent.Method.WEB
    )


class AnswerSerializer(serializers.Serializer[dict[str, object]]):
    method = serializers.ChoiceField(
        choices=[Consent.Method.APP, Consent.Method.WEB], default=Consent.Method.WEB
    )


class ConsentRequestSerializer(serializers.ModelSerializer[ConsentRequest]):
    patient = serializers.SerializerMethodField()
    facility = serializers.SerializerMethodField()
    doctor = serializers.SerializerMethodField()

    class Meta:
        model = ConsentRequest
        fields = (
            "id",
            "patient",
            "facility",
            "doctor",
            "scope",
            "duration",
            "status",
            "expires_at",
            "created_at",
        )
        read_only_fields = fields

    def get_patient(self, obj: ConsentRequest) -> dict[str, object]:
        return {"id": obj.patient_id, "full_name": obj.patient.full_name}

    def get_facility(self, obj: ConsentRequest) -> dict[str, object]:
        return {"id": obj.facility_id, "name": obj.facility.name}

    def get_doctor(self, obj: ConsentRequest) -> dict[str, object] | None:
        return _doctor(obj.doctor)


class RequestAccessSerializer(serializers.Serializer[dict[str, object]]):
    scope = serializers.ChoiceField(
        choices=ConsentRequest.Scope.choices, default=ConsentRequest.Scope.FACILITY
    )
    duration = serializers.ChoiceField(
        choices=ConsentRequest.Duration.choices, default=ConsentRequest.Duration.UNTIL_REVOKED
    )


class VerifyCodeSerializer(serializers.Serializer[dict[str, object]]):
    code = serializers.RegexField(r"^\s*\d{6}\s*$", error_messages={"invalid": "الرمز 6 أرقام"})
