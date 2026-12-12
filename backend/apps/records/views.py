from typing import Any

from django.core.exceptions import ValidationError as DjangoValidationError
from django.db.models import QuerySet
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import generics, status
from rest_framework.exceptions import PermissionDenied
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
from apps.labs import orders as lab_orders
from apps.labs.models import LabOrder
from apps.labs.serializers import LabOrderSerializer
from apps.patients.models import Patient
from apps.pharmacy import prescriptions as rx_service
from apps.pharmacy.models import Prescription
from apps.pharmacy.serializers import PrescriptionSerializer
from apps.staff.models import Role, StaffMembership

from . import access, access_log, attachments, consents, emergency, icd10, visits
from .models import (
    Attachment,
    Consent,
    ConsentRequest,
    EmergencyAccess,
    Icd10Code,
    MedicalProfile,
    Visit,
    VisitTemplate,
)
from .serializers import (
    AddendumSerializer,
    AddendumWriteSerializer,
    AnswerSerializer,
    AttachmentSerializer,
    AttachmentUploadSerializer,
    ConsentRequestSerializer,
    ConsentSerializer,
    EmergencyAccessSerializer,
    EmergencyOpenSerializer,
    EmergencyReviewSerializer,
    GrantSerializer,
    Icd10Serializer,
    MedicalProfileSerializer,
    OwnerEmergencySerializer,
    RequestAccessSerializer,
    VerifyCodeSerializer,
    VisitSerializer,
    VisitTemplateSerializer,
    VisitWriteSerializer,
)


class Icd10Search(generics.ListAPIView[Icd10Code]):
    """Diagnosis picker: search by code or by Arabic/English name (spelling tolerant)."""

    serializer_class = Icd10Serializer

    @extend_schema(parameters=[OpenApiParameter("q", str)])
    def get(self, request: Request, *args: object, **kwargs: object):  # type: ignore[no-untyped-def]
        return super().get(request, *args, **kwargs)

    def get_queryset(self) -> QuerySet[Icd10Code]:
        return icd10.search(self.request.query_params.get("q", "")[:100])


class AdminIcd10List(generics.ListCreateAPIView[Icd10Code]):
    permission_classes = [IsPlatformAdmin]
    serializer_class = Icd10Serializer

    def get_queryset(self) -> QuerySet[Icd10Code]:
        return icd10.search(self.request.query_params.get("q", "")[:100], include_inactive=True)

    def perform_create(self, serializer: Icd10Serializer) -> None:  # type: ignore[override]
        code = serializer.save()
        record(AuditLog.Action.CREATE, request=self.request, target=code, code=code.code)


class AdminIcd10Detail(generics.RetrieveUpdateAPIView[Icd10Code]):
    permission_classes = [IsPlatformAdmin]
    serializer_class = Icd10Serializer
    queryset = Icd10Code.objects.all()
    http_method_names = ["get", "patch"]

    def perform_update(self, serializer: Icd10Serializer) -> None:  # type: ignore[override]
        code = serializer.save()
        record(AuditLog.Action.UPDATE, request=self.request, target=code, code=code.code)


# --- Consent: patient side --------------------------------------------------------------------


def _consent_error(e: consents.ConsentError) -> Response:
    return Response({"detail": e.message, "code": e.code}, status=status.HTTP_400_BAD_REQUEST)


class MyConsents(APIView):
    """Who may read my record (or a dependent's with ?patient=). POST grants access."""

    @extend_schema(
        parameters=[OpenApiParameter("patient", int)], responses={200: ConsentSerializer(many=True)}
    )
    def get(self, request: Request) -> Response:
        patient = access.patient_for(current_user(request), request.query_params.get("patient"))
        rows = Consent.objects.filter(patient=patient).select_related(
            "patient", "facility", "doctor__user"
        )
        return Response(ConsentSerializer(rows, many=True).data)

    @extend_schema(request=GrantSerializer, responses={201: ConsentSerializer})
    def post(self, request: Request) -> Response:
        user = current_user(request)
        # Whose record first: an account with no such patient gets 404, not a form error.
        raw = request.data if isinstance(request.data, dict) else {}
        patient = access.patient_for(user, raw.get("patient"))
        body = GrantSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        data = body.validated_data
        facility = get_object_or_404(Facility, pk=data["facility"], status=Facility.Status.APPROVED)
        doctor = None
        if data.get("doctor"):
            doctor = get_object_or_404(
                StaffMembership,
                pk=data["doctor"],
                facility=facility,
                role=Role.DOCTOR,
                is_active=True,
            )
        try:
            consent = consents.grant(
                patient,
                facility,
                by=user,
                method=str(data["method"]),
                doctor=doctor,
                duration=str(data["duration"]),
            )
        except consents.ConsentError as e:
            return _consent_error(e)
        return Response(ConsentSerializer(consent).data, status=status.HTTP_201_CREATED)


class MyConsentRevoke(APIView):
    @extend_schema(request=None, responses={200: ConsentSerializer})
    def post(self, request: Request, pk: int) -> Response:
        user = current_user(request)
        consent = get_object_or_404(Consent, pk=pk, patient__in=access.patients_of(user))
        return Response(ConsentSerializer(consents.revoke(consent, by=user)).data)


class MyConsentRequests(APIView):
    """Doctors waiting for an answer (pending, not expired)."""

    @extend_schema(
        parameters=[OpenApiParameter("patient", int)],
        responses={200: ConsentRequestSerializer(many=True)},
    )
    def get(self, request: Request) -> Response:
        user = current_user(request)
        patients = access.patients_of(user)
        if request.query_params.get("patient"):
            patients = patients.filter(
                pk=access.patient_for(user, request.query_params["patient"]).pk
            )
        rows = ConsentRequest.objects.filter(
            patient__in=patients,
            status=ConsentRequest.Status.PENDING,
            expires_at__gt=timezone.now(),
        ).select_related("patient", "facility", "doctor__user")
        return Response(ConsentRequestSerializer(rows, many=True).data)


class MyConsentRequestAnswer(APIView):
    accept = True

    @extend_schema(request=AnswerSerializer, responses={200: ConsentRequestSerializer})
    def post(self, request: Request, pk: int) -> Response:
        user = current_user(request)
        req = get_object_or_404(ConsentRequest, pk=pk, patient__in=access.patients_of(user))
        body = AnswerSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        try:
            req = consents.answer(
                req, by=user, accept=self.accept, method=str(body.validated_data["method"])
            )
        except consents.ConsentError as e:
            return _consent_error(e)
        return Response(ConsentRequestSerializer(req).data)


# --- Consent: doctor side ---------------------------------------------------------------------


class DoctorPatientView(APIView):
    """Base for /facilities/{f}/patients/{pid}/... used by the patient's doctor."""

    permission_classes = (FacilityRolePermission,)
    facility_roles = {"GET": (Role.DOCTOR,), "POST": (Role.DOCTOR,)}

    def doctor_and_patient(self, request: Request, pid: int) -> tuple[StaffMembership, Patient]:
        facility = get_facility(self)
        doctor = access.doctor_membership(current_user(request), facility.pk)
        patient = get_object_or_404(Patient, pk=pid)
        if doctor is None:
            raise Http404
        info = access.doctor_access(doctor, patient)
        if not (info.own_facility or info.full):
            raise Http404
        return doctor, patient


class DoctorRecordAccess(DoctorPatientView):
    """What this doctor may see of the patient now, and any request waiting for an answer."""

    @extend_schema(responses={200: dict})
    def get(self, request: Request, facility_pk: int, pid: int) -> Response:
        doctor, patient = self.doctor_and_patient(request, pid)
        info = access.doctor_access(doctor, patient)
        pending = (
            ConsentRequest.objects.filter(
                patient=patient,
                doctor=doctor,
                status=ConsentRequest.Status.PENDING,
                expires_at__gt=timezone.now(),
            )
            .order_by("-id")
            .first()
        )
        return Response(
            {
                "level": info.level,
                "can_write": access.todays_appointment(doctor, patient) is not None,
                "consent": ConsentSerializer(info.consent).data if info.consent else None,
                "emergency_until": info.emergency.ends_at if info.emergency else None,
                "pending_request": (
                    {
                        "id": pending.pk,
                        "expires_at": pending.expires_at,
                        "sms": bool(pending.sent_to),
                    }
                    if pending
                    else None
                ),
            }
        )


class DoctorConsentRequest(DoctorPatientView):
    @extend_schema(request=RequestAccessSerializer, responses={201: dict})
    def post(self, request: Request, facility_pk: int, pid: int) -> Response:
        doctor, patient = self.doctor_and_patient(request, pid)
        body = RequestAccessSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        try:
            req = consents.request_access(
                doctor,
                patient,
                scope=str(body.validated_data["scope"]),
                duration=str(body.validated_data["duration"]),
            )
        except consents.ConsentError as e:
            return Response(
                {"detail": e.message, "code": e.code}, status=status.HTTP_429_TOO_MANY_REQUESTS
            )
        return Response(
            {"id": req.pk, "expires_at": req.expires_at, "sms": bool(req.sent_to)},
            status=status.HTTP_201_CREATED,
        )


class DoctorConsentVerify(DoctorPatientView):
    @extend_schema(request=VerifyCodeSerializer, responses={201: ConsentSerializer})
    def post(self, request: Request, facility_pk: int, pid: int) -> Response:
        doctor, patient = self.doctor_and_patient(request, pid)
        body = VerifyCodeSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        try:
            consent = consents.verify_code(doctor, patient, str(body.validated_data["code"]))
        except consents.ConsentError as e:
            return _consent_error(e)
        return Response(ConsentSerializer(consent).data, status=status.HTTP_201_CREATED)


# --- Record: doctor side ----------------------------------------------------------------------


def _lab_orders(qs: QuerySet[LabOrder]) -> list[Any]:
    """Lab orders shown with the record (expired ones left out); values only when ready."""
    rows = lab_orders.with_details(qs.exclude(status=LabOrder.Status.EXPIRED))
    return list(LabOrderSerializer(rows, many=True).data)


def _prescriptions(qs: QuerySet[Prescription]) -> list[Any]:
    """Prescriptions shown with the record, newest first."""
    return list(PrescriptionSerializer(rx_service.with_details(qs), many=True).data)


def _visit_error(e: visits.VisitError) -> Response:
    return Response({"detail": e.message, "code": e.code}, status=e.status)


def visits_queryset(qs: QuerySet[Visit]) -> QuerySet[Visit]:
    return qs.select_related("facility", "doctor__user").prefetch_related(
        "diagnoses__code", "addenda__doctor__user"
    )


class DoctorRecord(DoctorPatientView):
    """The record as this doctor may see it. Every read is audited."""

    @extend_schema(responses={200: dict})
    def get(self, request: Request, facility_pk: int, pid: int) -> Response:
        doctor, patient = self.doctor_and_patient(request, pid)
        user = current_user(request)
        info = access.doctor_access(doctor, patient)
        rows = list(visits_queryset(access.visible_visits(doctor, patient)))
        profile = None
        if info.full:
            found = MedicalProfile.objects.filter(patient=patient).first()
            profile = MedicalProfileSerializer(found or MedicalProfile(patient=patient)).data
        visits.log_read(
            user,
            patient,
            facility_id=doctor.facility_id,
            what="record",
            level=info.level,
            visits=[v.pk for v in rows],
            request=request,
        )
        return Response(
            {
                "patient": {
                    "id": patient.pk,
                    "full_name": patient.full_name,
                    "date_of_birth": patient.date_of_birth,
                    "sex": patient.sex,
                },
                "level": info.level,
                "can_write": access.todays_appointment(doctor, patient) is not None,
                "profile": profile,
                "visits": VisitSerializer(rows, many=True, context={"user": user}).data,
                "lab_orders": _lab_orders(lab_orders.visible_to_doctor(doctor, patient)),
                "prescriptions": _prescriptions(rx_service.visible_to_doctor(doctor, patient)),
            }
        )


class DoctorProfile(DoctorPatientView):
    """Allergies, chronic conditions, medicines. Needs the patient's consent (not emergency)."""

    facility_roles = {"PUT": (Role.DOCTOR,)}

    @extend_schema(request=MedicalProfileSerializer, responses={200: MedicalProfileSerializer})
    def put(self, request: Request, facility_pk: int, pid: int) -> Response:
        doctor, patient = self.doctor_and_patient(request, pid)
        if access.doctor_access(doctor, patient).consent is None:
            return Response(
                {"detail": "اطلب موافقة المريض أولًا", "code": "consent_required"},
                status=status.HTTP_403_FORBIDDEN,
            )
        body = MedicalProfileSerializer(data=request.data, partial=True)
        body.is_valid(raise_exception=True)
        profile = visits.update_profile(
            patient,
            {k: str(v) for k, v in body.validated_data.items()},
            by=current_user(request),
            facility_id=doctor.facility_id,
        )
        return Response(MedicalProfileSerializer(profile).data)


class DoctorVisits(DoctorPatientView):
    """Record today's visit. Needs an appointment with this doctor today."""

    facility_roles = {"POST": (Role.DOCTOR,)}

    @extend_schema(request=VisitWriteSerializer, responses={201: VisitSerializer})
    def post(self, request: Request, facility_pk: int, pid: int) -> Response:
        doctor, patient = self.doctor_and_patient(request, pid)
        appointment = access.todays_appointment(doctor, patient)
        if appointment is None:
            return Response(
                {"detail": "لا يوجد موعد اليوم لهذا المريض معك", "code": "no_appointment"},
                status=status.HTTP_403_FORBIDDEN,
            )
        body = VisitWriteSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        try:
            visit = visits.create_visit(
                doctor,
                patient,
                appointment,
                texts=body.texts(),
                follow_up_date=body.validated_data.get("follow_up_date"),
                diagnoses=body.diagnosis_inputs() or [],
                finish_appointment=bool(body.validated_data["finish_appointment"]),
            )
        except visits.VisitError as e:
            return _visit_error(e)
        visit = visits_queryset(Visit.objects.filter(pk=visit.pk)).get()
        data = VisitSerializer(visit, context={"user": current_user(request)}).data
        return Response(data, status=status.HTTP_201_CREATED)


class _OwnVisitView(DoctorPatientView):
    def visit(self, request: Request, pid: int, vid: int) -> tuple[StaffMembership, Visit]:
        doctor, patient = self.doctor_and_patient(request, pid)
        # Only visits this doctor wrote are reachable here; others are not their business.
        visit = get_object_or_404(
            Visit, pk=vid, patient=patient, doctor__user=current_user(request)
        )
        return doctor, visit


class DoctorVisitDetail(_OwnVisitView):
    """Edit within 24 hours (author only)."""

    facility_roles = {"PATCH": (Role.DOCTOR,)}

    @extend_schema(request=VisitWriteSerializer, responses={200: VisitSerializer})
    def patch(self, request: Request, facility_pk: int, pid: int, vid: int) -> Response:
        doctor, visit = self.visit(request, pid, vid)
        body = VisitWriteSerializer(data=request.data, partial=True)
        body.is_valid(raise_exception=True)
        try:
            visit = visits.edit_visit(
                visit,
                doctor,
                texts=body.texts(),
                follow_up_date=body.validated_data.get("follow_up_date", visits.UNSET),
                diagnoses=body.diagnosis_inputs(),
            )
        except visits.VisitError as e:
            return _visit_error(e)
        visit = visits_queryset(Visit.objects.filter(pk=visit.pk)).get()
        return Response(VisitSerializer(visit, context={"user": current_user(request)}).data)


class DoctorAddenda(_OwnVisitView):
    facility_roles = {"POST": (Role.DOCTOR,)}

    @extend_schema(request=AddendumWriteSerializer, responses={201: AddendumSerializer})
    def post(self, request: Request, facility_pk: int, pid: int, vid: int) -> Response:
        doctor, visit = self.visit(request, pid, vid)
        body = AddendumWriteSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        try:
            addendum = visits.add_addendum(visit, doctor, str(body.validated_data["text"]))
        except visits.VisitError as e:
            return _visit_error(e)
        return Response(AddendumSerializer(addendum).data, status=status.HTTP_201_CREATED)


# --- Visit templates (a doctor's own) -----------------------------------------------------------


def _require_doctor(request: Request) -> None:
    if not StaffMembership.objects.filter(
        user=current_user(request),
        role=Role.DOCTOR,
        is_active=True,
        facility__status=Facility.Status.APPROVED,
    ).exists():
        raise PermissionDenied("القوالب للأطباء فقط")


class MyVisitTemplates(generics.ListCreateAPIView[VisitTemplate]):
    serializer_class = VisitTemplateSerializer
    pagination_class = None

    def initial(self, request: Request, *args: object, **kwargs: object) -> None:
        super().initial(request, *args, **kwargs)
        _require_doctor(request)

    def get_queryset(self) -> QuerySet[VisitTemplate]:
        if getattr(self, "swagger_fake_view", False):
            return VisitTemplate.objects.none()
        return VisitTemplate.objects.filter(owner=current_user(self.request))

    def get_serializer_context(self) -> dict[str, object]:
        return {**super().get_serializer_context(), "user": current_user(self.request)}

    def perform_create(self, serializer: VisitTemplateSerializer) -> None:  # type: ignore[override]
        serializer.save(owner=current_user(self.request))


class MyVisitTemplateDetail(generics.RetrieveUpdateDestroyAPIView[VisitTemplate]):
    serializer_class = VisitTemplateSerializer
    http_method_names = ("get", "patch", "delete", "options")

    def initial(self, request: Request, *args: object, **kwargs: object) -> None:
        super().initial(request, *args, **kwargs)
        _require_doctor(request)

    def get_queryset(self) -> QuerySet[VisitTemplate]:
        if getattr(self, "swagger_fake_view", False):
            return VisitTemplate.objects.none()
        return VisitTemplate.objects.filter(owner=current_user(self.request))

    def get_serializer_context(self) -> dict[str, object]:
        return {**super().get_serializer_context(), "user": current_user(self.request)}


# --- Attachments: doctor side -------------------------------------------------------------------


class DoctorAttachments(DoctorPatientView):
    """List the files this doctor may see; upload one during today's appointment."""

    parser_classes = (MultiPartParser, FormParser)

    @extend_schema(responses={200: AttachmentSerializer(many=True)})
    def get(self, request: Request, facility_pk: int, pid: int) -> Response:
        doctor, patient = self.doctor_and_patient(request, pid)
        rows = attachments.visible_to_doctor(doctor, patient).select_related(
            "uploaded_by", "facility"
        )
        return Response(AttachmentSerializer(rows, many=True).data)

    @extend_schema(request=AttachmentUploadSerializer, responses={201: AttachmentSerializer})
    def post(self, request: Request, facility_pk: int, pid: int) -> Response:
        doctor, patient = self.doctor_and_patient(request, pid)
        if access.todays_appointment(doctor, patient) is None:
            return Response(
                {"detail": "لا يوجد موعد اليوم لهذا المريض معك", "code": "no_appointment"},
                status=status.HTTP_403_FORBIDDEN,
            )
        body = AttachmentUploadSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        visit = None
        if body.validated_data.get("visit"):
            visit = get_object_or_404(
                Visit, pk=body.validated_data["visit"], patient=patient, doctor__user=doctor.user
            )
        try:
            attachment = attachments.upload(
                patient,
                body.validated_data["file"],
                title=str(body.validated_data["title"]),
                by=current_user(request),
                facility_id=doctor.facility_id,
                visit=visit,
            )
        except DjangoValidationError as e:
            return Response({"file": e.messages}, status=status.HTTP_400_BAD_REQUEST)
        return Response(AttachmentSerializer(attachment).data, status=status.HTTP_201_CREATED)


class DoctorAttachmentDownload(DoctorPatientView):
    @extend_schema(responses={(200, "application/octet-stream"): bytes})
    def get(self, request: Request, facility_pk: int, pid: int, aid: int) -> HttpResponse:
        doctor, patient = self.doctor_and_patient(request, pid)
        attachment = get_object_or_404(attachments.visible_to_doctor(doctor, patient), pk=aid)
        return attachments.download(
            attachment, by=current_user(request), facility_id=doctor.facility_id, request=request
        )


# --- Emergency access -------------------------------------------------------------------------


class DoctorEmergencyAccess(DoctorPatientView):
    """Break glass: 24 hours of read-only access with a written reason. Always reviewed."""

    facility_roles = {"POST": (Role.DOCTOR,)}

    @extend_schema(request=EmergencyOpenSerializer, responses={201: EmergencyAccessSerializer})
    def post(self, request: Request, facility_pk: int, pid: int) -> Response:
        doctor, patient = self.doctor_and_patient(request, pid)
        body = EmergencyOpenSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        try:
            opened, created = emergency.open_access(
                doctor, patient, str(body.validated_data["reason"])
            )
        except emergency.EmergencyError as e:
            return Response({"detail": e.message, "code": e.code}, status=400)
        return Response(
            EmergencyAccessSerializer(opened).data,
            status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
        )


class FacilityEmergencyOutcomes(generics.ListAPIView[EmergencyAccess]):
    """For the owner: their doctors' emergency uses judged not justified."""

    permission_classes = (FacilityRolePermission,)
    facility_roles = {"GET": (Role.OWNER,)}
    serializer_class = OwnerEmergencySerializer

    def get_queryset(self) -> QuerySet[EmergencyAccess]:
        if getattr(self, "swagger_fake_view", False):
            return EmergencyAccess.objects.none()
        return EmergencyAccess.objects.filter(
            facility=get_facility(self), review=EmergencyAccess.Review.NOT_JUSTIFIED
        ).select_related("doctor__user")


class AdminEmergencyList(generics.ListAPIView[EmergencyAccess]):
    """Every emergency use, newest first; ?review=pending for the work queue."""

    permission_classes = (IsPlatformAdmin,)
    serializer_class = EmergencyAccessSerializer
    filterset_fields = ("review",)

    def get_queryset(self) -> QuerySet[EmergencyAccess]:
        return EmergencyAccess.objects.select_related("facility", "doctor__user", "reviewed_by")

    def list(self, request: Request, *args: object, **kwargs: object) -> Response:
        response = super().list(request, *args, **kwargs)
        record(AuditLog.Action.READ, request=request, event="emergency.listed")
        return response


class AdminEmergencyReview(APIView):
    permission_classes = (IsPlatformAdmin,)

    @extend_schema(request=EmergencyReviewSerializer, responses={200: EmergencyAccessSerializer})
    def post(self, request: Request, pk: int) -> Response:
        item = get_object_or_404(EmergencyAccess, pk=pk)
        body = EmergencyReviewSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        try:
            item = emergency.review(
                item,
                by=current_user(request),
                outcome=str(body.validated_data["outcome"]),
                note=str(body.validated_data["note"]),
            )
        except emergency.EmergencyError as e:
            return Response({"detail": e.message, "code": e.code}, status=400)
        return Response(EmergencyAccessSerializer(item).data)


# --- Record: patient side (self and dependents with ?patient=) ---------------------------------

PATIENT_PARAM = OpenApiParameter("patient", int, description="A dependent's id; empty for self")


def _my_patient(request: Request) -> Patient:
    return access.patient_for(current_user(request), request.query_params.get("patient"))


class MyRecord(APIView):
    """The whole record: profile, every visit (all facilities), counts."""

    @extend_schema(parameters=[PATIENT_PARAM], responses={200: dict})
    def get(self, request: Request) -> Response:
        user = current_user(request)
        patient = _my_patient(request)
        rows = list(visits_queryset(Visit.objects.filter(patient=patient)))
        profile = MedicalProfile.objects.filter(patient=patient).first()
        visits.log_read(
            user,
            patient,
            facility_id=None,
            what="record",
            level="owner",
            visits=[v.pk for v in rows],
            request=request,
        )
        return Response(
            {
                "patient": {"id": patient.pk, "full_name": patient.full_name},
                "profile": MedicalProfileSerializer(profile or MedicalProfile()).data,
                "visits": VisitSerializer(rows, many=True, context={"user": user}).data,
                "lab_orders": _lab_orders(LabOrder.objects.filter(patient=patient)),
                "prescriptions": _prescriptions(Prescription.objects.filter(patient=patient)),
            }
        )


class MyAttachments(APIView):
    parser_classes = (MultiPartParser, FormParser)

    @extend_schema(parameters=[PATIENT_PARAM], responses={200: AttachmentSerializer(many=True)})
    def get(self, request: Request) -> Response:
        patient = _my_patient(request)
        rows = Attachment.objects.filter(patient=patient).select_related("uploaded_by", "facility")
        return Response(AttachmentSerializer(rows, many=True).data)

    @extend_schema(
        parameters=[PATIENT_PARAM],
        request=AttachmentUploadSerializer,
        responses={201: AttachmentSerializer},
    )
    def post(self, request: Request) -> Response:
        """The patient adds an old report; it is marked 'رفعه المريض'."""
        patient = _my_patient(request)
        body = AttachmentUploadSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        try:
            attachment = attachments.upload(
                patient,
                body.validated_data["file"],
                title=str(body.validated_data["title"]),
                by=current_user(request),
                by_patient=True,
            )
        except DjangoValidationError as e:
            return Response({"file": e.messages}, status=status.HTTP_400_BAD_REQUEST)
        return Response(AttachmentSerializer(attachment).data, status=status.HTTP_201_CREATED)


class MyAttachmentDownload(APIView):
    @extend_schema(responses={(200, "application/octet-stream"): bytes})
    def get(self, request: Request, pk: int) -> HttpResponse:
        user = current_user(request)
        attachment = get_object_or_404(Attachment, pk=pk, patient__in=access.patients_of(user))
        return attachments.download(attachment, by=user, facility_id=None, request=request)


class MyAccessLog(generics.GenericAPIView[AuditLog]):
    """Who opened, wrote or asked for this record, newest first."""

    @extend_schema(parameters=[PATIENT_PARAM], responses={200: dict})
    def get(self, request: Request) -> Response:
        patient = _my_patient(request)
        page = self.paginate_queryset(access_log.entries(patient, current_user(request)))
        return self.get_paginated_response(access_log.serialize(list(page or [])))
