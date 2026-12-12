from datetime import date
from typing import Any

from django.utils import timezone
from rest_framework import serializers

from .models import LabOffer, LabOrder, LabOrderEvent, LabOrderItem, LabTest


class LabTestSerializer(serializers.ModelSerializer[LabTest]):
    class Meta:
        model = LabTest
        fields = (
            "id",
            "code",
            "name_ar",
            "name_en",
            "sample",
            "unit",
            "result_kind",
            "low",
            "high",
            "normal_text",
            "is_active",
        )
        read_only_fields = ("id",)

    def validate_code(self, value: str) -> str:
        code = value.strip().upper()
        if not code or len(code) > 20 or not all(ch.isalnum() or ch in "-_." for ch in code):
            raise serializers.ValidationError("رمز التحليل غير صحيح")
        return code

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        low = attrs.get("low", getattr(self.instance, "low", None))
        high = attrs.get("high", getattr(self.instance, "high", None))
        if low is not None and high is not None and low > high:
            raise serializers.ValidationError({"low": "الحد الأدنى أكبر من الحد الأعلى"})
        return attrs


class TestBriefSerializer(serializers.ModelSerializer[LabTest]):
    class Meta:
        model = LabTest
        fields = (
            "id",
            "code",
            "name_ar",
            "sample",
            "unit",
            "result_kind",
            "low",
            "high",
            "normal_text",
        )
        read_only_fields = fields


class LabOfferSerializer(serializers.ModelSerializer[LabOffer]):
    test = TestBriefSerializer(read_only=True)
    test_id = serializers.PrimaryKeyRelatedField(
        source="test", queryset=LabTest.objects.filter(is_active=True), write_only=True
    )

    class Meta:
        model = LabOffer
        fields = ("id", "test", "test_id", "price", "turnaround_hours", "is_available")
        read_only_fields = ("id",)

    def validate_turnaround_hours(self, value: int) -> int:
        if not 1 <= value <= 24 * 30:
            raise serializers.ValidationError("مدة غير معقولة")
        return value


class LabOrderItemSerializer(serializers.ModelSerializer[LabOrderItem]):
    test = TestBriefSerializer(read_only=True)
    value = serializers.SerializerMethodField(method_name="result_value")
    flag = serializers.SerializerMethodField(method_name="result_flag")

    class Meta:
        model = LabOrderItem
        fields = ("id", "test", "price", "value", "flag")
        read_only_fields = fields

    def _show(self, item: LabOrderItem) -> bool:
        return bool(self.context.get("show_values")) or item.order.status == LabOrder.Status.READY

    def result_value(self, item: LabOrderItem) -> str | None:
        return item.value if self._show(item) else None

    def result_flag(self, item: LabOrderItem) -> str | None:
        return item.flag if self._show(item) else None


class LabOrderEventSerializer(serializers.ModelSerializer[LabOrderEvent]):
    class Meta:
        model = LabOrderEvent
        fields = ("status", "kind", "note", "at")
        read_only_fields = fields


def _age(born: date) -> int:
    today = timezone.localdate()
    return today.year - born.year - ((today.month, today.day) < (born.month, born.day))


class LabOrderSerializer(serializers.ModelSerializer[LabOrder]):
    """For the patient and doctors. Values appear only once results are released."""

    status_label = serializers.CharField(source="get_status_display", read_only=True)
    patient = serializers.SerializerMethodField()
    doctor = serializers.SerializerMethodField()
    facility = serializers.SerializerMethodField()
    lab = serializers.SerializerMethodField()
    items = LabOrderItemSerializer(many=True, read_only=True)
    events = LabOrderEventSerializer(many=True, read_only=True)
    total = serializers.SerializerMethodField()

    class Meta:
        model = LabOrder
        fields = (
            "id",
            "code",
            "status",
            "status_label",
            "priority",
            "note",
            "patient",
            "doctor",
            "facility",
            "lab",
            "items",
            "total",
            "report",
            "created_at",
            "expires_at",
            "received_at",
            "ready_at",
            "corrected_at",
            "events",
        )
        read_only_fields = fields

    def get_patient(self, o: LabOrder) -> dict[str, Any]:
        p = o.patient
        return {"id": p.pk, "full_name": p.full_name, "sex": p.sex, "age": _age(p.date_of_birth)}

    def get_doctor(self, o: LabOrder) -> dict[str, Any]:
        return {"id": o.doctor_id, "full_name": o.doctor.user.full_name}

    def get_facility(self, o: LabOrder) -> dict[str, Any]:
        return {"id": o.facility_id, "name": o.facility.name}

    def get_lab(self, o: LabOrder) -> dict[str, Any] | None:
        if o.lab is None:
            return None
        return {"id": o.lab_id, "name": o.lab.name, "phone": o.lab.phone, "address": o.lab.address}

    def get_total(self, o: LabOrder) -> int | None:
        prices = [i.price for i in o.items.all()]
        if not prices or any(p is None for p in prices):
            return None
        return int(sum(prices))  # type: ignore[arg-type]


class CreateOrderSerializer(serializers.Serializer[Any]):
    tests = serializers.ListField(child=serializers.IntegerField(min_value=1), max_length=20)
    note = serializers.CharField(required=False, allow_blank=True, max_length=1000, default="")
    priority = serializers.ChoiceField(
        choices=LabOrder.Priority.choices, default=LabOrder.Priority.ROUTINE
    )
    visit = serializers.IntegerField(required=False, allow_null=True, default=None)


class LookupSerializer(serializers.Serializer[Any]):
    code = serializers.CharField(max_length=12)
    phone_last4 = serializers.CharField(max_length=8)


class ResultRowSerializer(serializers.Serializer[Any]):
    item = serializers.IntegerField(min_value=1)
    value = serializers.CharField(allow_blank=True, max_length=2000)


class ResultsSerializer(serializers.Serializer[Any]):
    results = ResultRowSerializer(many=True)
    reason = serializers.CharField(required=False, allow_blank=True, max_length=500, default="")


class ChooseLabSerializer(serializers.Serializer[Any]):
    lab = serializers.IntegerField(min_value=1)


class CancelSerializer(serializers.Serializer[Any]):
    reason = serializers.CharField(required=False, allow_blank=True, max_length=500, default="")


class ReportUploadSerializer(serializers.Serializer[Any]):
    file = serializers.FileField()
