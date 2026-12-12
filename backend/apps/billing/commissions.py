"""The platform's commission on each invoice (SPEC §15).

Which rule applies: the facility's own rule for the invoice's service type if one is in force
on the day, otherwise the platform default for that type, otherwise none (no commission).

amount = round(base × percent / 100) + fixed fee, capped at the maximum when one is set.
base = the invoice lines without the platform fee line (discount lines included).

Borne by the facility: the invoice does not change; the amount is the platform's share of it.
Borne by the patient: a "platform service fee" line is added to the invoice.
The amount is fixed when the invoice is issued and kept with it; a voided invoice owes nothing.
"""

from dataclasses import dataclass
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from django.db import IntegrityError, transaction
from django.db.models import Q, QuerySet
from django.utils import timezone

from apps.accounts.models import User
from apps.audit.models import AuditLog
from apps.audit.service import record
from apps.facilities.models import Facility

from .models import MAX_YER, CommissionRule, Invoice, InvoiceCommission, InvoiceLine, ServiceType

FEE_LINE = "رسوم خدمة منصة صحتي"
B = CommissionRule.BorneBy


class CommissionError(Exception):
    def __init__(self, message: str, code: str, status: int = 400) -> None:
        super().__init__(message)
        self.message = message
        self.code = code
        self.status = status


def service_type_of(invoice: Invoice) -> str:
    kind = invoice.facility.kind
    if invoice.lab_order_id is not None or kind == Facility.Kind.LAB:
        return ServiceType.LAB
    if kind == Facility.Kind.PHARMACY:
        return ServiceType.PHARMACY
    if invoice.appointment_id is not None:
        return ServiceType.BOOKING
    return ServiceType.CLINIC_SERVICE


def in_force(on: date) -> Q:
    return Q(effective_from__lte=on) & (Q(ends_on__isnull=True) | Q(ends_on__gte=on))


def rule_for(facility_id: int, service_type: str, on: date) -> CommissionRule | None:
    rules = CommissionRule.objects.filter(in_force(on), service_type=service_type)
    return (
        rules.filter(facility_id=facility_id).order_by("-effective_from", "-id").first()
        or rules.filter(facility__isnull=True).order_by("-effective_from", "-id").first()
    )


def amount_for(base: int, percent: Decimal, fixed_fee: int, max_fee: int | None) -> int:
    if base <= 0:
        return 0
    cut = (Decimal(base) * percent / 100).quantize(Decimal(1), rounding=ROUND_HALF_UP)
    amount = int(cut) + fixed_fee
    if max_fee is not None:
        amount = min(amount, max_fee)
    return max(0, min(amount, MAX_YER))


@dataclass(frozen=True)
class Terms:
    rule: CommissionRule | None
    base: int
    amount: int

    @property
    def borne_by(self) -> str:
        return self.rule.borne_by if self.rule else B.FACILITY


def apply(invoice: Invoice, *, on: date | None = None) -> Terms:
    """Set the invoice's service type, fee line and total from the rule in force.

    Call inside the transaction that saves or issues the invoice.
    """
    on = on or timezone.localdate()
    invoice.service_type = service_type_of(invoice)
    invoice.lines.filter(is_platform_fee=True).delete()
    base = sum(line.total for line in invoice.lines.all())
    rule = rule_for(invoice.facility_id, invoice.service_type, on)
    amount = amount_for(base, rule.percent, rule.fixed_fee, rule.max_fee) if rule else 0
    total = base
    if rule is not None and rule.borne_by == B.PATIENT and amount > 0:
        InvoiceLine.objects.create(
            invoice=invoice,
            description=FEE_LINE,
            quantity=1,
            unit_price=amount,
            total=amount,
            is_platform_fee=True,
        )
        total += amount
    invoice.total = total
    invoice.save(update_fields=["service_type", "total"])
    return Terms(rule, base, amount)


def fix(invoice: Invoice, terms: Terms) -> InvoiceCommission:
    """Keep the terms with an invoice being issued."""
    rule = terms.rule
    return InvoiceCommission.objects.create(
        invoice=invoice,
        facility_id=invoice.facility_id,
        service_type=invoice.service_type,
        rule=rule,
        base=terms.base,
        percent=rule.percent if rule else Decimal(0),
        fixed_fee=rule.fixed_fee if rule else 0,
        max_fee=rule.max_fee if rule else None,
        borne_by=terms.borne_by,
        amount=terms.amount,
    )


# --- Admin: rules ----------------------------------------------------------------------------


def state(rule: CommissionRule, today: date) -> str:
    if rule.effective_from > today:
        return "upcoming"
    if rule.ends_on is not None and rule.ends_on < today:
        return "ended"
    return "active"


def create_rule(data: dict[str, Any], *, by: User) -> CommissionRule:
    today = timezone.localdate()
    if data["effective_from"] < today:
        raise CommissionError(
            "لا يمكن أن يبدأ السريان قبل اليوم؛ الفواتير السابقة تحتفظ بعمولتها",
            "past_start",
        )
    max_fee = data.get("max_fee")
    if max_fee is not None and max_fee < data.get("fixed_fee", 0):
        raise CommissionError("الحد الأقصى أقل من الرسوم الثابتة", "bad_max")
    try:
        with transaction.atomic():
            rule = CommissionRule.objects.create(created_by=by, **data)
    except IntegrityError:
        raise CommissionError(
            "توجد قاعدة لهذه الخدمة تبدأ في نفس اليوم؛ احذفها أو اختر تاريخًا آخر",
            "duplicate_start",
            409,
        ) from None
    record(
        AuditLog.Action.CREATE,
        actor=by,
        target=rule,
        facility_id=rule.facility_id,
        event="commission.rule_created",
        service_type=rule.service_type,
        percent=str(rule.percent),
        fixed_fee=rule.fixed_fee,
        borne_by=rule.borne_by,
    )
    return rule


def end_rule(rule: CommissionRule, *, by: User, on: date | None = None) -> CommissionRule:
    """Stop a rule after the given day (default today)."""
    today = timezone.localdate()
    on = on or today
    if rule.ends_on is not None and rule.ends_on < today:
        raise CommissionError("القاعدة منتهية من قبل", "already_ended", 409)
    if on < today or on < rule.effective_from:
        raise CommissionError("تاريخ الإيقاف غير صحيح", "bad_end")
    rule.ends_on = on
    rule.save(update_fields=["ends_on"])
    record(
        AuditLog.Action.UPDATE,
        actor=by,
        target=rule,
        facility_id=rule.facility_id,
        event="commission.rule_ended",
        ends_on=on.isoformat(),
    )
    return rule


def delete_rule(rule: CommissionRule, *, by: User) -> None:
    """Only a rule that has not started yet can be deleted; started rules are history."""
    if rule.effective_from <= timezone.localdate():
        raise CommissionError("القاعدة بدأت؛ يمكن إيقافها فقط", "started", 409)
    record(
        AuditLog.Action.DELETE,
        actor=by,
        target=rule,
        facility_id=rule.facility_id,
        event="commission.rule_deleted",
    )
    rule.delete()


def effective(facility_id: int | None, on: date) -> list[dict[str, Any]]:
    """For each service type: the rule in force and where it comes from."""
    rows = []
    for value, label in ServiceType.choices:
        rule = (
            rule_for(facility_id, value, on)
            if facility_id
            else CommissionRule.objects.filter(
                in_force(on), service_type=value, facility__isnull=True
            )
            .order_by("-effective_from", "-id")
            .first()
        )
        source = "none" if rule is None else ("facility" if rule.facility_id else "default")
        rows.append({"service_type": value, "label": label, "source": source, "rule": rule})
    return rows


def rules(facility: str | None) -> QuerySet[CommissionRule]:
    qs = CommissionRule.objects.select_related("facility", "created_by")
    if facility == "default":
        return qs.filter(facility__isnull=True)
    if facility and facility.isdigit():
        return qs.filter(facility_id=int(facility))
    if facility == "overrides":
        return qs.filter(facility__isnull=False)
    return qs
