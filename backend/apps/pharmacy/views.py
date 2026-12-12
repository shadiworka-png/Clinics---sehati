"""Drugs, pharmacy stock, prescriptions and dispensing: reference, doctor, pharmacy and patient."""

from typing import Any

from django.db.models import QuerySet
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import generics, status
from rest_framework.exceptions import PermissionDenied
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.permissions import IsAuthenticated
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
from apps.records import access
from apps.records.models import Visit
from apps.staff.models import Role, StaffMembership

from . import catalog, prescriptions, stock
from .models import Drug, PharmacyStock, Prescription, PrescriptionTemplate
from .serializers import (
    CancelSerializer,
    DispenseInputSerializer,
    DrugSerializer,
    IssueSerializer,
    LookupSerializer,
    PrescriptionSerializer,
    StockSerializer,
    StockSetSerializer,
    StockUploadSerializer,
    TemplateSerializer,
)

PATIENT_PARAM = OpenApiParameter("patient", int, description="A dependent's id; empty for self")
XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


def _rx_error(e: prescriptions.RxError | stock.StockError) -> Response:
    return Response({"detail": e.message, "code": e.code}, status=e.status)


def _read(request: Request, rx: Prescription, facility_id: int | None) -> None:
    record(
        AuditLog.Action.READ,
        request=request,
        target=rx,
        patient_id=rx.patient_id,
        facility_id=facility_id,
        event="rx.viewed",
    )


def _fresh(rx_id: int) -> dict[str, Any]:
    rx = prescriptions.with_details(Prescription.objects.filter(pk=rx_id)).get()
    return dict(PrescriptionSerializer(rx).data)


# --- Reference --------------------------------------------------------------------------------


class DrugSearch(generics.ListAPIView[Drug]):
    """Drug picker: search by code, Arabic or generic name, or a trade name (spelling tolerant)."""

    serializer_class = DrugSerializer

    @extend_schema(parameters=[OpenApiParameter("q", str)])
    def get(self, request: Request, *args: object, **kwargs: object):  # type: ignore[no-untyped-def]
        return super().get(request, *args, **kwargs)

    def get_queryset(self) -> QuerySet[Drug]:
        return catalog.search(self.request.query_params.get("q", "")[:100])


class AdminDrugList(generics.ListCreateAPIView[Drug]):
    permission_classes = [IsPlatformAdmin]
    serializer_class = DrugSerializer

    def get_queryset(self) -> QuerySet[Drug]:
        return catalog.search(self.request.query_params.get("q", "")[:100], include_inactive=True)

    def perform_create(self, serializer: DrugSerializer) -> None:  # type: ignore[override]
        drug = serializer.save()
        record(AuditLog.Action.CREATE, request=self.request, target=drug, code=drug.code)


class AdminDrugDetail(generics.RetrieveUpdateAPIView[Drug]):
    permission_classes = [IsPlatformAdmin]
    serializer_class = DrugSerializer
    queryset = Drug.objects.all()
    http_method_names = ["get", "patch"]

    def perform_update(self, serializer: DrugSerializer) -> None:  # type: ignore[override]
        drug = serializer.save()
        record(AuditLog.Action.UPDATE, request=self.request, target=drug, code=drug.code)


# --- Pharmacy side ----------------------------------------------------------------------------


class PharmacyView(APIView):
    """Base for /facilities/{ph}/... Only pharmacies; 404 for clinics and labs."""

    permission_classes = (FacilityRolePermission,)
    facility_roles: dict[str, tuple[str, ...]] = {
        "GET": (Role.PHARMACIST,),
        "POST": (Role.PHARMACIST,),
    }

    def pharmacy(self) -> Facility:
        facility = get_facility(self)
        if facility.kind != Facility.Kind.PHARMACY:
            raise Http404
        return facility

    def rx(self, rx_id: int) -> Prescription:
        qs = prescriptions.for_pharmacy(self.pharmacy())
        return get_object_or_404(prescriptions.with_details(qs), pk=rx_id)


STOCK_ROLES = (Role.OWNER, Role.PHARMACIST)


class Stock(PharmacyView, generics.ListAPIView[PharmacyStock]):
    """The pharmacy's stock list; POST sets one drug's status."""

    serializer_class = StockSerializer
    facility_roles = {"GET": STOCK_ROLES, "POST": STOCK_ROLES}
    pagination_class = None

    def get_queryset(self) -> QuerySet[PharmacyStock]:
        return PharmacyStock.objects.filter(pharmacy=self.pharmacy()).select_related("drug")

    @extend_schema(request=StockSetSerializer, responses={200: StockSerializer})
    def post(self, request: Request, facility_pk: int) -> Response:
        body = StockSetSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        drug = Drug.objects.filter(pk=body.validated_data["drug"]).first()
        if drug is None:
            return Response({"detail": "دواء غير موجود", "code": "unknown_drug"}, status=400)
        try:
            row = stock.set_status(
                self.pharmacy(), drug, body.validated_data["status"], by=current_user(request)
            )
        except stock.StockError as e:
            return _rx_error(e)
        return Response(StockSerializer(row).data)


class StockUpload(PharmacyView):
    """GET: an Excel sheet of every drug with the current status. POST: upload it back."""

    parser_classes = (MultiPartParser, FormParser)
    facility_roles = {"GET": STOCK_ROLES, "POST": STOCK_ROLES}

    @extend_schema(responses={(200, XLSX): bytes})
    def get(self, request: Request, facility_pk: int) -> HttpResponse:
        response = HttpResponse(stock.template(self.pharmacy()), content_type=XLSX)
        response["Content-Disposition"] = 'attachment; filename="stock.xlsx"'
        return response

    @extend_schema(request=StockUploadSerializer, responses={200: dict})
    def post(self, request: Request, facility_pk: int) -> Response:
        body = StockUploadSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        try:
            result = stock.upload(
                self.pharmacy(), body.validated_data["file"], by=current_user(request)
            )
        except stock.StockError as e:
            return _rx_error(e)
        return Response({"updated": result.updated, "errors": result.errors})


class PharmacyLookup(PharmacyView):
    """Find a prescription by its code and the last 4 digits of the patient's phone."""

    @extend_schema(request=LookupSerializer, responses={200: PrescriptionSerializer})
    def post(self, request: Request, facility_pk: int) -> Response:
        body = LookupSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        try:
            rx = prescriptions.lookup(
                self.pharmacy(), by=current_user(request), **body.validated_data
            )
        except prescriptions.RxError as e:
            return _rx_error(e)
        return Response(_fresh(rx.pk))


class PharmacyPrescription(PharmacyView):
    @extend_schema(responses={200: PrescriptionSerializer})
    def get(self, request: Request, facility_pk: int, rx: int) -> Response:
        found = self.rx(rx)
        _read(request, found, self.pharmacy().pk)
        return Response(PrescriptionSerializer(found).data)


class PharmacyDispense(PharmacyView):
    @extend_schema(request=DispenseInputSerializer, responses={200: PrescriptionSerializer})
    def post(self, request: Request, facility_pk: int, rx: int) -> Response:
        found = self.rx(rx)
        body = DispenseInputSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        lines: dict[int, int] = {}
        for line in body.validated_data["lines"]:
            lines[line["item"]] = lines.get(line["item"], 0) + line["quantity"]
        try:
            prescriptions.dispense(
                found,
                self.pharmacy(),
                lines,
                by=current_user(request),
                note=body.validated_data["note"],
                id_checked=body.validated_data["id_checked"],
            )
        except prescriptions.RxError as e:
            return _rx_error(e)
        return Response(_fresh(found.pk))


class PharmacyDispenses(PharmacyView, generics.ListAPIView[Prescription]):
    """Prescriptions this pharmacy dispensed, newest first."""

    serializer_class = PrescriptionSerializer

    def get_queryset(self) -> QuerySet[Prescription]:
        qs = Prescription.objects.filter(dispenses__pharmacy=self.pharmacy()).distinct()
        return prescriptions.with_details(qs).order_by("-issued_at", "-id")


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
        """The doctor's own patients (record rules), or one they prescribed for."""
        patient = get_object_or_404(Patient, pk=pid)
        info = access.doctor_access(doctor, patient)
        if not (
            info.own_facility
            or info.full
            or Prescription.objects.filter(patient=patient, doctor=doctor).exists()
        ):
            raise Http404
        return patient


class DoctorPrescriptions(DoctorView):
    @extend_schema(responses={200: PrescriptionSerializer(many=True)})
    def get(self, request: Request, facility_pk: int, pid: int) -> Response:
        doctor = self.doctor(request)
        patient = self.patient(doctor, pid)
        rows = list(prescriptions.with_details(prescriptions.visible_to_doctor(doctor, patient)))
        record(
            AuditLog.Action.READ,
            request=request,
            target=patient,
            patient_id=patient.pk,
            facility_id=doctor.facility_id,
            event="rx.listed",
        )
        return Response(PrescriptionSerializer(rows, many=True).data)

    @extend_schema(request=IssueSerializer, responses={201: PrescriptionSerializer})
    def post(self, request: Request, facility_pk: int, pid: int) -> Response:
        doctor = self.doctor(request)
        patient = self.patient(doctor, pid)
        body = IssueSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        data = body.validated_data
        visit = None
        if data["visit"]:
            visit = Visit.objects.filter(pk=data["visit"]).first()
            if visit is None:
                return Response({"detail": "الزيارة غير موجودة", "code": "bad_visit"}, status=400)
        try:
            rx = prescriptions.issue(doctor, patient, data["items"], note=data["note"], visit=visit)
        except prescriptions.RxError as e:
            return _rx_error(e)
        return Response(_fresh(rx.pk), status=status.HTTP_201_CREATED)


class DoctorPrescriptionCancel(DoctorView):
    @extend_schema(request=CancelSerializer, responses={200: PrescriptionSerializer})
    def post(self, request: Request, facility_pk: int, pid: int, rx: int) -> Response:
        doctor = self.doctor(request)
        found = get_object_or_404(Prescription, pk=rx, patient_id=pid, doctor=doctor)
        body = CancelSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        try:
            prescriptions.cancel(found, by=doctor.user, reason=body.validated_data["reason"])
        except prescriptions.RxError as e:
            return _rx_error(e)
        return Response(_fresh(found.pk))


def _require_doctor(request: Request) -> None:
    user = current_user(request)
    if not StaffMembership.objects.filter(user=user, role=Role.DOCTOR, is_active=True).exists():
        raise PermissionDenied("القوالب متاحة للأطباء فقط")


class MyTemplates(generics.ListCreateAPIView[PrescriptionTemplate]):
    """The signed-in doctor's own prescription templates."""

    permission_classes = (IsAuthenticated,)
    serializer_class = TemplateSerializer
    pagination_class = None

    def initial(self, request: Request, *args: Any, **kwargs: Any) -> None:
        super().initial(request, *args, **kwargs)
        _require_doctor(request)

    def get_queryset(self) -> QuerySet[PrescriptionTemplate]:
        if getattr(self, "swagger_fake_view", False):
            return PrescriptionTemplate.objects.none()
        return PrescriptionTemplate.objects.filter(owner=current_user(self.request))

    def create(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        body = TemplateSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        try:
            template = prescriptions.save_template(
                current_user(request), body.validated_data["name"], body.validated_data["items"]
            )
        except prescriptions.RxError as e:
            return _rx_error(e)
        return Response(TemplateSerializer(template).data, status=status.HTTP_201_CREATED)


class MyTemplateDetail(generics.RetrieveUpdateDestroyAPIView[PrescriptionTemplate]):
    permission_classes = (IsAuthenticated,)
    serializer_class = TemplateSerializer
    http_method_names = ["get", "put", "delete"]

    def initial(self, request: Request, *args: Any, **kwargs: Any) -> None:
        super().initial(request, *args, **kwargs)
        _require_doctor(request)

    def get_queryset(self) -> QuerySet[PrescriptionTemplate]:
        if getattr(self, "swagger_fake_view", False):
            return PrescriptionTemplate.objects.none()
        return PrescriptionTemplate.objects.filter(owner=current_user(self.request))

    def update(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        template = self.get_object()
        body = TemplateSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        try:
            template = prescriptions.save_template(
                current_user(request),
                body.validated_data["name"],
                body.validated_data["items"],
                template,
            )
        except prescriptions.RxError as e:
            return _rx_error(e)
        return Response(TemplateSerializer(template).data)


# --- Patient side -----------------------------------------------------------------------------


def _my_rx(request: Request, pk: int) -> Prescription:
    return get_object_or_404(
        prescriptions.with_details(prescriptions.for_patient_account(current_user(request))), pk=pk
    )


class MyPrescriptions(generics.ListAPIView[Prescription]):
    serializer_class = PrescriptionSerializer

    @extend_schema(parameters=[PATIENT_PARAM])
    def get(self, request: Request, *args: object, **kwargs: object):  # type: ignore[no-untyped-def]
        return super().get(request, *args, **kwargs)

    def get_queryset(self) -> QuerySet[Prescription]:
        user = current_user(self.request)
        patient = access.patient_for(user, self.request.query_params.get("patient"))
        return prescriptions.with_details(Prescription.objects.filter(patient=patient))


class MyPrescriptionDetail(APIView):
    @extend_schema(responses={200: PrescriptionSerializer})
    def get(self, request: Request, pk: int) -> Response:
        rx = _my_rx(request, pk)
        _read(request, rx, None)
        return Response(PrescriptionSerializer(rx).data)


class MyPrescriptionPharmacies(APIView):
    """Pharmacies that report having medicines still due, most complete first."""

    @extend_schema(parameters=[OpenApiParameter("district", int)], responses={200: dict})
    def get(self, request: Request, pk: int) -> Response:
        rx = _my_rx(request, pk)
        if not prescriptions.is_open(rx):
            return Response([])
        try:
            district = int(request.query_params.get("district") or 0) or None
        except ValueError:
            district = None
        due = [i for i in rx.items.all() if i.due > 0]
        return Response(
            [
                {
                    "id": c.pharmacy.pk,
                    "name": c.pharmacy.name,
                    "district": c.pharmacy.district.name,
                    "address": c.pharmacy.address,
                    "phone": c.pharmacy.phone,
                    "available": c.available,
                    "limited": c.limited,
                    "missing": [
                        i.drug_id
                        for i in due
                        if i.drug_id not in c.available and i.drug_id not in c.limited
                    ],
                    "updated_at": c.updated_at,
                }
                for c in prescriptions.pharmacies_for(rx, district)[:30]
            ]
        )
