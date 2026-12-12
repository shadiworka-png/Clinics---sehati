from datetime import date
from typing import Any

from django.utils import timezone
from rest_framework import serializers

from .models import (
    Dispense,
    Drug,
    PharmacyStock,
    Prescription,
    PrescriptionItem,
    PrescriptionTemplate,
)


class DrugSerializer(serializers.ModelSerializer[Drug]):
    class Meta:
        model = Drug
        fields = (
            "id",
            "code",
            "generic_name",
            "name_ar",
            "form",
            "strength",
            "brands",
            "is_active",
            "controlled",
        )
        read_only_fields = ("id",)

    def validate_code(self, value: str) -> str:
        code = value.strip().upper()
        if not code or len(code) > 20 or not all(ch.isalnum() or ch in "-_." for ch in code):
            raise serializers.ValidationError("رمز الدواء غير صحيح")
        qs = Drug.objects.filter(code=code)
        if self.instance is not None:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise serializers.ValidationError("الرمز مستخدم لدواء آخر")
        return code


class DrugBriefSerializer(serializers.ModelSerializer[Drug]):
    class Meta:
        model = Drug
        fields = ("id", "code", "generic_name", "name_ar", "form", "strength", "controlled")
        read_only_fields = fields


class StockSerializer(serializers.ModelSerializer[PharmacyStock]):
    drug = DrugBriefSerializer(read_only=True)
    status_label = serializers.CharField(source="get_status_display", read_only=True)

    class Meta:
        model = PharmacyStock
        fields = ("id", "drug", "status", "status_label", "updated_at")
        read_only_fields = fields


class StockSetSerializer(serializers.Serializer[Any]):
    drug = serializers.IntegerField(min_value=1)
    status = serializers.ChoiceField(choices=PharmacyStock.Status.choices)


class StockUploadSerializer(serializers.Serializer[Any]):
    file = serializers.FileField()


class ItemInputSerializer(serializers.Serializer[Any]):
    drug = serializers.IntegerField(min_value=1)
    dose = serializers.CharField(max_length=60)
    frequency = serializers.CharField(max_length=60)
    duration = serializers.CharField(max_length=60, required=False, allow_blank=True, default="")
    quantity = serializers.IntegerField(min_value=1, max_value=99)
    instructions = serializers.CharField(
        max_length=500, required=False, allow_blank=True, default=""
    )


class IssueSerializer(serializers.Serializer[Any]):
    items = ItemInputSerializer(many=True)
    note = serializers.CharField(required=False, allow_blank=True, max_length=1000, default="")
    visit = serializers.IntegerField(required=False, allow_null=True, default=None)


class TemplateSerializer(serializers.ModelSerializer[PrescriptionTemplate]):
    items = ItemInputSerializer(many=True)
    drugs = serializers.SerializerMethodField()

    class Meta:
        model = PrescriptionTemplate
        fields = ("id", "name", "items", "drugs", "created_at")
        read_only_fields = ("id", "drugs", "created_at")

    def validate_name(self, value: str) -> str:
        if not value.strip():
            raise serializers.ValidationError("اكتب اسم القالب")
        return value.strip()

    def get_drugs(self, t: PrescriptionTemplate) -> list[dict[str, Any]]:
        """The drugs of the template as they are now (a drug may have been edited)."""
        ids = [int(i["drug"]) for i in t.items]
        found = Drug.objects.in_bulk(ids)
        return [DrugBriefSerializer(found[i]).data for i in ids if i in found]


class LookupSerializer(serializers.Serializer[Any]):
    code = serializers.CharField(max_length=12)
    phone_last4 = serializers.CharField(max_length=8)


class DispenseLineInputSerializer(serializers.Serializer[Any]):
    item = serializers.IntegerField(min_value=1)
    quantity = serializers.IntegerField(min_value=0, max_value=99)


class DispenseInputSerializer(serializers.Serializer[Any]):
    lines = DispenseLineInputSerializer(many=True)
    note = serializers.CharField(required=False, allow_blank=True, max_length=500, default="")
    id_checked = serializers.BooleanField(required=False, default=False)


class CancelSerializer(serializers.Serializer[Any]):
    reason = serializers.CharField(required=False, allow_blank=True, max_length=500, default="")


class ItemSerializer(serializers.ModelSerializer[PrescriptionItem]):
    drug = DrugBriefSerializer(read_only=True)
    due = serializers.IntegerField(read_only=True)

    class Meta:
        model = PrescriptionItem
        fields = (
            "id",
            "drug",
            "dose",
            "frequency",
            "duration",
            "quantity",
            "instructions",
            "dispensed",
            "due",
        )
        read_only_fields = fields


class DispenseSerializer(serializers.ModelSerializer[Dispense]):
    pharmacy = serializers.SerializerMethodField()
    pharmacist = serializers.SerializerMethodField()
    lines = serializers.SerializerMethodField()

    class Meta:
        model = Dispense
        fields = ("id", "pharmacy", "pharmacist", "at", "note", "id_checked", "lines")
        read_only_fields = fields

    def get_pharmacy(self, d: Dispense) -> dict[str, Any]:
        return {"id": d.pharmacy_id, "name": d.pharmacy.name, "phone": d.pharmacy.phone}

    def get_pharmacist(self, d: Dispense) -> str:
        return d.pharmacist.full_name

    def get_lines(self, d: Dispense) -> list[dict[str, int]]:
        return [{"item": line.item_id, "quantity": line.quantity} for line in d.lines.all()]


def _age(born: date) -> int:
    today = timezone.localdate()
    return today.year - born.year - ((today.month, today.day) < (born.month, born.day))


class PrescriptionSerializer(serializers.ModelSerializer[Prescription]):
    status_label = serializers.CharField(source="get_status_display", read_only=True)
    patient = serializers.SerializerMethodField()
    doctor = serializers.SerializerMethodField()
    facility = serializers.SerializerMethodField()
    items = ItemSerializer(many=True, read_only=True)
    dispenses = DispenseSerializer(many=True, read_only=True)

    class Meta:
        model = Prescription
        fields = (
            "id",
            "code",
            "status",
            "status_label",
            "note",
            "patient",
            "doctor",
            "facility",
            "items",
            "dispenses",
            "issued_at",
            "valid_until",
        )
        read_only_fields = fields

    def get_patient(self, rx: Prescription) -> dict[str, Any]:
        p = rx.patient
        return {"id": p.pk, "full_name": p.full_name, "sex": p.sex, "age": _age(p.date_of_birth)}

    def get_doctor(self, rx: Prescription) -> dict[str, Any]:
        return {"id": rx.doctor_id, "full_name": rx.doctor.user.full_name}

    def get_facility(self, rx: Prescription) -> dict[str, Any]:
        return {"id": rx.facility_id, "name": rx.facility.name}
