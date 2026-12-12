"""E-prescriptions from doctor to pharmacy (SPEC Phase 6, §12). Every status change lives here.

active → partly_dispensed → dispensed
cancelled: by the prescribing doctor while something is still due
expired:   30 days after issue, if something is still due
"""

import secrets
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import timedelta
from typing import Any

from django.db import IntegrityError, transaction
from django.db.models import Prefetch, Q, QuerySet
from django.utils import timezone

from apps.accounts.models import User
from apps.accounts.otp import _hit
from apps.accounts.tasks import send_sms
from apps.audit.models import AuditLog
from apps.audit.service import record
from apps.facilities.models import Facility
from apps.notifications.service import push_to_account
from apps.patients.models import Patient
from apps.records import access
from apps.records.models import Visit
from apps.staff.models import StaffMembership

from .models import (
    Dispense,
    DispenseLine,
    Drug,
    PharmacyStock,
    Prescription,
    PrescriptionItem,
    PrescriptionLookup,
    PrescriptionTemplate,
)

S = Prescription.Status
VALIDITY = timedelta(days=30)
MAX_ITEMS = 15
MAX_TEMPLATES = 50
CODE_ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"  # no 0/O, 1/I/L
LOOKUPS_PER_WINDOW = 10
LOOKUP_WINDOW = 600  # seconds
LOOKUP_ACCESS = timedelta(hours=24)  # a lookup lets the pharmacy open the prescription this long
OPEN = (S.ACTIVE, S.PARTLY_DISPENSED)
ITEM_FIELDS = ("drug", "dose", "frequency", "duration", "quantity", "instructions")


class RxError(Exception):
    def __init__(self, message: str, code: str, status: int = 400) -> None:
        super().__init__(message)
        self.message = message
        self.code = code
        self.status = status


def _audit(
    action: str,
    rx: Prescription,
    actor: User | None,
    event: str,
    *,
    facility_id: int | None = None,
    **extra: Any,
) -> None:
    record(
        action,
        actor=actor,
        target=rx,
        patient_id=rx.patient_id,
        facility_id=facility_id,
        event=event,
        **extra,
    )


def _new_code() -> str:
    return "".join(secrets.choice(CODE_ALPHABET) for _ in range(8))


def _phone_of(patient: Patient) -> str:
    account = access.account_for(patient)
    return (account.phone if account else "") or patient.phone


def _whose(patient: Patient) -> str:
    return "" if patient.user_id else f" لـ {patient.full_name}"


def _push(rx: Prescription, title: str, body: str, kind: str) -> None:
    account = access.account_for(rx.patient)
    if account is not None:
        transaction.on_commit(
            lambda: push_to_account(
                account, title, body, {"kind": kind, "prescription": str(rx.pk)}
            )
        )


def is_open(rx: Prescription, now: Any = None) -> bool:
    return rx.status in OPEN and rx.valid_until > (now or timezone.now())


# --- Items (shared by prescriptions and templates) --------------------------------------------


def clean_items(rows: Iterable[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """Checks a list of items; returns them with the Drug objects attached under 'drug_obj'."""
    items = [dict(r) for r in rows]
    if not items:
        raise RxError("أضف دواءً واحدًا على الأقل", "no_items")
    if len(items) > MAX_ITEMS:
        raise RxError(f"الحد الأقصى {MAX_ITEMS} دواءً في الوصفة", "too_many_items")
    ids = [int(i["drug"]) for i in items]
    if len(set(ids)) != len(ids):
        raise RxError("الدواء نفسه مكرر في الوصفة", "duplicate_drug")
    drugs = Drug.objects.in_bulk(ids)
    for item in items:
        drug = drugs.get(int(item["drug"]))
        if drug is None or not drug.is_active:
            raise RxError("دواء غير موجود في القائمة", "unknown_drug")
        item["drug_obj"] = drug
    return items


# --- Doctor -----------------------------------------------------------------------------------


def issue(
    doctor: StaffMembership,
    patient: Patient,
    rows: Iterable[Mapping[str, Any]],
    *,
    note: str = "",
    visit: Visit | None = None,
) -> Prescription:
    """A doctor prescribes for a patient they see today. The patient gets the code by SMS."""
    if access.todays_appointment(doctor, patient) is None:
        raise RxError("لا يوجد موعد اليوم لهذا المريض معك", "no_appointment", 403)
    if visit is not None and (visit.patient_id != patient.pk or visit.doctor_id != doctor.pk):
        raise RxError("الزيارة لا تخص هذا المريض", "bad_visit")
    items = clean_items(rows)
    now = timezone.now()
    for _ in range(5):
        try:
            with transaction.atomic():
                rx = Prescription.objects.create(
                    patient=patient,
                    doctor=doctor,
                    facility_id=doctor.facility_id,
                    visit=visit,
                    note=note.strip(),
                    code=_new_code(),
                    valid_until=now + VALIDITY,
                )
                break
        except IntegrityError:  # pragma: no cover - 31^8 codes, a clash is very unlikely
            continue
    else:  # pragma: no cover
        raise RxError("تعذر إنشاء رمز الوصفة، حاول مرة أخرى", "code_clash", 503)
    PrescriptionItem.objects.bulk_create(
        PrescriptionItem(
            prescription=rx,
            drug=i["drug_obj"],
            dose=i["dose"].strip(),
            frequency=i["frequency"].strip(),
            duration=i.get("duration", "").strip(),
            quantity=i["quantity"],
            instructions=i.get("instructions", "").strip(),
        )
        for i in items
    )
    _audit(AuditLog.Action.CREATE, rx, doctor.user, "rx.issued", facility_id=doctor.facility_id)
    names = "، ".join(i["drug_obj"].name_ar for i in items[:3]) + ("…" if len(items) > 3 else "")
    phone = _phone_of(patient)
    if phone:
        sms = (
            f"صحتي: وصفة طبية من {doctor.user.full_name}{_whose(patient)}: {names}. "
            f"رمز الوصفة {rx.code} — اعرضه في أي صيدلية. صالحة 30 يومًا."
        )
        transaction.on_commit(lambda: send_sms.delay(phone, sms))
    _push(rx, "وصفة طبية جديدة", f"{names} — رمز الوصفة {rx.code}", "prescription")
    return rx


def cancel(rx: Prescription, *, by: User, reason: str = "") -> Prescription:
    with transaction.atomic():
        rx = Prescription.objects.select_for_update().get(pk=rx.pk)
        if rx.status not in OPEN:
            raise RxError("لا يمكن إلغاء هذه الوصفة", "not_cancellable", 409)
        rx.status = S.CANCELLED
        rx.save(update_fields=["status"])
        _audit(
            AuditLog.Action.UPDATE,
            rx,
            by,
            "rx.cancelled",
            facility_id=rx.facility_id,
            reason=reason.strip()[:200],
        )
    _push(rx, "أُلغيت وصفة طبية", f"ألغى الطبيب الوصفة {rx.code}", "prescription")
    return rx


def expire_old(now: Any = None) -> int:
    moment = now or timezone.now()
    return Prescription.objects.filter(status__in=OPEN, valid_until__lte=moment).update(
        status=S.EXPIRED
    )


def save_template(
    owner: User,
    name: str,
    rows: Iterable[Mapping[str, Any]],
    template: PrescriptionTemplate | None = None,
) -> PrescriptionTemplate:
    items = clean_items(rows)
    stored = [{k: (i["drug"] if k == "drug" else i.get(k, "")) for k in ITEM_FIELDS} for i in items]
    if template is None:
        if PrescriptionTemplate.objects.filter(owner=owner).count() >= MAX_TEMPLATES:
            raise RxError(f"الحد الأقصى {MAX_TEMPLATES} قالبًا", "too_many_templates")
        template = PrescriptionTemplate(owner=owner)
    template.name = name.strip()
    template.items = stored
    template.save()
    return template


# --- Pharmacy ---------------------------------------------------------------------------------


def lookup(pharmacy: Facility, *, code: str, phone_last4: str, by: User) -> Prescription:
    """Find an open prescription by its code and the last 4 digits of the patient's phone."""
    hits = _hit(f"rx:lookup:{by.pk}", LOOKUP_WINDOW)
    if hits > LOOKUPS_PER_WINDOW:
        raise RxError("محاولات كثيرة، انتظر قليلًا ثم حاول", "too_many_lookups", 429)
    code = code.strip().upper()
    digits = "".join(ch for ch in phone_last4 if ch.isdigit())
    rx = (
        Prescription.objects.filter(code=code, status__in=OPEN, valid_until__gt=timezone.now())
        .select_related("patient__user", "patient__manager")
        .first()
    )
    if rx is None or len(digits) != 4 or not _phone_of(rx.patient).endswith(digits):
        raise RxError("لم يُعثر على وصفة بهذا الرمز ورقم الهاتف", "not_found", 404)
    PrescriptionLookup.objects.create(prescription=rx, pharmacy=pharmacy, by=by)
    _audit(AuditLog.Action.READ, rx, by, "rx.looked_up", facility_id=pharmacy.pk)
    return rx


def dispense(
    rx: Prescription,
    pharmacy: Facility,
    lines: Mapping[int, int],
    *,
    by: User,
    note: str = "",
    id_checked: bool = False,
) -> Dispense:
    """Hand over some or all of what is still due. The row lock makes two pharmacists at the same
    moment take turns, so the second one sees what the first gave."""
    wanted = {int(k): int(v) for k, v in lines.items() if int(v) != 0}
    if not wanted:
        raise RxError("حدد الكمية المصروفة لدواء واحد على الأقل", "nothing_to_dispense")
    if any(q < 0 for q in wanted.values()):
        raise RxError("كمية غير صحيحة", "bad_quantity")
    with transaction.atomic():
        rx = Prescription.objects.select_for_update().get(pk=rx.pk)
        if rx.status == S.DISPENSED:
            raise RxError("صُرفت هذه الوصفة بالكامل من قبل", "already_dispensed", 409)
        if not is_open(rx):
            raise RxError("الوصفة ملغاة أو منتهية", "not_open", 409)
        items = {i.pk: i for i in rx.items.select_for_update().select_related("drug")}
        for item_id, qty in wanted.items():
            item = items.get(item_id)
            if item is None:
                raise RxError("دواء لا يخص هذه الوصفة", "bad_item")
            if qty > item.due:
                raise RxError(
                    f"الكمية المتبقية من {item.drug.name_ar} هي {item.due} فقط",
                    "more_than_due",
                    409,
                )
        controlled = [items[i] for i in wanted if items[i].drug.controlled]
        for item in controlled:
            # Controlled medicines: all of it in one hand-over, never in parts.
            if item.dispensed or wanted[item.pk] != item.quantity:
                raise RxError(
                    f"{item.drug.name_ar} دواء خاضع للرقابة: يُصرف كاملًا ({item.quantity}) مرة واحدة",
                    "controlled_whole_only",
                    409,
                )
        if controlled and not id_checked:
            raise RxError("تحقق من هوية المستلم قبل صرف دواء خاضع للرقابة", "id_check_required")
        record_ = Dispense.objects.create(
            prescription=rx,
            pharmacy=pharmacy,
            pharmacist=by,
            note=note.strip(),
            id_checked=bool(controlled) and id_checked,
        )
        DispenseLine.objects.bulk_create(
            DispenseLine(dispense=record_, item=items[i], quantity=q) for i, q in wanted.items()
        )
        for item_id, qty in wanted.items():
            item = items[item_id]
            item.dispensed += qty
            item.save(update_fields=["dispensed"])
        done = all(i.due == 0 for i in items.values())
        rx.status = S.DISPENSED if done else S.PARTLY_DISPENSED
        rx.save(update_fields=["status"])
        _audit(
            AuditLog.Action.UPDATE,
            rx,
            by,
            "rx.dispensed" if done else "rx.partly_dispensed",
            facility_id=pharmacy.pk,
            controlled=len(controlled),
            id_checked=record_.id_checked,
        )
    _push(
        rx,
        "صُرفت الوصفة" if done else "صُرف جزء من الوصفة",
        f"{pharmacy.name} — رمز الوصفة {rx.code}",
        "prescription",
    )
    return record_


def for_pharmacy(pharmacy: Facility, now: Any = None) -> QuerySet[Prescription]:
    """Prescriptions this pharmacy dispensed, or looked up in the last 24 hours."""
    since = (now or timezone.now()) - LOOKUP_ACCESS
    return Prescription.objects.filter(
        Q(dispenses__pharmacy=pharmacy) | Q(lookups__pharmacy=pharmacy, lookups__at__gte=since)
    ).distinct()


# --- Patient ----------------------------------------------------------------------------------


def for_patient_account(user: User) -> QuerySet[Prescription]:
    return Prescription.objects.filter(patient__in=access.patients_of(user))


@dataclass(frozen=True)
class PharmacyChoice:
    pharmacy: Facility
    available: list[int]
    limited: list[int]
    updated_at: Any


def pharmacies_for(rx: Prescription, district_id: int | None = None) -> list[PharmacyChoice]:
    """Approved pharmacies that report having any medicine still due, most complete first."""
    due = [i.drug_id for i in rx.items.all() if i.due > 0]
    if not due:
        return []
    rows = PharmacyStock.objects.filter(
        drug_id__in=due,
        status__in=(PharmacyStock.Status.AVAILABLE, PharmacyStock.Status.LIMITED),
        pharmacy__kind=Facility.Kind.PHARMACY,
        pharmacy__status=Facility.Status.APPROVED,
    ).select_related("pharmacy__district")
    if district_id:
        rows = rows.filter(pharmacy__district_id=district_id)
    found: dict[int, dict[str, Any]] = {}
    for row in rows:
        entry = found.setdefault(
            row.pharmacy_id,
            {
                "pharmacy": row.pharmacy,
                "available": [],
                "limited": [],
                "updated_at": row.updated_at,
            },
        )
        entry[row.status].append(row.drug_id)
        entry["updated_at"] = max(entry["updated_at"], row.updated_at)
    choices = [PharmacyChoice(**e) for e in found.values()]
    return sorted(
        choices,
        key=lambda c: (-(len(c.available) + len(c.limited)), -len(c.available), c.pharmacy.name),
    )


# --- Doctor visibility ------------------------------------------------------------------------


def visible_to_doctor(doctor: StaffMembership, patient: Patient) -> QuerySet[Prescription]:
    """Own prescriptions always; others follow the record rules (facility, consent, emergency)."""
    info = access.doctor_access(doctor, patient)
    qs = Prescription.objects.filter(patient=patient)
    if info.full:
        return qs
    if info.own_facility:
        return qs.filter(facility_id=doctor.facility_id)
    return qs.filter(doctor=doctor)


def with_details(qs: QuerySet[Prescription]) -> QuerySet[Prescription]:
    """Everything the prescription serializer reads, in a fixed number of queries."""
    return qs.select_related("patient", "doctor__user", "facility").prefetch_related(
        Prefetch("items", queryset=PrescriptionItem.objects.select_related("drug")),
        Prefetch(
            "dispenses",
            queryset=Dispense.objects.select_related("pharmacy", "pharmacist").prefetch_related(
                "lines"
            ),
        ),
    )
