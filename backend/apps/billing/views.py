"""Invoices, payments, subscriptions, reports and health statistics endpoints."""

from datetime import date
from typing import Any

from django.conf import settings
from django.db.models import QuerySet, Sum
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import generics, status
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.access.permissions import (
    FacilityRolePermission,
    IsPlatformAdmin,
    current_user,
    get_facility,
)
from apps.audit.models import AuditLog
from apps.audit.service import record
from apps.booking.models import Appointment
from apps.facilities.models import Facility
from apps.labs.models import LabOrder
from apps.patients.models import Patient
from apps.records import access
from apps.staff.models import Role

from . import commissions, invoices, payments, reports, settlements
from .models import CommissionRule, Invoice, Payment, Plan, SettlementStatement, Subscription
from .serializers import (
    AmountSerializer,
    CommissionRuleSerializer,
    DraftSerializer,
    EndRuleSerializer,
    InvoiceSerializer,
    MockConfirmSerializer,
    NewStatementSerializer,
    PaymentSerializer,
    PaySerializer,
    PlanSerializer,
    ReasonSerializer,
    RefundSerializer,
    SettlementPayInputSerializer,
    SettlementStatementSerializer,
    SettlementTermsSerializer,
    SubscriptionSerializer,
)

XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
RANGE = [OpenApiParameter("from", str), OpenApiParameter("to", str)]
PATIENT_PARAM = OpenApiParameter("patient", int, description="A dependent's id; empty for self")


def _error(
    e: invoices.BillingError | reports.ReportError | commissions.CommissionError,
) -> Response:
    code = getattr(e, "status", 400)
    return Response({"detail": e.message, "code": e.code}, status=code)


def _fresh(pk: int) -> dict[str, Any]:
    return dict(InvoiceSerializer(invoices.with_details(Invoice.objects.filter(pk=pk)).get()).data)


def _period(request: Request) -> reports.Period:
    return reports.period(
        request.query_params.get("from"),
        request.query_params.get("to"),
        today=timezone.localdate(),
    )


def _xlsx(content: bytes, name: str) -> HttpResponse:
    response = HttpResponse(content, content_type=XLSX)
    response["Content-Disposition"] = f'attachment; filename="{name}"'
    return response


# --- Facility: invoices -----------------------------------------------------------------------


class BillingView(APIView):
    permission_classes = (FacilityRolePermission,)
    facility_roles: dict[str, tuple[str, ...]] = {
        "GET": invoices.BILLING_ROLES,
        "POST": invoices.BILLING_ROLES,
        "PUT": invoices.BILLING_ROLES,
    }

    def invoice(self, pk: int) -> Invoice:
        qs = Invoice.objects.filter(facility=get_facility(self))
        return get_object_or_404(invoices.with_details(qs), pk=pk)

    def links(self, data: dict[str, Any]) -> dict[str, Any]:
        facility = get_facility(self)
        patient = appointment = lab_order = None
        if data.get("appointment"):
            appointment = Appointment.objects.filter(
                pk=data["appointment"], facility=facility
            ).first()
            if appointment is None:
                raise invoices.BillingError("الموعد لا يخص منشأتك", "bad_appointment")
        if data.get("lab_order"):
            lab_order = LabOrder.objects.filter(pk=data["lab_order"], lab=facility).first()
            if lab_order is None:
                raise invoices.BillingError("طلب التحاليل لا يخص مختبرك", "bad_lab_order")
        if data.get("patient"):
            patient = Patient.objects.filter(pk=data["patient"]).first()
            if patient is None or not (
                access.cared_for_by(patient, facility.pk)
                or LabOrder.objects.filter(patient=patient, lab=facility).exists()
            ):
                raise invoices.BillingError("المريض غير مسجل في منشأتك", "bad_patient")
        return {"patient": patient, "appointment": appointment, "lab_order": lab_order}


class FacilityInvoices(BillingView, generics.ListAPIView[Invoice]):
    serializer_class = InvoiceSerializer

    @extend_schema(parameters=[OpenApiParameter("status", str), OpenApiParameter("q", str)])
    def get(self, request: Request, *args: object, **kwargs: object):  # type: ignore[no-untyped-def]
        return super().get(request, *args, **kwargs)

    def get_queryset(self) -> QuerySet[Invoice]:
        qs = Invoice.objects.filter(facility=get_facility(self))
        wanted = self.request.query_params.get("status")
        if wanted in Invoice.Status.values:
            qs = qs.filter(status=wanted)
        q = self.request.query_params.get("q", "").strip()[:50]
        if q:
            qs = qs.filter(number__icontains=q) | qs.filter(customer_name__icontains=q)
        return invoices.with_details(qs)

    @extend_schema(request=DraftSerializer, responses={201: InvoiceSerializer})
    def post(self, request: Request, facility_pk: int) -> Response:
        body = DraftSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        data = body.validated_data
        try:
            invoice = invoices.save_draft(
                get_facility(self),
                by=current_user(request),
                lines=data["lines"],
                customer_name=data["customer_name"],
                customer_phone=data["customer_phone"],
                **self.links(data),
            )
        except invoices.BillingError as e:
            return _error(e)
        return Response(_fresh(invoice.pk), status=status.HTTP_201_CREATED)


class InvoiceSuggest(BillingView):
    """Lines to start a draft from an appointment (its service) or a lab order (fixed prices)."""

    @extend_schema(
        parameters=[OpenApiParameter("appointment", int), OpenApiParameter("lab_order", int)],
        responses={200: dict},
    )
    def get(self, request: Request, facility_pk: int) -> Response:
        try:
            links = self.links(
                {
                    "appointment": request.query_params.get("appointment"),
                    "lab_order": request.query_params.get("lab_order"),
                }
            )
        except invoices.BillingError as e:
            return _error(e)
        except ValueError:
            raise Http404 from None
        source = links["appointment"] or links["lab_order"]
        patient = source.patient if source else None
        return Response(
            {
                "patient": {"id": patient.pk, "full_name": patient.full_name} if patient else None,
                "lines": invoices.suggested_lines(
                    get_facility(self),
                    appointment=links["appointment"],
                    lab_order=links["lab_order"],
                ),
            }
        )


class FacilityInvoiceDetail(BillingView):
    @extend_schema(responses={200: InvoiceSerializer})
    def get(self, request: Request, facility_pk: int, pk: int) -> Response:
        return Response(InvoiceSerializer(self.invoice(pk)).data)

    @extend_schema(request=DraftSerializer, responses={200: InvoiceSerializer})
    def put(self, request: Request, facility_pk: int, pk: int) -> Response:
        invoice = self.invoice(pk)
        body = DraftSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        data = body.validated_data
        try:
            invoices.save_draft(
                get_facility(self),
                by=current_user(request),
                lines=data["lines"],
                customer_name=data["customer_name"],
                customer_phone=data["customer_phone"],
                invoice=invoice,
                **self.links(data),
            )
        except invoices.BillingError as e:
            return _error(e)
        return Response(_fresh(invoice.pk))


class InvoiceAction(BillingView):
    """issue, void (owner), cash payment, refund (owner)."""

    action = ""

    @extend_schema(request=None, responses={200: InvoiceSerializer})
    def post(self, request: Request, facility_pk: int, pk: int) -> Response:
        invoice = self.invoice(pk)
        user = current_user(request)
        try:
            if self.action == "issue":
                invoices.issue(invoice, by=user)
            elif self.action == "void":
                reason = ReasonSerializer(data=request.data)
                reason.is_valid(raise_exception=True)
                invoices.void(invoice, by=user, reason=reason.validated_data["reason"])
            elif self.action == "pay":
                cash = AmountSerializer(data=request.data)
                cash.is_valid(raise_exception=True)
                invoices.record_cash(invoice, by=user, **cash.validated_data)
            else:
                body = RefundSerializer(data=request.data)
                body.is_valid(raise_exception=True)
                invoices.refund(invoice, by=user, **body.validated_data)
        except invoices.BillingError as e:
            return _error(e)
        return Response(_fresh(invoice.pk))


# --- Facility: subscription and reports -------------------------------------------------------


def subscription_state(facility_id: int, today: date) -> dict[str, Any]:
    current = (
        Subscription.objects.filter(
            facility_id=facility_id, starts_on__lte=today, ends_on__gte=today
        )
        .select_related("plan", "facility")
        .first()
    )
    latest = (
        current
        or Subscription.objects.filter(facility_id=facility_id)
        .select_related("plan", "facility")
        .first()
    )
    state = "active" if current else ("ended" if latest else "none")
    if current and (current.ends_on - today).days <= 7:
        state = "ending"
    return {
        "state": state,
        "subscription": SubscriptionSerializer(latest).data if latest else None,
    }


class FacilitySubscription(APIView):
    permission_classes = (FacilityRolePermission,)
    facility_roles = {"GET": (Role.OWNER,)}
    require_approved = False

    @extend_schema(responses={200: dict})
    def get(self, request: Request, facility_pk: int) -> Response:
        return Response(subscription_state(get_facility(self).pk, timezone.localdate()))


class FacilityReport(APIView):
    permission_classes = (FacilityRolePermission,)
    facility_roles = {"GET": (Role.OWNER,)}
    export = False

    @extend_schema(parameters=RANGE, responses={200: dict, (200, XLSX): bytes})
    def get(self, request: Request, facility_pk: int) -> Response | HttpResponse:
        facility = get_facility(self)
        try:
            summary = reports.facility_summary(facility, _period(request))
        except reports.ReportError as e:
            return _error(e)
        record(
            AuditLog.Action.READ,
            request=request,
            target=facility,
            facility_id=facility.pk,
            event="report.viewed",
            export=self.export,
        )
        if self.export:
            title = f"تقرير {facility.name}"
            return _xlsx(reports.to_excel(title, summary), f"report-{facility.pk}.xlsx")
        return Response(summary)


# --- Patient ----------------------------------------------------------------------------------


def _my_invoice(request: Request, pk: int) -> Invoice:
    qs = invoices.for_patient_account(current_user(request))
    return get_object_or_404(invoices.with_details(qs), pk=pk)


class MyInvoices(generics.ListAPIView[Invoice]):
    serializer_class = InvoiceSerializer

    @extend_schema(parameters=[PATIENT_PARAM])
    def get(self, request: Request, *args: object, **kwargs: object):  # type: ignore[no-untyped-def]
        return super().get(request, *args, **kwargs)

    def get_queryset(self) -> QuerySet[Invoice]:
        user = current_user(self.request)
        patient = access.patient_for(user, self.request.query_params.get("patient"))
        return invoices.with_details(
            Invoice.objects.filter(patient=patient).exclude(status=Invoice.Status.DRAFT)
        )


class MyInvoiceDetail(APIView):
    @extend_schema(responses={200: InvoiceSerializer})
    def get(self, request: Request, pk: int) -> Response:
        return Response(InvoiceSerializer(_my_invoice(request, pk)).data)


class MyInvoicePay(APIView):
    """Start a wallet payment of the whole balance. The wallet confirms it later."""

    @extend_schema(request=PaySerializer, responses={201: PaymentSerializer})
    def post(self, request: Request, pk: int) -> Response:
        invoice = _my_invoice(request, pk)
        body = PaySerializer(data=request.data)
        body.is_valid(raise_exception=True)
        try:
            payment = payments.start_wallet(
                invoice,
                by=current_user(request),
                provider_name=body.validated_data["provider"],
                phone=body.validated_data["phone"],
            )
        except invoices.BillingError as e:
            return _error(e)
        data = dict(PaymentSerializer(payment).data)
        data["mock_confirm"] = bool(settings.PAYMENT_MOCK_CONFIRM and payment.provider == "mock")
        return Response(data, status=status.HTTP_201_CREATED)


class PaymentWebhook(APIView):
    """Called by the wallet provider. Signed (HMAC-SHA256 over timestamp and body)."""

    permission_classes = (AllowAny,)
    authentication_classes: list[Any] = []
    throttle_scope = "auth"

    @extend_schema(request=None, responses={200: dict})
    def post(self, request: Request, provider: str) -> Response:
        try:
            wallet = payments.provider(provider)
        except invoices.BillingError:
            raise Http404 from None
        headers = {k.lower(): v for k, v in request.headers.items()}
        try:
            reference, outcome = wallet.parse_webhook(headers, request.body)
        except payments.WebhookError:
            return Response({"detail": "invalid"}, status=status.HTTP_400_BAD_REQUEST)
        payments.complete(wallet.name, reference, outcome)
        return Response({"ok": True})


class MockWalletConfirm(APIView):
    """Development only: the payer confirms (or declines) a mock wallet payment."""

    @extend_schema(request=MockConfirmSerializer, responses={200: PaymentSerializer})
    def post(self, request: Request, reference: str) -> Response:
        if not settings.PAYMENT_MOCK_CONFIRM:
            raise Http404
        user = current_user(request)
        payment = get_object_or_404(
            Payment,
            provider="mock",
            reference=reference,
            invoice__patient__in=access.patients_of(user),
        )
        body = MockConfirmSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        done = payments.complete("mock", reference, body.validated_data["result"])
        return Response(PaymentSerializer(done or payment).data)


# --- Admin ------------------------------------------------------------------------------------


class AdminPlans(generics.ListCreateAPIView[Plan]):
    permission_classes = (IsPlatformAdmin,)
    serializer_class = PlanSerializer
    queryset = Plan.objects.all()
    pagination_class = None

    def perform_create(self, serializer: PlanSerializer) -> None:  # type: ignore[override]
        plan = serializer.save()
        record(AuditLog.Action.CREATE, request=self.request, target=plan)


class AdminPlanDetail(generics.RetrieveUpdateAPIView[Plan]):
    permission_classes = (IsPlatformAdmin,)
    serializer_class = PlanSerializer
    queryset = Plan.objects.all()
    http_method_names = ["get", "patch"]

    def perform_update(self, serializer: PlanSerializer) -> None:  # type: ignore[override]
        plan = serializer.save()
        record(AuditLog.Action.UPDATE, request=self.request, target=plan)


class AdminSubscriptions(generics.ListCreateAPIView[Subscription]):
    permission_classes = (IsPlatformAdmin,)
    serializer_class = SubscriptionSerializer

    @extend_schema(parameters=[OpenApiParameter("facility", int)])
    def get(self, request: Request, *args: object, **kwargs: object):  # type: ignore[no-untyped-def]
        return super().get(request, *args, **kwargs)

    def get_queryset(self) -> QuerySet[Subscription]:
        qs = Subscription.objects.select_related("plan", "facility")
        facility = self.request.query_params.get("facility")
        if facility and facility.isdigit():
            qs = qs.filter(facility_id=int(facility))
        return qs

    def perform_create(self, serializer: SubscriptionSerializer) -> None:  # type: ignore[override]
        plan = serializer.validated_data["plan"]
        sub = serializer.save(
            created_by=current_user(self.request), monthly_price=plan.monthly_price
        )
        record(
            AuditLog.Action.CREATE, request=self.request, target=sub, facility_id=sub.facility_id
        )


class AdminReport(APIView):
    permission_classes = (IsPlatformAdmin,)
    export = False

    @extend_schema(parameters=RANGE, responses={200: dict, (200, XLSX): bytes})
    def get(self, request: Request) -> Response | HttpResponse:
        try:
            p = _period(request)
        except reports.ReportError as e:
            return _error(e)
        summary = reports.admin_summary(p)
        if self.export:
            stats = reports.health_stats(p)
            return _xlsx(reports.to_excel("تقرير منصة صحتي", summary, stats), "sehati-report.xlsx")
        return Response(summary)


class AdminHealthStats(APIView):
    """Patients per district, month and diagnosis; groups under 5 patients are hidden."""

    permission_classes = (IsPlatformAdmin,)

    @extend_schema(parameters=[*RANGE, OpenApiParameter("district", int)], responses={200: dict})
    def get(self, request: Request) -> Response:
        try:
            p = _period(request)
        except reports.ReportError as e:
            return _error(e)
        district = request.query_params.get("district", "")
        rows = reports.health_stats(p, int(district) if district.isdigit() else None)
        return Response({"min_cell": reports.MIN_CELL, "from": p.start, "to": p.end, "rows": rows})


# --- Admin: platform commission ---------------------------------------------------------------


class AdminCommissionRules(generics.ListCreateAPIView[CommissionRule]):
    """Defaults (no facility) and per-facility overrides. Rules are never edited, only ended."""

    permission_classes = (IsPlatformAdmin,)
    serializer_class = CommissionRuleSerializer

    @extend_schema(
        parameters=[
            OpenApiParameter("facility", str, description="An id, 'default' or 'overrides'"),
            OpenApiParameter("service_type", str),
        ]
    )
    def get(self, request: Request, *args: object, **kwargs: object):  # type: ignore[no-untyped-def]
        return super().get(request, *args, **kwargs)

    def get_queryset(self) -> QuerySet[CommissionRule]:
        qs = commissions.rules(self.request.query_params.get("facility"))
        wanted = self.request.query_params.get("service_type")
        if wanted:
            qs = qs.filter(service_type=wanted)
        return qs

    def create(self, request: Request, *args: object, **kwargs: object) -> Response:
        body = CommissionRuleSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        try:
            rule = commissions.create_rule(dict(body.validated_data), by=current_user(request))
        except commissions.CommissionError as e:
            return _error(e)
        return Response(CommissionRuleSerializer(rule).data, status=status.HTTP_201_CREATED)


class AdminCommissionRule(APIView):
    permission_classes = (IsPlatformAdmin,)

    @extend_schema(responses={204: None})
    def delete(self, request: Request, pk: int) -> Response:
        rule = get_object_or_404(CommissionRule, pk=pk)
        try:
            commissions.delete_rule(rule, by=current_user(request))
        except commissions.CommissionError as e:
            return _error(e)
        return Response(status=status.HTTP_204_NO_CONTENT)


class AdminCommissionRuleEnd(APIView):
    permission_classes = (IsPlatformAdmin,)

    @extend_schema(request=EndRuleSerializer, responses={200: CommissionRuleSerializer})
    def post(self, request: Request, pk: int) -> Response:
        rule = get_object_or_404(CommissionRule, pk=pk)
        body = EndRuleSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        try:
            commissions.end_rule(rule, by=current_user(request), on=body.validated_data["ends_on"])
        except commissions.CommissionError as e:
            return _error(e)
        return Response(CommissionRuleSerializer(rule).data)


class AdminCommissionEffective(APIView):
    """The rate in force today for each service type: the platform's, or one facility's."""

    permission_classes = (IsPlatformAdmin,)

    @extend_schema(parameters=[OpenApiParameter("facility", int)], responses={200: dict})
    def get(self, request: Request) -> Response:
        raw = request.query_params.get("facility", "")
        rows = commissions.effective(int(raw) if raw.isdigit() else None, timezone.localdate())
        return Response(
            [
                {
                    **{k: v for k, v in row.items() if k != "rule"},
                    "rule": CommissionRuleSerializer(row["rule"]).data if row["rule"] else None,
                }
                for row in rows
            ]
        )


class AdminCommissionReport(APIView):
    permission_classes = (IsPlatformAdmin,)
    export = False

    @extend_schema(
        parameters=[*RANGE, OpenApiParameter("facility", int)],
        responses={200: dict, (200, XLSX): bytes},
    )
    def get(self, request: Request) -> Response | HttpResponse:
        try:
            p = _period(request)
        except reports.ReportError as e:
            return _error(e)
        raw = request.query_params.get("facility", "")
        summary = reports.commission_summary(p, int(raw) if raw.isdigit() else None)
        record(
            AuditLog.Action.READ, request=request, event="report.commissions", export=self.export
        )
        if self.export:
            return _xlsx(reports.commission_excel(summary), "sehati-commissions.xlsx")
        return Response(summary)


# --- Settling commission with facilities ------------------------------------------------------


def _statements() -> QuerySet[SettlementStatement]:
    return SettlementStatement.objects.select_related("facility").prefetch_related(
        "payments", "payments__recorded_by"
    )


class AdminSettlementOverview(APIView):
    """Per facility: agreed terms, commission not yet billed, owed and overdue."""

    permission_classes = (IsPlatformAdmin,)

    @extend_schema(responses={200: dict})
    def get(self, request: Request) -> Response:
        return Response(settlements.overview())


class AdminSettlementTerms(APIView):
    permission_classes = (IsPlatformAdmin,)

    @extend_schema(responses={200: SettlementTermsSerializer})
    def get(self, request: Request, pk: int) -> Response:
        facility = get_object_or_404(Facility, pk=pk)
        return Response(SettlementTermsSerializer(settlements.terms_for(facility)).data)

    @extend_schema(request=SettlementTermsSerializer, responses={200: SettlementTermsSerializer})
    def put(self, request: Request, pk: int) -> Response:
        facility = get_object_or_404(Facility, pk=pk)
        body = SettlementTermsSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        terms = settlements.save_terms(
            facility, dict(body.validated_data), by=current_user(request)
        )
        return Response(SettlementTermsSerializer(terms).data)


class AdminSettlements(generics.ListAPIView[SettlementStatement]):
    permission_classes = (IsPlatformAdmin,)
    serializer_class = SettlementStatementSerializer

    @extend_schema(parameters=[OpenApiParameter("facility", int), OpenApiParameter("status", str)])
    def get(self, request: Request, *args: object, **kwargs: object):  # type: ignore[no-untyped-def]
        return super().get(request, *args, **kwargs)

    def get_queryset(self) -> QuerySet[SettlementStatement]:
        qs = _statements()
        facility = self.request.query_params.get("facility", "")
        if facility.isdigit():
            qs = qs.filter(facility_id=int(facility))
        wanted = self.request.query_params.get("status")
        if wanted == "unpaid":
            qs = qs.exclude(status=SettlementStatement.Status.PAID)
        elif wanted in SettlementStatement.Status.values:
            qs = qs.filter(status=wanted)
        return qs

    @extend_schema(request=NewStatementSerializer, responses={201: SettlementStatementSerializer})
    def post(self, request: Request) -> Response:
        body = NewStatementSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        facility = get_object_or_404(Facility, pk=body.validated_data["facility"])
        try:
            st = settlements.create_statement(
                facility, by=current_user(request), until=body.validated_data["until"]
            )
        except commissions.CommissionError as e:
            return _error(e)
        return Response(
            SettlementStatementSerializer(_statements().get(pk=st.pk)).data,
            status=status.HTTP_201_CREATED,
        )


class AdminSettlementsGenerate(APIView):
    """Statements for every facility whose agreed period has ended (manual terms excluded)."""

    permission_classes = (IsPlatformAdmin,)

    @extend_schema(request=None, responses={200: dict})
    def post(self, request: Request) -> Response:
        made = settlements.generate_due(by=current_user(request))
        return Response(
            {
                "created": len(made),
                "statements": SettlementStatementSerializer(
                    _statements().filter(pk__in=[m.pk for m in made]), many=True
                ).data,
            }
        )


class AdminSettlementPay(APIView):
    permission_classes = (IsPlatformAdmin,)

    @extend_schema(
        request=SettlementPayInputSerializer, responses={200: SettlementStatementSerializer}
    )
    def post(self, request: Request, pk: int) -> Response:
        statement = get_object_or_404(SettlementStatement, pk=pk)
        body = SettlementPayInputSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        try:
            settlements.record_payment(statement, by=current_user(request), **body.validated_data)
        except commissions.CommissionError as e:
            return _error(e)
        return Response(SettlementStatementSerializer(_statements().get(pk=pk)).data)


class FacilitySettlements(APIView):
    """The owner sees the agreed terms and the platform's statements for the facility."""

    permission_classes = (FacilityRolePermission,)
    facility_roles = {"GET": (Role.OWNER,)}

    @extend_schema(responses={200: dict})
    def get(self, request: Request, facility_pk: int) -> Response:
        facility = get_facility(self)
        statements = _statements().filter(facility=facility)[:50]
        return Response(
            {
                "terms": SettlementTermsSerializer(settlements.terms_for(facility)).data,
                "unbilled": settlements.unbilled(facility.pk).aggregate(s=Sum("amount"))["s"] or 0,
                "statements": SettlementStatementSerializer(statements, many=True).data,
            }
        )
