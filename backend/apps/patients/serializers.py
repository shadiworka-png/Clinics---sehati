from datetime import date
from typing import Any

from rest_framework import serializers

from apps.accounts.serializers import PhoneField

from .models import Patient, PossibleDuplicate


def validate_birth_date(value: date) -> None:
    if value > date.today():
        raise serializers.ValidationError("تاريخ الميلاد في المستقبل")
    if value.year < 1900:
        raise serializers.ValidationError("تاريخ الميلاد غير صحيح")


class PatientSerializer(serializers.ModelSerializer[Patient]):
    date_of_birth = serializers.DateField(validators=[validate_birth_date])

    class Meta:
        model = Patient
        fields = ("id", "full_name", "date_of_birth", "sex", "phone", "relationship", "created_at")
        read_only_fields: tuple[str, ...] = ("id", "phone", "created_at")


class SelfPatientSerializer(PatientSerializer):
    class Meta(PatientSerializer.Meta):
        read_only_fields = ("id", "phone", "relationship", "created_at")


class FacilityPatientSerializer(PatientSerializer):
    phone = PhoneField(max_length=20, required=False, allow_blank=True)

    class Meta(PatientSerializer.Meta):
        read_only_fields: tuple[str, ...] = ("id", "relationship", "created_at")


class DuplicateMatchSerializer(serializers.Serializer[dict[str, Any]]):
    patient_id = serializers.IntegerField()
    reasons = serializers.ListField(child=serializers.CharField())


class PossibleDuplicateSerializer(serializers.ModelSerializer[PossibleDuplicate]):
    patient_a = PatientSerializer(read_only=True)
    patient_b = PatientSerializer(read_only=True)

    class Meta:
        model = PossibleDuplicate
        fields = ("id", "patient_a", "patient_b", "reasons", "status", "created_at", "resolved_at")


class ResolveDuplicateSerializer(serializers.Serializer[dict[str, Any]]):
    resolution = serializers.ChoiceField(
        choices=[PossibleDuplicate.Status.NOT_DUPLICATE, PossibleDuplicate.Status.CONFIRMED]
    )
