"""Invoices and payments (SPEC Phase 7, §13). Every change to money lives here.

draft → issued → partly_paid → paid
void: by the owner, from draft, or from issued before any payment
"""

from collections.abc import Iterable, Mapping
from typing import Any

from django.db import transaction
from django.db.models import QuerySet, Sum
from django.utils import timezone

from apps.accounts.models import User
from apps.audit.models import AuditLog
from apps.audit.service import record
from apps.booking.models import Appointment
from apps.facilities.models import Facility, Service
from apps.labs.models import LabOrder
from apps.patients.models import Patient
from apps.records import access
from apps.staff.models import Role, StaffMembership

from . import commissions
from .models import MAX_YER, Invoice, InvoiceCounter, InvoiceLine, Payment

S = Invoice.Status
MAX_LINES = 50
OPEN = (S.ISSUED, S.PARTLY_PAID)
BILLING_ROLES = (Role.OWNER, Role.RECEPTIONIST, Role.LAB_STAFF, Role.PHARMACIST)


class BillingError(Exception):
    def __init__(self, message: str, code: str, status: int = 400) -> None:
        super().__init__(message)
        self.message = message
        self.code = code
        self.status = status


def is_owner(user: User, facility: Facility) -> bool:
    return StaffMembership.objects.filter(
        user=user, facility=facility, role=Role.OWNER, is_active=True
    ).exists()


def _audit(action: str, invoice: Invoice, by: User | None, event: str, **extra: Any) -> None:
    record(
        action,
        actor=by,
        target=invoice,
        facility_id=invoice.facility_id,
        patient_id=invoice.patient_id,
        event=event,
        **extra,
    )


# --- Drafts -----------------------------------------------------------------------------------


def _clean_lines(
    facility: Facility, rows: Iterable[Mapping[str, Any]], *, owner: bool
) -> list[InvoiceLine]:
    # The platform fee line is the server's to add; a client sending it back is ignored.
    rows = [
        row
        for row in rows
        if not row.get("is_platform_fee")
        and not (not row.get("service") and (row.get("description") or "") == commissions.FEE_LINE)
    ]
    if not rows:
        raise BillingError("أضف بندًا واحدًا على الأقل", "no_lines")
    if len(rows) > MAX_LINES:
        raise BillingError(f"الحد الأقصى {MAX_LINES} بندًا", "too_many_lines")
    lines = []
    for row in rows:
        service = None
        if row.get("service"):
            service = Service.objects.filter(
                pk=row["service"], facility=facility, is_active=True
            ).first()
            if service is None:
                raise BillingError("الخدمة غير موجودة في منشأتك", "bad_service")
        description = (row.get("description") or (service.name if service else "")).strip()
        price = row.get("unit_price")
        if price is None:
            if service is None:
                raise BillingError("اكتب سعر البند", "no_price")
            price = service.price_yer
        price = int(price)
        quantity = int(row.get("quantity") or 1)
        if not description:
            raise BillingError("اكتب وصف البند", "no_description")
        if not 1 <= quantity <= 999 or abs(price) > MAX_YER:
            raise BillingError("كمية أو سعر غير صحيح", "bad_amount")
        if price < 0 and not owner:
            raise BillingError("الخصم لمالك المنشأة فقط", "discount_owner_only", 403)
        lines.append(
            InvoiceLine(
                description=description[:200],
                quantity=quantity,
                unit_price=price,
                total=price * quantity,
                service=service,
            )
        )
    if sum(line.total for line in lines) <= 0:
        raise BillingError("مجموع الفاتورة يجب أن يكون أكبر من صفر", "bad_total")
    return lines


def _customer(
    facility: Facility, patient: Patient | None, name: str, phone: str
) -> tuple[str, str]:
    if patient is not None:
        account = access.account_for(patient)
        return patient.full_name, (account.phone if account else "") or patient.phone
    if not name.strip():
        raise BillingError("اكتب اسم العميل", "no_customer")
    return name.strip()[:150], phone.strip()[:16]


def suggested_lines(
    facility: Facility, *, appointment: Appointment | None, lab_order: LabOrder | None
) -> list[dict[str, Any]]:
    """Lines to start a draft from: the booked service, or the lab order's fixed prices."""
    service = appointment.service if appointment is not None else None
    if service is not None:
        return [{"service": service.pk, "description": service.name, "quantity": 1}]
    if lab_order is not None:
        return [
            {"description": item.test.name_ar, "quantity": 1, "unit_price": int(item.price)}
            for item in lab_order.items.select_related("test")
            if item.price is not None
        ]
    return []


def save_draft(
    facility: Facility,
    *,
    by: User,
    lines: Iterable[Mapping[str, Any]],
    patient: Patient | None = None,
    customer_name: str = "",
    customer_phone: str = "",
    appointment: Appointment | None = None,
    lab_order: LabOrder | None = None,
    invoice: Invoice | None = None,
) -> Invoice:
    if invoice is not None and invoice.status != S.DRAFT:
        raise BillingError("لا يمكن تعديل فاتورة صادرة", "not_draft", 409)
    if appointment is not None and appointment.facility_id != facility.pk:
        raise BillingError("الموعد لا يخص منشأتك", "bad_appointment")
    if lab_order is not None and (
        lab_order.lab_id != facility.pk or lab_order.status in ("ordered", "cancelled", "expired")
    ):
        raise BillingError("طلب التحاليل لا يخص مختبرك", "bad_lab_order")
    for linked in (appointment, lab_order):
        if linked is not None and patient is not None and linked.patient_id != patient.pk:
            raise BillingError("المريض لا يطابق الموعد أو الطلب", "bad_patient")
    linked_to = appointment or lab_order
    if patient is None and linked_to is not None:
        patient = linked_to.patient
    built = _clean_lines(facility, lines, owner=is_owner(by, facility))
    name, phone = _customer(facility, patient, customer_name, customer_phone)
    with transaction.atomic():
        if invoice is None:
            invoice = Invoice(facility=facility, created_by=by)
        invoice.patient = patient
        invoice.customer_name = name
        invoice.customer_phone = phone
        invoice.appointment = appointment
        invoice.lab_order = lab_order
        invoice.total = sum(line.total for line in built)
        invoice.save()
        invoice.lines.all().delete()
        for line in built:
            line.invoice = invoice
        InvoiceLine.objects.bulk_create(built)
        commissions.apply(invoice)
        _audit(AuditLog.Action.UPDATE, invoice, by, "invoice.draft_saved")
    return invoice


# --- Issue and void ---------------------------------------------------------------------------


def _next_number(facility: Facility, year: int) -> str:
    counter, _ = InvoiceCounter.objects.get_or_create(facility=facility, year=year)
    counter = InvoiceCounter.objects.select_for_update().get(pk=counter.pk)
    counter.last += 1
    counter.save(update_fields=["last"])
    return f"{facility.pk}-{year}-{counter.last:06d}"


def issue(invoice: Invoice, *, by: User) -> Invoice:
    with transaction.atomic():
        invoice = Invoice.objects.select_for_update().get(pk=invoice.pk)
        if invoice.status != S.DRAFT:
            raise BillingError("الفاتورة صادرة من قبل", "not_draft", 409)
        now = timezone.now()
        terms = commissions.apply(invoice, on=timezone.localdate(now))
        commissions.fix(invoice, terms)
        invoice.number = _next_number(invoice.facility, timezone.localdate(now).year)
        invoice.status = S.ISSUED
        invoice.issued_at = now
        invoice.issued_by = by
        invoice.save(update_fields=["number", "status", "issued_at", "issued_by"])
        _audit(
            AuditLog.Action.UPDATE,
            invoice,
            by,
            "invoice.issued",
            number=invoice.number,
            commission=terms.amount,
        )
    return invoice


def void(invoice: Invoice, *, by: User, reason: str) -> Invoice:
    if not is_owner(by, invoice.facility):
        raise BillingError("إلغاء الفواتير لمالك المنشأة فقط", "owner_only", 403)
    if not reason.strip():
        raise BillingError("اكتب سبب الإلغاء", "no_reason")
    with transaction.atomic():
        invoice = Invoice.objects.select_for_update().get(pk=invoice.pk)
        if invoice.status not in (S.DRAFT, S.ISSUED) or invoice.paid != 0:
            raise BillingError("لا يمكن إلغاء فاتورة عليها مدفوعات", "not_voidable", 409)
        invoice.status = S.VOID
        invoice.void_reason = reason.strip()[:300]
        invoice.save(update_fields=["status", "void_reason"])
        _audit(AuditLog.Action.UPDATE, invoice, by, "invoice.voided")
    return invoice


# --- Payments ---------------------------------------------------------------------------------


def _settle(invoice: Invoice) -> None:
    """Recompute what was paid from succeeded payments; call inside the invoice's lock."""
    paid = (
        invoice.payments.filter(status=Payment.Status.SUCCEEDED).aggregate(s=Sum("amount"))["s"]
        or 0
    )
    invoice.paid = paid
    invoice.status = S.PAID if paid >= invoice.total else S.PARTLY_PAID if paid > 0 else S.ISSUED
    invoice.save(update_fields=["paid", "status"])


def _receipt_number(invoice: Invoice) -> str:
    n = invoice.payments.exclude(receipt_number="").count() + 1
    return f"{invoice.number}-R{n}"


def record_cash(invoice: Invoice, amount: int, *, by: User, note: str = "") -> Payment:
    with transaction.atomic():
        invoice = Invoice.objects.select_for_update().get(pk=invoice.pk)
        if invoice.status not in OPEN:
            raise BillingError("الفاتورة غير مفتوحة للدفع", "not_open", 409)
        if amount <= 0 or amount > invoice.balance:
            raise BillingError(f"المبلغ يجب أن يكون بين 1 و{invoice.balance} ريال", "bad_amount")
        payment = Payment.objects.create(
            invoice=invoice,
            amount=amount,
            method=Payment.Method.CASH,
            status=Payment.Status.SUCCEEDED,
            note=note.strip()[:300],
            receipt_number=_receipt_number(invoice),
            received_by=by,
            completed_at=timezone.now(),
        )
        _settle(invoice)
        _audit(AuditLog.Action.CREATE, invoice, by, "invoice.paid_cash", amount=amount)
    return payment


def refund(invoice: Invoice, amount: int, *, by: User, reason: str) -> Payment:
    if not is_owner(by, invoice.facility):
        raise BillingError("الاسترداد لمالك المنشأة فقط", "owner_only", 403)
    if not reason.strip():
        raise BillingError("اكتب سبب الاسترداد", "no_reason")
    with transaction.atomic():
        invoice = Invoice.objects.select_for_update().get(pk=invoice.pk)
        if amount <= 0 or amount > invoice.paid:
            raise BillingError(f"يمكن استرداد حتى {invoice.paid} ريال", "bad_amount")
        payment = Payment.objects.create(
            invoice=invoice,
            amount=-amount,
            method=Payment.Method.CASH,
            status=Payment.Status.SUCCEEDED,
            note=reason.strip()[:300],
            receipt_number=_receipt_number(invoice),
            received_by=by,
            completed_at=timezone.now(),
        )
        _settle(invoice)
        _audit(AuditLog.Action.CREATE, invoice, by, "invoice.refunded", amount=amount)
    return payment


# --- Who sees what ----------------------------------------------------------------------------


def for_patient_account(user: User) -> QuerySet[Invoice]:
    """Issued invoices of the account and its family; drafts are the facility's business."""
    return Invoice.objects.filter(patient__in=access.patients_of(user)).exclude(status=S.DRAFT)


def with_details(qs: QuerySet[Invoice]) -> QuerySet[Invoice]:
    return qs.select_related("facility", "facility__district", "patient").prefetch_related(
        "lines", "payments"
    )
