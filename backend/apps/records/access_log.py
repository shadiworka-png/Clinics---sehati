"""'Who viewed my record' (SPEC §10), built from the append-only audit log."""

from django.db.models import QuerySet

from apps.accounts.models import User
from apps.audit.models import AuditLog
from apps.facilities.models import Facility
from apps.patients.models import Patient

LABELS = {
    "record.viewed": "اطّلع على السجل الطبي",
    "attachment.downloaded": "فتح ملفًا مرفقًا",
    "attachment.uploaded": "أضاف ملفًا",
    "visit.created": "سجّل زيارة",
    "visit.edited": "عدّل زيارة",
    "visit.addendum": "أضاف ملحقًا لزيارة",
    "profile.updated": "حدّث الملف الطبي",
    "emergency.opened": "فتح السجل في حالة طارئة",
    "consent.requested": "طلب الاطلاع على السجل",
    "consent.granted": "حصل على الموافقة",
    "lab.ordered": "طلب تحاليل",
    "lab.looked_up": "فتح طلب التحاليل في المختبر",
    "lab.received": "استلم طلب التحاليل",
    "lab.viewed": "اطّلع على نتائج التحاليل",
    "lab.listed": "اطّلع على طلبات التحاليل",
    "lab.results_entered": "أدخل نتائج التحاليل",
    "lab.report_attached": "أرفق تقرير التحاليل",
    "lab.ready": "أصدر نتائج التحاليل",
    "lab.corrected": "عدّل نتائج التحاليل",
    "rx.issued": "كتب وصفة طبية",
    "rx.cancelled": "ألغى وصفة طبية",
    "rx.looked_up": "فتح الوصفة في الصيدلية",
    "rx.viewed": "اطّلع على الوصفة الطبية",
    "rx.listed": "اطّلع على الوصفات الطبية",
    "rx.partly_dispensed": "صرف جزءًا من الوصفة",
    "rx.dispensed": "صرف الوصفة",
}


def entries(patient: Patient, viewer: User) -> QuerySet[AuditLog]:
    """What others did with this record. The account's own actions are left out."""
    return (
        AuditLog.objects.filter(patient_id=patient.pk, metadata__event__in=list(LABELS))
        .exclude(actor=viewer)
        .select_related("actor")
        .order_by("-created_at", "-id")
    )


def serialize(rows: list[AuditLog]) -> list[dict[str, object]]:
    names = dict(
        Facility.objects.filter(pk__in={r.facility_id for r in rows if r.facility_id}).values_list(
            "pk", "name"
        )
    )
    out: list[dict[str, object]] = []
    for row in rows:
        event = str(row.metadata.get("event", ""))
        out.append(
            {
                "id": row.pk,
                "at": row.created_at,
                "event": event,
                "label": LABELS.get(event, event),
                "who": row.actor.full_name if row.actor else "",
                "facility": names.get(row.facility_id) if row.facility_id else None,
                "emergency": event == "emergency.opened"
                or row.metadata.get("level") == "emergency",
                "by_sms_code": event == "consent.granted" and row.metadata.get("method") == "sms",
            }
        )
    return out
