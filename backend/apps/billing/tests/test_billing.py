"""Invoices, cash and wallet payments, subscriptions, reports and health statistics."""

import io
import json
import threading
import time
from datetime import date, timedelta
from typing import Any

import pytest
from django.db import connection
from django.utils import timezone
from openpyxl import load_workbook

from apps.accounts.models import User
from apps.audit.models import AuditLog
from apps.billing import invoices, payments, reports
from apps.billing.models import Invoice, Payment, Plan, Subscription
from apps.booking.models import Appointment
from apps.facilities.models import District, Facility, Service
from apps.notifications.models import DeviceToken
from apps.notifications.push import MemoryPushProvider
from apps.patients.models import Patient
from apps.records.models import Diagnosis, Icd10Code, Visit
from apps.staff.models import StaffMembership
from conftest import add_member, client_for, make_facility, make_user

pytestmark = pytest.mark.django_db
S = Invoice.Status
SECRET = "test-webhook-secret"


class World:
    def __init__(self) -> None:
        self.clinic = make_facility()
        self.owner = StaffMembership.objects.get(facility=self.clinic, role="owner").user
        self.desk = add_member(self.clinic, "receptionist")
        self.doctor_user = add_member(self.clinic, "doctor")
        self.doctor = StaffMembership.objects.get(user=self.doctor_user, facility=self.clinic)
        self.service = Service.objects.create(facility=self.clinic, name="كشف عام", price_yer=3000)
        self.account = make_user(full_name="سعاد")
        self.patient = Patient.objects.create(
            user=self.account, full_name="سعاد", date_of_birth="1990-01-01", sex="female"
        )
        self.appointment = Appointment.objects.create(
            patient=self.patient,
            facility=self.clinic,
            doctor=self.doctor,
            service=self.service,
            date=timezone.localdate(),
            kind=Appointment.Kind.QUEUE,
            source=Appointment.Source.DESK,
            status=Appointment.Status.DONE,
            booked_by=self.desk,
        )

    def url(self, tail: str = "") -> str:
        return f"/api/v1/facilities/{self.clinic.pk}/invoices/{tail}"

    def draft(self, user: User | None = None, **body: Any) -> Any:
        body.setdefault("appointment", self.appointment.pk)
        body.setdefault("lines", [{"service": self.service.pk}])
        return client_for(user or self.desk).post(self.url(), body, format="json")

    def issued(self, lines: list[dict[str, Any]] | None = None) -> Invoice:
        draft = invoices.save_draft(
            self.clinic,
            by=self.desk,
            lines=lines or [{"service": self.service.pk}],
            appointment=self.appointment,
        )
        return invoices.issue(draft, by=self.desk)

    def act(self, invoice: Invoice, action: str, user: User | None = None, **body: Any) -> Any:
        return client_for(user or self.desk).post(
            self.url(f"{invoice.pk}/{action}/"), body, format="json"
        )


def webhook(body: dict[str, Any], *, secret: str = SECRET, age: int = 0) -> Any:
    raw = json.dumps(body).encode()
    ts = str(int(time.time()) - age)
    return client_for(None).post(
        "/api/v1/payments/webhook/mock/",
        raw,
        content_type="application/json",
        HTTP_X_SEHATI_TIMESTAMP=ts,
        HTTP_X_SEHATI_SIGNATURE=payments.sign(secret, ts, raw),
    )


# --- Drafts and issuing -----------------------------------------------------------------------


def test_receptionist_drafts_a_visit_invoice_from_the_booked_service() -> None:
    w = World()
    suggest = client_for(w.desk).get(w.url(f"suggest/?appointment={w.appointment.pk}"))
    assert suggest.status_code == 200
    assert suggest.json()["patient"]["full_name"] == "سعاد"
    assert suggest.json()["lines"][0]["service"] == w.service.pk

    response = w.draft(
        lines=[{"service": w.service.pk}, {"description": "ضماد", "unit_price": 500, "quantity": 2}]
    )
    assert response.status_code == 201, response.json()
    data = response.json()
    assert data["status"] == "draft"
    assert data["number"] == ""
    assert data["total"] == 4000
    assert data["customer_name"] == "سعاد"
    assert data["customer_phone"] == w.account.phone
    assert [line["total"] for line in data["lines"]] == [3000, 1000]


def test_walk_in_customer_without_patient_needs_a_name() -> None:
    w = World()
    lines = [{"description": "قياس ضغط", "unit_price": 500}]
    response = w.draft(appointment=None, lines=lines)
    assert response.status_code == 400
    assert response.json()["code"] == "no_customer"
    response = w.draft(appointment=None, lines=lines, customer_name="زائر")
    assert response.status_code == 201
    assert response.json()["patient"] is None


@pytest.mark.parametrize(
    ("lines", "code"),
    [
        ([], "no_lines"),
        ([{"description": "بدون سعر"}], "no_price"),
        ([{"unit_price": 100}], "no_description"),
        ([{"description": "x", "unit_price": 0}], "bad_total"),
        ([{"description": "x", "unit_price": 100_000_001}], "bad_amount"),
    ],
)
def test_bad_lines_are_refused(lines: list[dict[str, Any]], code: str) -> None:
    w = World()
    response = w.draft(lines=lines)
    assert response.status_code == 400
    assert response.json()["code"] == code


def test_too_many_lines_are_refused() -> None:
    w = World()
    lines = [{"description": "x", "unit_price": 1}] * (invoices.MAX_LINES + 1)
    assert w.draft(lines=lines).json()["code"] == "too_many_lines"


def test_service_of_another_facility_is_refused() -> None:
    w = World()
    other = make_facility()
    foreign = Service.objects.create(facility=other, name="كشف", price_yer=1)
    response = w.draft(lines=[{"service": foreign.pk}])
    assert response.json()["code"] == "bad_service"


def test_appointment_or_patient_of_another_facility_is_refused() -> None:
    w = World()
    other = World()
    assert w.draft(appointment=other.appointment.pk).json()["code"] == "bad_appointment"
    stranger = Patient.objects.create(full_name="غريب", date_of_birth="1990-01-01", sex="male")
    response = w.draft(appointment=None, patient=stranger.pk)
    assert response.json()["code"] == "bad_patient"
    response = w.draft(patient=other.patient.pk)
    assert response.json()["code"] == "bad_patient"


def test_discount_line_is_for_the_owner_only() -> None:
    w = World()
    lines = [{"service": w.service.pk}, {"description": "خصم", "unit_price": -1000}]
    assert w.draft(lines=lines).status_code == 403
    response = w.draft(w.owner, lines=lines)
    assert response.status_code == 201
    assert response.json()["total"] == 2000


def test_draft_can_be_edited_until_it_is_issued() -> None:
    w = World()
    pk = w.draft().json()["id"]
    client = client_for(w.desk)
    body = {
        "appointment": w.appointment.pk,
        "lines": [{"description": "مراجعة", "unit_price": 1500}],
    }
    response = client.put(w.url(f"{pk}/"), body, format="json")
    assert response.status_code == 200
    assert response.json()["total"] == 1500
    assert len(response.json()["lines"]) == 1

    issued = client.post(w.url(f"{pk}/issue/"))
    assert issued.status_code == 200
    assert issued.json()["status"] == "issued"
    year = timezone.localdate().year
    assert issued.json()["number"] == f"{w.clinic.pk}-{year}-000001"
    assert client.put(w.url(f"{pk}/"), body, format="json").status_code == 409
    assert client.post(w.url(f"{pk}/issue/")).status_code == 409


def test_numbers_are_sequential_per_facility() -> None:
    w = World()
    other = World()
    numbers = [w.issued().number for _ in range(3)]
    year = timezone.localdate().year
    assert numbers == [f"{w.clinic.pk}-{year}-00000{n}" for n in (1, 2, 3)]
    assert other.issued().number == f"{other.clinic.pk}-{year}-000001"


@pytest.mark.django_db(transaction=True, serialized_rollback=True)
@pytest.mark.usefixtures("concurrent_db")
def test_issuing_at_the_same_time_never_repeats_a_number() -> None:
    w = World()
    drafts = [
        invoices.save_draft(
            w.clinic, by=w.desk, lines=[{"service": w.service.pk}], appointment=w.appointment
        )
        for _ in range(4)
    ]
    barrier = threading.Barrier(len(drafts))
    errors: list[BaseException] = []

    def attempt(invoice: Invoice) -> None:
        try:
            barrier.wait()
            invoices.issue(invoice, by=w.desk)
        except BaseException as e:
            errors.append(e)
        finally:
            connection.close()

    threads = [threading.Thread(target=attempt, args=(d,)) for d in drafts]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert errors == []
    numbers = sorted(Invoice.objects.values_list("number", flat=True))
    assert len(set(numbers)) == 4
    assert numbers[-1].endswith("000004")


def test_void_needs_the_owner_a_reason_and_no_payments() -> None:
    w = World()
    invoice = w.issued()
    assert w.act(invoice, "void", reason="خطأ").status_code == 403
    assert w.act(invoice, "void", w.owner).status_code == 400
    response = w.act(invoice, "void", w.owner, reason="خطأ في البند")
    assert response.status_code == 200
    assert response.json()["status"] == "void"
    assert w.act(invoice, "pay", amount=100).status_code == 409

    paid = w.issued()
    invoices.record_cash(paid, 100, by=w.desk)
    response = w.act(paid, "void", w.owner, reason="خطأ")
    assert response.status_code == 409
    assert AuditLog.objects.filter(metadata__event="invoice.voided").count() == 1


# --- Cash and refunds -------------------------------------------------------------------------


def test_cash_payments_settle_the_invoice_with_receipts() -> None:
    w = World()
    invoice = w.issued()
    first = w.act(invoice, "pay", amount=1000, note="دفعة أولى")
    assert first.status_code == 200
    assert first.json()["status"] == "partly_paid"
    assert first.json()["balance"] == 2000
    second = w.act(invoice, "pay", amount=2000)
    data = second.json()
    assert data["status"] == "paid"
    assert data["paid"] == 3000
    assert data["balance"] == 0
    receipts = [p["receipt_number"] for p in data["payments"]]
    assert sorted(receipts) == [f"{invoice.number}-R1", f"{invoice.number}-R2"]
    assert all(p["received_by"] for p in data["payments"])


def test_overpaying_or_paying_a_draft_is_refused() -> None:
    w = World()
    invoice = w.issued()
    assert w.act(invoice, "pay", amount=3001).json()["code"] == "bad_amount"
    assert w.act(invoice, "pay", amount=0).status_code == 400
    draft_pk = w.draft().json()["id"]
    draft = Invoice.objects.get(pk=draft_pk)
    assert w.act(draft, "pay", amount=10).status_code == 409


def test_refund_is_owner_only_and_at_most_what_was_paid() -> None:
    w = World()
    invoice = w.issued()
    invoices.record_cash(invoice, 3000, by=w.desk)
    assert w.act(invoice, "refund", amount=500, reason="خطأ").status_code == 403
    assert w.act(invoice, "refund", w.owner, amount=3001, reason="خطأ").status_code == 400
    response = w.act(invoice, "refund", w.owner, amount=500, reason="إرجاع")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "partly_paid"
    assert data["paid"] == 2500
    assert sorted(p["amount"] for p in data["payments"]) == [-500, 3000]


def test_staff_of_another_facility_and_doctors_cannot_bill() -> None:
    w = World()
    invoice = w.issued()
    other = World()
    assert client_for(other.desk).get(w.url(f"{invoice.pk}/")).status_code == 403
    assert client_for(w.doctor_user).get(w.url()).status_code == 403
    assert client_for(w.account).get(w.url()).status_code == 403
    # An id of another facility is not found through this facility.
    assert client_for(other.desk).get(other.url(f"{invoice.pk}/")).status_code == 404


def test_list_filters_by_status_and_search() -> None:
    w = World()
    paid = w.issued()
    invoices.record_cash(paid, 3000, by=w.desk)
    w.issued()
    client = client_for(w.desk)
    rows = client.get(w.url("?status=paid")).json()["results"]
    assert [r["id"] for r in rows] == [paid.pk]
    rows = client.get(w.url(f"?q={paid.number}")).json()["results"]
    assert [r["id"] for r in rows] == [paid.pk]
    assert len(client.get(w.url("?q=سعاد")).json()["results"]) == 2


def test_lab_staff_bills_a_received_lab_order_from_its_prices() -> None:
    from apps.labs.models import LabOrder, LabOrderItem, LabTest

    w = World()
    lab = make_facility(kind="lab")
    staff = add_member(lab, "lab_staff")
    test = LabTest.objects.order_by("pk").first()
    assert test is not None
    order = LabOrder.objects.create(
        patient=w.patient,
        doctor=w.doctor,
        facility=w.clinic,
        lab=lab,
        code="ABCD2345",
        status=LabOrder.Status.RECEIVED,
        expires_at=timezone.now() + timedelta(days=30),
        received_at=timezone.now(),
    )
    LabOrderItem.objects.create(order=order, test=test, price=2500)
    client = client_for(staff)
    suggest = client.get(f"/api/v1/facilities/{lab.pk}/invoices/suggest/?lab_order={order.pk}")
    assert suggest.status_code == 200
    lines = suggest.json()["lines"]
    assert lines == [{"description": test.name_ar, "quantity": 1, "unit_price": 2500}]
    response = client.post(
        f"/api/v1/facilities/{lab.pk}/invoices/",
        {"lab_order": order.pk, "lines": lines},
        format="json",
    )
    assert response.status_code == 201
    assert response.json()["patient"] == w.patient.pk
    # The clinic that ordered the tests cannot bill the lab's order.
    response = w.draft(appointment=None, lab_order=order.pk)
    assert response.json()["code"] == "bad_lab_order"


# --- Patient side and the mock wallet ---------------------------------------------------------


def test_patient_sees_issued_invoices_of_the_family_only() -> None:
    w = World()
    invoice = w.issued()
    w.draft()  # drafts stay with the facility
    stranger = make_user()
    mine = client_for(w.account).get("/api/v1/me/invoices/").json()["results"]
    assert [r["id"] for r in mine] == [invoice.pk]
    assert mine[0]["facility"]["name"] == w.clinic.name
    assert client_for(w.account).get(f"/api/v1/me/invoices/{invoice.pk}/").status_code == 200
    assert client_for(stranger).get(f"/api/v1/me/invoices/{invoice.pk}/").status_code == 404
    assert client_for(stranger).get("/api/v1/me/invoices/").status_code == 404  # no patient


def test_mock_wallet_pays_the_whole_balance_after_confirmation() -> None:
    w = World()
    DeviceToken.objects.create(user=w.account, token="t1", platform="android")
    MemoryPushProvider.outbox.clear()
    invoice = w.issued()
    invoices.record_cash(invoice, 1000, by=w.desk)
    client = client_for(w.account)
    started = client.post(f"/api/v1/me/invoices/{invoice.pk}/pay/", {"phone": "777123456"})
    assert started.status_code == 201
    data = started.json()
    assert data["status"] == "pending"
    assert data["amount"] == 2000
    assert data["mock_confirm"] is True
    reference = data["reference"]
    assert reference.startswith("MOCK-")
    # Starting again returns the same pending payment.
    again = client.post(f"/api/v1/me/invoices/{invoice.pk}/pay/", {"phone": "777123456"})
    assert again.json()["reference"] == reference

    stranger = client_for(make_user())
    assert stranger.post(f"/api/v1/payments/mock/{reference}/confirm/").status_code == 404
    confirmed = client.post(f"/api/v1/payments/mock/{reference}/confirm/")
    assert confirmed.status_code == 200
    assert confirmed.json()["status"] == "succeeded"
    invoice.refresh_from_db()
    assert invoice.status == S.PAID
    assert invoice.paid == 3000
    assert any(title == "تم الدفع" for _, title, _ in MemoryPushProvider.outbox)
    assert Payment.objects.get(reference=reference).receipt_number == f"{invoice.number}-R2"


def test_mock_confirm_is_off_unless_enabled(settings: Any) -> None:
    w = World()
    invoice = w.issued()
    payment = payments.start_wallet(invoice, by=w.account, provider_name="mock", phone="777123456")
    settings.PAYMENT_MOCK_CONFIRM = False
    client = client_for(w.account)
    assert client.post(f"/api/v1/payments/mock/{payment.reference}/confirm/").status_code == 404
    # Without the test page nobody could ever confirm a mock payment: refuse to start one.
    started = client.post(f"/api/v1/me/invoices/{invoice.pk}/pay/", {"phone": "777123456"})
    assert started.status_code == 409
    assert started.json()["code"] == "wallet_unavailable"


def test_wallet_refuses_bad_phone_unknown_provider_and_closed_invoice() -> None:
    w = World()
    invoice = w.issued()
    client = client_for(w.account)
    url = f"/api/v1/me/invoices/{invoice.pk}/pay/"
    assert client.post(url, {"phone": "12"}).json()["code"] == "bad_phone"
    assert client.post(url, {"phone": "777123456", "provider": "nope"}).status_code == 404
    invoices.record_cash(invoice, 3000, by=w.desk)
    assert client.post(url, {"phone": "777123456"}).status_code == 409


def test_signed_webhook_completes_once() -> None:
    w = World()
    invoice = w.issued()
    payment = payments.start_wallet(invoice, by=w.account, provider_name="mock", phone="777123456")
    body = {"reference": payment.reference, "status": "succeeded"}
    assert webhook(body).status_code == 200
    assert webhook(body).status_code == 200  # a repeat changes nothing
    invoice.refresh_from_db()
    assert invoice.paid == 3000
    assert invoice.payments.filter(status="succeeded").count() == 1


@pytest.mark.parametrize(
    ("kwargs", "body"),
    [
        ({"secret": "wrong"}, None),
        ({"age": 3600}, None),
        ({}, {"reference": "x"}),
        ({}, {"reference": "x", "status": "paid"}),
    ],
)
def test_bad_webhooks_are_refused(kwargs: dict[str, Any], body: dict[str, Any] | None) -> None:
    w = World()
    invoice = w.issued()
    payment = payments.start_wallet(invoice, by=w.account, provider_name="mock", phone="777123456")
    response = webhook(body or {"reference": payment.reference, "status": "succeeded"}, **kwargs)
    assert response.status_code == 400
    payment.refresh_from_db()
    assert payment.status == "pending"


def test_webhook_without_secret_or_unknown_provider(settings: Any) -> None:
    assert client_for(None).post("/api/v1/payments/webhook/nope/", {}).status_code == 404
    settings.PAYMENT_WEBHOOK_SECRET = ""
    assert webhook({"reference": "x", "status": "succeeded"}).status_code == 400


def test_failed_wallet_payment_leaves_the_balance() -> None:
    w = World()
    DeviceToken.objects.create(user=w.account, token="t1", platform="android")
    MemoryPushProvider.outbox.clear()
    invoice = w.issued()
    payment = payments.start_wallet(invoice, by=w.account, provider_name="mock", phone="777123456")
    assert webhook({"reference": payment.reference, "status": "failed"}).status_code == 200
    invoice.refresh_from_db()
    assert invoice.status == S.ISSUED
    assert any(title == "لم يتم الدفع" for _, title, _ in MemoryPushProvider.outbox)


def test_wallet_success_after_cash_payment_is_not_double_counted() -> None:
    w = World()
    invoice = w.issued()
    payment = payments.start_wallet(invoice, by=w.account, provider_name="mock", phone="777123456")
    invoices.record_cash(invoice, 3000, by=w.desk)
    webhook({"reference": payment.reference, "status": "succeeded"})
    payment.refresh_from_db()
    invoice.refresh_from_db()
    assert payment.status == "failed"
    assert invoice.paid == 3000


# --- Plans and subscriptions ------------------------------------------------------------------


def test_admin_manages_plans_and_subscriptions() -> None:
    w = World()
    admin = client_for(make_user(is_platform_admin=True))
    plan = admin.post(
        "/api/v1/admin/plans/",
        {"name": "أساسية", "monthly_price": 20000, "max_doctors": 3, "max_staff": 6},
        format="json",
    )
    assert plan.status_code == 201
    assert plan.json()["is_active"] is True
    today = timezone.localdate()
    body = {
        "facility": w.clinic.pk,
        "plan": plan.json()["id"],
        "starts_on": today.isoformat(),
        "ends_on": (today + timedelta(days=30)).isoformat(),
    }
    sub = admin.post("/api/v1/admin/subscriptions/", body)
    assert sub.status_code == 201, sub.json()
    assert sub.json()["monthly_price"] == 20000
    assert admin.post("/api/v1/admin/subscriptions/", body).status_code == 400  # overlap
    backwards = {**body, "ends_on": (today - timedelta(days=60)).isoformat()}
    assert admin.post("/api/v1/admin/subscriptions/", backwards).status_code == 400
    # A later price change does not touch the existing subscription.
    admin.patch(f"/api/v1/admin/plans/{plan.json()['id']}/", {"monthly_price": 99000})
    assert Subscription.objects.get().monthly_price == 20000

    state = client_for(w.owner).get(f"/api/v1/facilities/{w.clinic.pk}/subscription/").json()
    assert state["state"] == "active"
    assert state["subscription"]["plan_name"] == "أساسية"
    listed = admin.get(f"/api/v1/admin/subscriptions/?facility={w.clinic.pk}").json()
    assert len(listed["results"]) == 1
    assert client_for(w.owner).get("/api/v1/admin/plans/").status_code == 403


def test_subscription_states() -> None:
    from apps.billing.views import subscription_state

    w = World()
    today = date(2026, 6, 15)
    assert subscription_state(w.clinic.pk, today)["state"] == "none"
    plan = Plan.objects.create(name="ب", monthly_price=1)
    Subscription.objects.create(
        facility=w.clinic,
        plan=plan,
        starts_on=date(2026, 6, 1),
        ends_on=date(2026, 6, 20),
        monthly_price=1,
        created_by=w.owner,
    )
    assert subscription_state(w.clinic.pk, today)["state"] == "ending"
    assert subscription_state(w.clinic.pk, date(2026, 6, 5))["state"] == "active"
    assert subscription_state(w.clinic.pk, date(2026, 7, 1))["state"] == "ended"
    assert (
        client_for(w.desk).get(f"/api/v1/facilities/{w.clinic.pk}/subscription/").status_code == 403
    )


# --- Reports ----------------------------------------------------------------------------------


def test_facility_report_numbers() -> None:
    w = World()
    paid = w.issued()
    invoices.record_cash(paid, 3000, by=w.desk)
    open_one = w.issued()
    invoices.record_cash(open_one, 1000, by=w.desk)
    voided = w.issued()
    invoices.void(voided, by=w.owner, reason="خطأ")
    wallet = w.issued()
    pay = payments.start_wallet(wallet, by=w.account, provider_name="mock", phone="777123456")
    payments.complete("mock", pay.reference, "succeeded")

    response = client_for(w.owner).get(f"/api/v1/facilities/{w.clinic.pk}/reports/summary/")
    assert response.status_code == 200
    data = response.json()
    assert data["appointments"]["total"] == 1
    assert data["appointments"]["done"] == 1
    assert data["invoices"] == {"issued": 3, "void": 1, "billed": 9000, "outstanding": 2000}
    assert data["payments"]["total"] == 7000
    assert data["payments"]["cash"] == 4000
    assert data["payments"]["wallet"] == 3000
    assert data["payments"]["by_day"] == [{"day": timezone.localdate().isoformat(), "amount": 7000}]
    assert AuditLog.objects.filter(
        metadata__event="report.viewed", facility_id=w.clinic.pk
    ).exists()
    assert (
        client_for(w.desk).get(f"/api/v1/facilities/{w.clinic.pk}/reports/summary/").status_code
        == 403
    )


def test_report_range_is_checked() -> None:
    w = World()
    client = client_for(w.owner)
    base = f"/api/v1/facilities/{w.clinic.pk}/reports/summary/"
    assert client.get(base + "?from=2026-02-01&to=2026-01-01").status_code == 400
    assert client.get(base + "?from=2025-01-01&to=2026-06-01").status_code == 400
    assert client.get(base + "?from=nope").status_code == 400
    old = client.get(base + "?from=2020-01-01&to=2020-01-31").json()
    assert old["payments"]["total"] == 0


def test_report_excel_export_is_rtl() -> None:
    w = World()
    invoices.record_cash(w.issued(), 3000, by=w.desk)
    w.clinic.name = '=HYPERLINK("x")'
    w.clinic.save()
    response = client_for(w.owner).get(f"/api/v1/facilities/{w.clinic.pk}/reports/export/")
    assert response.status_code == 200
    assert response["Content-Type"].startswith("application/vnd.openxmlformats")
    book = load_workbook(io.BytesIO(response.content))
    assert book.sheetnames == ["الملخص", "الإيراد اليومي"]
    sheet = book["الملخص"]
    assert sheet.sheet_view.rightToLeft
    values = {row[0]: row[1] for row in sheet.iter_rows(values_only=True) if row and row[0]}
    assert values["نقدًا (ريال)"] == 3000
    assert book["الإيراد اليومي"]["B2"].value == 3000


def test_admin_report_and_export() -> None:
    w = World()
    invoices.record_cash(w.issued(), 3000, by=w.desk)
    admin = client_for(make_user(is_platform_admin=True))
    data = admin.get("/api/v1/admin/reports/summary/").json()
    assert data["payments"]["total"] == 3000
    assert data["facilities"]["clinic"]["approved"] == 1
    assert data["subscriptions"]["without"] == 1
    export = admin.get("/api/v1/admin/reports/export/")
    assert export.status_code == 200
    book = load_workbook(io.BytesIO(export.content))
    assert "إحصاءات صحية" in book.sheetnames
    assert client_for(w.owner).get("/api/v1/admin/reports/summary/").status_code == 403


def _visits(facility: Facility, doctor: StaffMembership, code: str, n: int, day: date) -> None:
    icd = Icd10Code.objects.get(code=code)
    for i in range(n):
        patient = Patient.objects.create(full_name=f"م{i}", date_of_birth="1990-01-01", sex="male")
        visit = Visit.objects.create(
            patient=patient, facility=facility, doctor=doctor, visit_date=day
        )
        Diagnosis.objects.create(visit=visit, code=icd, is_primary=True)


def test_health_stats_hide_small_groups() -> None:
    w = World()
    day = timezone.localdate()
    _visits(w.clinic, w.doctor, "J20.9", 5, day)
    _visits(w.clinic, w.doctor, "J06.9", 4, day)
    admin = client_for(make_user(is_platform_admin=True))
    response = admin.get("/api/v1/admin/health-stats/")
    assert response.status_code == 200
    rows = response.json()["rows"]
    assert response.json()["min_cell"] == 5
    assert rows == [
        {
            "district": w.clinic.district.name,
            "month": day.strftime("%Y-%m"),
            "code": "J20.9",
            "label": Icd10Code.objects.get(code="J20.9").label_ar,
            "patients": 5,
        }
    ]
    other = District.objects.exclude(pk=w.clinic.district_id).first()
    assert other is not None
    filtered = admin.get(f"/api/v1/admin/health-stats/?district={other.pk}").json()
    assert filtered["rows"] == []
    assert client_for(w.owner).get("/api/v1/admin/health-stats/").status_code == 403
    # Rows carry counts only: no names, no ids.
    assert set(rows[0]) == {"district", "month", "code", "label", "patients"}


def test_excel_text_is_never_a_formula() -> None:
    assert reports._safe('=HYPERLINK("x")') == '\'=HYPERLINK("x")'
    assert reports._safe("-1+2") == "'-1+2"
    assert reports._safe(-5) == -5
    assert reports._safe("عيادة") == "عيادة"


def test_health_stats_use_whole_months() -> None:
    """Overlapping ranges inside one month give the same rows, so they cannot be subtracted."""
    w = World()
    _visits(w.clinic, w.doctor, "J20.9", 5, date(2026, 3, 1))
    _visits(w.clinic, w.doctor, "J20.9", 1, date(2026, 3, 20))
    first = reports.health_stats(reports.Period(date(2026, 3, 1), date(2026, 3, 10)))
    whole = reports.health_stats(reports.Period(date(2026, 3, 1), date(2026, 3, 31)))
    assert first == whole
    assert whole[0]["patients"] == 6


def test_period_defaults_to_last_thirty_days() -> None:
    p = reports.period(None, None, today=date(2026, 12, 12))
    assert (p.start, p.end) == (date(2026, 11, 13), date(2026, 12, 12))
