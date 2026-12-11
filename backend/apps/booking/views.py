import hashlib
import json
from datetime import date
from typing import Any

from django.conf import settings
from django.db import transaction
from django.db.models import Q, QuerySet
from django.shortcuts import get_object_or_404
from django.utils import timezone
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import generics, serializers, status
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.access.permissions import (
    FacilityRolePermission,
    current_user,
    get_facility,
    token_has_mfa,
)
from apps.audit.models import AuditLog
from apps.audit.service import record
from apps.patients.models import Patient
from apps.staff.models import Role, StaffMembership

from . import live, queue, services, slots, sync
from .models import Appointment, DoctorQueue, FacilityPolicy
from .serializers import (
    AppointmentSerializer,
    BookSerializer,
    CancelSerializer,
    DeskBookSerializer,
    DoctorQueueSerializer,
    NextSerializer,
    PolicySerializer,
    PositionSerializer,
    QueueBoardSerializer,
    QueueEntrySerializer,
    SlotQuerySerializer,
    SlotSerializer,
    SyncSerializer,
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
        if data["kind"] == Appointment.Kind.QUEUE:
            appointment = queue.join(
                patient=patient,
                doctor=doctor,
                service_id=data.get("service"),
                source=data["source"],
                by=user,
                online=True,
            )
        else:
            appointment = services.book_slot(
                patient=patient,
                doctor=doctor,
                service=services.service_for(doctor, data.get("service")),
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


def _with_etag(request: Request, payload: dict[str, Any]) -> Response:
    """Small polling answers: an unchanged payload costs a 304 with no body."""
    digest = hashlib.sha256(json.dumps(payload, sort_keys=True, default=str).encode()).hexdigest()
    etag = f'"{digest[:16]}"'
    if request.headers.get("If-None-Match") == etag:
        response = Response(status=status.HTTP_304_NOT_MODIFIED)
    else:
        response = Response(payload)
    response["ETag"] = etag
    response["Cache-Control"] = "no-cache"
    return response


class AppointmentLive(APIView):
    """Where the patient stands in the line and the expected wait (polling fallback)."""

    @extend_schema(responses={200: PositionSerializer})
    def get(self, request: Request, pk: int) -> Response:
        appointment = get_object_or_404(_my_appointments(request), pk=pk)
        return _with_etag(request, PositionSerializer(queue.position(appointment)).data)


class PublicQueueStatus(APIView):
    """Public, anonymous queue board: numbers only, no patient data. Supports ETag."""

    permission_classes = (AllowAny,)
    authentication_classes = ()

    @extend_schema(responses={200: QueueBoardSerializer})
    def get(self, request: Request, pk: int) -> Response:
        q = get_object_or_404(
            DoctorQueue.objects.select_related("current"),
            pk=pk,
            facility__status="approved",
        )
        payload = {
            "id": q.pk,
            "date": q.date.isoformat(),
            "status": q.status,
            "serving_number": q.current.queue_number if q.current else None,
            "last_number": q.last_number,
            "waiting": queue.in_line(q).count(),
            "version": q.version,
        }
        return _with_etag(request, payload)


class WebSocketTicket(APIView):
    """A single-use ticket (valid for a minute) to open a live-updates WebSocket."""

    @extend_schema(request=None, responses={201: dict})
    def post(self, request: Request) -> Response:
        user = current_user(request)
        ticket = live.issue_ticket(user, mfa=token_has_mfa(request))
        return Response(
            {"ticket": ticket, "expires_in": settings.WS_TICKET_SECONDS},
            status=status.HTTP_201_CREATED,
        )


# --- Front desk ------------------------------------------------------------------------------

FRONT_DESK = (Role.OWNER, Role.RECEPTIONIST)


def _day(request: Request) -> date:
    raw = request.query_params.get("date")
    if not raw:
        return timezone.localdate()
    field = serializers.DateField()
    return field.to_internal_value(raw)


def _queue_payload(doctor: StaffMembership, day: date) -> dict[str, Any]:
    q = queue.get_queue(doctor, day)
    entries = (
        Appointment.objects.filter(doctor=doctor, date=day)
        .select_related("patient")
        .order_by("queue_key", "slot_start", "id")
    )
    return {
        "queue": DoctorQueueSerializer(q).data,
        "entries": QueueEntrySerializer(entries, many=True).data,
    }


class FacilityQueues(APIView):
    """Every doctor's line for a day (today by default)."""

    permission_classes = (FacilityRolePermission,)
    facility_roles = {"GET": FRONT_DESK}

    @extend_schema(parameters=[OpenApiParameter("date", str)], responses={200: dict})
    def get(self, request: Request, facility_pk: int) -> Response:
        facility = get_facility(self)
        day = _day(request)
        doctors = StaffMembership.objects.filter(
            facility=facility, role=Role.DOCTOR, is_active=True
        ).select_related("user")
        payload = [_queue_payload(d, day) for d in doctors]
        record(
            AuditLog.Action.READ,
            request=request,
            facility_id=facility.pk,
            resource="queues",
            date=day.isoformat(),
            appointments=sum(len(p["entries"]) for p in payload),
        )
        return Response({"date": day, "queues": payload})


class DoctorOwnQueue(APIView):
    """A doctor sees their own line (read-only in Phase 2); the front desk sees any doctor's."""

    permission_classes = (FacilityRolePermission,)
    facility_roles = {"GET": (*FRONT_DESK, Role.DOCTOR)}

    @extend_schema(parameters=[OpenApiParameter("date", str)], responses={200: dict})
    def get(self, request: Request, facility_pk: int, pk: int) -> Response:
        facility = get_facility(self)
        doctor = get_object_or_404(
            StaffMembership, pk=pk, facility=facility, role=Role.DOCTOR, is_active=True
        )
        roles = self.request_roles  # type: ignore[attr-defined]
        if not roles & set(FRONT_DESK) and doctor.user_id != request.user.pk:
            return Response(status=status.HTTP_403_FORBIDDEN)
        day = _day(request)
        payload = _queue_payload(doctor, day)
        record(
            AuditLog.Action.READ,
            request=request,
            target=doctor,
            facility_id=facility.pk,
            resource="queue",
            date=day.isoformat(),
        )
        return Response(payload)


class FacilityAppointments(APIView):
    """Front desk books on behalf of walk-in, phone and WhatsApp patients."""

    permission_classes = (FacilityRolePermission,)
    facility_roles = {"POST": FRONT_DESK}

    @extend_schema(request=DeskBookSerializer, responses={201: AppointmentSerializer})
    def post(self, request: Request, facility_pk: int) -> Response:
        facility = get_facility(self)
        user = current_user(request)
        body = DeskBookSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        data = body.validated_data
        doctor = services.bookable_doctor(data["doctor"])
        if doctor.facility_id != facility.pk:
            raise services.BookingError("الطبيب لا يعمل في هذه المنشأة", "doctor_unavailable")
        with transaction.atomic():
            patient = services.resolve_desk_patient(facility, data)
            if data["kind"] == Appointment.Kind.QUEUE:
                appointment = queue.join(
                    patient=patient,
                    doctor=doctor,
                    service_id=data.get("service"),
                    source=data["source"],
                    by=user,
                    online=False,
                )
            else:
                appointment = services.book_slot(
                    patient=patient,
                    doctor=doctor,
                    service=services.service_for(doctor, data.get("service")),
                    day=data["date"],
                    start=data["slot_start"],
                    source=data["source"],
                    booked_by=user,
                    online=False,
                )
            record(
                AuditLog.Action.CREATE,
                request=request,
                target=appointment,
                facility_id=facility.pk,
                patient_id=patient.pk,
                source=data["source"],
            )
            walk_in_at_desk = (
                data["kind"] == Appointment.Kind.QUEUE and data["source"] == Appointment.Source.DESK
            )
            if not walk_in_at_desk:
                queue.notify_after_commit(appointment, "booked")
        return Response(AppointmentSerializer(appointment).data, status=status.HTTP_201_CREATED)


class FacilityAppointmentAction(APIView):
    """check-in, call, start, done, no-show and cancel on one appointment."""

    permission_classes = (FacilityRolePermission,)
    facility_roles = {"POST": FRONT_DESK}
    action: str = ""

    ACTIONS = {
        "check_in": queue.check_in,
        "call": queue.call,
        "start": queue.start,
        "done": queue.done,
        "no_show": queue.no_show,
    }

    @extend_schema(request=CancelSerializer, responses={200: AppointmentSerializer})
    def post(self, request: Request, facility_pk: int, pk: int) -> Response:
        facility = get_facility(self)
        user = current_user(request)
        appointment = get_object_or_404(Appointment, pk=pk, facility=facility)
        if self.action == "cancel":
            body = CancelSerializer(data=request.data)
            body.is_valid(raise_exception=True)
            updated = queue.desk_cancel(appointment, user, body.validated_data.get("reason", ""))
        else:
            updated = self.ACTIONS[self.action](appointment, user)
        record(
            AuditLog.Action.UPDATE,
            request=request,
            target=updated,
            facility_id=facility.pk,
            patient_id=updated.patient_id,
            event=f"appointment.{self.action}",
        )
        return Response(AppointmentSerializer(updated).data)


class QueueNext(APIView):
    """The big "التالي" button."""

    permission_classes = (FacilityRolePermission,)
    facility_roles = {"POST": FRONT_DESK}

    @extend_schema(request=NextSerializer, responses={200: dict})
    def post(self, request: Request, facility_pk: int, pk: int) -> Response:
        facility = get_facility(self)
        q = get_object_or_404(DoctorQueue, pk=pk, facility=facility)
        body = NextSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        called = queue.next_patient(
            q,
            current_user(request),
            expected_current=body.validated_data.get("expected_current", queue.UNSET),
        )
        record(
            AuditLog.Action.UPDATE,
            request=request,
            target=q,
            facility_id=facility.pk,
            event="queue.next",
            called=called.pk if called else None,
        )
        return Response(_queue_payload(q.doctor, q.date))


class QueueSetStatus(APIView):
    permission_classes = (FacilityRolePermission,)
    facility_roles = {"POST": FRONT_DESK}
    status_value: str = ""

    @extend_schema(request=None, responses={200: DoctorQueueSerializer})
    def post(self, request: Request, facility_pk: int, pk: int) -> Response:
        facility = get_facility(self)
        q = get_object_or_404(DoctorQueue, pk=pk, facility=facility)
        updated = queue.set_status(q, self.status_value, current_user(request))
        record(
            AuditLog.Action.UPDATE,
            request=request,
            target=updated,
            facility_id=facility.pk,
            event=f"queue.{self.status_value}",
        )
        return Response(DoctorQueueSerializer(updated).data)


class FacilitySync(APIView):
    """The offline desk sends what it did while disconnected; see apps/booking/sync.py."""

    permission_classes = (FacilityRolePermission,)
    facility_roles = {"POST": FRONT_DESK}

    @extend_schema(request=SyncSerializer, responses={200: dict})
    def post(self, request: Request, facility_pk: int) -> Response:
        facility = get_facility(self)
        body = SyncSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        data = body.validated_data
        results = sync.apply_batch(facility, current_user(request), data["device_id"], data["ops"])
        record(
            AuditLog.Action.UPDATE,
            request=request,
            facility_id=facility.pk,
            event="queue.sync",
            device_id=data["device_id"],
            ops=len(results),
            rejected=sum(1 for r in results if r["status"] == "rejected"),
        )
        return Response({"results": results, "server_time": timezone.now()})


class FacilityDashboard(APIView):
    """Owner's day at a glance: bookings, queue, no-shows and waiting times (no patient data)."""

    permission_classes = (FacilityRolePermission,)
    facility_roles = {"GET": (Role.OWNER,)}

    @extend_schema(parameters=[OpenApiParameter("date", str)], responses={200: dict})
    def get(self, request: Request, facility_pk: int) -> Response:
        facility = get_facility(self)
        day = _day(request)
        appointments = list(
            Appointment.objects.filter(facility=facility, date=day).select_related("doctor__user")
        )
        by_status: dict[str, int] = dict.fromkeys(Appointment.Status.values, 0)
        by_source: dict[str, int] = dict.fromkeys(Appointment.Source.values, 0)
        waits: list[float] = []
        consults: list[float] = []
        per_doctor: dict[int, dict[str, Any]] = {}
        for a in appointments:
            by_status[a.status] += 1
            by_source[a.source] += 1
            if a.checked_in_at and a.called_at and a.called_at >= a.checked_in_at:
                waits.append((a.called_at - a.checked_in_at).total_seconds() / 60)
            if a.started_at and a.finished_at:
                consults.append((a.finished_at - a.started_at).total_seconds() / 60)
            row = per_doctor.setdefault(
                a.doctor_id,
                {"doctor": a.doctor_id, "name": a.doctor.user.full_name, "total": 0, "done": 0},
            )
            row["total"] += 1
            row["done"] += a.status == Appointment.Status.DONE
        waiting_now = sum(
            1 for a in appointments if a.status in queue.WAITING and a.queue_key is not None
        )

        def avg(values: list[float]) -> int | None:
            return round(sum(values) / len(values)) if values else None

        return Response(
            {
                "date": day,
                "total": len(appointments),
                "by_status": by_status,
                "by_source": by_source,
                "waiting_now": waiting_now,
                "avg_wait_minutes": avg(waits),
                "avg_consult_minutes": avg(consults),
                "doctors": sorted(per_doctor.values(), key=lambda r: r["name"]),
            }
        )
