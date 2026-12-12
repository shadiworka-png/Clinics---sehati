"""Writing the record: visits, diagnoses, addenda and the medical profile (SPEC §10).

Visits are never deleted. The author may edit for 24 hours; every edit keeps the previous text
as an encrypted VisitVersion. After that only addenda can be added.
Audit rows carry ids only, never medical text.
"""

import json
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Any

from django.db import transaction
from django.utils import timezone

from apps.accounts.models import User
from apps.audit.models import AuditLog
from apps.audit.service import record
from apps.booking import queue
from apps.booking.models import Appointment
from apps.patients.models import Patient
from apps.staff.models import StaffMembership

from .models import Addendum, Diagnosis, Icd10Code, MedicalProfile, Visit, VisitVersion

EDIT_WINDOW = timedelta(hours=24)
TEXT_FIELDS = ("complaint", "examination", "plan")


class VisitError(Exception):
    def __init__(self, message: str, code: str, status: int = 400) -> None:
        super().__init__(message)
        self.message = message
        self.code = code
        self.status = status


@dataclass(frozen=True)
class DiagnosisInput:
    code: str
    is_primary: bool = False
    note: str = ""


def _codes(items: list[DiagnosisInput]) -> dict[str, Icd10Code]:
    wanted = [item.code.strip().upper() for item in items]
    if len(set(wanted)) != len(wanted):
        raise VisitError("التشخيص مكرر", "duplicate_diagnosis")
    found = {c.code: c for c in Icd10Code.objects.filter(code__in=wanted, is_active=True)}
    missing = [code for code in wanted if code not in found]
    if missing:
        raise VisitError(f"رمز غير معروف: {missing[0]}", "unknown_code")
    if sum(1 for item in items if item.is_primary) > 1:
        raise VisitError("تشخيص رئيسي واحد فقط", "two_primary")
    return found


def _set_diagnoses(visit: Visit, items: list[DiagnosisInput]) -> None:
    codes = _codes(items)
    visit.diagnoses.all().delete()
    has_primary = any(item.is_primary for item in items)
    for index, item in enumerate(items):
        Diagnosis.objects.create(
            visit=visit,
            code=codes[item.code.strip().upper()],
            # The first one is primary when the doctor did not choose.
            is_primary=item.is_primary or (not has_primary and index == 0),
            note=item.note,
        )


def snapshot(visit: Visit) -> dict[str, Any]:
    return {
        **{field: getattr(visit, field) for field in TEXT_FIELDS},
        "follow_up_date": visit.follow_up_date.isoformat() if visit.follow_up_date else None,
        "diagnoses": [
            {"code": d.code.code, "is_primary": d.is_primary, "note": d.note}
            for d in visit.diagnoses.select_related("code")
        ],
        "updated_at": visit.updated_at.isoformat(),
    }


def create_visit(
    doctor: StaffMembership,
    patient: Patient,
    appointment: Appointment,
    *,
    texts: dict[str, str],
    follow_up_date: date | None,
    diagnoses: list[DiagnosisInput],
    finish_appointment: bool = False,
) -> Visit:
    if Visit.objects.filter(appointment=appointment).exists():
        raise VisitError("سُجّلت زيارة لهذا الموعد، عدّلها بدل إضافة زيارة جديدة", "exists", 409)
    with transaction.atomic():
        visit = Visit.objects.create(
            patient=patient,
            facility_id=doctor.facility_id,
            doctor=doctor,
            appointment=appointment,
            visit_date=timezone.localdate(),
            follow_up_date=follow_up_date,
            **{field: texts.get(field, "") for field in TEXT_FIELDS},
        )
        _set_diagnoses(visit, diagnoses)
        record(
            AuditLog.Action.CREATE,
            actor=doctor.user,
            target=visit,
            patient_id=patient.pk,
            facility_id=doctor.facility_id,
            event="visit.created",
            diagnoses=len(diagnoses),
        )
    if finish_appointment and appointment.status in queue.WITH_DOCTOR:
        queue.done(appointment, doctor.user)
    return visit


class _Unset:
    """Passed as follow_up_date when the request did not mention it."""


UNSET = _Unset()


def can_edit(visit: Visit, user: User, at: Any = None) -> bool:
    at = at or timezone.now()
    return visit.doctor.user_id == user.pk and at - visit.created_at <= EDIT_WINDOW


def edit_visit(
    visit: Visit,
    doctor: StaffMembership,
    *,
    texts: dict[str, str],
    follow_up_date: date | _Unset | None,
    diagnoses: list[DiagnosisInput] | None,
) -> Visit:
    """Change a visit inside the 24-hour window. The previous text is kept as a version."""
    with transaction.atomic():
        visit = Visit.objects.select_for_update().get(pk=visit.pk)
        if visit.doctor.user_id != doctor.user_id:
            raise VisitError("لا يعدّل الزيارة إلا كاتبها", "not_author", 403)
        if timezone.now() - visit.created_at > EDIT_WINDOW:
            raise VisitError("انتهت مدة التعديل (24 ساعة). أضف ملحقًا بدلًا من ذلك", "locked", 409)
        VisitVersion.objects.create(
            visit=visit,
            snapshot=json.dumps(snapshot(visit), ensure_ascii=False),
            edited_by=doctor.user,
        )
        for field in TEXT_FIELDS:
            if field in texts:
                setattr(visit, field, texts[field])
        if not isinstance(follow_up_date, _Unset):
            visit.follow_up_date = follow_up_date
        visit.edit_count += 1
        visit.save()
        if diagnoses is not None:
            _set_diagnoses(visit, diagnoses)
        record(
            AuditLog.Action.UPDATE,
            actor=doctor.user,
            target=visit,
            patient_id=visit.patient_id,
            facility_id=visit.facility_id,
            event="visit.edited",
            version=visit.edit_count,
        )
    return visit


def add_addendum(visit: Visit, doctor: StaffMembership, text: str) -> Addendum:
    if visit.doctor.user_id != doctor.user_id:
        raise VisitError("لا يضيف الملحق إلا كاتب الزيارة", "not_author", 403)
    if not text.strip():
        raise VisitError("اكتب نص الملحق", "empty")
    addendum = Addendum.objects.create(visit=visit, text=text.strip(), doctor=doctor)
    record(
        AuditLog.Action.CREATE,
        actor=doctor.user,
        target=addendum,
        patient_id=visit.patient_id,
        facility_id=visit.facility_id,
        event="visit.addendum",
        visit=visit.pk,
    )
    return addendum


def update_profile(
    patient: Patient, data: dict[str, str], *, by: User, facility_id: int | None
) -> MedicalProfile:
    profile, _ = MedicalProfile.objects.get_or_create(patient=patient)
    for field in ("blood_type", "chronic_conditions", "allergies", "medications"):
        if field in data:
            setattr(profile, field, data[field])
    profile.updated_by = by
    profile.save()
    record(
        AuditLog.Action.UPDATE,
        actor=by,
        target=profile,
        patient_id=patient.pk,
        facility_id=facility_id,
        event="profile.updated",
        fields=sorted(k for k in data if k != "patient"),
    )
    return profile


def log_read(
    user: User,
    patient: Patient,
    *,
    facility_id: int | None,
    what: str,
    level: str,
    visits: list[int],
    request: Any = None,
) -> None:
    """One audit row per read of medical data; the patient's access log is built from these."""
    record(
        AuditLog.Action.READ,
        request=request,
        actor=user,
        patient_id=patient.pk,
        facility_id=facility_id,
        event=f"{what}.viewed",
        level=level,
        visits=visits,
    )
