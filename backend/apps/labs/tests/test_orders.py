"""Lab orders: ordering, choosing a lab, the lab workflow, results, corrections and visibility."""

import contextlib
from datetime import timedelta
from decimal import Decimal
from typing import Any

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import connection
from django.utils import timezone
from rest_framework.test import APIClient

from apps.audit.models import AuditLog
from apps.booking.models import Appointment
from apps.labs import orders
from apps.labs.models import LabOffer, LabOrder, LabOrderEvent, LabTest
from apps.notifications.models import DeviceToken
from apps.notifications.push import MemoryPushProvider
from apps.patients.models import Patient
from apps.records.models import Attachment, Consent
from apps.staff.models import StaffMembership
from conftest import add_member, client_for, make_facility, make_user

pytestmark = pytest.mark.django_db
S = LabOrder.Status
PDF = b"%PDF-1.4\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF\n"


class World:
    def __init__(self) -> None:
        self.clinic = make_facility()
        self.doctor_user = add_member(self.clinic, "doctor")
        self.doctor = StaffMembership.objects.get(user=self.doctor_user, facility=self.clinic)
        self.account = make_user(full_name="سعاد")
        self.patient = Patient.objects.create(
            user=self.account, full_name="سعاد", date_of_birth="1990-01-01", sex="female"
        )
        Appointment.objects.create(
            patient=self.patient,
            facility=self.clinic,
            doctor=self.doctor,
            date=timezone.localdate(),
            kind=Appointment.Kind.QUEUE,
            source=Appointment.Source.DESK,
            status=Appointment.Status.IN_CONSULTATION,
            booked_by=self.account,
        )
        self.lab = make_facility(kind="lab")
        self.lab_user = add_member(self.lab, "lab_staff")
        self.hb = LabTest.objects.get(code="CBC-HB")
        self.fbs = LabTest.objects.get(code="FBS")
        self.malaria = LabTest.objects.get(code="MAL-RDT")
        for test, price in ((self.hb, 1500), (self.fbs, 1000), (self.malaria, 2000)):
            LabOffer.objects.create(lab=self.lab, test=test, price=price)

    def order(self, tests: list[LabTest] | None = None) -> LabOrder:
        tests = tests or [self.hb, self.fbs]
        return orders.create_order(self.doctor, self.patient, [t.pk for t in tests], note="فقر دم؟")

    def last4(self) -> str:
        return self.account.phone[-4:]

    def lab_client(self) -> APIClient:
        return client_for(self.lab_user)

    def lab_url(self, tail: str) -> str:
        return f"/api/v1/facilities/{self.lab.pk}/{tail}"

    def received(self) -> LabOrder:
        return orders.receive(self.order(), self.lab, by=self.lab_user)

    def in_progress(self) -> LabOrder:
        order = self.received()
        order = orders.advance(order, by=self.lab_user, to=S.SAMPLE_TAKEN)
        return order

    def items(self, order: LabOrder) -> dict[str, int]:
        return {i.test.code: i.pk for i in order.items.select_related("test")}


@pytest.fixture
def w() -> World:
    return World()


# --- Catalog ----------------------------------------------------------------------------------


def test_starter_catalog_is_loaded_and_searchable(w: World) -> None:
    assert LabTest.objects.count() >= 80
    found = client_for(w.account).get("/api/v1/lab-tests/", {"q": "سكر صايم"}).json()
    assert found["results"][0]["code"] == "FBS"
    by_code = client_for(w.account).get("/api/v1/lab-tests/", {"q": "hba1c"}).json()
    assert by_code["results"][0]["code"] == "HBA1C"


def test_only_admins_edit_the_catalog(w: World) -> None:
    body = {"code": "zz-1", "name_ar": "تحليل", "name_en": "Test", "sample": "دم"}
    assert client_for(w.doctor_user).post("/api/v1/admin/lab-tests/", body).status_code == 403
    admin = make_user(full_name="مدير", is_platform_admin=True)
    made = client_for(admin).post("/api/v1/admin/lab-tests/", body)
    assert made.status_code == 201, made.content
    assert made.json()["code"] == "ZZ-1"
    bad = client_for(admin).post(
        "/api/v1/admin/lab-tests/", {**body, "code": "ZZ-2", "low": "5", "high": "1"}
    )
    assert bad.status_code == 400


# --- Lab offers -------------------------------------------------------------------------------


def test_lab_sets_its_tests_and_prices(w: World) -> None:
    client = client_for(w.lab.created_by)
    url = w.lab_url("lab-offers/")
    tsh = LabTest.objects.get(code="TSH")
    made = client.post(url, {"test_id": tsh.pk, "price": 3500, "turnaround_hours": 48})
    assert made.status_code == 201, made.content
    again = client.post(url, {"test_id": tsh.pk, "price": 1})
    assert again.status_code == 400
    offer = made.json()["id"]
    changed = client.patch(f"{url}{offer}/", {"price": 3000, "is_available": False})
    assert changed.json()["price"] == "3000"
    assert {o["test"]["code"] for o in client.get(url).json()} >= {"TSH", "FBS"}
    assert client.delete(f"{url}{offer}/").status_code == 204


def test_offers_are_only_for_labs(w: World) -> None:
    client = client_for(w.clinic.created_by)
    assert client.get(f"/api/v1/facilities/{w.clinic.pk}/lab-offers/").status_code == 404
    add_member(w.clinic, "lab_staff", w.lab_user)
    response = client_for(w.lab_user).get(f"/api/v1/facilities/{w.clinic.pk}/lab-offers/")
    assert response.status_code == 404


# --- Ordering ---------------------------------------------------------------------------------


def test_doctor_orders_tests_and_patient_gets_the_code(
    w: World, sms_outbox: list[tuple[str, str]]
) -> None:
    response = client_for(w.doctor_user).post(
        f"/api/v1/facilities/{w.clinic.pk}/patients/{w.patient.pk}/lab-orders/",
        {"tests": [w.hb.pk, w.fbs.pk, w.hb.pk], "note": "فقر دم؟", "priority": "urgent"},
        format="json",
    )
    assert response.status_code == 201, response.content
    data = response.json()
    assert data["status"] == "ordered"
    assert [i["test"]["code"] for i in data["items"]] == ["CBC-HB", "FBS"]
    assert data["lab"] is None
    order = LabOrder.objects.get(pk=data["id"])
    assert len(order.code) == 8
    assert any(order.code in text for phone, text in sms_outbox if phone == w.account.phone)
    assert order.events.get().status == S.ORDERED
    assert AuditLog.objects.filter(metadata__event="lab.ordered", patient_id=w.patient.pk).exists()


def test_ordering_needs_an_appointment_today(w: World) -> None:
    other = make_facility()
    add_member(other, "doctor", w.doctor_user)
    membership = StaffMembership.objects.get(user=w.doctor_user, facility=other)
    with pytest.raises(orders.LabError) as e:
        orders.create_order(membership, w.patient, [w.hb.pk])
    assert e.value.code == "no_appointment"


@pytest.mark.parametrize(
    ("tests", "code"),
    [([], "no_tests"), ([999_999], "unknown_test"), (list(range(1, 22)), "too_many_tests")],
)
def test_order_needs_valid_tests(w: World, tests: list[int], code: str) -> None:
    with pytest.raises(orders.LabError) as e:
        orders.create_order(w.doctor, w.patient, tests)
    assert e.value.code == code


def test_inactive_test_cannot_be_ordered(w: World) -> None:
    w.hb.is_active = False
    w.hb.save()
    with pytest.raises(orders.LabError):
        w.order([w.hb])


def test_note_and_results_are_encrypted(w: World) -> None:
    order = w.in_progress()
    orders.enter_results(order, {w.items(order)["CBC-HB"]: "9.5"}, by=w.lab_user)
    with connection.cursor() as cursor:
        cursor.execute("SELECT note FROM labs_laborder WHERE id = %s", [order.pk])
        assert "فقر" not in cursor.fetchone()[0]
        cursor.execute("SELECT value FROM labs_laborderitem WHERE order_id = %s", [order.pk])
        assert all("9.5" not in (row[0] or "") for row in cursor.fetchall())


# --- Choosing a lab ---------------------------------------------------------------------------


def test_patient_sees_labs_with_all_tests_and_total(w: World) -> None:
    order = w.order()
    partial = make_facility(kind="lab")
    LabOffer.objects.create(lab=partial, test=w.hb, price=100)
    closed = make_facility(kind="lab", status="pending")
    for t in (w.hb, w.fbs):
        LabOffer.objects.create(lab=closed, test=t, price=1)
    rows = client_for(w.account).get(f"/api/v1/me/lab-orders/{order.pk}/labs/").json()
    assert [(r["id"], r["total"]) for r in rows] == [(w.lab.pk, 2500)]


def test_patient_chooses_a_lab_and_the_lab_sees_it(w: World) -> None:
    order = w.order()
    client = client_for(w.account)
    chosen = client.post(f"/api/v1/me/lab-orders/{order.pk}/choose-lab/", {"lab": w.lab.pk})
    assert chosen.status_code == 200, chosen.content
    assert chosen.json()["lab"]["id"] == w.lab.pk
    listed = w.lab_client().get(w.lab_url("lab-orders/"), {"status": "ordered"}).json()
    assert [o["id"] for o in listed["results"]] == [order.pk]
    received = w.lab_client().post(w.lab_url(f"lab-orders/{order.pk}/receive/"))
    assert received.json()["status"] == "received"


def test_cannot_choose_a_lab_missing_tests(w: World) -> None:
    order = w.order()
    other = make_facility(kind="lab")
    LabOffer.objects.create(lab=other, test=w.hb, price=100)
    response = client_for(w.account).post(
        f"/api/v1/me/lab-orders/{order.pk}/choose-lab/", {"lab": other.pk}
    )
    assert response.status_code == 409
    assert response.json()["code"] == "lab_missing_tests"


def test_choosing_needs_an_open_order(w: World) -> None:
    order = w.received()
    with pytest.raises(orders.LabError) as e:
        orders.choose_lab(order, w.lab, by=w.account)
    assert e.value.code == "not_open"


# --- At the lab counter -----------------------------------------------------------------------


def test_lab_receives_by_code_and_phone(w: World) -> None:
    order = w.order()
    client = w.lab_client()
    preview = client.post(
        w.lab_url("lab-orders/lookup/"), {"code": order.code.lower(), "phone_last4": w.last4()}
    )
    assert preview.status_code == 200, preview.content
    body = preview.json()
    assert body["patient"]["full_name"] == "سعاد"
    assert body["note"] == "فقر دم؟"
    received = client.post(
        w.lab_url("lab-orders/receive/"), {"code": order.code, "phone_last4": w.last4()}
    )
    assert received.json()["status"] == "received"
    order.refresh_from_db()
    assert order.lab == w.lab
    assert [i.price for i in order.items.all()] == [Decimal(1500), Decimal(1000)]
    assert received.json()["total"] == 2500


def test_wrong_phone_or_code_finds_nothing(w: World) -> None:
    order = w.order()
    client = w.lab_client()
    wrong_phone = client.post(
        w.lab_url("lab-orders/lookup/"), {"code": order.code, "phone_last4": "0000"}
    )
    assert wrong_phone.status_code == 404
    wrong_code = client.post(
        w.lab_url("lab-orders/lookup/"), {"code": "ZZZZZZZZ", "phone_last4": w.last4()}
    )
    assert wrong_code.status_code == 404


def test_lookups_are_rate_limited(w: World) -> None:
    order = w.order()
    client = w.lab_client()
    for _ in range(orders.LOOKUPS_PER_WINDOW):
        client.post(w.lab_url("lab-orders/lookup/"), {"code": "ZZZZZZZZ", "phone_last4": "1"})
    blocked = client.post(
        w.lab_url("lab-orders/lookup/"), {"code": order.code, "phone_last4": w.last4()}
    )
    assert blocked.status_code == 429


def test_a_good_lookup_does_not_reset_the_limit(w: World) -> None:
    order = w.order()
    for i in range(orders.LOOKUPS_PER_WINDOW):
        code, last4 = (order.code, w.last4()) if i % 2 else ("ZZZZZZZZ", "1234")
        with contextlib.suppress(orders.LabError):
            orders.lookup(w.lab, code=code, phone_last4=last4, by=w.lab_user)
    with pytest.raises(orders.LabError) as e:
        orders.lookup(w.lab, code=order.code, phone_last4=w.last4(), by=w.lab_user)
    assert e.value.code == "too_many_lookups"


def test_dependent_order_uses_the_family_phone(w: World) -> None:
    child = Patient.objects.create(
        manager=w.account, full_name="ليان", date_of_birth="2019-05-01", sex="female"
    )
    Appointment.objects.create(
        patient=child,
        facility=w.clinic,
        doctor=w.doctor,
        date=timezone.localdate(),
        kind=Appointment.Kind.QUEUE,
        source=Appointment.Source.DESK,
        status=Appointment.Status.CALLED,
        booked_by=w.account,
    )
    order = orders.create_order(w.doctor, child, [w.malaria.pk])
    found = orders.lookup(w.lab, code=order.code, phone_last4=w.last4(), by=w.lab_user)
    assert found.pk == order.pk


def test_lab_must_offer_every_test_to_receive(w: World) -> None:
    order = w.order([w.hb, LabTest.objects.get(code="TSH")])
    with pytest.raises(orders.LabError) as e:
        orders.receive(order, w.lab, by=w.lab_user)
    assert e.value.code == "lab_missing_tests"


def test_expired_orders_cannot_be_received(w: World) -> None:
    order = w.order()
    LabOrder.objects.filter(pk=order.pk).update(expires_at=timezone.now() - timedelta(minutes=1))
    with pytest.raises(orders.LabError):
        orders.lookup(w.lab, code=order.code, phone_last4=w.last4(), by=w.lab_user)
    assert orders.expire_old() == 1
    order.refresh_from_db()
    assert order.status == S.EXPIRED


# --- Status changes ---------------------------------------------------------------------------


def test_every_status_step_in_order(w: World, sms_outbox: list[tuple[str, str]]) -> None:
    order = w.order()
    client = w.lab_client()
    client.post(w.lab_url("lab-orders/receive/"), {"code": order.code, "phone_last4": w.last4()})
    early = client.post(w.lab_url(f"lab-orders/{order.pk}/start/"))
    assert early.status_code == 409
    taken = client.post(w.lab_url(f"lab-orders/{order.pk}/sample-taken/"))
    assert taken.json()["status"] == "sample_taken"
    started = client.post(w.lab_url(f"lab-orders/{order.pk}/start/"))
    assert started.json()["status"] == "in_progress"
    ids = w.items(order)
    entered = client.post(
        w.lab_url(f"lab-orders/{order.pk}/results/"),
        {"results": [{"item": ids["CBC-HB"], "value": "9.8"}, {"item": ids["FBS"], "value": "88"}]},
        format="json",
    )
    assert entered.status_code == 200, entered.content
    released = client.post(w.lab_url(f"lab-orders/{order.pk}/release/"))
    assert released.json()["status"] == "ready"
    statuses = list(LabOrderEvent.objects.filter(order=order).values_list("status", flat=True))
    assert statuses == ["ordered", "received", "sample_taken", "in_progress", "ready"]
    assert any("جاهزة" in text for phone, text in sms_outbox if phone == w.account.phone)


@pytest.mark.parametrize("status", [S.ORDERED, S.READY, S.CANCELLED, S.EXPIRED, S.IN_PROGRESS])
def test_advance_refuses_wrong_steps(w: World, status: str) -> None:
    order = w.order()
    LabOrder.objects.filter(pk=order.pk).update(status=status)
    for to in (S.SAMPLE_TAKEN, S.IN_PROGRESS):
        if status == S.SAMPLE_TAKEN and to == S.IN_PROGRESS:
            continue
        with pytest.raises(orders.LabError):
            orders.advance(order, by=w.lab_user, to=to)


def test_results_need_a_sample(w: World) -> None:
    order = w.received()
    with pytest.raises(orders.LabError) as e:
        orders.enter_results(order, {w.items(order)["FBS"]: "90"}, by=w.lab_user)
    assert e.value.code == "no_sample"


def test_entering_results_moves_to_in_progress(w: World) -> None:
    order = w.in_progress()
    order = orders.enter_results(order, {w.items(order)["FBS"]: "90"}, by=w.lab_user)
    assert order.status == S.IN_PROGRESS


def test_flags_low_normal_high(w: World) -> None:
    order = w.in_progress()
    ids = w.items(order)
    orders.enter_results(order, {ids["CBC-HB"]: "9,5", ids["FBS"]: "250"}, by=w.lab_user)
    flags = {i.test.code: (i.value, i.flag) for i in order.items.select_related("test")}
    assert flags == {"CBC-HB": ("9.5", "low"), "FBS": ("250", "high")}
    orders.enter_results(order, {ids["FBS"]: "90"}, by=w.lab_user)
    assert order.items.get(pk=ids["FBS"]).flag == "normal"


def test_text_results_have_no_flag(w: World) -> None:
    order = orders.receive(w.order([w.malaria]), w.lab, by=w.lab_user)
    orders.advance(order, by=w.lab_user, to=S.SAMPLE_TAKEN)
    orders.enter_results(order, {w.items(order)["MAL-RDT"]: "إيجابي P. falciparum"}, by=w.lab_user)
    item = order.items.get()
    assert (item.value, item.flag) == ("إيجابي P. falciparum", "")


def test_number_results_must_be_numbers(w: World) -> None:
    order = w.in_progress()
    with pytest.raises(orders.LabError) as e:
        orders.enter_results(order, {w.items(order)["FBS"]: "مرتفع"}, by=w.lab_user)
    assert e.value.code == "not_a_number"


def test_result_for_another_order_is_refused(w: World) -> None:
    order = w.in_progress()
    other = w.in_progress()
    with pytest.raises(orders.LabError) as e:
        orders.enter_results(order, {w.items(other)["FBS"]: "90"}, by=w.lab_user)
    assert e.value.code == "unknown_item"


def test_release_needs_every_result_or_a_report(w: World) -> None:
    order = w.in_progress()
    orders.enter_results(order, {w.items(order)["FBS"]: "90"}, by=w.lab_user)
    with pytest.raises(orders.LabError) as e:
        orders.release(order, by=w.lab_user)
    assert e.value.code == "results_missing"
    upload = SimpleUploadedFile("r.pdf", PDF, content_type="application/pdf")
    orders.attach_report(order, upload, by=w.lab_user)
    assert orders.release(order, by=w.lab_user).status == S.READY


def test_report_upload_becomes_a_record_attachment(w: World) -> None:
    order = w.in_progress()
    response = w.lab_client().post(
        w.lab_url(f"lab-orders/{order.pk}/report/"),
        {"file": SimpleUploadedFile("r.pdf", PDF, content_type="application/pdf")},
        format="multipart",
    )
    assert response.status_code == 200, response.content
    attachment = Attachment.objects.get(pk=response.json()["report"])
    assert attachment.patient == w.patient
    assert attachment.facility == w.lab
    assert attachment.by_patient is False
    fake = w.lab_client().post(
        w.lab_url(f"lab-orders/{order.pk}/report/"),
        {"file": SimpleUploadedFile("r.pdf", b"not a pdf", content_type="application/pdf")},
        format="multipart",
    )
    assert fake.status_code == 400


def test_correction_after_release_keeps_history(w: World, sms_outbox: list[Any]) -> None:
    order = w.in_progress()
    ids = w.items(order)
    orders.enter_results(order, {ids["CBC-HB"]: "9.5", ids["FBS"]: "90"}, by=w.lab_user)
    orders.release(order, by=w.lab_user)
    client = w.lab_client()
    url = w.lab_url(f"lab-orders/{order.pk}/results/")
    no_reason = client.post(url, {"results": [{"item": ids["FBS"], "value": "95"}]}, format="json")
    assert no_reason.json()["code"] == "reason_required"
    fixed = client.post(
        url,
        {"results": [{"item": ids["FBS"], "value": "95"}], "reason": "خطأ في الإدخال"},
        format="json",
    )
    assert fixed.status_code == 200, fixed.content
    assert fixed.json()["corrected_at"]
    event = order.events.get(kind="correction")
    assert event.note == "خطأ في الإدخال"
    assert event.previous == f'{{"{ids["FBS"]}": "90"}}'
    erase = client.post(
        url,
        {"results": [{"item": ids["FBS"], "value": ""}], "reason": "حذف النتيجة"},
        format="json",
    )
    assert erase.json()["code"] == "results_missing"
    assert order.items.get(pk=ids["FBS"]).value == "95"


def test_ready_notifies_patient_and_doctor(w: World) -> None:
    MemoryPushProvider.outbox.clear()
    DeviceToken.objects.create(user=w.account, token="patient-token", platform="android")
    DeviceToken.objects.create(user=w.doctor_user, token="doctor-token", platform="android")
    order = w.in_progress()
    ids = w.items(order)
    orders.enter_results(order, {ids["CBC-HB"]: "13", ids["FBS"]: "90"}, by=w.lab_user)
    orders.release(order, by=w.lab_user)
    sent = {(token, title) for token, title, _ in MemoryPushProvider.outbox}
    assert ("patient-token", "نتائج التحاليل جاهزة") in sent
    assert ("doctor-token", "نتائج تحاليل جاهزة") in sent


# --- Cancelling -------------------------------------------------------------------------------


def test_patient_and_doctor_cancel_before_the_sample(w: World) -> None:
    order = w.order()
    response = client_for(w.account).post(f"/api/v1/me/lab-orders/{order.pk}/cancel/")
    assert response.json()["status"] == "cancelled"
    second = w.received()
    url = (
        f"/api/v1/facilities/{w.clinic.pk}/patients/{w.patient.pk}/"
        f"lab-orders/{second.pk}/cancel/"
    )
    assert client_for(w.doctor_user).post(url, {"reason": "طلب مكرر"}).json()["status"] == (
        "cancelled"
    )
    third = w.in_progress()
    late = client_for(w.account).post(f"/api/v1/me/lab-orders/{third.pk}/cancel/")
    assert late.status_code == 409


def test_only_the_ordering_doctor_cancels(w: World) -> None:
    order = w.order()
    colleague = add_member(w.clinic, "doctor")
    url = f"/api/v1/facilities/{w.clinic.pk}/patients/{w.patient.pk}/lab-orders/{order.pk}/cancel/"
    assert client_for(colleague).post(url).status_code == 404


# --- Who sees what ----------------------------------------------------------------------------


def test_patient_sees_values_only_when_ready(w: World) -> None:
    order = w.in_progress()
    ids = w.items(order)
    orders.enter_results(order, {ids["CBC-HB"]: "9.5", ids["FBS"]: "90"}, by=w.lab_user)
    client = client_for(w.account)
    before = client.get(f"/api/v1/me/lab-orders/{order.pk}/").json()
    assert {i["value"] for i in before["items"]} == {None}
    lab_view = w.lab_client().get(w.lab_url(f"lab-orders/{order.pk}/")).json()
    assert {i["value"] for i in lab_view["items"]} == {"9.5", "90"}
    orders.release(order, by=w.lab_user)
    after = client.get(f"/api/v1/me/lab-orders/{order.pk}/").json()
    assert {(i["value"], i["flag"]) for i in after["items"]} == {("9.5", "low"), ("90", "normal")}
    assert AuditLog.objects.filter(metadata__event="lab.viewed", patient_id=w.patient.pk).exists()


def test_family_account_sees_dependent_orders_only_with_patient_param(w: World) -> None:
    order = w.order()
    stranger = make_user(full_name="غريب")
    Patient.objects.create(user=stranger, full_name="غريب", date_of_birth="1980-01-01", sex="male")
    assert client_for(stranger).get(f"/api/v1/me/lab-orders/{order.pk}/").status_code == 404
    mine = client_for(w.account).get("/api/v1/me/lab-orders/").json()
    assert [o["id"] for o in mine["results"]] == [order.pk]
    assert client_for(stranger).get("/api/v1/me/lab-orders/").json()["results"] == []


def test_other_lab_cannot_see_or_touch_the_order(w: World) -> None:
    order = w.received()
    other = make_facility(kind="lab")
    staff = add_member(other, "lab_staff")
    client = client_for(staff)
    base = f"/api/v1/facilities/{other.pk}/lab-orders/"
    assert client.get(f"{base}{order.pk}/").status_code == 404
    assert client.post(f"{base}{order.pk}/sample-taken/").status_code == 404
    assert client.get(base).json()["results"] == []


def test_lab_owner_cannot_read_orders(w: World) -> None:
    order = w.received()
    owner = client_for(w.lab.created_by)
    assert owner.get(w.lab_url("lab-orders/")).status_code == 403
    assert owner.get(w.lab_url(f"lab-orders/{order.pk}/")).status_code == 403


def test_other_doctors_follow_record_rules(w: World) -> None:
    order = w.order()
    other_clinic = make_facility()
    other_doctor_user = add_member(other_clinic, "doctor")
    other_doctor = StaffMembership.objects.get(user=other_doctor_user)
    url = f"/api/v1/facilities/{other_clinic.pk}/patients/{w.patient.pk}/lab-orders/"
    assert client_for(other_doctor_user).get(url).status_code == 404
    Consent.objects.create(
        patient=w.patient, facility=other_clinic, method="app", starts_at=timezone.now()
    )
    listed = client_for(other_doctor_user).get(url).json()
    assert [o["id"] for o in listed] == [order.pk]
    assert orders.visible_to_doctor(other_doctor, w.patient).count() == 1
    colleague = add_member(w.clinic, "doctor")
    same = f"/api/v1/facilities/{w.clinic.pk}/patients/{w.patient.pk}/lab-orders/"
    Appointment.objects.filter(patient=w.patient).update(doctor=w.doctor)
    assert [o["id"] for o in client_for(colleague).get(same).json()] == [order.pk]


def test_doctor_ready_list(w: World) -> None:
    order = w.in_progress()
    ids = w.items(order)
    orders.enter_results(order, {ids["CBC-HB"]: "13", ids["FBS"]: "90"}, by=w.lab_user)
    orders.release(order, by=w.lab_user)
    rows = client_for(w.doctor_user).get(f"/api/v1/facilities/{w.clinic.pk}/lab-results/").json()
    assert [r["id"] for r in rows] == [order.pk]
    assert rows[0]["items"][0]["value"] == "13"


def test_lab_events_show_in_the_patient_access_log(w: World) -> None:
    order = w.in_progress()
    ids = w.items(order)
    orders.enter_results(order, {ids["CBC-HB"]: "13", ids["FBS"]: "90"}, by=w.lab_user)
    orders.release(order, by=w.lab_user)
    rows = client_for(w.account).get("/api/v1/me/record/access-log/").json()["results"]
    labels = {r["label"] for r in rows}
    assert {"طلب تحاليل", "استلم طلب التحاليل", "أصدر نتائج التحاليل"} <= labels


def test_expiry_task(w: World) -> None:
    from apps.labs.tasks import expire_lab_orders

    order = w.order()
    LabOrder.objects.filter(pk=order.pk).update(expires_at=timezone.now())
    assert expire_lab_orders() == 1


def test_results_appear_in_the_patient_record(w: World) -> None:
    order = w.in_progress()
    ids = w.items(order)
    orders.enter_results(order, {ids["CBC-HB"]: "9.5", ids["FBS"]: "90"}, by=w.lab_user)
    orders.release(order, by=w.lab_user)
    expired = w.order()
    LabOrder.objects.filter(pk=expired.pk).update(status=S.EXPIRED)
    record = client_for(w.account).get("/api/v1/me/record/").json()
    assert [o["id"] for o in record["lab_orders"]] == [order.pk]
    assert record["lab_orders"][0]["items"][0]["flag"] == "low"
    doctor_view = (
        client_for(w.doctor_user)
        .get(f"/api/v1/facilities/{w.clinic.pk}/patients/{w.patient.pk}/record/")
        .json()
    )
    assert [o["id"] for o in doctor_view["lab_orders"]] == [order.pk]


def test_search_prefers_the_plain_test_on_a_tie(w: World) -> None:
    found = client_for(w.account).get("/api/v1/lab-tests/", {"q": "هيموجلوبين"}).json()
    assert found["results"][0]["code"] == "CBC-HB"
