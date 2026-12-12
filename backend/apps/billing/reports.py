"""Facility and admin reports, Excel export, and anonymized health statistics (SPEC §13).

Reports read counts and sums only, never medical text or names.
"""

import io
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Any

from django.db.models import Avg, Count, DurationField, ExpressionWrapper, F, Q, Sum
from django.db.models.functions import TruncDate, TruncMonth
from django.utils import timezone
from openpyxl import Workbook

from apps.accounts.models import User
from apps.booking.models import Appointment
from apps.facilities.models import Facility
from apps.labs.models import LabOrder
from apps.patients.models import Patient
from apps.pharmacy.models import Dispense, Prescription
from apps.records.models import Diagnosis

from .models import Invoice, InvoiceCommission, Payment, ServiceType, Subscription

MAX_DAYS = 366
MIN_CELL = 5  # health statistics: groups smaller than this are hidden
A = Appointment.Status


class ReportError(Exception):
    def __init__(self, message: str, code: str = "bad_range") -> None:
        super().__init__(message)
        self.message = message
        self.code = code


@dataclass(frozen=True)
class Period:
    start: date
    end: date  # inclusive


def period(raw_from: str | None, raw_to: str | None, *, today: date) -> Period:
    try:
        end = date.fromisoformat(raw_to) if raw_to else today
        start = date.fromisoformat(raw_from) if raw_from else end - timedelta(days=29)
    except ValueError:
        raise ReportError("تاريخ غير صحيح") from None
    if start > end:
        raise ReportError("تاريخ البداية بعد تاريخ النهاية")
    if (end - start).days >= MAX_DAYS:
        raise ReportError(f"المدة القصوى {MAX_DAYS} يومًا")
    return Period(start, end)


def _money(payments: Any) -> dict[str, Any]:
    ok = payments.filter(status=Payment.Status.SUCCEEDED)
    by_method = dict(ok.values_list("method").annotate(s=Sum("amount")).values_list("method", "s"))
    by_day = [
        {"day": row["day"].isoformat(), "amount": row["s"]}
        for row in ok.annotate(day=TruncDate("completed_at"))
        .values("day")
        .annotate(s=Sum("amount"))
        .order_by("day")
    ]
    return {
        "total": sum(by_method.values()),
        "cash": by_method.get(Payment.Method.CASH, 0),
        "wallet": by_method.get(Payment.Method.WALLET, 0),
        "by_day": by_day,
    }


def facility_summary(facility: Facility, p: Period) -> dict[str, Any]:
    days = Q(date__gte=p.start, date__lte=p.end)
    appointments = Appointment.objects.filter(days, facility=facility)
    counts = dict(appointments.values_list("status").annotate(n=Count("id")))
    waited = appointments.filter(checked_in_at__isnull=False, started_at__isnull=False).aggregate(
        avg=Avg(
            ExpressionWrapper(F("started_at") - F("checked_in_at"), output_field=DurationField())
        )
    )["avg"]
    invoices = Invoice.objects.filter(
        facility=facility, issued_at__date__gte=p.start, issued_at__date__lte=p.end
    )
    payments = Payment.objects.filter(
        invoice__facility=facility,
        completed_at__date__gte=p.start,
        completed_at__date__lte=p.end,
    )
    in_range = {"created_at__date__gte": p.start, "created_at__date__lte": p.end}
    rx_range = {"issued_at__date__gte": p.start, "issued_at__date__lte": p.end}
    return {
        "facility": {"id": facility.pk, "name": facility.name, "kind": facility.kind},
        "from": p.start.isoformat(),
        "to": p.end.isoformat(),
        "appointments": {
            "total": sum(counts.values()),
            "done": counts.get(A.DONE, 0),
            "no_show": counts.get(A.NO_SHOW, 0),
            "cancelled": counts.get(A.CANCELLED, 0),
            "average_wait_minutes": round(waited.total_seconds() / 60) if waited else None,
        },
        "invoices": {
            "issued": invoices.exclude(status=Invoice.Status.VOID).count(),
            "void": invoices.filter(status=Invoice.Status.VOID).count(),
            "billed": invoices.exclude(status=Invoice.Status.VOID).aggregate(s=Sum("total"))["s"]
            or 0,
            "outstanding": sum(
                i.total - i.paid
                for i in invoices.filter(
                    status__in=(Invoice.Status.ISSUED, Invoice.Status.PARTLY_PAID)
                ).only("total", "paid")
            ),
        },
        "payments": _money(payments),
        "lab_orders": {
            "ordered": LabOrder.objects.filter(facility=facility, **in_range).count(),
            "received": LabOrder.objects.filter(
                lab=facility, received_at__date__gte=p.start, received_at__date__lte=p.end
            ).count(),
        },
        "platform_fees": _fees_of(
            InvoiceCommission.objects.filter(
                facility=facility,
                invoice__issued_at__date__gte=p.start,
                invoice__issued_at__date__lte=p.end,
            ).exclude(invoice__status=Invoice.Status.VOID)
        ),
        "prescriptions": {
            "issued": Prescription.objects.filter(facility=facility, **rx_range).count(),
            "dispensed": Dispense.objects.filter(
                pharmacy=facility, at__date__gte=p.start, at__date__lte=p.end
            ).count(),
        },
    }


def admin_summary(p: Period) -> dict[str, Any]:
    by_kind: defaultdict[str, dict[str, int]] = defaultdict(dict)
    for row in Facility.objects.values("kind", "status").annotate(n=Count("id")):
        by_kind[row["kind"]][row["status"]] = row["n"]
    active = Subscription.objects.filter(starts_on__lte=p.end, ends_on__gte=p.end)
    payments = Payment.objects.filter(
        completed_at__date__gte=p.start, completed_at__date__lte=p.end
    )
    return {
        "from": p.start.isoformat(),
        "to": p.end.isoformat(),
        "facilities": dict(by_kind),
        "users": User.objects.count(),
        "patients": Patient.objects.count(),
        "appointments": Appointment.objects.filter(date__gte=p.start, date__lte=p.end).count(),
        "subscriptions": {
            "active": active.count(),
            "monthly_total": active.aggregate(s=Sum("monthly_price"))["s"] or 0,
            "without": Facility.objects.filter(status=Facility.Status.APPROVED)
            .exclude(subscriptions__in=active)
            .count(),
        },
        "payments": _money(payments),
    }


# --- Platform commission ---------------------------------------------------------------------


def _collected(c: InvoiceCommission) -> int:
    """The share of the commission on money actually received (paid / total, refunds included)."""
    total = c.invoice.total
    if total <= 0 or c.invoice.paid <= 0:
        return 0
    return min(c.amount, round(c.amount * c.invoice.paid / total))


def _fees_of(qs: Any) -> dict[str, int]:
    rows = list(qs.select_related("invoice").only("amount", "borne_by", "invoice"))
    return {
        "total": sum(c.amount for c in rows),
        "collected": sum(_collected(c) for c in rows),
        "from_patients": sum(c.amount for c in rows if c.borne_by == "patient"),
        "from_facility": sum(c.amount for c in rows if c.borne_by == "facility"),
    }


def commission_summary(p: Period, facility_id: int | None = None) -> dict[str, Any]:
    """The platform's earnings from issued, not voided invoices, by service, facility and month."""
    qs = (
        InvoiceCommission.objects.filter(
            invoice__issued_at__date__gte=p.start, invoice__issued_at__date__lte=p.end
        )
        .exclude(invoice__status=Invoice.Status.VOID)
        .select_related("invoice", "facility")
    )
    if facility_id:
        qs = qs.filter(facility_id=facility_id)
    rows = list(qs)
    labels = dict(ServiceType.choices)

    def blank() -> dict[str, int]:
        return {"invoices": 0, "billed": 0, "commission": 0, "collected": 0}

    by_service: dict[str, dict[str, int]] = {key: blank() for key in labels}
    by_facility: dict[int, dict[str, Any]] = {}
    by_month: dict[str, dict[str, int]] = {}
    for c in rows:
        got = _collected(c)
        issued = c.invoice.issued_at
        month = timezone.localtime(issued).strftime("%Y-%m") if issued else ""
        f = by_facility.setdefault(
            c.facility_id,
            {"id": c.facility_id, "name": c.facility.name, "kind": c.facility.kind, **blank()},
        )
        for bucket in (by_service[c.service_type], f, by_month.setdefault(month, blank())):
            bucket["invoices"] += 1
            bucket["billed"] += c.base
            bucket["commission"] += c.amount
            bucket["collected"] += got
    return {
        "from": p.start.isoformat(),
        "to": p.end.isoformat(),
        "totals": {
            "invoices": len(rows),
            "billed": sum(c.base for c in rows),
            "commission": sum(c.amount for c in rows),
            "collected": sum(_collected(c) for c in rows),
            "from_patients": sum(c.amount for c in rows if c.borne_by == "patient"),
            "from_facility": sum(c.amount for c in rows if c.borne_by == "facility"),
        },
        "by_service": [
            {"service_type": key, "label": labels[key], **values}
            for key, values in by_service.items()
        ],
        "by_facility": sorted(by_facility.values(), key=lambda r: (-r["commission"], r["name"])),
        "by_month": [{"month": m, **v} for m, v in sorted(by_month.items())],
    }


def commission_excel(summary: dict[str, Any]) -> bytes:
    book = Workbook()
    sheet = book.create_sheet("الملخص", 0)
    del book[book.sheetnames[1]]
    sheet.sheet_view.rightToLeft = True
    t = summary["totals"]
    sheet.append(["أرباح منصة صحتي من العمولات"])
    sheet.append(["من", summary["from"], "إلى", summary["to"]])
    sheet.append([])
    for label, key in (
        ("عدد الفواتير", "invoices"),
        ("قيمة الفواتير قبل العمولة (ريال)", "billed"),
        ("العمولة المستحقة (ريال)", "commission"),
        ("العمولة على المبالغ المحصلة (ريال)", "collected"),
        ("يتحملها المرضى (ريال)", "from_patients"),
        ("تتحملها المنشآت (ريال)", "from_facility"),
    ):
        sheet.append([label, t[key]])
    sheet.column_dimensions["A"].width = 36
    sheet.column_dimensions["B"].width = 16
    head = ["عدد الفواتير", "قيمة الفواتير (ريال)", "العمولة (ريال)", "المحصل (ريال)"]
    keys = ("invoices", "billed", "commission", "collected")
    services = book.create_sheet("حسب الخدمة")
    services.sheet_view.rightToLeft = True
    services.append(["الخدمة", *head])
    for row in summary["by_service"]:
        services.append(_row([row["label"], *(row[k] for k in keys)]))
    facilities = book.create_sheet("حسب المنشأة")
    facilities.sheet_view.rightToLeft = True
    facilities.append(["المنشأة", *head])
    for row in summary["by_facility"]:
        facilities.append(_row([row["name"], *(row[k] for k in keys)]))
    months = book.create_sheet("حسب الشهر")
    months.sheet_view.rightToLeft = True
    months.append(["الشهر", *head])
    for row in summary["by_month"]:
        months.append(_row([row["month"], *(row[k] for k in keys)]))
    for ws in (services, facilities, months):
        ws.column_dimensions["A"].width = 30
    out = io.BytesIO()
    book.save(out)
    return out.getvalue()


def health_stats(p: Period, district_id: int | None = None) -> list[dict[str, Any]]:
    """Patients per district, month and diagnosis code. Groups under MIN_CELL are left out.

    The period is widened to whole months, so two overlapping ranges cannot be subtracted to
    reveal a group smaller than MIN_CELL.
    """
    start = p.start.replace(day=1)
    end = (p.end.replace(day=1) + timedelta(days=32)).replace(day=1) - timedelta(days=1)
    qs = Diagnosis.objects.filter(visit__visit_date__gte=start, visit__visit_date__lte=end).exclude(
        visit__facility__district__isnull=True
    )
    if district_id:
        qs = qs.filter(visit__facility__district_id=district_id)
    rows = (
        qs.annotate(month=TruncMonth("visit__visit_date"))
        .values(
            "visit__facility__district__name",
            "month",
            "code__code",
            "code__label_ar",
        )
        .annotate(patients=Count("visit__patient", distinct=True))
        .filter(patients__gte=MIN_CELL)
        .order_by("visit__facility__district__name", "month", "-patients", "code__code")
    )
    return [
        {
            "district": r["visit__facility__district__name"],
            "month": r["month"].strftime("%Y-%m"),
            "code": r["code__code"],
            "label": r["code__label_ar"],
            "patients": r["patients"],
        }
        for r in rows
    ]


# --- Excel ------------------------------------------------------------------------------------

LABELS = {
    "total": "المجموع",
    "done": "اكتملت",
    "no_show": "لم يحضر",
    "cancelled": "ملغاة",
    "average_wait_minutes": "متوسط الانتظار (دقيقة)",
    "issued": "صادرة",
    "void": "ملغاة",
    "billed": "قيمة الفواتير (ريال)",
    "outstanding": "غير المدفوع (ريال)",
    "cash": "نقدًا (ريال)",
    "wallet": "محفظة (ريال)",
    "ordered": "طُلبت",
    "received": "استُلمت",
    "dispensed": "صُرفت",
    "active": "نشطة",
    "monthly_total": "الإيراد الشهري (ريال)",
    "without": "منشآت بلا اشتراك",
    "collected": "على المبالغ المحصلة (ريال)",
    "from_patients": "يتحملها المرضى (ريال)",
    "from_facility": "تتحملها المنشأة (ريال)",
}
SECTIONS = {
    "appointments": "المواعيد",
    "invoices": "الفواتير",
    "payments": "المدفوعات",
    "lab_orders": "التحاليل",
    "prescriptions": "الوصفات",
    "platform_fees": "عمولة منصة صحتي",
    "subscriptions": "الاشتراكات",
}


def _safe(value: Any) -> Any:
    """Text that a spreadsheet would run as a formula is stored as plain text."""
    if isinstance(value, str) and value[:1] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + value
    return value


def _row(values: list[Any]) -> list[Any]:
    return [_safe(v) for v in values]


def to_excel(
    title: str, summary: dict[str, Any], extra: list[dict[str, Any]] | None = None
) -> bytes:
    book = Workbook()
    sheet = book.create_sheet("الملخص", 0)
    del book[book.sheetnames[1]]
    sheet.sheet_view.rightToLeft = True
    sheet.append(_row([title]))
    sheet.append(["من", summary["from"], "إلى", summary["to"]])
    for key, section in SECTIONS.items():
        values = summary.get(key)
        if not isinstance(values, dict):
            continue
        sheet.append([])
        sheet.append([section])
        for name, value in values.items():
            if isinstance(value, list | dict):
                continue
            sheet.append([LABELS.get(name, name), value if value is not None else "—"])
    sheet.column_dimensions["A"].width = 28
    sheet.column_dimensions["B"].width = 16
    by_day = summary.get("payments", {}).get("by_day", [])
    if by_day:
        days = book.create_sheet("الإيراد اليومي")
        days.sheet_view.rightToLeft = True
        days.append(["اليوم", "المبلغ (ريال)"])
        for row in by_day:
            days.append([row["day"], row["amount"]])
    if extra is not None:
        stats = book.create_sheet("إحصاءات صحية")
        stats.sheet_view.rightToLeft = True
        stats.append(["المديرية", "الشهر", "الرمز", "التشخيص", "عدد المرضى"])
        for row in extra:
            stats.append(
                _row([row["district"], row["month"], row["code"], row["label"], row["patients"]])
            )
    out = io.BytesIO()
    book.save(out)
    return out.getvalue()
