from django.db import transaction
from django.db.models import QuerySet
from django.shortcuts import get_object_or_404
from django.utils import timezone
from drf_spectacular.utils import extend_schema
from rest_framework import generics, serializers, status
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
from apps.staff.models import Role

from .duplicates import flag_duplicates
from .models import Patient, PossibleDuplicate
from .serializers import (
    FacilityPatientSerializer,
    PatientSerializer,
    PossibleDuplicateSerializer,
    ResolveDuplicateSerializer,
    SelfPatientSerializer,
)

FRONT_DESK = (Role.OWNER, Role.RECEPTIONIST)


def _duplicates_payload(patient: Patient) -> list[dict[str, object]]:
    payload = []
    for dup in flag_duplicates(patient):
        other = dup.patient_b if dup.patient_a_id == patient.pk else dup.patient_a
        payload.append({"patient_id": other.pk, "reasons": dup.reasons})
    return payload


class MyPatientProfile(APIView):
    """The caller's own patient profile. PUT creates or updates it."""

    @extend_schema(responses={200: SelfPatientSerializer})
    def get(self, request: Request) -> Response:
        patient = get_object_or_404(Patient, user=current_user(request))
        record(AuditLog.Action.READ, request=request, target=patient, patient_id=patient.pk)
        return Response(SelfPatientSerializer(patient).data)

    @extend_schema(request=SelfPatientSerializer, responses={200: SelfPatientSerializer})
    def put(self, request: Request) -> Response:
        user = current_user(request)
        patient = Patient.objects.filter(user=user).first()
        serializer = SelfPatientSerializer(patient, data=request.data)
        serializer.is_valid(raise_exception=True)
        with transaction.atomic():
            saved = serializer.save(user=user, phone=user.phone)
            action = AuditLog.Action.UPDATE if patient else AuditLog.Action.CREATE
            record(action, request=request, target=saved, patient_id=saved.pk)
            if patient is None:
                _duplicates_payload(saved)
        return Response(SelfPatientSerializer(saved).data)


class DependentListCreate(generics.ListCreateAPIView[Patient]):
    """Family account: people this user manages (children, elderly parents)."""

    serializer_class = PatientSerializer
    pagination_class = None

    def get_queryset(self) -> QuerySet[Patient]:
        return Patient.objects.filter(manager=current_user(self.request))

    def list(self, request: Request, *args: object, **kwargs: object) -> Response:
        response = super().list(request)
        record(
            AuditLog.Action.READ,
            request=request,
            target=None,
            dependents=[p["id"] for p in response.data],
        )
        return response

    def perform_create(self, serializer: serializers.BaseSerializer[Patient]) -> None:
        if Patient.objects.filter(manager=current_user(self.request)).count() >= 20:
            raise serializers.ValidationError({"detail": "الحد الأقصى 20 تابعًا"})
        patient = serializer.save(manager=self.request.user)
        record(AuditLog.Action.CREATE, request=self.request, target=patient, patient_id=patient.pk)
        _duplicates_payload(patient)


class DependentDetail(generics.RetrieveUpdateAPIView[Patient]):
    serializer_class = PatientSerializer
    http_method_names = ["get", "patch"]

    def get_queryset(self) -> QuerySet[Patient]:
        return Patient.objects.filter(manager=current_user(self.request))

    def retrieve(self, request: Request, *args: object, **kwargs: object) -> Response:
        patient = self.get_object()
        record(AuditLog.Action.READ, request=request, target=patient, patient_id=patient.pk)
        return Response(self.get_serializer(patient).data)

    def perform_update(self, serializer: serializers.BaseSerializer[Patient]) -> None:
        patient = serializer.save()
        record(
            AuditLog.Action.UPDATE,
            request=self.request,
            target=patient,
            patient_id=patient.pk,
            fields=sorted(serializer.validated_data),
        )


class FacilityPatients(APIView):
    """Front desk registers walk-in and phone patients, and finds patients it registered.

    Search is by exact phone number only (no browsing of patient lists).
    """

    permission_classes = [FacilityRolePermission]
    facility_roles = {"GET": FRONT_DESK, "POST": FRONT_DESK}

    @extend_schema(responses={200: FacilityPatientSerializer(many=True)})
    def get(self, request: Request, facility_pk: int) -> Response:
        phone_raw = request.query_params.get("phone", "")
        phone_field = FacilityPatientSerializer().fields["phone"]
        try:
            phone = phone_field.to_internal_value(phone_raw)
        except serializers.ValidationError:
            return Response({"phone": ["أدخل رقم جوال صحيح للبحث"]}, status=400)
        patients = Patient.objects.filter(registered_by_facility=get_facility(self), phone=phone)[
            :20
        ]
        for patient in patients:
            record(
                AuditLog.Action.READ,
                request=request,
                target=patient,
                patient_id=patient.pk,
                facility_id=facility_pk,
            )
        return Response(FacilityPatientSerializer(patients, many=True).data)

    @extend_schema(request=FacilityPatientSerializer, responses={201: dict})
    def post(self, request: Request, facility_pk: int) -> Response:
        serializer = FacilityPatientSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        with transaction.atomic():
            patient = serializer.save(registered_by_facility=get_facility(self))
            record(
                AuditLog.Action.CREATE,
                request=request,
                target=patient,
                patient_id=patient.pk,
                facility_id=facility_pk,
            )
            matches = _duplicates_payload(patient)
        return Response(
            {"patient": FacilityPatientSerializer(patient).data, "possible_duplicates": matches},
            status=status.HTTP_201_CREATED,
        )


class AdminDuplicateList(generics.ListAPIView[PossibleDuplicate]):
    permission_classes = [IsPlatformAdmin]
    serializer_class = PossibleDuplicateSerializer
    filterset_fields = ("status",)

    def get_queryset(self) -> QuerySet[PossibleDuplicate]:
        return PossibleDuplicate.objects.select_related("patient_a", "patient_b")

    def list(self, request: Request, *args: object, **kwargs: object) -> Response:
        response = super().list(request)
        record(AuditLog.Action.READ, request=request, target=None, view="duplicates")
        return response


class AdminDuplicateResolve(APIView):
    """Mark a pair as not a duplicate, or confirm it. Merging records comes with Phase 4."""

    permission_classes = [IsPlatformAdmin]

    @extend_schema(request=ResolveDuplicateSerializer, responses={200: PossibleDuplicateSerializer})
    def post(self, request: Request, pk: int) -> Response:
        serializer = ResolveDuplicateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        dup = get_object_or_404(PossibleDuplicate, pk=pk, status=PossibleDuplicate.Status.OPEN)
        dup.status = serializer.validated_data["resolution"]
        dup.resolved_by = current_user(request)
        dup.resolved_at = timezone.now()
        dup.save(update_fields=["status", "resolved_by", "resolved_at"])
        record(AuditLog.Action.UPDATE, request=request, target=dup, resolution=dup.status)
        return Response(PossibleDuplicateSerializer(dup).data)
