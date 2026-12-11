"""Medical files: encrypted before storage, streamed back only after the access check (SPEC §10)."""

from django.core.files.uploadedfile import UploadedFile
from django.db.models import Q, QuerySet
from django.http import HttpResponse

from apps.accounts.models import User
from apps.audit.models import AuditLog
from apps.audit.service import record
from apps.core.files import read_decrypted, save_encrypted, validate_upload
from apps.patients.models import Patient
from apps.staff.models import StaffMembership

from . import access
from .models import Attachment, Visit

MAX_BYTES = 10 * 1024 * 1024
_EXT = {"application/pdf": "pdf", "image/png": "png", "image/jpeg": "jpg"}


def upload(
    patient: Patient,
    file: UploadedFile[bytes],
    *,
    title: str,
    by: User,
    facility_id: int | None = None,
    visit: Visit | None = None,
    by_patient: bool = False,
) -> Attachment:
    """Validate (type from content, 10 MB), encrypt, store. Raises ValidationError."""
    data, content_type = validate_upload(file, MAX_BYTES)
    key = save_encrypted(f"records/{patient.pk}", data, content_type)
    attachment = Attachment.objects.create(
        patient=patient,
        visit=visit,
        facility_id=facility_id,
        title=title.strip(),
        storage_key=key,
        content_type=content_type,
        size=len(data),
        uploaded_by=by,
        by_patient=by_patient,
    )
    record(
        AuditLog.Action.CREATE,
        actor=by,
        target=attachment,
        patient_id=patient.pk,
        facility_id=facility_id,
        event="attachment.uploaded",
        by_patient=by_patient,
    )
    return attachment


def visible_to_doctor(doctor: StaffMembership, patient: Patient) -> QuerySet[Attachment]:
    """Same rule as visits: own facility's files, or everything with consent/emergency."""
    info = access.doctor_access(doctor, patient)
    qs = Attachment.objects.filter(patient=patient)
    if info.full:
        return qs
    if info.own_facility:
        return qs.filter(Q(facility_id=doctor.facility_id) & Q(by_patient=False))
    return qs.none()


def download(
    attachment: Attachment, *, by: User, facility_id: int | None, request: object = None
) -> HttpResponse:
    record(
        AuditLog.Action.READ,
        request=request,  # type: ignore[arg-type]
        actor=by,
        target=attachment,
        patient_id=attachment.patient_id,
        facility_id=facility_id,
        event="attachment.downloaded",
    )
    response = HttpResponse(
        read_decrypted(attachment.storage_key), content_type=attachment.content_type
    )
    ext = _EXT.get(attachment.content_type, "bin")
    response["Content-Disposition"] = f'attachment; filename="sehati-{attachment.pk}.{ext}"'
    response["Cache-Control"] = "private, no-store"
    response["X-Content-Type-Options"] = "nosniff"
    return response
