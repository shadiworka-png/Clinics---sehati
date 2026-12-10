from typing import Any

from rest_framework import serializers

from apps.accounts.serializers import PhoneField
from apps.facilities.models import Specialty

from .models import Doctor, Role, StaffMembership, WorkingHours


class StaffSerializer(serializers.ModelSerializer[StaffMembership]):
    phone = serializers.CharField(source="user.phone", read_only=True)
    full_name = serializers.CharField(source="user.full_name", read_only=True)

    class Meta:
        model = StaffMembership
        fields = ("id", "user", "phone", "full_name", "role", "is_active", "created_at")
        read_only_fields = fields


class AddStaffSerializer(serializers.Serializer[dict[str, Any]]):
    phone = PhoneField(max_length=20)
    full_name = serializers.CharField(max_length=150)
    role = serializers.ChoiceField(choices=[r for r in Role.values if r != Role.OWNER])
    license_number = serializers.CharField(max_length=50, required=False, allow_blank=True)
    specialties = serializers.PrimaryKeyRelatedField(
        queryset=Specialty.objects.all(), many=True, required=False
    )


class WorkingHoursSerializer(serializers.ModelSerializer[WorkingHours]):
    class Meta:
        model = WorkingHours
        fields = ("weekday", "start_time", "end_time")


class DoctorSerializer(serializers.ModelSerializer[StaffMembership]):
    """A doctor as seen inside one facility: membership + shared professional profile."""

    phone = serializers.CharField(source="user.phone", read_only=True)
    full_name = serializers.CharField(source="user.full_name", read_only=True)
    license_number = serializers.CharField(
        source="user.doctor_profile.license_number", read_only=True
    )
    bio = serializers.CharField(source="user.doctor_profile.bio", read_only=True)
    specialties = serializers.SerializerMethodField()
    working_hours = WorkingHoursSerializer(many=True, read_only=True)

    class Meta:
        model = StaffMembership
        fields = (
            "id",
            "phone",
            "full_name",
            "license_number",
            "bio",
            "specialties",
            "working_hours",
            "is_active",
        )

    def get_specialties(self, obj: StaffMembership) -> list[dict[str, Any]]:
        return [{"id": s.pk, "name": s.name} for s in obj.user.doctor_profile.specialties.all()]


class DoctorProfileUpdateSerializer(serializers.ModelSerializer[Doctor]):
    specialties = serializers.PrimaryKeyRelatedField(queryset=Specialty.objects.all(), many=True)

    class Meta:
        model = Doctor
        fields = ("license_number", "bio", "specialties")
