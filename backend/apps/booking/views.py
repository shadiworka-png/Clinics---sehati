from django.db.models import Q, QuerySet
from django.shortcuts import get_object_or_404
from django.utils import timezone
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import generics, status
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.access.permissions import FacilityRolePermission, current_user, get_facility
from apps.audit.models import AuditLog
from apps.audit.service import record
from apps.patients.models import Patient
from apps.staff.models import Role

from . import services, slots
from .models import Appointment, FacilityPolicy
from .serializers import (
    AppointmentSerializer,
    BookSerializer,
    CancelSerializer,
    PolicySerializer,
    SlotQuerySerializer,
    SlotSerializer,
)


class PublicDoctorSlots(APIView):
    """Free and taken slots for one doctor on one day. Public, no patient data."""

    permission_classes = (AllowAny,)
    authentication_classes = ()

    @extend_schema(
        parameters=[
            OpenApiParameter("date", str, required=True),
            OpenApiParameter("service", int),
        ],
        responses={200: SlotSerializer(many=True)},
    )
    def get(self, request: Request, pk: int) -> Response:
        query = SlotQuerySerializer(data=request.query_params)
        query.is_valid(raise_exception=True)
        doctor = services.bookable_doctor(pk)
        service = services.service_for(doctor, query.validated_data.get("service"))
        day = query.validated_data["date"]
        services.check_window(doctor.facility, day)
        minutes = services.slot_minutes(service)
        result = slots.generate(doctor, day, minutes)
        return Response(
            {
                "date": day,
                "minutes": minutes,
                "slots": SlotSerializer(result, many=True).data,
            }
        )


def _managed_patient(user_patients: list[Patient], patient_id: int | None) -> Patient:
    if patient_id is None:
        own = next((p for p in user_patients if p.manager_id is None), None)
        if own is None:
            raise services.BookingError("أكمل ملفك الشخصي قبل الحجز", "patient_profile_required")
        return own
    chosen = next((p for p in user_patients if p.pk == patient_id), None)
    if chosen is None:
        raise services.BookingError("المريض غير موجود في حسابك", "patient_not_found")
    return chosen


class AppointmentCreate(APIView):
    """A patient books a slot for themselves or a family member."""

    @extend_schema(request=BookSerializer, responses={201: AppointmentSerializer})
    def post(self, request: Request) -> Response:
        user = current_user(request)
        body = BookSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        data = body.validated_data
        patient = _managed_patient(services.patients_managed_by(user), data.get("patient"))
        doctor = services.bookable_doctor(data["doctor"])
        service = services.service_for(doctor, data.get("service"))
        appointment = services.book_slot(
            patient=patient,
            doctor=doctor,
            service=service,
            day=data["date"],
            start=data["slot_start"],
            source=data["source"],
            booked_by=user,
            online=True,
        )
        record(
            AuditLog.Action.CREATE,
            request=request,
            target=appointment,
            facility_id=appointment.facility_id,
            patient_id=patient.pk,
        )
        return Response(AppointmentSerializer(appointment).data, status=status.HTTP_201_CREATED)


def _my_appointments(request: Request) -> QuerySet[Appointment]:
    user = current_user(request)
    return Appointment.objects.filter(
        Q(patient__user=user) | Q(patient__manager=user)
    ).select_related("patient", "doctor__user", "facility__policy", "service")


class MyAppointments(generics.ListAPIView[Appointment]):
    serializer_class = AppointmentSerializer

    @extend_schema(parameters=[OpenApiParameter("when", str, enum=["upcoming", "past"])])
    def get(self, request: Request, *args: object, **kwargs: object) -> Response:
        return super().get(request, *args, **kwargs)

    def get_queryset(self) -> QuerySet[Appointment]:
        if getattr(self, "swagger_fake_view", False):
            return Appointment.objects.none()
        qs = _my_appointments(self.request)
        today = timezone.localdate()
        when = self.request.query_params.get("when", "upcoming")
        if when == "past":
            return qs.filter(Q(date__lt=today) | ~Q(status__in=Appointment.ACTIVE)).order_by(
                "-date", "-slot_start", "-id"
            )
        return qs.filter(date__gte=today, status__in=Appointment.ACTIVE)


class AppointmentDetail(generics.RetrieveAPIView[Appointment]):
    serializer_class = AppointmentSerializer

    def get_queryset(self) -> QuerySet[Appointment]:
        if getattr(self, "swagger_fake_view", False):
            return Appointment.objects.none()
        return _my_appointments(self.request)


class AppointmentCancel(APIView):
    @extend_schema(request=CancelSerializer, responses={200: AppointmentSerializer})
    def post(self, request: Request, pk: int) -> Response:
        user = current_user(request)
        body = CancelSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        appointment = get_object_or_404(_my_appointments(request), pk=pk)
        services.patient_cancel(appointment, user, body.validated_data.get("reason", ""))
        record(
            AuditLog.Action.UPDATE,
            request=request,
            target=appointment,
            facility_id=appointment.facility_id,
            patient_id=appointment.patient_id,
            event="appointment.cancelled",
        )
        return Response(AppointmentSerializer(appointment).data)


class FacilityPolicyView(APIView):
    """Booking rules. Front desk can read them; only the owner changes them."""

    permission_classes = (FacilityRolePermission,)
    facility_roles = {
        "GET": (Role.OWNER, Role.RECEPTIONIST),
        "PUT": (Role.OWNER,),
    }

    @extend_schema(responses={200: PolicySerializer})
    def get(self, request: Request, facility_pk: int) -> Response:
        policy = FacilityPolicy.for_facility(get_facility(self))
        return Response(PolicySerializer(policy).data)

    @extend_schema(request=PolicySerializer, responses={200: PolicySerializer})
    def put(self, request: Request, facility_pk: int) -> Response:
        policy = FacilityPolicy.for_facility(get_facility(self))
        body = PolicySerializer(policy, data=request.data)
        body.is_valid(raise_exception=True)
        saved = body.save()
        record(
            AuditLog.Action.UPDATE,
            request=request,
            target=saved,
            facility_id=saved.facility_id,
            changes=dict(body.validated_data),
        )
        return Response(PolicySerializer(saved).data)
