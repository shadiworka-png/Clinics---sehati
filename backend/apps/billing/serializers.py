from typing import Any

from django.utils import timezone
from rest_framework import serializers

from apps.facilities.models import Facility

from . import commissions
from .models import (
    CommissionRule,
    Invoice,
    InvoiceLine,
    Payment,
    Plan,
    SettlementMethod,
    SettlementPayment,
    SettlementStatement,
    SettlementTerms,
    Subscription,
)


class LineInputSerializer(serializers.Serializer[Any]):
    description = serializers.CharField(max_length=200, required=False, allow_blank=True)
    quantity = serializers.IntegerField(min_value=1, max_value=999, default=1)
    unit_price = serializers.IntegerField(required=False, allow_null=True, default=None)
    service = serializers.IntegerField(required=False, allow_null=True, default=None)
    is_platform_fee = serializers.BooleanField(required=False, default=False)


class DraftSerializer(serializers.Serializer[Any]):
    lines = LineInputSerializer(many=True)
    patient = serializers.IntegerField(required=False, allow_null=True, default=None)
    customer_name = serializers.CharField(
        max_length=150, required=False, allow_blank=True, default=""
    )
    customer_phone = serializers.CharField(
        max_length=16, required=False, allow_blank=True, default=""
    )
    appointment = serializers.IntegerField(required=False, allow_null=True, default=None)
    lab_order = serializers.IntegerField(required=False, allow_null=True, default=None)


class AmountSerializer(serializers.Serializer[Any]):
    amount = serializers.IntegerField(min_value=1, max_value=100_000_000)
    note = serializers.CharField(max_length=300, required=False, allow_blank=True, default="")


class ReasonSerializer(serializers.Serializer[Any]):
    reason = serializers.CharField(max_length=300)


class RefundSerializer(serializers.Serializer[Any]):
    amount = serializers.IntegerField(min_value=1, max_value=100_000_000)
    reason = serializers.CharField(max_length=300)


class PaySerializer(serializers.Serializer[Any]):
    provider = serializers.CharField(max_length=30, default="mock")
    phone = serializers.CharField(max_length=20)


class MockConfirmSerializer(serializers.Serializer[Any]):
    result = serializers.ChoiceField(choices=["succeeded", "failed"], default="succeeded")


class LineSerializer(serializers.ModelSerializer[InvoiceLine]):
    class Meta:
        model = InvoiceLine
        fields = (
            "id",
            "description",
            "quantity",
            "unit_price",
            "total",
            "service",
            "is_platform_fee",
        )
        read_only_fields = fields


class PaymentSerializer(serializers.ModelSerializer[Payment]):
    method_label = serializers.CharField(source="get_method_display", read_only=True)
    status_label = serializers.CharField(source="get_status_display", read_only=True)
    received_by = serializers.SerializerMethodField()

    class Meta:
        model = Payment
        fields = (
            "id",
            "amount",
            "method",
            "method_label",
            "status",
            "status_label",
            "provider",
            "reference",
            "receipt_number",
            "note",
            "received_by",
            "created_at",
            "completed_at",
        )
        read_only_fields = fields

    def get_received_by(self, p: Payment) -> str | None:
        return p.received_by.full_name if p.received_by else None


class InvoiceSerializer(serializers.ModelSerializer[Invoice]):
    status_label = serializers.CharField(source="get_status_display", read_only=True)
    facility = serializers.SerializerMethodField()
    lines = LineSerializer(many=True, read_only=True)
    payments = PaymentSerializer(many=True, read_only=True)
    balance = serializers.IntegerField(read_only=True)

    class Meta:
        model = Invoice
        fields = (
            "id",
            "number",
            "status",
            "status_label",
            "facility",
            "patient",
            "customer_name",
            "customer_phone",
            "appointment",
            "lab_order",
            "service_type",
            "lines",
            "total",
            "paid",
            "balance",
            "payments",
            "created_at",
            "issued_at",
            "void_reason",
        )
        read_only_fields = fields

    def get_facility(self, i: Invoice) -> dict[str, Any]:
        f = i.facility
        return {
            "id": f.pk,
            "name": f.name,
            "kind": f.kind,
            "address": f.address,
            "phone": f.phone,
            "district": f.district.name,
        }


class PlanSerializer(serializers.ModelSerializer[Plan]):
    class Meta:
        model = Plan
        fields = ("id", "name", "monthly_price", "max_doctors", "max_staff", "is_active")
        read_only_fields = ("id",)


class SubscriptionSerializer(serializers.ModelSerializer[Subscription]):
    plan_name = serializers.CharField(source="plan.name", read_only=True)
    facility_name = serializers.CharField(source="facility.name", read_only=True)
    plan = serializers.PrimaryKeyRelatedField(queryset=Plan.objects.filter(is_active=True))

    class Meta:
        model = Subscription
        fields = (
            "id",
            "facility",
            "facility_name",
            "plan",
            "plan_name",
            "starts_on",
            "ends_on",
            "monthly_price",
            "note",
            "created_at",
        )
        read_only_fields = ("id", "monthly_price", "created_at")

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        if attrs["ends_on"] < attrs["starts_on"]:
            raise serializers.ValidationError({"ends_on": "تاريخ النهاية قبل البداية"})
        overlap = Subscription.objects.filter(
            facility=attrs["facility"],
            starts_on__lte=attrs["ends_on"],
            ends_on__gte=attrs["starts_on"],
        )
        if self.instance is not None:
            overlap = overlap.exclude(pk=self.instance.pk)
        if overlap.exists():
            raise serializers.ValidationError({"starts_on": "يتداخل مع اشتراك آخر لهذه المنشأة"})
        return attrs


class CommissionRuleSerializer(serializers.ModelSerializer[CommissionRule]):
    facility = serializers.PrimaryKeyRelatedField(
        queryset=Facility.objects.all(), allow_null=True, required=False, default=None
    )
    facility_name = serializers.SerializerMethodField()
    service_type_label = serializers.CharField(source="get_service_type_display", read_only=True)
    borne_by_label = serializers.CharField(source="get_borne_by_display", read_only=True)
    state = serializers.SerializerMethodField()
    created_by_name = serializers.CharField(source="created_by.full_name", read_only=True)
    percent = serializers.DecimalField(
        max_digits=5, decimal_places=2, min_value=0, max_value=100, coerce_to_string=False
    )

    class Meta:
        model = CommissionRule
        fields = (
            "id",
            "facility",
            "facility_name",
            "service_type",
            "service_type_label",
            "percent",
            "fixed_fee",
            "max_fee",
            "borne_by",
            "borne_by_label",
            "effective_from",
            "ends_on",
            "state",
            "note",
            "created_by_name",
            "created_at",
        )
        read_only_fields = ("id", "ends_on", "created_at")
        validators: list[Any] = []  # a duplicate start is answered by the service, in Arabic

    def get_facility_name(self, r: CommissionRule) -> str | None:
        return r.facility.name if r.facility else None

    def get_state(self, r: CommissionRule) -> str:
        return commissions.state(r, timezone.localdate())


class EndRuleSerializer(serializers.Serializer[Any]):
    ends_on = serializers.DateField(required=False, allow_null=True, default=None)


class SettlementTermsSerializer(serializers.ModelSerializer[SettlementTerms]):
    period_label = serializers.CharField(source="get_period_display", read_only=True)
    method_label = serializers.CharField(source="get_method_display", read_only=True)

    class Meta:
        model = SettlementTerms
        fields = (
            "period",
            "period_label",
            "method",
            "method_label",
            "due_days",
            "payment_details",
            "note",
            "updated_at",
        )
        read_only_fields = ("updated_at",)


class SettlementPaymentSerializer(serializers.ModelSerializer[SettlementPayment]):
    method_label = serializers.CharField(source="get_method_display", read_only=True)
    recorded_by = serializers.CharField(source="recorded_by.full_name", read_only=True)

    class Meta:
        model = SettlementPayment
        fields = (
            "id",
            "amount",
            "method",
            "method_label",
            "reference",
            "paid_on",
            "note",
            "recorded_by",
            "created_at",
        )
        read_only_fields = fields


class SettlementStatementSerializer(serializers.ModelSerializer[SettlementStatement]):
    facility_name = serializers.CharField(source="facility.name", read_only=True)
    status_label = serializers.CharField(source="get_status_display", read_only=True)
    method_label = serializers.CharField(source="get_method_display", read_only=True)
    balance = serializers.IntegerField(read_only=True)
    overdue = serializers.SerializerMethodField()
    payments = SettlementPaymentSerializer(many=True, read_only=True)

    class Meta:
        model = SettlementStatement
        fields = (
            "id",
            "number",
            "facility",
            "facility_name",
            "period_start",
            "period_end",
            "invoices",
            "billed",
            "amount",
            "paid",
            "balance",
            "status",
            "status_label",
            "method",
            "method_label",
            "due_on",
            "overdue",
            "payments",
            "created_at",
        )
        read_only_fields = fields

    def get_overdue(self, st: SettlementStatement) -> bool:
        return st.status != SettlementStatement.Status.PAID and st.due_on < timezone.localdate()


class NewStatementSerializer(serializers.Serializer[Any]):
    facility = serializers.IntegerField()
    until = serializers.DateField(required=False, allow_null=True, default=None)


class SettlementPayInputSerializer(serializers.Serializer[Any]):
    amount = serializers.IntegerField(min_value=1, max_value=100_000_000)
    method = serializers.ChoiceField(choices=SettlementMethod.choices)
    paid_on = serializers.DateField()
    reference = serializers.CharField(max_length=64, required=False, allow_blank=True, default="")
    note = serializers.CharField(max_length=300, required=False, allow_blank=True, default="")
