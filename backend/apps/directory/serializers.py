"""Public (no-login) representations. Only what a patient needs to choose a doctor."""

from typing import Any

from rest_framework import serializers

from apps.facilities.models import Facility, Service
from apps.staff.models import StaffMembership, WorkingHours


class PublicHoursSerializer(serializers.ModelSerializer[WorkingHours]):
    class Meta:
        model = WorkingHours
        fields = ("weekday", "start_time", "end_time")


class PublicServiceSerializer(serializers.ModelSerializer[Service]):
    class Meta:
        model = Service
        fields = ("id", "name", "price_yer", "duration_minutes")


class FacilityBriefSerializer(serializers.ModelSerializer[Facility]):
    district_name = serializers.CharField(source="district.name")

    class Meta:
        model = Facility
        fields: tuple[str, ...] = (
            "id",
            "kind",
            "name",
            "district",
            "district_name",
            "address",
            "landmark",
        )


class DoctorCardSerializer(serializers.ModelSerializer[StaffMembership]):
    """A doctor at one facility (the membership id is the public doctor id)."""

    full_name = serializers.CharField(source="user.full_name")
    specialties = serializers.SerializerMethodField()
    facility = FacilityBriefSerializer()
    working_hours = PublicHoursSerializer(many=True)

    class Meta:
        model = StaffMembership
        fields: tuple[str, ...] = ("id", "full_name", "specialties", "facility", "working_hours")

    def get_specialties(self, obj: StaffMembership) -> list[dict[str, Any]]:
        profile = getattr(obj.user, "doctor_profile", None)
        if profile is None:
            return []
        return [{"id": s.pk, "name": s.name} for s in profile.specialties.all()]


class DoctorProfileSerializer(DoctorCardSerializer):
    bio = serializers.SerializerMethodField()
    services = serializers.SerializerMethodField()
    facility_phone = serializers.CharField(source="facility.phone")

    class Meta(DoctorCardSerializer.Meta):
        fields = (*DoctorCardSerializer.Meta.fields, "bio", "services", "facility_phone")

    def get_bio(self, obj: StaffMembership) -> str:
        profile = getattr(obj.user, "doctor_profile", None)
        return profile.bio if profile else ""

    def get_services(self, obj: StaffMembership) -> list[dict[str, Any]]:
        services = obj.facility.services.filter(is_active=True)
        return PublicServiceSerializer(services, many=True).data  # type: ignore[return-value]


class FacilityProfileSerializer(FacilityBriefSerializer):
    services = serializers.SerializerMethodField()
    doctors = serializers.SerializerMethodField()

    class Meta(FacilityBriefSerializer.Meta):
        fields = (
            *FacilityBriefSerializer.Meta.fields,
            "phone",
            "description",
            "services",
            "doctors",
        )

    def get_services(self, obj: Facility) -> list[dict[str, Any]]:
        return PublicServiceSerializer(  # type: ignore[return-value]
            obj.services.filter(is_active=True), many=True
        ).data

    def get_doctors(self, obj: Facility) -> list[dict[str, Any]]:
        from .search import doctors

        members = doctors(facility=obj.pk)
        return [
            {
                "id": m.pk,
                "full_name": m.user.full_name,
                "specialties": DoctorCardSerializer().get_specialties(m),
            }
            for m in members
        ]
