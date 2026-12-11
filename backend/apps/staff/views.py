from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from django.db.models import QuerySet
from django.shortcuts import get_object_or_404
from drf_spectacular.utils import extend_schema
from rest_framework import generics, status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.access.permissions import FacilityRolePermission, current_user, get_facility
from apps.accounts.models import User
from apps.audit.models import AuditLog
from apps.audit.service import record

from .models import ROLES_BY_KIND, Doctor, Role, StaffMembership, WorkingHours, validate_no_overlap
from .serializers import (
    AddStaffSerializer,
    DoctorProfileUpdateSerializer,
    DoctorSerializer,
    StaffSerializer,
    WorkingHoursSerializer,
)

ANY_STAFF = (Role.OWNER, Role.RECEPTIONIST, Role.DOCTOR, Role.LAB_STAFF, Role.PHARMACIST)


class StaffListCreate(APIView):
    permission_classes = [FacilityRolePermission]
    facility_roles = {"GET": (Role.OWNER,), "POST": (Role.OWNER,)}

    @extend_schema(responses={200: StaffSerializer(many=True)})
    def get(self, request: Request, facility_pk: int) -> Response:
        members = StaffMembership.objects.filter(
            facility=get_facility(self), is_active=True
        ).select_related("user")
        return Response(StaffSerializer(members, many=True).data)

    @extend_schema(request=AddStaffSerializer, responses={201: StaffSerializer})
    def post(self, request: Request, facility_pk: int) -> Response:
        facility = get_facility(self)
        serializer = AddStaffSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        if data["role"] not in ROLES_BY_KIND[facility.kind]:
            return Response({"role": ["هذا الدور غير متاح لهذا النوع من المنشآت"]}, status=400)
        with transaction.atomic():
            user, created = User.objects.get_or_create(
                phone=data["phone"], defaults={"full_name": data["full_name"]}
            )
            if created:
                user.set_unusable_password()
                user.save(update_fields=["password"])
            elif not user.is_active:
                return Response({"phone": ["هذا الحساب موقوف"]}, status=400)
            if StaffMembership.objects.filter(
                user=user, facility=facility, role=data["role"], is_active=True
            ).exists():
                return Response({"detail": "هذا الشخص مضاف بنفس الدور"}, status=409)
            membership = StaffMembership.objects.create(
                user=user, facility=facility, role=data["role"], added_by=current_user(request)
            )
            if data["role"] == Role.DOCTOR:
                doctor, _ = Doctor.objects.get_or_create(user=user)
                if data.get("license_number") and not doctor.license_number:
                    doctor.license_number = data["license_number"]
                    doctor.save(update_fields=["license_number"])
                if data.get("specialties"):
                    doctor.specialties.add(*data["specialties"])
            record(
                AuditLog.Action.STAFF_ADDED,
                request=request,
                target=membership,
                facility_id=facility.pk,
                role=data["role"],
            )
        return Response(StaffSerializer(membership).data, status=status.HTTP_201_CREATED)


class StaffRemove(APIView):
    permission_classes = [FacilityRolePermission]
    facility_roles = {"DELETE": (Role.OWNER,)}

    def delete(self, request: Request, facility_pk: int, pk: int) -> Response:
        membership = get_object_or_404(
            StaffMembership, pk=pk, facility_id=facility_pk, is_active=True
        )
        if membership.role == Role.OWNER:
            return Response({"detail": "لا يمكن إزالة مالك المنشأة"}, status=400)
        membership.is_active = False
        membership.save(update_fields=["is_active"])
        record(
            AuditLog.Action.STAFF_REMOVED,
            request=request,
            target=membership,
            facility_id=membership.facility_id,
            role=membership.role,
        )
        return Response(status=status.HTTP_204_NO_CONTENT)


def doctor_memberships(facility_pk: int) -> QuerySet[StaffMembership]:
    return (
        StaffMembership.objects.filter(facility_id=facility_pk, role=Role.DOCTOR, is_active=True)
        .select_related("user", "user__doctor_profile")
        .prefetch_related("working_hours", "user__doctor_profile__specialties")
    )


class DoctorList(generics.ListAPIView[StaffMembership]):
    permission_classes = [FacilityRolePermission]
    facility_roles = {"GET": ANY_STAFF}
    serializer_class = DoctorSerializer
    pagination_class = None

    def get_queryset(self) -> QuerySet[StaffMembership]:
        return doctor_memberships(get_facility(self).pk)


class DoctorDetail(APIView):
    """Owner edits the doctor's profile; the doctor can edit their own."""

    permission_classes = [FacilityRolePermission]
    facility_roles = {"GET": ANY_STAFF, "PATCH": (Role.OWNER, Role.DOCTOR)}

    def _membership(self, facility_pk: int, pk: int) -> StaffMembership:
        return get_object_or_404(doctor_memberships(facility_pk), pk=pk)

    @extend_schema(responses={200: DoctorSerializer})
    def get(self, request: Request, facility_pk: int, pk: int) -> Response:
        return Response(DoctorSerializer(self._membership(facility_pk, pk)).data)

    @extend_schema(request=DoctorProfileUpdateSerializer, responses={200: DoctorSerializer})
    def patch(self, request: Request, facility_pk: int, pk: int) -> Response:
        membership = self._membership(facility_pk, pk)
        roles = self.request_roles  # type: ignore[attr-defined]
        if Role.OWNER not in roles and membership.user_id != request.user.pk:
            return Response(status=status.HTTP_403_FORBIDDEN)
        serializer = DoctorProfileUpdateSerializer(
            membership.user.doctor_profile, data=request.data, partial=True
        )
        serializer.is_valid(raise_exception=True)
        serializer.save()
        record(
            AuditLog.Action.UPDATE,
            request=request,
            target=membership.user.doctor_profile,
            facility_id=membership.facility_id,
        )
        return Response(DoctorSerializer(self._membership(facility_pk, pk)).data)


class DoctorHours(APIView):
    """Weekly working hours of a doctor in this facility. PUT replaces the whole week."""

    permission_classes = [FacilityRolePermission]
    facility_roles = {"GET": ANY_STAFF, "PUT": (Role.OWNER,)}

    @extend_schema(responses={200: WorkingHoursSerializer(many=True)})
    def get(self, request: Request, facility_pk: int, pk: int) -> Response:
        membership = get_object_or_404(doctor_memberships(facility_pk), pk=pk)
        return Response(WorkingHoursSerializer(membership.working_hours.all(), many=True).data)

    @extend_schema(
        request=WorkingHoursSerializer(many=True),
        responses={200: WorkingHoursSerializer(many=True)},
    )
    def put(self, request: Request, facility_pk: int, pk: int) -> Response:
        membership = get_object_or_404(doctor_memberships(facility_pk), pk=pk)
        serializer = WorkingHoursSerializer(data=request.data, many=True)
        serializer.is_valid(raise_exception=True)
        slots = [(s["weekday"], s["start_time"], s["end_time"]) for s in serializer.validated_data]
        if len(slots) > 21:
            return Response({"detail": "عدد الفترات كبير جدًا"}, status=400)
        try:
            validate_no_overlap(slots)
        except DjangoValidationError as exc:
            return Response({"detail": exc.messages[0]}, status=400)
        with transaction.atomic():
            membership.working_hours.all().delete()
            WorkingHours.objects.bulk_create(
                [
                    WorkingHours(membership=membership, weekday=w, start_time=s, end_time=e)
                    for w, s, e in slots
                ]
            )
            record(
                AuditLog.Action.UPDATE,
                request=request,
                target=membership,
                facility_id=membership.facility_id,
                field="working_hours",
            )
        return Response(WorkingHoursSerializer(membership.working_hours.all(), many=True).data)
