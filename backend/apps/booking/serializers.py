from datetime import timedelta
from typing import Any

from django.utils import timezone
from rest_framework import serializers

from apps.accounts.serializers import PhoneField
from apps.patients.models import Patient

from .models import Appointment, DoctorQueue, FacilityPolicy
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
    kind = serializers.ChoiceField(choices=Appointment.Kind.choices, default="scheduled")
    doctor = serializers.IntegerField(min_value=1)
    service = serializers.IntegerField(required=False, min_value=1, allow_null=True)
    date = serializers.DateField(required=False, help_text="Required for a scheduled visit.")
    slot_start = serializers.TimeField(required=False, help_text="Required for a scheduled visit.")
    patient = serializers.IntegerField(
        required=False, min_value=1, allow_null=True, help_text="Omit to book for yourself."
    )
    source = serializers.ChoiceField(  # type: ignore[assignment]
        choices=[Appointment.Source.APP, Appointment.Source.WEB], default=Appointment.Source.WEB
    )

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        require_slot(attrs)
        return attrs


def require_slot(data: dict[str, Any]) -> None:
    if data["kind"] == Appointment.Kind.SCHEDULED:
        missing = {
            name: ["هذا الحقل مطلوب للموعد المحدد"]
            for name in ("date", "slot_start")
            if not data.get(name)
        }
        if missing:
            raise serializers.ValidationError(missing)


class DeskBookSerializer(serializers.Serializer[Any]):
    """Front desk books for a walk-in, phone or WhatsApp patient."""

    kind = serializers.ChoiceField(choices=Appointment.Kind.choices)
    doctor = serializers.IntegerField(min_value=1)
    service = serializers.IntegerField(required=False, min_value=1, allow_null=True)
    date = serializers.DateField(required=False)
    slot_start = serializers.TimeField(required=False)
    source = serializers.ChoiceField(  # type: ignore[assignment]
        choices=[Appointment.Source.DESK, Appointment.Source.PHONE, Appointment.Source.WHATSAPP]
    )
    patient = serializers.IntegerField(required=False, min_value=1, help_text="Known patient id.")
    phone = PhoneField(max_length=20, required=False, allow_blank=True)
    full_name = serializers.CharField(required=False, max_length=150)
    date_of_birth = serializers.DateField(required=False)
    sex = serializers.ChoiceField(choices=Patient.Sex.choices, required=False)

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        require_slot(attrs)
        if not attrs.get("patient") and not attrs.get("full_name"):
            raise serializers.ValidationError({"full_name": ["أدخل اسم المريض"]})
        return attrs


class QueueStatusSerializer(serializers.Serializer[Any]):
    status = serializers.ChoiceField(choices=DoctorQueue.Status.choices)


class NextSerializer(serializers.Serializer[Any]):
    expected_current = serializers.IntegerField(
        required=False,
        allow_null=True,
        help_text="Appointment the screen shows as current; protects against a double tap.",
    )


class PositionSerializer(serializers.Serializer[Any]):
    queue_status = serializers.CharField()
    status = serializers.CharField()
    queue_number = serializers.IntegerField(allow_null=True)
    serving_number = serializers.IntegerField(allow_null=True)
    ahead = serializers.IntegerField(allow_null=True)
    wait_min = serializers.IntegerField(allow_null=True)
    wait_max = serializers.IntegerField(allow_null=True)


class QueueBoardSerializer(serializers.Serializer[Any]):
    id = serializers.IntegerField()
    date = serializers.DateField()
    status = serializers.CharField()
    serving_number = serializers.IntegerField(allow_null=True)
    last_number = serializers.IntegerField()
    waiting = serializers.IntegerField()
    version = serializers.IntegerField()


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


class QueueEntrySerializer(serializers.ModelSerializer[Appointment]):
    """A line in the front-desk queue screen."""

    patient = serializers.SerializerMethodField()
    slot_start = serializers.TimeField(format="%H:%M", read_only=True)

    class Meta:
        model = Appointment
        fields = (
            "id",
            "kind",
            "status",
            "queue_number",
            "slot_start",
            "source",
            "patient",
            "checked_in_at",
            "called_at",
            "queue_key",
            "created_at",
        )
        read_only_fields = fields

    def get_patient(self, obj: Appointment) -> dict[str, Any]:
        return {
            "id": obj.patient_id,
            "full_name": obj.patient.full_name,
            "phone": obj.patient.phone,
        }


class DoctorQueueSerializer(serializers.ModelSerializer[DoctorQueue]):
    doctor_name = serializers.CharField(source="doctor.user.full_name", read_only=True)

    class Meta:
        model = DoctorQueue
        fields = (
            "id",
            "doctor",
            "doctor_name",
            "date",
            "status",
            "current",
            "last_number",
            "version",
        )
        read_only_fields = fields


class SyncPatientSerializer(serializers.Serializer[Any]):
    patient = serializers.IntegerField(required=False, min_value=1)
    phone = PhoneField(max_length=20, required=False, allow_blank=True)
    full_name = serializers.CharField(required=False, max_length=150)
    date_of_birth = serializers.DateField(required=False)
    sex = serializers.ChoiceField(choices=Patient.Sex.choices, required=False)


class SyncOpSerializer(serializers.Serializer[Any]):
    op_id = serializers.UUIDField()
    action = serializers.ChoiceField(
        choices=["walk_in", "check_in", "call", "start", "done", "no_show", "cancel"]
    )
    at = serializers.DateTimeField(required=False)
    appointment = serializers.CharField(
        required=False, max_length=64, help_text="Appointment id, or a walk-in's temp_id."
    )
    temp_id = serializers.CharField(required=False, max_length=64)
    doctor = serializers.IntegerField(required=False, min_value=1)
    service = serializers.IntegerField(required=False, min_value=1)
    source = serializers.ChoiceField(  # type: ignore[assignment]
        choices=[Appointment.Source.DESK, Appointment.Source.PHONE, Appointment.Source.WHATSAPP],
        required=False,
    )
    reason = serializers.CharField(required=False, allow_blank=True, max_length=200)
    patient = SyncPatientSerializer(required=False)

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        if attrs["action"] == "walk_in":
            missing = [n for n in ("temp_id", "doctor", "patient") if not attrs.get(n)]
        else:
            missing = [] if attrs.get("appointment") else ["appointment"]
        if missing:
            raise serializers.ValidationError({n: ["هذا الحقل مطلوب"] for n in missing})
        return attrs


class SyncSerializer(serializers.Serializer[Any]):
    device_id = serializers.CharField(max_length=64)
    ops = serializers.ListField(child=SyncOpSerializer(), min_length=1, max_length=500)
