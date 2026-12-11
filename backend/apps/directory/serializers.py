"""Public (no-login) representations. Only what a patient needs to choose a doctor."""

from typing import Any

from django.utils import timezone
from rest_framework import serializers

from apps.facilities.models import Facility, Service
from apps.staff.models import StaffMembership, WorkingHours

from .search import our_weekday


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
    today = serializers.SerializerMethodField()

    class Meta(DoctorCardSerializer.Meta):
        fields = (*DoctorCardSerializer.Meta.fields, "bio", "services", "facility_phone", "today")

    def get_today(self, obj: StaffMembership) -> dict[str, Any]:
        """Today's line, for "join today's queue". Reading never creates a queue."""
        from apps.booking.models import DoctorQueue, FacilityPolicy
        from apps.booking.queue import in_line

        day = timezone.localdate()
        queue = DoctorQueue.objects.filter(doctor=obj, date=day).select_related("current").first()
        return {
            "date": day,
            "works_today": obj.working_hours.filter(weekday=our_weekday(day)).exists(),
            "remote_queue": FacilityPolicy.for_facility(obj.facility).allow_remote_queue,
            "queue_id": queue.pk if queue else None,
            "queue_status": queue.status if queue else DoctorQueue.Status.OPEN,
            "waiting": in_line(queue).count() if queue else 0,
            "serving_number": queue.current.queue_number if queue and queue.current else None,
        }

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
