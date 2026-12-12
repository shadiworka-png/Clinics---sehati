"""Settling the platform's commission with each facility (SPEC §15).

Each facility has its own terms, as negotiated: how often it is billed (weekly, monthly,
quarterly or by hand), how it pays, and how many days it has to pay.

A statement takes every commission of the facility not yet on a statement whose invoice was
issued up to the statement's last day (late ones are never lost, never counted twice).
Payments are recorded against a statement until it is paid.
"""

from datetime import date, timedelta
from typing import Any

from django.db import transaction
from django.db.models import Count, Min, Q, Sum
from django.utils import timezone

from apps.accounts.models import User
from apps.audit.models import AuditLog
from apps.audit.service import record
from apps.facilities.models import Facility

from .commissions import CommissionError
from .models import (
    Invoice,
    InvoiceCommission,
    SettlementPayment,
    SettlementStatement,
    SettlementTerms,
)

P = SettlementTerms.Period
S = SettlementStatement.Status
FRIDAY = 4  # the Yemeni week runs Saturday to Friday


def terms_for(facility: Facility) -> SettlementTerms:
    """The facility's terms, or the defaults (monthly, cash, 7 days) if none were agreed."""
    found = SettlementTerms.objects.filter(facility=facility).first()
    return found or SettlementTerms(facility=facility)


def save_terms(facility: Facility, data: dict[str, Any], *, by: User) -> SettlementTerms:
    terms, _ = SettlementTerms.objects.update_or_create(
        facility=facility, defaults={**data, "updated_by": by}
    )
    record(
        AuditLog.Action.UPDATE,
        actor=by,
        target=terms,
        facility_id=facility.pk,
        event="settlement.terms_saved",
        period=terms.period,
        method=terms.method,
        due_days=terms.due_days,
    )
    return terms


def last_closed_day(period: str, today: date) -> date:
    """The last day of the latest period that has fully ended before today."""
    yesterday = today - timedelta(days=1)
    if period == P.WEEKLY:
        return yesterday - timedelta(days=(yesterday.weekday() - FRIDAY) % 7)
    first_of_month = today.replace(day=1)
    if period == P.QUARTERLY:
        quarter_start = first_of_month.replace(month=(today.month - 1) // 3 * 3 + 1)
        return quarter_start - timedelta(days=1)
    if period == P.MONTHLY:
        return first_of_month - timedelta(days=1)
    return yesterday


def unbilled(facility_id: int | None = None, until: date | None = None) -> Any:
    qs = InvoiceCommission.objects.filter(statement__isnull=True, amount__gt=0).exclude(
        invoice__status=Invoice.Status.VOID
    )
    if facility_id is not None:
        qs = qs.filter(facility_id=facility_id)
    if until is not None:
        qs = qs.filter(invoice__issued_at__date__lte=until)
    return qs


def create_statement(
    facility: Facility, *, by: User, until: date | None = None
) -> SettlementStatement:
    today = timezone.localdate()
    terms = terms_for(facility)
    until = until or last_closed_day(terms.period, today)
    if until > today:
        raise CommissionError("لا يمكن إصدار كشف لفترة لم تنتهِ بعد", "future_end")
    with transaction.atomic():
        Facility.objects.select_for_update().get(pk=facility.pk)
        rows = unbilled(facility.pk, until).select_for_update(of=("self",))
        ids = list(rows.values_list("id", flat=True))
        if not ids:
            raise CommissionError("لا توجد عمولات غير مفوترة حتى هذا التاريخ", "nothing_due")
        picked = InvoiceCommission.objects.filter(id__in=ids)
        sums = picked.aggregate(
            amount=Sum("amount"),
            billed=Sum("base"),
            n=Count("id"),
            first=Min("invoice__issued_at"),
        )
        previous = SettlementStatement.objects.filter(facility=facility).order_by("-id").first()
        start = (
            previous.period_end + timedelta(days=1)
            if previous is not None
            else timezone.localtime(sums["first"]).date()
        )
        start = min(start, timezone.localtime(sums["first"]).date())
        count = SettlementStatement.objects.filter(facility=facility).count() + 1
        statement = SettlementStatement.objects.create(
            facility=facility,
            number=f"S-{facility.pk}-{count:04d}",
            period_start=start,
            period_end=until,
            invoices=sums["n"],
            billed=max(0, sums["billed"] or 0),
            amount=sums["amount"] or 0,
            method=terms.method,
            due_on=today + timedelta(days=terms.due_days),
            created_by=by,
        )
        picked.update(statement=statement)
        record(
            AuditLog.Action.CREATE,
            actor=by,
            target=statement,
            facility_id=facility.pk,
            event="settlement.statement_created",
            amount=statement.amount,
        )
    return statement


def generate_due(*, by: User) -> list[SettlementStatement]:
    """A statement for each facility whose agreed period has ended and has commission due.

    Facilities on manual terms are left for the admin to bill by hand.
    """
    today = timezone.localdate()
    made = []
    facility_ids = unbilled().values_list("facility_id", flat=True).distinct()
    for facility in Facility.objects.filter(pk__in=facility_ids).order_by("pk"):
        terms = terms_for(facility)
        if terms.period == P.MANUAL:
            continue
        until = last_closed_day(terms.period, today)
        if unbilled(facility.pk, until).exists():
            made.append(create_statement(facility, by=by, until=until))
    return made


def record_payment(
    statement: SettlementStatement,
    *,
    by: User,
    amount: int,
    method: str,
    paid_on: date,
    reference: str = "",
    note: str = "",
) -> SettlementPayment:
    if paid_on > timezone.localdate():
        raise CommissionError("تاريخ الدفع في المستقبل", "future_payment")
    with transaction.atomic():
        statement = SettlementStatement.objects.select_for_update().get(pk=statement.pk)
        if amount <= 0 or amount > statement.balance:
            raise CommissionError(
                f"المبلغ يجب أن يكون بين 1 و{statement.balance} ريال", "bad_amount"
            )
        payment = SettlementPayment.objects.create(
            statement=statement,
            amount=amount,
            method=method,
            paid_on=paid_on,
            reference=reference.strip()[:64],
            note=note.strip()[:300],
            recorded_by=by,
        )
        statement.paid += amount
        statement.status = S.PAID if statement.paid >= statement.amount else S.PARTLY_PAID
        statement.save(update_fields=["paid", "status"])
        record(
            AuditLog.Action.CREATE,
            actor=by,
            target=statement,
            facility_id=statement.facility_id,
            event="settlement.paid",
            amount=amount,
            method=method,
        )
    return payment


def overview() -> list[dict[str, Any]]:
    """Per facility: commission not yet billed, what is owed on statements, and overdue."""
    today = timezone.localdate()
    pending = dict(
        unbilled()
        .values_list("facility_id")
        .annotate(s=Sum("amount"))
        .values_list("facility_id", "s")
    )
    open_ = SettlementStatement.objects.exclude(status=S.PAID)
    owed: dict[int, dict[str, int]] = {}
    for row in open_.values("facility_id").annotate(
        total=Sum("amount"),
        got=Sum("paid"),
        n=Count("id"),
        overdue=Sum("amount", filter=Q(due_on__lt=today)),
        overdue_paid=Sum("paid", filter=Q(due_on__lt=today)),
    ):
        owed[row["facility_id"]] = {
            "owed": (row["total"] or 0) - (row["got"] or 0),
            "open_statements": row["n"],
            "overdue": (row["overdue"] or 0) - (row["overdue_paid"] or 0),
        }
    ids = (
        set(pending)
        | set(owed)
        | set(SettlementTerms.objects.values_list("facility_id", flat=True))
    )
    terms = {t.facility_id: t for t in SettlementTerms.objects.filter(facility_id__in=ids)}
    rows = []
    for facility in Facility.objects.filter(pk__in=ids).order_by("name"):
        t = terms.get(facility.pk) or SettlementTerms(facility=facility)
        rows.append(
            {
                "facility": {"id": facility.pk, "name": facility.name, "kind": facility.kind},
                "terms": {
                    "agreed": facility.pk in terms,
                    "period": t.period,
                    "period_label": t.get_period_display(),
                    "method": t.method,
                    "method_label": t.get_method_display(),
                    "due_days": t.due_days,
                    "payment_details": t.payment_details,
                    "note": t.note,
                },
                "unbilled": pending.get(facility.pk, 0),
                "owed": owed.get(facility.pk, {}).get("owed", 0),
                "open_statements": owed.get(facility.pk, {}).get("open_statements", 0),
                "overdue": owed.get(facility.pk, {}).get("overdue", 0),
            }
        )
    return rows
