from datetime import timedelta
from typing import Any

from django.utils import timezone
from rest_framework import serializers

from .models import Appointment, FacilityPolicy
from .services import starts_at


class PolicySerializer(serializers.ModelSerializer[FacilityPolicy]):
    class Meta:
        model = FacilityPolicy
        fields = (
            "booking_window_days",
            "cancel_cutoff_minutes",
            "no_show_grace_minutes",
            "max_no_shows",
            "no_show_period_days",
            "block_days",
            "allow_remote_queue",
            "updated_at",
        )
        read_only_fields = ("updated_at",)


class SlotSerializer(serializers.Serializer[Any]):
    start = serializers.TimeField(format="%H:%M")
    end = serializers.TimeField(format="%H:%M")
    available = serializers.BooleanField()


class SlotQuerySerializer(serializers.Serializer[Any]):
    date = serializers.DateField()
    service = serializers.IntegerField(required=False, min_value=1)


class BookSerializer(serializers.Serializer[Any]):
    doctor = serializers.IntegerField(min_value=1)
    service = serializers.IntegerField(required=False, min_value=1, allow_null=True)
    date = serializers.DateField()
    slot_start = serializers.TimeField()
    patient = serializers.IntegerField(
        required=False, min_value=1, allow_null=True, help_text="Omit to book for yourself."
    )
    source = serializers.ChoiceField(  # type: ignore[assignment]
        choices=[Appointment.Source.APP, Appointment.Source.WEB], default=Appointment.Source.WEB
    )


class CancelSerializer(serializers.Serializer[Any]):
    reason = serializers.CharField(required=False, allow_blank=True, max_length=200)


class AppointmentSerializer(serializers.ModelSerializer[Appointment]):
    patient = serializers.SerializerMethodField()
    doctor = serializers.SerializerMethodField()
    facility = serializers.SerializerMethodField()
    service = serializers.SerializerMethodField()
    slot_start = serializers.TimeField(format="%H:%M", read_only=True)
    slot_end = serializers.TimeField(format="%H:%M", read_only=True)
    can_cancel = serializers.SerializerMethodField()

    class Meta:
        model = Appointment
        fields = (
            "id",
            "kind",
            "status",
            "date",
            "slot_start",
            "slot_end",
            "queue_number",
            "source",
            "patient",
            "doctor",
            "facility",
            "service",
            "can_cancel",
            "created_at",
            "cancelled_at",
        )
        read_only_fields = fields

    def get_patient(self, obj: Appointment) -> dict[str, Any]:
        return {"id": obj.patient_id, "full_name": obj.patient.full_name}

    def get_doctor(self, obj: Appointment) -> dict[str, Any]:
        return {"id": obj.doctor_id, "full_name": obj.doctor.user.full_name}

    def get_facility(self, obj: Appointment) -> dict[str, Any]:
        f = obj.facility
        return {"id": f.pk, "name": f.name, "address": f.address, "landmark": f.landmark}

    def get_service(self, obj: Appointment) -> dict[str, Any] | None:
        s = obj.service
        return None if s is None else {"id": s.pk, "name": s.name, "price_yer": s.price_yer}

    def get_can_cancel(self, obj: Appointment) -> bool:
        if obj.status != Appointment.Status.BOOKED:
            return False
        begins = starts_at(obj)
        if begins is None:
            return True
        policy = FacilityPolicy.for_facility(obj.facility)
        return timezone.now() <= begins - timedelta(minutes=policy.cancel_cutoff_minutes)
