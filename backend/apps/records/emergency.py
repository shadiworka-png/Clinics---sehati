"""Emergency access ('كسر الزجاج', SPEC §10).

A doctor at a facility caring for the patient states a reason and gets read-only access to the
whole record for 24 hours. The patient (or family account) is told by SMS at once. Every use is
reviewed by a platform admin; the facility owner sees uses judged not justified.
"""

from datetime import timedelta

from django.db import transaction
from django.utils import timezone

from apps.accounts.models import User
from apps.accounts.tasks import send_sms
from apps.audit.models import AuditLog
from apps.audit.service import record
from apps.notifications.service import push_to_account
from apps.patients.models import Patient
from apps.staff.models import StaffMembership

from .access import account_for, active_emergency
from .models import EmergencyAccess

DURATION = timedelta(hours=24)
MIN_REASON = 10


class EmergencyError(Exception):
    def __init__(self, message: str, code: str) -> None:
        super().__init__(message)
        self.message = message
        self.code = code


def _sms_text(access: EmergencyAccess, patient: Patient) -> str:
    whose = "سجلك الطبي" if patient.user_id else f"السجل الطبي لـ {patient.full_name}"
    return (
        f"صحتي: فتح {access.doctor.user.full_name} من {access.facility.name} {whose} "
        "في حالة طارئة لمدة 24 ساعة. ستراجع إدارة المنصة هذا الدخول، "
        "ويمكنك رؤيته في «من اطّلع على سجلي»."
    )


def open_access(
    doctor: StaffMembership, patient: Patient, reason: str
) -> tuple[EmergencyAccess, bool]:
    """Returns (access, created). An access already running is returned as it is."""
    reason = reason.strip()
    if len(reason) < MIN_REASON:
        raise EmergencyError("اكتب سبب الحالة الطارئة بوضوح", "reason_required")
    current = active_emergency(doctor, patient)
    if current is not None:
        return current, False
    now = timezone.now()
    with transaction.atomic():
        access = EmergencyAccess.objects.create(
            patient=patient,
            facility_id=doctor.facility_id,
            doctor=doctor,
            reason=reason,
            starts_at=now,
            ends_at=now + DURATION,
        )
        record(
            AuditLog.Action.CREATE,
            actor=doctor.user,
            target=access,
            patient_id=patient.pk,
            facility_id=doctor.facility_id,
            event="emergency.opened",
        )
    account = account_for(patient)
    phone = account.phone if account else patient.phone
    if phone:
        message = _sms_text(access, patient)
        transaction.on_commit(lambda: send_sms.delay(phone, message))
    if account is not None:
        transaction.on_commit(
            lambda: push_to_account(
                account,
                "دخول طارئ إلى السجل الطبي",
                f"{doctor.user.full_name} من {access.facility.name}",
                {"kind": "emergency_access", "access": str(access.pk)},
            )
        )
    return access, True


def review(access: EmergencyAccess, *, by: User, outcome: str, note: str) -> EmergencyAccess:
    if outcome not in (EmergencyAccess.Review.JUSTIFIED, EmergencyAccess.Review.NOT_JUSTIFIED):
        raise EmergencyError("اختر: مبرر أو غير مبرر", "bad_outcome")
    if outcome == EmergencyAccess.Review.NOT_JUSTIFIED and not note.strip():
        raise EmergencyError("اكتب سبب الحكم بعدم التبرير", "note_required")
    access.review = outcome
    access.review_note = note.strip()
    access.reviewed_by = by
    access.reviewed_at = timezone.now()
    access.save(update_fields=["review", "review_note", "reviewed_by", "reviewed_at"])
    record(
        AuditLog.Action.UPDATE,
        actor=by,
        target=access,
        patient_id=access.patient_id,
        facility_id=access.facility_id,
        event="emergency.reviewed",
        outcome=outcome,
    )
    return access
