"""Settling the platform's commission with each facility, on terms agreed per facility."""

from datetime import date, timedelta
from decimal import Decimal

import pytest
from django.utils import timezone

from apps.billing import invoices, settlements
from apps.billing.models import (
    CommissionRule,
    InvoiceCommission,
    ServiceType,
    SettlementStatement,
)
from conftest import client_for, make_user

from .test_billing import World

pytestmark = pytest.mark.django_db
ADMIN = "/api/v1/admin"


def setup_world() -> World:
    w = World()
    CommissionRule.objects.create(
        service_type=ServiceType.BOOKING,
        percent=Decimal("10"),
        effective_from=timezone.localdate(),
        created_by=make_user(),
    )
    return w


@pytest.mark.parametrize(
    ("period", "today", "expected"),
    [
        ("monthly", date(2026, 12, 13), date(2026, 11, 30)),
        ("monthly", date(2026, 1, 1), date(2025, 12, 31)),
        ("quarterly", date(2026, 12, 13), date(2026, 9, 30)),
        ("quarterly", date(2026, 4, 1), date(2026, 3, 31)),
        ("weekly", date(2026, 12, 13), date(2026, 12, 11)),  # Sunday → last Friday
        ("weekly", date(2026, 12, 12), date(2026, 12, 11)),  # Saturday → yesterday
        ("weekly", date(2026, 12, 11), date(2026, 12, 4)),  # Friday → the Friday before
        ("manual", date(2026, 12, 13), date(2026, 12, 12)),
    ],
)
def test_last_closed_day(period: str, today: date, expected: date) -> None:
    assert settlements.last_closed_day(period, today) == expected


def test_terms_statement_and_payments_by_admin() -> None:
    w = setup_world()
    first, second = w.issued(), w.issued()
    voided = w.issued()
    invoices.void(voided, by=w.owner, reason="خطأ")
    admin = client_for(make_user(is_platform_admin=True))
    today = timezone.localdate()

    default = admin.get(f"{ADMIN}/settlement-terms/{w.clinic.pk}/").json()
    assert (default["period"], default["method"], default["due_days"]) == ("monthly", "cash", 7)
    saved = admin.put(
        f"{ADMIN}/settlement-terms/{w.clinic.pk}/",
        {
            "period": "manual",
            "method": "remittance",
            "due_days": 10,
            "payment_details": "صرافة النجم - تعز",
            "note": "اتفاق مع المالك",
        },
        format="json",
    )
    assert saved.status_code == 200, saved.json()
    assert saved.json()["method_label"] == "حوالة عبر صرافة"

    overview = admin.get(f"{ADMIN}/settlements/overview/").json()
    row = next(r for r in overview if r["facility"]["id"] == w.clinic.pk)
    assert (row["unbilled"], row["owed"], row["terms"]["agreed"]) == (600, 0, True)

    # Manual terms: generate-all skips the facility; the admin bills it by hand.
    assert admin.post(f"{ADMIN}/settlements/generate/").json()["created"] == 0
    future = {"facility": w.clinic.pk, "until": (today + timedelta(days=1)).isoformat()}
    assert admin.post(f"{ADMIN}/settlements/", future, format="json").json()["code"] == (
        "future_end"
    )
    made = admin.post(
        f"{ADMIN}/settlements/",
        {"facility": w.clinic.pk, "until": today.isoformat()},
        format="json",
    )
    assert made.status_code == 201, made.json()
    st = made.json()
    assert (st["invoices"], st["billed"], st["amount"], st["status"]) == (2, 6000, 600, "open")
    assert st["method"] == "remittance"
    assert st["due_on"] == (today + timedelta(days=10)).isoformat()
    assert st["number"] == f"S-{w.clinic.pk}-0001"
    assert set(
        InvoiceCommission.objects.filter(statement_id=st["id"]).values_list("invoice_id", flat=True)
    ) == {first.pk, second.pk}
    # Nothing left to bill: never counted twice.
    again = admin.post(f"{ADMIN}/settlements/", {"facility": w.clinic.pk}, format="json")
    assert again.json()["code"] == "nothing_due"

    pay = f"{ADMIN}/settlements/{st['id']}/payments/"
    body = {"amount": 400, "method": "remittance", "paid_on": today.isoformat(), "reference": "H-1"}
    part = admin.post(pay, body, format="json").json()
    assert (part["paid"], part["balance"], part["status"]) == (400, 200, "partly_paid")
    assert admin.post(pay, {**body, "amount": 500}, format="json").json()["code"] == "bad_amount"
    later = {**body, "paid_on": (today + timedelta(days=2)).isoformat()}
    assert admin.post(pay, later, format="json").json()["code"] == "future_payment"
    done = admin.post(pay, {**body, "amount": 200}, format="json").json()
    assert (done["status"], len(done["payments"])) == ("paid", 2)
    assert admin.get(f"{ADMIN}/settlements/?status=unpaid").json()["count"] == 0

    # A later invoice goes on the next statement, starting the day after.
    w.issued()
    nxt = settlements.create_statement(w.clinic, by=w.owner, until=today)
    assert nxt.amount == 300
    assert nxt.number.endswith("-0002")

    # The owner sees terms and statements, read-only; other roles don't.
    mine = client_for(w.owner).get(f"/api/v1/facilities/{w.clinic.pk}/settlements/").json()
    assert mine["terms"]["payment_details"] == "صرافة النجم - تعز"
    assert [s["number"] for s in mine["statements"]] == [nxt.number, st["number"]]
    assert (
        client_for(w.desk).get(f"/api/v1/facilities/{w.clinic.pk}/settlements/").status_code == 403
    )
    assert client_for(w.owner).get(f"{ADMIN}/settlements/").status_code == 403
    assert client_for(w.owner).post(pay, body, format="json").status_code == 403


def test_generate_due_uses_each_facility_period() -> None:
    w = setup_world()
    invoice = w.issued()
    # Issued last month: a monthly facility is due now.
    last_month = timezone.now() - timedelta(days=timezone.localdate().day + 1)
    type(invoice).objects.filter(pk=invoice.pk).update(issued_at=last_month)
    w.issued()  # this month: stays for next time
    admin = make_user(is_platform_admin=True)
    made = settlements.generate_due(by=admin)
    assert [s.amount for s in made] == [300]
    assert settlements.unbilled(w.clinic.pk).count() == 1
    assert settlements.generate_due(by=admin) == []


def test_overdue_in_overview() -> None:
    w = setup_world()
    w.issued()
    st = settlements.create_statement(w.clinic, by=w.owner, until=timezone.localdate())
    SettlementStatement.objects.filter(pk=st.pk).update(
        due_on=timezone.localdate() - timedelta(days=1)
    )
    row = next(r for r in settlements.overview() if r["facility"]["id"] == w.clinic.pk)
    assert (row["owed"], row["overdue"], row["open_statements"]) == (300, 300, 1)
