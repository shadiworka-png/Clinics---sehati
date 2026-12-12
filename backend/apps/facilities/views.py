from typing import Any, ClassVar

from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from django.db.models import Count, QuerySet
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from drf_spectacular.utils import extend_schema
from rest_framework import generics, serializers, status
from rest_framework.parsers import MultiPartParser
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.access.permissions import (
    FacilityRolePermission,
    HasMFAToken,
    IsPlatformAdmin,
    current_user,
    get_facility,
)
from apps.audit.models import AuditLog
from apps.audit.service import record
from apps.core.files import read_decrypted, save_encrypted, validate_upload
from apps.staff.models import Role, StaffMembership

from . import notify
from .models import District, Facility, FacilityLicense, FacilityReview, Service, Specialty
from .serializers import (
    AdminFacilitySerializer,
    DistrictSerializer,
    FacilitySerializer,
    LicenseSerializer,
    LicenseUploadSerializer,
    ReviewDecisionSerializer,
    ServiceSerializer,
    SpecialtySerializer,
)

ANY_STAFF = (Role.OWNER, Role.RECEPTIONIST, Role.DOCTOR, Role.LAB_STAFF, Role.PHARMACIST)


class DistrictList(generics.ListAPIView[District]):
    permission_classes = [AllowAny]
    serializer_class = DistrictSerializer
    queryset = District.objects.all()
    pagination_class = None


class SpecialtyList(generics.ListAPIView[Specialty]):
    permission_classes = [AllowAny]
    serializer_class = SpecialtySerializer
    queryset = Specialty.objects.all()
    pagination_class = None


# --- Owner -------------------------------------------------------------------------------------


class FacilityRegister(generics.CreateAPIView[Facility]):
    """Register a facility. The caller becomes its owner. Requires a 2FA-verified session."""

    permission_classes = [HasMFAToken]
    serializer_class = FacilitySerializer

    @transaction.atomic
    def perform_create(self, serializer: serializers.BaseSerializer[Facility]) -> None:
        user = current_user(self.request)
        facility = serializer.save(created_by=user)
        StaffMembership.objects.create(user=user, facility=facility, role=Role.OWNER, added_by=user)
        record(
            AuditLog.Action.FACILITY_SUBMITTED,
            request=self.request,
            target=facility,
            facility_id=facility.pk,
        )


class MyFacilities(APIView):
    """Facilities where the caller has an active role, with those roles."""

    @extend_schema(responses={200: dict})
    def get(self, request: Request) -> Response:
        memberships = (
            StaffMembership.objects.filter(user=current_user(request), is_active=True)
            .select_related("facility", "facility__district")
            .order_by("facility_id")
        )
        result: dict[int, dict[str, Any]] = {}
        for m in memberships:
            entry = result.setdefault(
                m.facility_id, {**FacilitySerializer(m.facility).data, "roles": []}
            )
            entry["roles"].append(m.role)
            if m.role == Role.DOCTOR:
                entry["doctor_id"] = m.pk  # the doctor's own queue and visit screen use it
        return Response(list(result.values()))


class FacilityDetail(generics.RetrieveUpdateAPIView[Facility]):
    permission_classes = [FacilityRolePermission]
    facility_roles = {"GET": ANY_STAFF, "PATCH": (Role.OWNER,)}
    require_approved = False
    serializer_class = FacilitySerializer
    http_method_names = ["get", "patch"]

    def get_object(self) -> Facility:
        facility = get_facility(self)
        self.check_object_permissions(self.request, facility)
        return facility

    def perform_update(self, serializer: serializers.BaseSerializer[Facility]) -> None:
        if (
            serializer.instance is not None
            and serializer.instance.status == Facility.Status.REJECTED
        ):
            raise serializers.ValidationError({"detail": "لا يمكن تعديل منشأة مرفوضة"})
        facility = serializer.save()
        record(
            AuditLog.Action.UPDATE,
            request=self.request,
            target=facility,
            facility_id=facility.pk,
            fields=sorted(serializer.validated_data),
        )


class FacilityResubmit(APIView):
    permission_classes = [FacilityRolePermission]
    facility_roles = {"POST": (Role.OWNER,)}
    require_approved = False

    @extend_schema(request=None, responses={200: FacilitySerializer})
    def post(self, request: Request, facility_pk: int) -> Response:
        facility = get_facility(self)
        if facility.status != Facility.Status.NEEDS_INFO:
            return Response({"detail": "لا يوجد طلب معلومات مفتوح"}, status=400)
        facility.status = Facility.Status.PENDING
        facility.save(update_fields=["status", "updated_at"])
        record(
            AuditLog.Action.FACILITY_SUBMITTED,
            request=request,
            target=facility,
            facility_id=facility.pk,
            resubmitted=True,
        )
        return Response(FacilitySerializer(facility).data)


class LicenseListCreate(APIView):
    permission_classes = [FacilityRolePermission]
    facility_roles = {"GET": (Role.OWNER,), "POST": (Role.OWNER,)}
    require_approved = False
    parser_classes = [MultiPartParser]

    @extend_schema(responses={200: LicenseSerializer(many=True)})
    def get(self, request: Request, facility_pk: int) -> Response:
        facility = get_facility(self)
        return Response(LicenseSerializer(facility.licenses.all(), many=True).data)

    @extend_schema(request=LicenseUploadSerializer, responses={201: LicenseSerializer})
    def post(self, request: Request, facility_pk: int) -> Response:
        facility = get_facility(self)
        if facility.status in (Facility.Status.REJECTED, Facility.Status.SUSPENDED):
            return Response({"detail": "لا يمكن رفع ملفات لهذه المنشأة"}, status=400)
        if facility.licenses.count() >= 10:
            return Response({"detail": "الحد الأقصى 10 ملفات"}, status=400)
        serializer = LicenseUploadSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        upload = serializer.validated_data["file"]
        try:
            data, content_type = validate_upload(upload)
        except DjangoValidationError as exc:
            return Response({"file": exc.messages}, status=400)
        name = save_encrypted(f"licenses/{facility.pk}", data, content_type)
        license_ = FacilityLicense.objects.create(
            facility=facility,
            storage_name=name,
            original_name=upload.name[:255] if upload.name else "license",
            content_type=content_type,
            size=len(data),
            uploaded_by=current_user(request),
        )
        record(AuditLog.Action.CREATE, request=request, target=license_, facility_id=facility.pk)
        return Response(LicenseSerializer(license_).data, status=status.HTTP_201_CREATED)


def license_response(request: Request, license_: FacilityLicense) -> HttpResponse:
    record(AuditLog.Action.READ, request=request, target=license_, facility_id=license_.facility_id)
    response = HttpResponse(
        read_decrypted(license_.storage_name), content_type=license_.content_type
    )
    response["Content-Disposition"] = f'attachment; filename="license-{license_.pk}"'
    response["Cache-Control"] = "private, no-store"
    response["X-Content-Type-Options"] = "nosniff"
    return response


class LicenseDownload(APIView):
    permission_classes = [FacilityRolePermission]
    facility_roles = {"GET": (Role.OWNER,)}
    require_approved = False

    def get(self, request: Request, facility_pk: int, pk: int) -> HttpResponse:
        license_ = get_object_or_404(FacilityLicense, pk=pk, facility_id=facility_pk)
        return license_response(request, license_)


class ServiceListCreate(generics.ListCreateAPIView[Service]):
    permission_classes = [FacilityRolePermission]
    facility_roles = {"GET": ANY_STAFF, "POST": (Role.OWNER,)}
    serializer_class = ServiceSerializer
    pagination_class = None

    def get_queryset(self) -> QuerySet[Service]:
        return Service.objects.filter(facility=get_facility(self))

    def get_serializer_context(self) -> dict[str, Any]:
        return {**super().get_serializer_context(), "facility": get_facility(self)}

    def perform_create(self, serializer: serializers.BaseSerializer[Service]) -> None:
        service = serializer.save(facility=get_facility(self))
        record(
            AuditLog.Action.CREATE,
            request=self.request,
            target=service,
            facility_id=service.facility_id,
        )


class ServiceDetail(generics.RetrieveUpdateDestroyAPIView[Service]):
    permission_classes = [FacilityRolePermission]
    facility_roles = {"GET": ANY_STAFF, "PATCH": (Role.OWNER,), "DELETE": (Role.OWNER,)}
    serializer_class = ServiceSerializer
    http_method_names = ["get", "patch", "delete"]

    def get_queryset(self) -> QuerySet[Service]:
        return Service.objects.filter(facility=get_facility(self))

    def get_serializer_context(self) -> dict[str, Any]:
        return {**super().get_serializer_context(), "facility": get_facility(self)}

    def perform_update(self, serializer: serializers.BaseSerializer[Service]) -> None:
        service = serializer.save()
        record(
            AuditLog.Action.UPDATE,
            request=self.request,
            target=service,
            facility_id=service.facility_id,
        )

    def perform_destroy(self, instance: Service) -> None:
        # Keep history for invoices later: deactivate instead of deleting.
        instance.is_active = False
        instance.save(update_fields=["is_active"])
        record(
            AuditLog.Action.DELETE,
            request=self.request,
            target=instance,
            facility_id=instance.facility_id,
        )


# --- Platform admin ----------------------------------------------------------------------------


class AdminFacilityList(generics.ListAPIView[Facility]):
    permission_classes = [IsPlatformAdmin]
    serializer_class = FacilitySerializer
    filterset_fields = ("status", "kind", "district")

    def get_queryset(self) -> QuerySet[Facility]:
        qs = Facility.objects.select_related("district").order_by("created_at")
        q = self.request.query_params.get("q", "").strip()[:60]
        return qs.filter(name__icontains=q) if q else qs


class AdminFacilityDetail(generics.RetrieveAPIView[Facility]):
    permission_classes = [IsPlatformAdmin]
    serializer_class = AdminFacilitySerializer
    queryset = Facility.objects.select_related("district", "created_by")


class AdminLicenseDownload(APIView):
    permission_classes = [IsPlatformAdmin]

    def get(self, request: Request, facility_pk: int, pk: int) -> HttpResponse:
        license_ = get_object_or_404(FacilityLicense, pk=pk, facility_id=facility_pk)
        return license_response(request, license_)


class AdminFacilityDecision(APIView):
    """approve / reject / request-info. Only facilities under review can be decided."""

    permission_classes = [IsPlatformAdmin]
    decision: str = ""

    TRANSITIONS: ClassVar[dict[str, str]] = {
        FacilityReview.Decision.APPROVED: Facility.Status.APPROVED,
        FacilityReview.Decision.REJECTED: Facility.Status.REJECTED,
        FacilityReview.Decision.INFO_REQUESTED: Facility.Status.NEEDS_INFO,
    }
    ACTIONS: ClassVar[dict[str, str]] = {
        FacilityReview.Decision.APPROVED: AuditLog.Action.FACILITY_APPROVED,
        FacilityReview.Decision.REJECTED: AuditLog.Action.FACILITY_REJECTED,
        FacilityReview.Decision.INFO_REQUESTED: AuditLog.Action.FACILITY_INFO_REQUESTED,
    }

    @extend_schema(request=ReviewDecisionSerializer, responses={200: AdminFacilitySerializer})
    def post(self, request: Request, pk: int) -> Response:
        serializer = ReviewDecisionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        message = serializer.validated_data.get("message", "")
        if self.decision != FacilityReview.Decision.APPROVED and not message.strip():
            return Response({"message": ["اكتب سبب القرار ليطّلع عليه مالك المنشأة"]}, status=400)
        with transaction.atomic():
            facility = get_object_or_404(Facility.objects.select_for_update(), pk=pk)
            if facility.status != Facility.Status.PENDING:
                return Response({"detail": "المنشأة ليست قيد المراجعة"}, status=409)
            facility.status = self.TRANSITIONS[self.decision]
            if self.decision == FacilityReview.Decision.APPROVED:
                facility.approved_at = timezone.now()
            facility.save(update_fields=["status", "approved_at", "updated_at"])
            FacilityReview.objects.create(
                facility=facility,
                reviewer=current_user(request),
                decision=self.decision,
                message=message,
            )
            record(
                self.ACTIONS[self.decision],
                request=request,
                target=facility,
                facility_id=facility.pk,
            )
            notify.facility_decision(facility, self.decision)
        return Response(AdminFacilitySerializer(facility).data)


class AdminStats(APIView):
    permission_classes = [IsPlatformAdmin]

    @extend_schema(responses={200: dict})
    def get(self, request: Request) -> Response:
        from apps.accounts.models import User
        from apps.patients.models import Patient, PossibleDuplicate

        by_status = dict(
            Facility.objects.values_list("status")
            .annotate(n=Count("id"))
            .values_list("status", "n")
        )
        by_kind = dict(
            Facility.objects.filter(status=Facility.Status.APPROVED)
            .values_list("kind")
            .annotate(n=Count("id"))
            .values_list("kind", "n")
        )
        by_role = dict(
            StaffMembership.objects.filter(is_active=True)
            .values_list("role")
            .annotate(n=Count("user", distinct=True))
            .values_list("role", "n")
        )
        return Response(
            {
                "users": User.objects.filter(is_active=True).count(),
                "patients": Patient.objects.count(),
                "facilities_by_status": by_status,
                "approved_facilities_by_kind": by_kind,
                "staff_by_role": by_role,
                "open_duplicates": PossibleDuplicate.objects.filter(
                    status=PossibleDuplicate.Status.OPEN
                ).count(),
            }
        )
