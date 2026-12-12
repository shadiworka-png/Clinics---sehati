"""Lab orders from doctor to lab and back (SPEC Phase 5, §11). Every status change lives here.

ordered → received → sample_taken → in_progress → ready
            cancelled: before the sample is taken (doctor or patient)
            expired:   not received by any lab within 30 days
"""

import json
import secrets
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import timedelta
from decimal import Decimal, InvalidOperation

from django.core.cache import cache
from django.core.files.uploadedfile import UploadedFile
from django.db import IntegrityError, transaction
from django.db.models import Count, Max, Prefetch, QuerySet, Sum
from django.utils import timezone

from apps.accounts.models import User
from apps.accounts.otp import _hit
from apps.accounts.tasks import send_sms
from apps.audit.models import AuditLog
from apps.audit.service import record
from apps.facilities.models import Facility
from apps.notifications.service import push_to_account
from apps.patients.models import Patient
from apps.records import access, attachments
from apps.records.models import Visit
from apps.staff.models import StaffMembership

from .models import LabOffer, LabOrder, LabOrderEvent, LabOrderItem, LabTest

S = LabOrder.Status
EXPIRY = timedelta(days=30)
MAX_TESTS = 20
CODE_ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"  # no 0/O, 1/I/L
LOOKUPS_PER_WINDOW = 10
LOOKUP_WINDOW = 600  # seconds

NEXT = {
    S.RECEIVED: S.SAMPLE_TAKEN,
    S.SAMPLE_TAKEN: S.IN_PROGRESS,
}
CANCELLABLE = (S.ORDERED, S.RECEIVED)
RESULT_STATUSES = (S.SAMPLE_TAKEN, S.IN_PROGRESS)


class LabError(Exception):
    def __init__(self, message: str, code: str, status: int = 400) -> None:
        super().__init__(message)
        self.message = message
        self.code = code
        self.status = status


def _event(
    order: LabOrder, actor: User | None, *, kind: str = "status", note: str = "", previous: str = ""
) -> None:
    LabOrderEvent.objects.create(
        order=order, status=order.status, kind=kind, actor=actor, note=note, previous=previous
    )


def _audit(
    action: str,
    order: LabOrder,
    actor: User | None,
    event: str,
    *,
    facility_id: int | None = None,
    request: object = None,
) -> None:
    record(
        action,
        request=request,  # type: ignore[arg-type]
        actor=actor,
        target=order,
        patient_id=order.patient_id,
        facility_id=facility_id,
        event=event,
    )


def _new_code() -> str:
    return "".join(secrets.choice(CODE_ALPHABET) for _ in range(8))


def _phone_of(patient: Patient) -> str:
    account = access.account_for(patient)
    return (account.phone if account else "") or patient.phone


def _tell_patient(order: LabOrder, sms: str, title: str, body: str, kind: str) -> None:
    patient = order.patient
    phone = _phone_of(patient)
    if phone:
        transaction.on_commit(lambda: send_sms.delay(phone, sms))
    account = access.account_for(patient)
    if account is not None:
        transaction.on_commit(
            lambda: push_to_account(account, title, body, {"kind": kind, "order": str(order.pk)})
        )


def _whose(patient: Patient) -> str:
    return "" if patient.user_id else f" لـ {patient.full_name}"


# --- Ordering ---------------------------------------------------------------------------------


def create_order(
    doctor: StaffMembership,
    patient: Patient,
    test_ids: Iterable[int],
    *,
    note: str = "",
    priority: str = LabOrder.Priority.ROUTINE,
    visit: Visit | None = None,
) -> LabOrder:
    """A doctor orders tests for a patient they see today. The patient gets the code by SMS."""
    if access.todays_appointment(doctor, patient) is None:
        raise LabError("لا يوجد موعد اليوم لهذا المريض معك", "no_appointment", 403)
    ids = list(dict.fromkeys(int(i) for i in test_ids))
    if not ids:
        raise LabError("اختر تحليلًا واحدًا على الأقل", "no_tests")
    if len(ids) > MAX_TESTS:
        raise LabError(f"الحد الأقصى {MAX_TESTS} تحليلًا في الطلب الواحد", "too_many_tests")
    tests = list(LabTest.objects.filter(pk__in=ids, is_active=True))
    if len(tests) != len(ids):
        raise LabError("تحليل غير موجود في القائمة", "unknown_test")
    if visit is not None and (visit.patient_id != patient.pk or visit.doctor_id != doctor.pk):
        raise LabError("الزيارة لا تخص هذا المريض", "bad_visit")
    if priority not in LabOrder.Priority.values:
        raise LabError("أولوية غير صحيحة", "bad_priority")
    now = timezone.now()
    for _ in range(5):
        try:
            with transaction.atomic():
                order = LabOrder.objects.create(
                    patient=patient,
                    doctor=doctor,
                    facility_id=doctor.facility_id,
                    visit=visit,
                    note=note.strip(),
                    priority=priority,
                    code=_new_code(),
                    expires_at=now + EXPIRY,
                )
                break
        except IntegrityError:  # pragma: no cover - 31^8 codes, a clash is very unlikely
            continue
    else:  # pragma: no cover
        raise LabError("تعذر إنشاء رمز الطلب، حاول مرة أخرى", "code_clash", 503)
    LabOrderItem.objects.bulk_create(LabOrderItem(order=order, test=t) for t in tests)
    _event(order, doctor.user)
    _audit(
        AuditLog.Action.CREATE, order, doctor.user, "lab.ordered", facility_id=doctor.facility_id
    )
    names = "، ".join(t.name_ar for t in tests[:3]) + ("…" if len(tests) > 3 else "")
    _tell_patient(
        order,
        f"صحتي: طلب {doctor.user.full_name} تحاليل{_whose(patient)}: {names}. "
        f"رمز الطلب {order.code} — اعرضه في أي مختبر أو اختر مختبرًا من التطبيق.",
        "طلب تحاليل جديد",
        f"{names} — رمز الطلب {order.code}",
        "lab_order",
    )
    return order


def cancel(order: LabOrder, *, by: User, reason: str = "") -> LabOrder:
    with transaction.atomic():
        order = LabOrder.objects.select_for_update().get(pk=order.pk)
        if order.status not in CANCELLABLE:
            raise LabError("لا يمكن إلغاء الطلب بعد أخذ العينة", "not_cancellable", 409)
        order.status = S.CANCELLED
        order.save(update_fields=["status"])
        _event(order, by, note=reason.strip())
        _audit(AuditLog.Action.UPDATE, order, by, "lab.cancelled", facility_id=order.lab_id)
    return order


def expire_old(now: object = None) -> int:
    moment = now or timezone.now()
    stale = LabOrder.objects.filter(status=S.ORDERED, expires_at__lte=moment)
    count = 0
    for order in stale:
        order.status = S.EXPIRED
        order.save(update_fields=["status"])
        _event(order, None)
        count += 1
    return count


# --- Choosing a lab ---------------------------------------------------------------------------


@dataclass(frozen=True)
class LabChoice:
    lab: Facility
    total: Decimal
    turnaround_hours: int


def labs_for(test_ids: Iterable[int], district_id: int | None = None) -> list[LabChoice]:
    """Approved labs that offer every one of the tests now, cheapest first."""
    ids = list(dict.fromkeys(int(i) for i in test_ids))
    if not ids:
        return []
    rows = (
        LabOffer.objects.filter(
            test_id__in=ids,
            is_available=True,
            lab__kind=Facility.Kind.LAB,
            lab__status=Facility.Status.APPROVED,
        )
        .values("lab_id")
        .annotate(n=Count("test_id"), total=Sum("price"), hours=Max("turnaround_hours"))
        .filter(n=len(ids))
    )
    totals = {r["lab_id"]: (r["total"], r["hours"]) for r in rows}
    labs = Facility.objects.filter(pk__in=totals).select_related("district")
    if district_id:
        labs = labs.filter(district_id=district_id)
    choices = [LabChoice(lab, totals[lab.pk][0], totals[lab.pk][1]) for lab in labs]
    return sorted(choices, key=lambda c: (c.total, c.turnaround_hours, c.lab.name))


def _item_test_ids(order: LabOrder) -> list[int]:
    return list(order.items.values_list("test_id", flat=True))


def _missing_tests(order: LabOrder, lab: Facility) -> list[str]:
    offered = set(
        LabOffer.objects.filter(lab=lab, is_available=True).values_list("test_id", flat=True)
    )
    return [i.test.name_ar for i in order.items.select_related("test") if i.test_id not in offered]


def choose_lab(order: LabOrder, lab: Facility, *, by: User) -> LabOrder:
    """The patient says which lab they will go to. The lab then sees the order in its list."""
    if order.status != S.ORDERED:
        raise LabError("لا يمكن تغيير المختبر الآن", "not_open", 409)
    if lab.kind != Facility.Kind.LAB or not lab.is_approved:
        raise LabError("المختبر غير متاح", "bad_lab")
    if _missing_tests(order, lab):
        raise LabError("هذا المختبر لا يجري كل التحاليل المطلوبة", "lab_missing_tests", 409)
    order.lab = lab
    order.save(update_fields=["lab"])
    _event(order, by, kind="lab_chosen")
    _audit(AuditLog.Action.UPDATE, order, by, "lab.chosen", facility_id=lab.pk)
    return order


# --- At the lab -------------------------------------------------------------------------------


def lookup(lab: Facility, *, code: str, phone_last4: str, by: User) -> LabOrder:
    """Find an open order by its code and the last 4 digits of the patient's phone."""
    hits = _hit(f"lab:lookup:{by.pk}", LOOKUP_WINDOW)
    if hits > LOOKUPS_PER_WINDOW:
        raise LabError("محاولات كثيرة، انتظر قليلًا ثم حاول", "too_many_lookups", 429)
    code = code.strip().upper()
    digits = "".join(ch for ch in phone_last4 if ch.isdigit())
    order = (
        LabOrder.objects.filter(code=code, status=S.ORDERED, expires_at__gt=timezone.now())
        .select_related("patient__user", "patient__manager")
        .first()
    )
    if order is None or len(digits) != 4 or not _phone_of(order.patient).endswith(digits):
        raise LabError("لم يُعثر على طلب بهذا الرمز ورقم الهاتف", "not_found", 404)
    cache.delete(f"lab:lookup:{by.pk}")
    _audit(AuditLog.Action.READ, order, by, "lab.looked_up", facility_id=lab.pk)
    return order


def receive(order: LabOrder, lab: Facility, *, by: User) -> LabOrder:
    """The lab takes the order; prices are fixed from the lab's list at this moment."""
    with transaction.atomic():
        order = LabOrder.objects.select_for_update().get(pk=order.pk)
        if order.status != S.ORDERED or order.expires_at <= timezone.now():
            raise LabError("الطلب غير متاح للاستلام", "not_open", 409)
        missing = _missing_tests(order, lab)
        if missing:
            raise LabError("المختبر لا يجري: " + "، ".join(missing), "lab_missing_tests", 409)
        prices = dict(
            LabOffer.objects.filter(lab=lab, test_id__in=_item_test_ids(order)).values_list(
                "test_id", "price"
            )
        )
        for item in order.items.all():
            item.price = prices[item.test_id]
            item.save(update_fields=["price"])
        order.lab = lab
        order.status = S.RECEIVED
        order.received_at = timezone.now()
        order.save(update_fields=["lab", "status", "received_at"])
        _event(order, by)
        _audit(AuditLog.Action.UPDATE, order, by, "lab.received", facility_id=lab.pk)
    return order


def advance(order: LabOrder, *, by: User, to: str) -> LabOrder:
    """received → sample_taken → in_progress, one step at a time."""
    with transaction.atomic():
        order = LabOrder.objects.select_for_update().get(pk=order.pk)
        if NEXT.get(order.status) != to:  # type: ignore[call-overload]
            raise LabError("لا يمكن الانتقال إلى هذه المرحلة الآن", "bad_transition", 409)
        order.status = to
        order.save(update_fields=["status"])
        _event(order, by)
        _audit(AuditLog.Action.UPDATE, order, by, f"lab.{to}", facility_id=order.lab_id)
    return order


def _flag(test: LabTest, value: str) -> str:
    if test.result_kind != LabTest.ResultKind.NUMBER:
        return ""
    number = Decimal(value)
    if test.low is not None and number < test.low:
        return LabOrderItem.Flag.LOW
    if test.high is not None and number > test.high:
        return LabOrderItem.Flag.HIGH
    return LabOrderItem.Flag.NORMAL


def _clean(test: LabTest, raw: object) -> str:
    value = str(raw if raw is not None else "").strip()
    if not value:
        return ""
    if len(value) > 2000:
        raise LabError("النتيجة طويلة جدًا", "value_too_long")
    if test.result_kind == LabTest.ResultKind.NUMBER:
        try:
            number = Decimal(value.replace("٫", ".").replace(",", "."))
        except InvalidOperation:
            raise LabError(f"نتيجة {test.name_ar} يجب أن تكون رقمًا", "not_a_number") from None
        if not number.is_finite():
            raise LabError(f"نتيجة {test.name_ar} يجب أن تكون رقمًا", "not_a_number")
        return format(number.normalize(), "f")
    return value


def _apply(order: LabOrder, values: Mapping[int, object], by: User) -> dict[str, str]:
    """Writes the given results; returns the values they replaced (by item id)."""
    items = {i.pk: i for i in order.items.select_related("test")}
    unknown = set(values) - set(items)
    if unknown:
        raise LabError("تحليل ليس في هذا الطلب", "unknown_item")
    previous: dict[str, str] = {}
    now = timezone.now()
    for item_id, raw in values.items():
        item = items[item_id]
        value = _clean(item.test, raw)
        if value == item.value:
            continue
        previous[str(item_id)] = item.value
        item.value = value
        item.flag = _flag(item.test, value) if value else ""
        item.entered_by = by
        item.entered_at = now
        item.save(update_fields=["value", "flag", "entered_by", "entered_at"])
    return previous


def enter_results(order: LabOrder, values: Mapping[int, object], *, by: User) -> LabOrder:
    """Save results while the order is being processed (a sample must have been taken)."""
    with transaction.atomic():
        order = LabOrder.objects.select_for_update().get(pk=order.pk)
        if order.status not in RESULT_STATUSES:
            code = "use_correction" if order.status == S.READY else "no_sample"
            raise LabError("لا يمكن إدخال النتائج في هذه المرحلة", code, 409)
        changed = _apply(order, values, by)
        if order.status == S.SAMPLE_TAKEN:
            order.status = S.IN_PROGRESS
            order.save(update_fields=["status"])
            _event(order, by)
        if changed:
            _audit(
                AuditLog.Action.UPDATE, order, by, "lab.results_entered", facility_id=order.lab_id
            )
    return order


def attach_report(order: LabOrder, file: UploadedFile[bytes], *, by: User) -> LabOrder:
    """A PDF/image report from the lab. It becomes part of the patient's record."""
    if order.status not in (*RESULT_STATUSES, S.READY):
        raise LabError("لا يمكن رفع التقرير في هذه المرحلة", "no_sample", 409)
    with transaction.atomic():
        report = attachments.upload(
            order.patient,
            file,
            title=f"نتائج تحاليل — طلب {order.code}",
            by=by,
            facility_id=order.lab_id,
        )
        previous = order.report_id
        order.report = report
        fields = ["report"]
        if order.status == S.READY:
            order.corrected_at = timezone.now()
            fields.append("corrected_at")
            _event(
                order,
                by,
                kind="correction",
                previous=json.dumps({"report": previous}),
                note="تقرير جديد",
            )
        order.save(update_fields=fields)
        _audit(AuditLog.Action.UPDATE, order, by, "lab.report_attached", facility_id=order.lab_id)
    return order


def _missing_results(order: LabOrder) -> list[str]:
    """Tests without a result. An attached report counts as the result for all of them."""
    if order.report_id:
        return []
    return [i.test.name_ar for i in order.items.select_related("test") if not i.value]


def _tell_results(order: LabOrder, *, corrected: bool) -> None:
    lab = order.lab.name if order.lab else ""
    word = "عُدّلت نتائج" if corrected else "نتائج"
    _tell_patient(
        order,
        f"صحتي: {word} تحاليلك{_whose(order.patient)} من {lab} جاهزة. "
        "افتح «سجلي الطبي» في التطبيق لرؤيتها.",
        "نتائج التحاليل جاهزة" if not corrected else "عُدّلت نتائج التحاليل",
        f"{lab} — طلب {order.code}",
        "lab_ready",
    )
    doctor = order.doctor.user
    transaction.on_commit(
        lambda: push_to_account(
            doctor,
            "نتائج تحاليل جاهزة",
            f"{order.patient.full_name} — {lab}",
            {"kind": "lab_ready_doctor", "order": str(order.pk)},
        )
    )


def release(order: LabOrder, *, by: User) -> LabOrder:
    """Mark results ready: every test needs a value, or a report must be attached."""
    with transaction.atomic():
        order = LabOrder.objects.select_for_update().get(pk=order.pk)
        if order.status not in RESULT_STATUSES:
            raise LabError("لا يمكن إصدار النتائج في هذه المرحلة", "bad_transition", 409)
        missing = _missing_results(order)
        if missing:
            raise LabError("نتائج ناقصة: " + "، ".join(missing), "results_missing", 409)
        order.status = S.READY
        order.ready_at = timezone.now()
        order.save(update_fields=["status", "ready_at"])
        _event(order, by)
        _audit(AuditLog.Action.UPDATE, order, by, "lab.ready", facility_id=order.lab_id)
        _tell_results(order, corrected=False)
    return order


def correct(order: LabOrder, values: Mapping[int, object], *, by: User, reason: str) -> LabOrder:
    """Change results after release. The old values stay in the history."""
    reason = reason.strip()
    if len(reason) < 5:
        raise LabError("اكتب سبب تعديل النتيجة", "reason_required")
    with transaction.atomic():
        order = LabOrder.objects.select_for_update().get(pk=order.pk)
        if order.status != S.READY:
            raise LabError("التعديل متاح بعد إصدار النتائج فقط", "not_ready", 409)
        changed = _apply(order, values, by)
        if not changed:
            raise LabError("لم تتغير أي نتيجة", "no_change")
        if _missing_results(order):
            raise LabError("لا يمكن حذف نتيجة بعد إصدارها", "results_missing", 409)
        order.corrected_at = timezone.now()
        order.save(update_fields=["corrected_at"])
        _event(order, by, kind="correction", note=reason, previous=json.dumps(changed))
        _audit(AuditLog.Action.UPDATE, order, by, "lab.corrected", facility_id=order.lab_id)
        _tell_results(order, corrected=True)
    return order


# --- Who sees which orders --------------------------------------------------------------------


def for_patient_account(user: User) -> QuerySet[LabOrder]:
    return LabOrder.objects.filter(patient__in=access.patients_of(user))


def for_lab(lab: Facility) -> QuerySet[LabOrder]:
    """Orders this lab took, plus open orders whose patient chose it."""
    return LabOrder.objects.filter(lab=lab).exclude(status__in=(S.EXPIRED,))


def visible_to_doctor(doctor: StaffMembership, patient: Patient) -> QuerySet[LabOrder]:
    """Own orders always; other orders follow the record rules (facility, consent, emergency)."""
    info = access.doctor_access(doctor, patient)
    qs = LabOrder.objects.filter(patient=patient)
    if info.full:
        return qs
    if info.own_facility:
        return qs.filter(facility_id=doctor.facility_id)
    return qs.filter(doctor=doctor)


def with_details(qs: QuerySet[LabOrder]) -> QuerySet[LabOrder]:
    """Everything the order serializer reads, in a fixed number of queries."""
    return qs.select_related("patient", "doctor__user", "facility", "lab").prefetch_related(
        Prefetch("items", queryset=LabOrderItem.objects.select_related("test", "order")),
        "events",
    )
