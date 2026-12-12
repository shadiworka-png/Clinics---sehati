"""Lab tests, lab prices and orders: reference, doctor, lab and patient endpoints."""

from datetime import timedelta
from typing import Any

from django.core.exceptions import ValidationError as DjangoValidationError
from django.db.models import Prefetch, QuerySet
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import generics, status
from rest_framework.exceptions import ValidationError
from rest_framework.parsers import FormParser, MultiPartParser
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
from apps.facilities.models import Facility
from apps.patients.models import Patient
from apps.records import access, attachments
from apps.records.models import Visit
from apps.staff.models import Role, StaffMembership

from . import catalog, orders
from .models import LabOffer, LabOrder, LabOrderItem, LabTest
from .serializers import (
    CancelSerializer,
    ChooseLabSerializer,
    CreateOrderSerializer,
    LabOfferSerializer,
    LabOrderSerializer,
    LabTestSerializer,
    LookupSerializer,
    ReportUploadSerializer,
    ResultsSerializer,
)

S = LabOrder.Status
PATIENT_PARAM = OpenApiParameter("patient", int, description="A dependent's id; empty for self")


def _error(e: orders.LabError) -> Response:
    return Response({"detail": e.message, "code": e.code}, status=e.status)


def order_queryset(qs: QuerySet[LabOrder]) -> QuerySet[LabOrder]:
    return qs.select_related("patient", "doctor__user", "facility", "lab").prefetch_related(
        Prefetch("items", queryset=LabOrderItem.objects.select_related("test", "order")),
        "events",
    )


def _read(request: Request, order: LabOrder, facility_id: int | None) -> None:
    record(
        AuditLog.Action.READ,
        request=request,
        target=order,
        patient_id=order.patient_id,
        facility_id=facility_id,
        event="lab.viewed",
    )


# --- Reference --------------------------------------------------------------------------------


class LabTestSearch(generics.ListAPIView[LabTest]):
    """Test picker: search by code or Arabic/English name (spelling tolerant)."""

    serializer_class = LabTestSerializer

    @extend_schema(parameters=[OpenApiParameter("q", str)])
    def get(self, request: Request, *args: object, **kwargs: object):  # type: ignore[no-untyped-def]
        return super().get(request, *args, **kwargs)

    def get_queryset(self) -> QuerySet[LabTest]:
        return catalog.search(self.request.query_params.get("q", "")[:100])


class AdminLabTestList(generics.ListCreateAPIView[LabTest]):
    permission_classes = [IsPlatformAdmin]
    serializer_class = LabTestSerializer

    def get_queryset(self) -> QuerySet[LabTest]:
        return catalog.search(self.request.query_params.get("q", "")[:100], include_inactive=True)

    def perform_create(self, serializer: LabTestSerializer) -> None:  # type: ignore[override]
        test = serializer.save()
        record(AuditLog.Action.CREATE, request=self.request, target=test, code=test.code)


class AdminLabTestDetail(generics.RetrieveUpdateAPIView[LabTest]):
    permission_classes = [IsPlatformAdmin]
    serializer_class = LabTestSerializer
    queryset = LabTest.objects.all()
    http_method_names = ["get", "patch"]

    def perform_update(self, serializer: LabTestSerializer) -> None:  # type: ignore[override]
        test = serializer.save()
        record(AuditLog.Action.UPDATE, request=self.request, target=test, code=test.code)


# --- Lab side ---------------------------------------------------------------------------------


class LabView(APIView):
    """Base for /facilities/{lab}/... Only lab facilities; 404 for clinics and pharmacies."""

    permission_classes = (FacilityRolePermission,)
    facility_roles: dict[str, tuple[str, ...]] = {
        "GET": (Role.LAB_STAFF,),
        "POST": (Role.LAB_STAFF,),
    }

    def lab(self) -> Facility:
        facility = get_facility(self)
        if facility.kind != Facility.Kind.LAB:
            raise Http404
        return facility

    def order(self, oid: int) -> LabOrder:
        return get_object_or_404(order_queryset(orders.for_lab(self.lab())), pk=oid)


class LabOffers(LabView, generics.ListCreateAPIView[LabOffer]):
    """The tests this lab performs and their prices (YER)."""

    serializer_class = LabOfferSerializer
    facility_roles = {"GET": (Role.OWNER, Role.LAB_STAFF), "POST": (Role.OWNER, Role.LAB_STAFF)}
    pagination_class = None

    def get_queryset(self) -> QuerySet[LabOffer]:
        return LabOffer.objects.filter(lab=self.lab()).select_related("test")

    def perform_create(self, serializer: LabOfferSerializer) -> None:  # type: ignore[override]
        lab = self.lab()
        if LabOffer.objects.filter(lab=lab, test=serializer.validated_data["test"]).exists():
            raise ValidationError({"test_id": "هذا التحليل موجود في قائمتك"})
        offer = serializer.save(lab=lab)
        record(AuditLog.Action.CREATE, request=self.request, target=offer, facility_id=lab.pk)


class LabOfferDetail(LabView, generics.RetrieveUpdateDestroyAPIView[LabOffer]):
    serializer_class = LabOfferSerializer
    facility_roles = {
        "GET": (Role.OWNER, Role.LAB_STAFF),
        "PATCH": (Role.OWNER, Role.LAB_STAFF),
        "DELETE": (Role.OWNER, Role.LAB_STAFF),
    }
    http_method_names = ["get", "patch", "delete"]

    def get_queryset(self) -> QuerySet[LabOffer]:
        return LabOffer.objects.filter(lab=self.lab()).select_related("test")

    def perform_update(self, serializer: LabOfferSerializer) -> None:  # type: ignore[override]
        serializer.validated_data.pop("test", None)  # the test of an offer never changes
        offer = serializer.save()
        record(AuditLog.Action.UPDATE, request=self.request, target=offer, facility_id=offer.lab_id)

    def perform_destroy(self, instance: LabOffer) -> None:
        record(
            AuditLog.Action.DELETE,
            request=self.request,
            target=instance,
            facility_id=instance.lab_id,
        )
        instance.delete()


class LabOrders(LabView, generics.ListAPIView[LabOrder]):
    """The lab's work list. ?status=ordered shows patients who chose this lab."""

    serializer_class = LabOrderSerializer

    @extend_schema(parameters=[OpenApiParameter("status", str)])
    def get(self, request: Request, *args: object, **kwargs: object):  # type: ignore[no-untyped-def]
        return super().get(request, *args, **kwargs)

    def get_queryset(self) -> QuerySet[LabOrder]:
        qs = orders.for_lab(self.lab())
        wanted = self.request.query_params.get("status")
        if wanted in S.values:
            qs = qs.filter(status=wanted)
        else:
            qs = qs.exclude(status__in=(S.CANCELLED,))
        return order_queryset(qs)

    def get_serializer_context(self) -> dict[str, Any]:
        return {**super().get_serializer_context(), "show_values": True}


def _lab_data(order: LabOrder) -> dict[str, Any]:
    return dict(
        LabOrderSerializer(
            order_queryset(LabOrder.objects.filter(pk=order.pk)).get(),
            context={"show_values": True},
        ).data
    )


class LabOrderLookup(LabView):
    """Find an order by its code and the last 4 digits of the patient's phone."""

    @extend_schema(request=LookupSerializer, responses={200: LabOrderSerializer})
    def post(self, request: Request, facility_pk: int) -> Response:
        body = LookupSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        try:
            order = orders.lookup(self.lab(), by=current_user(request), **body.validated_data)
        except orders.LabError as e:
            return _error(e)
        return Response(_lab_data(order))


class LabOrderReceiveByCode(LabView):
    @extend_schema(request=LookupSerializer, responses={200: LabOrderSerializer})
    def post(self, request: Request, facility_pk: int) -> Response:
        body = LookupSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        user = current_user(request)
        lab = self.lab()
        try:
            order = orders.lookup(lab, by=user, **body.validated_data)
            order = orders.receive(order, lab, by=user)
        except orders.LabError as e:
            return _error(e)
        return Response(_lab_data(order))


class LabOrderDetail(LabView):
    @extend_schema(responses={200: LabOrderSerializer})
    def get(self, request: Request, facility_pk: int, oid: int) -> Response:
        order = self.order(oid)
        _read(request, order, order.lab_id)
        return Response(LabOrderSerializer(order, context={"show_values": True}).data)


class LabOrderAction(LabView):
    """receive (an order whose patient chose this lab), sample-taken, start, release."""

    action = ""

    @extend_schema(request=None, responses={200: LabOrderSerializer})
    def post(self, request: Request, facility_pk: int, oid: int) -> Response:
        order = self.order(oid)
        user = current_user(request)
        try:
            if self.action == "receive":
                order = orders.receive(order, self.lab(), by=user)
            elif self.action == "release":
                order = orders.release(order, by=user)
            else:
                order = orders.advance(order, by=user, to=self.action)
        except orders.LabError as e:
            return _error(e)
        return Response(_lab_data(order))


class LabOrderResults(LabView):
    """Enter results; after release the same call corrects them (a reason is required)."""

    @extend_schema(request=ResultsSerializer, responses={200: LabOrderSerializer})
    def post(self, request: Request, facility_pk: int, oid: int) -> Response:
        order = self.order(oid)
        body = ResultsSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        values = {row["item"]: row["value"] for row in body.validated_data["results"]}
        user = current_user(request)
        try:
            if order.status == S.READY:
                order = orders.correct(order, values, by=user, reason=body.validated_data["reason"])
            else:
                order = orders.enter_results(order, values, by=user)
        except orders.LabError as e:
            return _error(e)
        return Response(_lab_data(order))


class LabOrderReport(LabView):
    """Upload the lab's report (PDF/image, 10 MB), or download it again."""

    parser_classes = (MultiPartParser, FormParser)

    @extend_schema(responses={(200, "application/octet-stream"): bytes})
    def get(self, request: Request, facility_pk: int, oid: int) -> HttpResponse:
        order = self.order(oid)
        if order.report is None:
            raise Http404
        return attachments.download(
            order.report, by=current_user(request), facility_id=order.lab_id, request=request
        )

    @extend_schema(request=ReportUploadSerializer, responses={200: LabOrderSerializer})
    def post(self, request: Request, facility_pk: int, oid: int) -> Response:
        order = self.order(oid)
        body = ReportUploadSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        try:
            order = orders.attach_report(
                order, body.validated_data["file"], by=current_user(request)
            )
        except orders.LabError as e:
            return _error(e)
        except DjangoValidationError as e:
            return Response({"file": e.messages}, status=status.HTTP_400_BAD_REQUEST)
        return Response(_lab_data(order))


# --- Doctor side ------------------------------------------------------------------------------


class DoctorView(APIView):
    permission_classes = (FacilityRolePermission,)
    facility_roles: dict[str, tuple[str, ...]] = {"GET": (Role.DOCTOR,), "POST": (Role.DOCTOR,)}

    def doctor(self, request: Request) -> StaffMembership:
        doctor = access.doctor_membership(current_user(request), get_facility(self).pk)
        if doctor is None:
            raise Http404
        return doctor

    def patient(self, doctor: StaffMembership, pid: int) -> Patient:
        """The doctor's own patients (record rules), or one they ordered tests for."""
        patient = get_object_or_404(Patient, pk=pid)
        info = access.doctor_access(doctor, patient)
        if not (
            info.own_facility
            or info.full
            or LabOrder.objects.filter(patient=patient, doctor=doctor).exists()
        ):
            raise Http404
        return patient


class DoctorLabOrders(DoctorView):
    @extend_schema(responses={200: LabOrderSerializer(many=True)})
    def get(self, request: Request, facility_pk: int, pid: int) -> Response:
        doctor = self.doctor(request)
        patient = self.patient(doctor, pid)
        rows = list(order_queryset(orders.visible_to_doctor(doctor, patient)))
        record(
            AuditLog.Action.READ,
            request=request,
            target=patient,
            patient_id=patient.pk,
            facility_id=doctor.facility_id,
            event="lab.listed",
        )
        return Response(LabOrderSerializer(rows, many=True).data)

    @extend_schema(request=CreateOrderSerializer, responses={201: LabOrderSerializer})
    def post(self, request: Request, facility_pk: int, pid: int) -> Response:
        doctor = self.doctor(request)
        patient = self.patient(doctor, pid)
        body = CreateOrderSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        data = body.validated_data
        visit = None
        if data["visit"]:
            visit = Visit.objects.filter(pk=data["visit"]).first()
            if visit is None:
                return Response({"detail": "الزيارة غير موجودة", "code": "bad_visit"}, status=400)
        try:
            order = orders.create_order(
                doctor,
                patient,
                data["tests"],
                note=data["note"],
                priority=data["priority"],
                visit=visit,
            )
        except orders.LabError as e:
            return _error(e)
        fresh = order_queryset(LabOrder.objects.filter(pk=order.pk)).get()
        return Response(LabOrderSerializer(fresh).data, status=status.HTTP_201_CREATED)


class DoctorLabOrderCancel(DoctorView):
    @extend_schema(request=CancelSerializer, responses={200: LabOrderSerializer})
    def post(self, request: Request, facility_pk: int, pid: int, oid: int) -> Response:
        doctor = self.doctor(request)
        order = get_object_or_404(LabOrder, pk=oid, patient_id=pid, doctor=doctor)
        body = CancelSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        try:
            order = orders.cancel(order, by=doctor.user, reason=body.validated_data["reason"])
        except orders.LabError as e:
            return _error(e)
        return Response(
            LabOrderSerializer(order_queryset(LabOrder.objects.filter(pk=order.pk)).get()).data
        )


class DoctorLabReport(DoctorView):
    @extend_schema(responses={(200, "application/octet-stream"): bytes})
    def get(self, request: Request, facility_pk: int, pid: int, oid: int) -> HttpResponse:
        doctor = self.doctor(request)
        patient = self.patient(doctor, pid)
        order = get_object_or_404(orders.visible_to_doctor(doctor, patient), pk=oid)
        if order.report is None or order.status != S.READY:
            raise Http404
        return attachments.download(
            order.report, by=doctor.user, facility_id=doctor.facility_id, request=request
        )


class DoctorLabResults(DoctorView):
    """Results of this doctor's orders released in the last 14 days, newest first."""

    @extend_schema(responses={200: LabOrderSerializer(many=True)})
    def get(self, request: Request, facility_pk: int) -> Response:
        doctor = self.doctor(request)
        since = timezone.now() - timedelta(days=14)
        rows = order_queryset(
            LabOrder.objects.filter(doctor=doctor, status=S.READY, ready_at__gte=since)
        ).order_by("-ready_at")[:50]
        return Response(LabOrderSerializer(rows, many=True).data)


# --- Patient side -----------------------------------------------------------------------------


def _my_order(request: Request, pk: int) -> LabOrder:
    return get_object_or_404(
        order_queryset(orders.for_patient_account(current_user(request))), pk=pk
    )


class MyLabOrders(generics.ListAPIView[LabOrder]):
    serializer_class = LabOrderSerializer

    @extend_schema(parameters=[PATIENT_PARAM])
    def get(self, request: Request, *args: object, **kwargs: object):  # type: ignore[no-untyped-def]
        return super().get(request, *args, **kwargs)

    def get_queryset(self) -> QuerySet[LabOrder]:
        user = current_user(self.request)
        patient = access.patient_for(user, self.request.query_params.get("patient"))
        return order_queryset(LabOrder.objects.filter(patient=patient))


class MyLabOrderDetail(APIView):
    @extend_schema(responses={200: LabOrderSerializer})
    def get(self, request: Request, pk: int) -> Response:
        order = _my_order(request, pk)
        _read(request, order, None)
        return Response(LabOrderSerializer(order).data)


class MyLabOrderLabs(APIView):
    """Labs that perform every test of the order, cheapest first, with the total in YER."""

    @extend_schema(parameters=[OpenApiParameter("district", int)], responses={200: dict})
    def get(self, request: Request, pk: int) -> Response:
        order = _my_order(request, pk)
        try:
            district = int(request.query_params.get("district") or 0) or None
        except ValueError:
            district = None
        choices = orders.labs_for([i.test_id for i in order.items.all()], district)
        return Response(
            [
                {
                    "id": c.lab.pk,
                    "name": c.lab.name,
                    "district": c.lab.district.name,
                    "address": c.lab.address,
                    "phone": c.lab.phone,
                    "total": int(c.total),
                    "turnaround_hours": c.turnaround_hours,
                }
                for c in choices
            ]
        )


class MyLabOrderChoose(APIView):
    @extend_schema(request=ChooseLabSerializer, responses={200: LabOrderSerializer})
    def post(self, request: Request, pk: int) -> Response:
        order = _my_order(request, pk)
        body = ChooseLabSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        lab = get_object_or_404(Facility, pk=body.validated_data["lab"], kind=Facility.Kind.LAB)
        try:
            order = orders.choose_lab(order, lab, by=current_user(request))
        except orders.LabError as e:
            return _error(e)
        return Response(LabOrderSerializer(_my_order(request, order.pk)).data)


class MyLabOrderCancel(APIView):
    @extend_schema(request=CancelSerializer, responses={200: LabOrderSerializer})
    def post(self, request: Request, pk: int) -> Response:
        order = _my_order(request, pk)
        body = CancelSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        try:
            orders.cancel(order, by=current_user(request), reason=body.validated_data["reason"])
        except orders.LabError as e:
            return _error(e)
        return Response(LabOrderSerializer(_my_order(request, pk)).data)
