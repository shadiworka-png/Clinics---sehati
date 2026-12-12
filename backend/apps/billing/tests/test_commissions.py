"""The platform's commission: rules, the amount on each invoice, and the earnings report."""

import io
from datetime import timedelta
from decimal import Decimal
from typing import Any

import pytest
from django.utils import timezone
from openpyxl import load_workbook

from apps.billing import commissions, invoices
from apps.billing.models import CommissionRule, Invoice, InvoiceCommission, ServiceType
from conftest import add_member, client_for, make_facility, make_user

from .test_billing import World

pytestmark = pytest.mark.django_db
RULES = "/api/v1/admin/commission-rules/"


def rule(service_type: str = ServiceType.BOOKING, **extra: Any) -> CommissionRule:
    extra.setdefault("percent", Decimal("10"))
    extra.setdefault("effective_from", timezone.localdate())
    extra.setdefault("created_by", make_user())
    return CommissionRule.objects.create(service_type=service_type, **extra)


def admin() -> Any:
    return client_for(make_user(is_platform_admin=True))


@pytest.mark.parametrize(
    ("base", "percent", "fixed", "cap", "expected"),
    [
        (3000, "10", 0, None, 300),
        (3000, "2.5", 0, None, 75),
        (1001, "5", 0, None, 50),  # 50.05 rounds to 50
        (1010, "5", 0, None, 51),  # 50.5 rounds half up
        (3000, "0", 200, None, 200),
        (3000, "10", 200, 400, 400),
        (0, "10", 200, None, 0),
    ],
)
def test_amount(base: int, percent: str, fixed: int, cap: int | None, expected: int) -> None:
    assert commissions.amount_for(base, Decimal(percent), fixed, cap) == expected


def test_facility_borne_commission_is_kept_and_invoice_total_unchanged() -> None:
    w = World()
    rule(percent=Decimal("10"))
    invoice = w.issued()
    assert invoice.total == 3000
    assert invoice.service_type == ServiceType.BOOKING
    c = InvoiceCommission.objects.get(invoice=invoice)
    assert (c.base, c.amount, c.borne_by, c.facility_id) == (3000, 300, "facility", w.clinic.pk)
    assert not invoice.lines.filter(is_platform_fee=True).exists()


def test_patient_borne_fee_is_a_line_and_is_not_duplicated_on_resave() -> None:
    w = World()
    rule(percent=Decimal("5"), fixed_fee=100, borne_by="patient")
    created = w.draft()
    assert created.status_code == 201
    body = created.json()
    fee = [line for line in body["lines"] if line["is_platform_fee"]]
    assert fee == [{**fee[0], "description": commissions.FEE_LINE, "unit_price": 250, "total": 250}]
    assert body["total"] == 3250
    # The form sends every line back, the fee line included: it must not count twice.
    again = client_for(w.desk).put(
        w.url(f"{body['id']}/"),
        {"appointment": w.appointment.pk, "lines": body["lines"]},
        format="json",
    )
    assert again.json()["total"] == 3250
    assert sum(1 for line in again.json()["lines"] if line["is_platform_fee"]) == 1
    issued = w.act(Invoice.objects.get(pk=body["id"]), "issue").json()
    assert issued["total"] == 3250
    assert InvoiceCommission.objects.get(invoice_id=body["id"]).amount == 250


def test_rule_changed_between_draft_and_issue_uses_the_rule_on_issue_day() -> None:
    w = World()
    old = rule(percent=Decimal("5"), borne_by="patient")
    draft = invoices.save_draft(
        w.clinic, by=w.desk, lines=[{"service": w.service.pk}], appointment=w.appointment
    )
    assert draft.total == 3150
    today = timezone.localdate()
    CommissionRule.objects.filter(pk=old.pk).update(
        effective_from=today - timedelta(days=5), ends_on=today - timedelta(days=1)
    )
    issued = invoices.issue(draft, by=w.desk)
    assert issued.total == 3000
    assert InvoiceCommission.objects.get(invoice=issued).amount == 0


def test_facility_override_wins_over_default_and_types_are_separate() -> None:
    w = World()
    rule(percent=Decimal("10"))
    rule(facility=w.clinic, percent=Decimal("2"))
    rule(ServiceType.CLINIC_SERVICE, percent=Decimal("7"))
    booked = w.issued()
    assert InvoiceCommission.objects.get(invoice=booked).amount == 60
    walk_in = invoices.issue(
        invoices.save_draft(
            w.clinic, by=w.desk, lines=[{"service": w.service.pk}], patient=w.patient
        ),
        by=w.desk,
    )
    assert walk_in.service_type == ServiceType.CLINIC_SERVICE
    assert InvoiceCommission.objects.get(invoice=walk_in).amount == 210
    other = make_facility()
    found = commissions.rule_for(other.pk, ServiceType.BOOKING, timezone.localdate())
    assert found is not None
    assert found.percent == 10


def test_service_type_of_lab_and_pharmacy() -> None:
    lab = make_facility(kind="lab")
    pharmacy = make_facility(kind="pharmacy")
    for facility, expected in ((lab, ServiceType.LAB), (pharmacy, ServiceType.PHARMACY)):
        staff = add_member(facility, "lab_staff" if facility.kind == "lab" else "pharmacist")
        invoice = invoices.save_draft(
            facility,
            by=staff,
            lines=[{"description": "بند", "unit_price": 1000}],
            customer_name="زائر",
        )
        assert invoice.service_type == expected


def test_no_rule_means_no_commission_and_future_rule_not_yet_applied() -> None:
    w = World()
    rule(percent=Decimal("10"), effective_from=timezone.localdate() + timedelta(days=3))
    invoice = w.issued()
    assert InvoiceCommission.objects.get(invoice=invoice).amount == 0


def test_admin_manages_rules() -> None:
    w = World()
    client = admin()
    today = timezone.localdate()
    body = {
        "service_type": "booking",
        "percent": "7.5",
        "fixed_fee": 100,
        "max_fee": 1000,
        "borne_by": "patient",
        "effective_from": today.isoformat(),
        "note": "بداية التشغيل",
    }
    made = client.post(RULES, body, format="json")
    assert made.status_code == 201, made.json()
    data = made.json()
    assert data["state"] == "active"
    assert data["percent"] == 7.5
    assert data["facility"] is None
    # Same start for the same scope and service: refused.
    assert client.post(RULES, body, format="json").status_code == 409
    # Past start: refused, history stays as it was.
    past = {**body, "effective_from": (today - timedelta(days=1)).isoformat()}
    assert client.post(RULES, past, format="json").json()["code"] == "past_start"
    assert client.post(RULES, {**body, "percent": "101"}, format="json").status_code == 400
    assert client.post(RULES, {**body, "max_fee": 50}, format="json").json()["code"] == "bad_max"
    # A facility override starting next week, then deleted before it starts.
    later = (today + timedelta(days=7)).isoformat()
    override = client.post(
        RULES, {**body, "facility": w.clinic.pk, "effective_from": later}, format="json"
    ).json()
    assert override["state"] == "upcoming"
    assert override["facility_name"] == w.clinic.name
    effective = client.get(f"{RULES}effective/?facility={w.clinic.pk}").json()
    booking = next(r for r in effective if r["service_type"] == "booking")
    assert booking["source"] == "default"
    assert client.get(f"{RULES}?facility=overrides").json()["count"] == 1
    assert client.delete(f"{RULES}{override['id']}/").status_code == 204
    # A started rule can't be deleted, only ended.
    assert client.delete(f"{RULES}{data['id']}/").json()["code"] == "started"
    ended = client.post(f"{RULES}{data['id']}/end/", {}, format="json")
    assert ended.json()["ends_on"] == today.isoformat()
    tomorrow = today + timedelta(days=1)
    assert commissions.rule_for(w.clinic.pk, "booking", tomorrow) is None
    # Only the platform admin.
    assert client_for(w.owner).get(RULES).status_code == 403
    assert client_for(w.owner).post(RULES, body, format="json").status_code == 403
    assert client_for(w.owner).post(f"{RULES}{data['id']}/end/").status_code == 403
    assert client_for(w.owner).delete(f"{RULES}{data['id']}/").status_code == 403


def test_commission_report_and_excel() -> None:
    w = World()
    rule(percent=Decimal("10"))
    rule(ServiceType.CLINIC_SERVICE, percent=Decimal("10"), borne_by="patient")
    paid = w.issued()
    invoices.record_cash(paid, 1500, by=w.desk)  # half paid: half the commission collected
    walk_in = invoices.issue(
        invoices.save_draft(
            w.clinic,
            by=w.desk,
            lines=[{"description": "ضماد", "unit_price": 1000}],
            patient=w.patient,
        ),
        by=w.desk,
    )
    assert walk_in.total == 1100
    voided = w.issued()
    invoices.void(voided, by=w.owner, reason="خطأ")
    client = admin()
    report = client.get("/api/v1/admin/reports/commissions/").json()
    t = report["totals"]
    assert (t["invoices"], t["billed"], t["commission"]) == (2, 4000, 400)
    assert (t["collected"], t["from_patients"], t["from_facility"]) == (150, 100, 300)
    by_service = {r["service_type"]: r for r in report["by_service"]}
    assert by_service["booking"]["commission"] == 300
    assert by_service["lab"]["invoices"] == 0
    assert report["by_facility"][0]["name"] == w.clinic.name
    other = make_facility()
    assert (
        client.get(f"/api/v1/admin/reports/commissions/?facility={other.pk}").json()["totals"][
            "invoices"
        ]
        == 0
    )
    xlsx = client.get("/api/v1/admin/reports/commissions/export/")
    assert xlsx.status_code == 200
    book = load_workbook(io.BytesIO(xlsx.content))
    assert book.sheetnames == ["الملخص", "حسب الخدمة", "حسب المنشأة", "حسب الشهر"]
    assert book["الملخص"]["B6"].value == 400
    # The facility owner sees what the platform takes from their invoices.
    mine = client_for(w.owner).get(f"/api/v1/facilities/{w.clinic.pk}/reports/summary/").json()
    assert mine["platform_fees"]["total"] == 400
    assert client_for(w.owner).get("/api/v1/admin/reports/commissions/").status_code == 403


def test_backfill_service_type_maps_old_invoices() -> None:
    """Invoices made before this feature: the migration fills the type from their links."""
    w = World()
    invoice = w.issued()
    Invoice.objects.filter(pk=invoice.pk).update(service_type="clinic_service")
    from importlib import import_module

    from django.apps import apps as global_apps

    migration = import_module("apps.billing.migrations.0002_commission")
    migration.backfill_service_type(global_apps, None)
    assert Invoice.objects.get(pk=invoice.pk).service_type == "booking"
