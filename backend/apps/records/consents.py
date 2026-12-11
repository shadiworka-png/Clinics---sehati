"""Granting, revoking and requesting consent (SPEC §10).

At the clinic a doctor asks; the patient (or the family account) gets an SMS code and a push.
The patient tells the doctor the code, or accepts in the app. Either way a Consent is created.
"""

import hmac
import secrets
from datetime import datetime, timedelta

from django.db import transaction
from django.utils import timezone

from apps.accounts.models import User
from apps.accounts.otp import _hit, hash_code
from apps.accounts.tasks import send_sms
from apps.audit.models import AuditLog
from apps.audit.service import record
from apps.facilities.models import Facility
from apps.notifications.service import push_to_account
from apps.patients.models import Patient
from apps.staff.models import Role, StaffMembership

from .access import account_for
from .models import Consent, ConsentRequest

REQUEST_TTL = timedelta(minutes=10)
MAX_ATTEMPTS = 5
REQUESTS_PER_PATIENT = 3  # per 10 minutes, so a doctor cannot flood a patient with SMS
VISIT_ONLY = timedelta(hours=24)


class ConsentError(Exception):
    def __init__(self, message: str, code: str) -> None:
        super().__init__(message)
        self.message = message
        self.code = code


def _ends_at(duration: str) -> datetime | None:
    if duration == ConsentRequest.Duration.VISIT:
        return timezone.now() + VISIT_ONLY
    return None


def grant(
    patient: Patient,
    facility: Facility,
    *,
    by: User | None,
    method: str,
    doctor: StaffMembership | None = None,
    duration: str = ConsentRequest.Duration.UNTIL_REVOKED,
    actor: User | None = None,
) -> Consent:
    """`by` is who agreed (None for an SMS code); `actor` is who did it, for the audit log."""
    if not facility.is_approved:
        raise ConsentError("المنشأة غير معتمدة", "facility_not_approved")
    if doctor is not None and (
        doctor.facility_id != facility.pk or doctor.role != Role.DOCTOR or not doctor.is_active
    ):
        raise ConsentError("الطبيب لا يعمل في هذه المنشأة", "doctor_not_in_facility")
    consent = Consent.objects.create(
        patient=patient,
        facility=facility,
        doctor=doctor,
        method=method,
        granted_by=by,
        starts_at=timezone.now(),
        ends_at=_ends_at(duration),
    )
    record(
        AuditLog.Action.CREATE,
        actor=actor or by,
        target=consent,
        patient_id=patient.pk,
        facility_id=facility.pk,
        event="consent.granted",
        method=method,
        scope="doctor" if doctor else "facility",
        duration=duration,
    )
    return consent


def revoke(consent: Consent, *, by: User) -> Consent:
    if consent.revoked_at is None:
        consent.revoked_at = timezone.now()
        consent.revoked_by = by
        consent.save(update_fields=["revoked_at", "revoked_by"])
        record(
            AuditLog.Action.UPDATE,
            actor=by,
            target=consent,
            patient_id=consent.patient_id,
            facility_id=consent.facility_id,
            event="consent.revoked",
        )
    return consent


def _sms_text(req: ConsentRequest, patient: Patient, code: str) -> str:
    whose = "سجلك الطبي" if patient.user_id else f"السجل الطبي لـ {patient.full_name}"
    return (
        f"يطلب {req.doctor.user.full_name} من {req.facility.name} الاطلاع على {whose} في صحتي.\n"
        f"إن وافقت أعطه الرمز: {code}\nصالح 10 دقائق. لا تعطه لغير طبيبك."
    )


def request_access(
    doctor: StaffMembership, patient: Patient, *, scope: str, duration: str
) -> ConsentRequest:
    """Create a request, text a code to the patient's phone and push it to their app."""
    if _hit(f"consent:req:{patient.pk}", 600) > REQUESTS_PER_PATIENT:
        raise ConsentError("طلبات كثيرة، حاول بعد 10 دقائق", "too_many_requests")
    account = account_for(patient)
    phone = account.phone if account else patient.phone
    code = f"{secrets.randbelow(1_000_000):06d}"
    now = timezone.now()
    with transaction.atomic():
        ConsentRequest.objects.filter(
            patient=patient, doctor=doctor, status=ConsentRequest.Status.PENDING
        ).update(status=ConsentRequest.Status.EXPIRED, answered_at=now)
        req = ConsentRequest.objects.create(
            patient=patient,
            facility_id=doctor.facility_id,
            doctor=doctor,
            scope=scope,
            duration=duration,
            code_hash=hash_code(code) if phone else "",
            sent_to=phone or "",
            expires_at=now + REQUEST_TTL,
        )
        record(
            AuditLog.Action.CREATE,
            actor=doctor.user,
            target=req,
            patient_id=patient.pk,
            facility_id=doctor.facility_id,
            event="consent.requested",
            scope=scope,
            duration=duration,
        )
    if phone:
        message = _sms_text(req, patient, code)
        transaction.on_commit(lambda: send_sms.delay(phone, message))
    if account is not None:
        title = "طلب الاطلاع على السجل الطبي"
        body = f"{doctor.user.full_name} من {req.facility.name}"
        transaction.on_commit(
            lambda: push_to_account(
                account, title, body, {"kind": "consent_request", "request": str(req.pk)}
            )
        )
    return req


def _pending(req: ConsentRequest) -> None:
    if req.status != ConsentRequest.Status.PENDING:
        raise ConsentError("هذا الطلب لم يعد قائمًا", "request_closed")
    if req.expires_at <= timezone.now():
        req.status = ConsentRequest.Status.EXPIRED
        req.save(update_fields=["status"])
        raise ConsentError("انتهت صلاحية الرمز، اطلب رمزًا جديدًا", "request_expired")


def _accept(req: ConsentRequest, *, by: User | None, method: str) -> Consent:
    consent = grant(
        req.patient,
        req.facility,
        by=by,
        actor=by or req.doctor.user,
        method=method,
        doctor=req.doctor if req.scope == ConsentRequest.Scope.DOCTOR else None,
        duration=req.duration,
    )
    req.status = ConsentRequest.Status.ACCEPTED
    req.answered_at = timezone.now()
    req.consent = consent
    req.save(update_fields=["status", "answered_at", "consent"])
    return consent


def verify_code(doctor: StaffMembership, patient: Patient, code: str) -> Consent:
    """The doctor types the code the patient read out. Wrong attempts are kept, not rolled back."""
    with transaction.atomic():
        req = (
            ConsentRequest.objects.select_for_update()
            .filter(patient=patient, doctor=doctor)
            .order_by("-created_at", "-id")
            .first()
        )
        if req is None:
            raise ConsentError("لا يوجد طلب، أرسل طلبًا أولًا", "no_request")
        _pending(req)
        ok = bool(req.code_hash) and hmac.compare_digest(req.code_hash, hash_code(code.strip()))
        if ok:
            return _accept(req, by=None, method=Consent.Method.SMS)
        req.attempts += 1
        if req.attempts >= MAX_ATTEMPTS:
            req.status = ConsentRequest.Status.EXPIRED
            req.answered_at = timezone.now()
        req.save(update_fields=["attempts", "status", "answered_at"])
    raise ConsentError("الرمز غير صحيح", "invalid_code")


def answer(req: ConsentRequest, *, by: User, accept: bool, method: str) -> ConsentRequest:
    """The patient answers in the app or on the web."""
    with transaction.atomic():
        req = ConsentRequest.objects.select_for_update().get(pk=req.pk)
        _pending(req)
        if accept:
            _accept(req, by=by, method=method)
        else:
            req.status = ConsentRequest.Status.DECLINED
            req.answered_at = timezone.now()
            req.save(update_fields=["status", "answered_at"])
            record(
                AuditLog.Action.UPDATE,
                actor=by,
                target=req,
                patient_id=req.patient_id,
                facility_id=req.facility_id,
                event="consent.declined",
            )
    req.refresh_from_db()
    return req
