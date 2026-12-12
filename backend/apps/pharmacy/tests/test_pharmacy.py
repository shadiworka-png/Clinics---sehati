"""Drug catalog, pharmacy stock, prescriptions, dispensing and who may see what."""

import contextlib
import io
import threading
import zipfile
from datetime import timedelta
from typing import Any

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import connection
from django.utils import timezone
from openpyxl import Workbook, load_workbook

from apps.accounts.models import User
from apps.audit.models import AuditLog
from apps.booking.models import Appointment
from apps.facilities.models import Facility
from apps.notifications.models import DeviceToken
from apps.notifications.push import MemoryPushProvider
from apps.patients.models import Patient
from apps.pharmacy import prescriptions, stock
from apps.pharmacy.models import (
    Dispense,
    Drug,
    PharmacyStock,
    Prescription,
    PrescriptionLookup,
    PrescriptionTemplate,
)
from apps.records.models import Consent
from apps.staff.models import StaffMembership
from conftest import add_member, client_for, make_facility, make_user

pytestmark = pytest.mark.django_db
S = Prescription.Status
XLSX_TYPE = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


def item(drug: Drug, quantity: int = 2, **extra: Any) -> dict[str, Any]:
    return {
        "drug": drug.pk,
        "dose": "قرص واحد",
        "frequency": "3 مرات يوميًا",
        "duration": "5 أيام",
        "quantity": quantity,
        "instructions": extra.pop("instructions", "بعد الأكل"),
        **extra,
    }


def xlsx(rows: list[list[Any]], name: str = "stock.xlsx") -> SimpleUploadedFile:
    book = Workbook()
    sheet = book.active
    for row in rows:
        sheet.append(row)  # type: ignore[union-attr]
    out = io.BytesIO()
    book.save(out)
    return SimpleUploadedFile(name, out.getvalue(), content_type=XLSX_TYPE)


def appointment_today(patient: Patient, doctor: StaffMembership, by: User) -> None:
    Appointment.objects.create(
        patient=patient,
        facility=doctor.facility,
        doctor=doctor,
        date=timezone.localdate(),
        kind=Appointment.Kind.QUEUE,
        source=Appointment.Source.DESK,
        status=Appointment.Status.IN_CONSULTATION,
        booked_by=by,
    )


class World:
    def __init__(self) -> None:
        self.clinic = make_facility()
        self.doctor_user = add_member(self.clinic, "doctor")
        self.doctor = StaffMembership.objects.get(user=self.doctor_user, facility=self.clinic)
        self.account = make_user(full_name="سعاد")
        self.patient = Patient.objects.create(
            user=self.account, full_name="سعاد", date_of_birth="1990-01-01", sex="female"
        )
        appointment_today(self.patient, self.doctor, self.account)
        self.pharmacy = make_facility(kind="pharmacy")
        self.pharmacist = add_member(self.pharmacy, "pharmacist")
        self.amox = Drug.objects.get(code="AMOX-500")
        self.para = Drug.objects.get(code="PARA-500")
        self.salb = Drug.objects.get(code="SALB-INH")

    def issue(self, rows: list[dict[str, Any]] | None = None) -> Prescription:
        rows = rows or [item(self.amox, 2), item(self.para, 1)]
        return prescriptions.issue(self.doctor, self.patient, rows, note="التهاب لوزتين")

    def last4(self) -> str:
        return self.account.phone[-4:]

    def ph_url(self, tail: str, pharmacy: Facility | None = None) -> str:
        return f"/api/v1/facilities/{(pharmacy or self.pharmacy).pk}/{tail}"

    def looked_up(self, rx: Prescription | None = None) -> Prescription:
        rx = rx or self.issue()
        return prescriptions.lookup(
            self.pharmacy, code=rx.code, phone_last4=self.last4(), by=self.pharmacist
        )

    def items(self, rx: Prescription) -> dict[str, int]:
        return {i.drug.code: i.pk for i in rx.items.select_related("drug")}


@pytest.fixture
def w() -> World:
    return World()


# --- Catalog ----------------------------------------------------------------------------------


def test_starter_catalog_is_loaded_and_searchable(w: World) -> None:
    assert Drug.objects.count() >= 120
    client = client_for(w.account)
    by_arabic = client.get("/api/v1/drugs/", {"q": "اموكسيسيلين"}).json()["results"]
    assert by_arabic[0]["code"].startswith("AMOX")
    by_brand = client.get("/api/v1/drugs/", {"q": "بنادول"}).json()["results"]
    assert by_brand[0]["code"].startswith("PARA")
    by_generic = client.get("/api/v1/drugs/", {"q": "salbutamol"}).json()["results"]
    assert by_generic[0]["code"].startswith("SALB")


def test_only_admins_edit_the_catalog(w: World) -> None:
    body = {"code": "zz-1", "generic_name": "Test", "name_ar": "دواء", "form": "أقراص"}
    assert client_for(w.doctor_user).post("/api/v1/admin/drugs/", body).status_code == 403
    admin = make_user(full_name="مدير", is_platform_admin=True)
    made = client_for(admin).post("/api/v1/admin/drugs/", body)
    assert made.status_code == 201, made.content
    assert made.json()["code"] == "ZZ-1"
    assert client_for(admin).post("/api/v1/admin/drugs/", body).status_code == 400
    off = client_for(admin).patch(f"/api/v1/admin/drugs/{made.json()['id']}/", {"is_active": False})
    assert off.status_code == 200
    found = client_for(w.account).get("/api/v1/drugs/", {"q": "ZZ-1"}).json()["results"]
    assert "ZZ-1" not in {d["code"] for d in found}


# --- Stock ------------------------------------------------------------------------------------


def test_pharmacy_sets_stock_by_hand(w: World) -> None:
    client = client_for(w.pharmacy.created_by)
    url = w.ph_url("stock/")
    made = client.post(url, {"drug": w.amox.pk, "status": "available"})
    assert made.status_code == 200, made.content
    changed = client_for(w.pharmacist).post(url, {"drug": w.amox.pk, "status": "limited"})
    assert changed.json()["status_label"] == "كمية محدودة"
    rows = client.get(url).json()
    assert [(r["drug"]["code"], r["status"]) for r in rows] == [("AMOX-500", "limited")]
    assert client.post(url, {"drug": w.amox.pk, "status": "lots"}).status_code == 400


def test_stock_is_only_for_pharmacies(w: World) -> None:
    client = client_for(w.clinic.created_by)
    assert client.get(f"/api/v1/facilities/{w.clinic.pk}/stock/").status_code == 404
    assert client_for(w.doctor_user).get(w.ph_url("stock/")).status_code == 403


def test_excel_upload_saves_good_rows_and_reports_bad_ones(w: World) -> None:
    PharmacyStock.objects.create(pharmacy=w.pharmacy, drug=w.salb, status="available")
    sheet = xlsx(
        [
            ["drug_code", "status"],
            ["amox-500", "متوفر"],
            ["PARA-500", "كمية محدودة"],
            ["SALB-INH", "غير متوفر"],
            ["NOPE-1", "available"],
            ["PARA-SYR", "ربما"],
            [None, None],
        ]
    )
    response = client_for(w.pharmacist).post(
        w.ph_url("stock/upload/"), {"file": sheet}, format="multipart"
    )
    assert response.status_code == 200, response.content
    data = response.json()
    assert data["updated"] == 3
    assert [(e["row"], e["code"]) for e in data["errors"]] == [(5, "NOPE-1"), (6, "PARA-SYR")]
    statuses = dict(
        PharmacyStock.objects.filter(pharmacy=w.pharmacy).values_list("drug__code", "status")
    )
    assert statuses == {"AMOX-500": "available", "PARA-500": "limited", "SALB-INH": "unavailable"}
    assert AuditLog.objects.filter(metadata__event="stock.uploaded").exists()


@pytest.mark.parametrize(
    ("upload", "code"),
    [
        (SimpleUploadedFile("stock.csv", b"a,b\n"), "bad_file"),
        (SimpleUploadedFile("stock.xlsx", b"not a zip"), "bad_file"),
        ("empty", "empty_file"),
    ],
)
def test_bad_excel_files_are_refused(w: World, upload: Any, code: str) -> None:
    file = xlsx([["drug_code", "status"]]) if upload == "empty" else upload
    with pytest.raises(stock.StockError) as e:
        stock.upload(w.pharmacy, file, by=w.pharmacist)
    assert e.value.code == code


def test_large_excel_files_are_refused(w: World) -> None:
    big = SimpleUploadedFile("stock.xlsx", b"x" * (stock.MAX_UPLOAD_BYTES + 1))
    with pytest.raises(stock.StockError) as e:
        stock.upload(w.pharmacy, big, by=w.pharmacist)
    assert e.value.code == "file_too_large"


def test_zip_bombs_are_refused(w: World) -> None:
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("xl/sharedStrings.xml", b"0" * (stock.MAX_UNPACKED_BYTES + 1))
    with pytest.raises(stock.StockError) as e:
        stock.upload(w.pharmacy, SimpleUploadedFile("s.xlsx", out.getvalue()), by=w.pharmacist)
    assert e.value.code == "file_too_large"


def test_stock_template_round_trips(w: World) -> None:
    stock.set_status(w.pharmacy, w.amox, "limited", by=w.pharmacist)
    response = client_for(w.pharmacist).get(w.ph_url("stock/upload/"))
    assert response.status_code == 200
    assert response["Content-Type"] == XLSX_TYPE
    book = load_workbook(io.BytesIO(response.content))
    rows = {r[0]: r[1] for r in book.active.iter_rows(min_row=2, values_only=True)}  # type: ignore[union-attr]
    assert rows["AMOX-500"] == "كمية محدودة"
    assert len(rows) == Drug.objects.filter(is_active=True).count()
    again = stock.upload(
        w.pharmacy, SimpleUploadedFile("s.xlsx", response.content), by=w.pharmacist
    )
    assert again.updated == 1
    assert again.errors == []


# --- Prescribing ------------------------------------------------------------------------------


def test_doctor_prescribes_and_patient_gets_the_code(
    w: World, sms_outbox: list[tuple[str, str]]
) -> None:
    DeviceToken.objects.create(user=w.account, token="tok-1", platform="android")
    response = client_for(w.doctor_user).post(
        f"/api/v1/facilities/{w.clinic.pk}/patients/{w.patient.pk}/prescriptions/",
        {"items": [item(w.amox, 2), item(w.para, 1)], "note": "التهاب لوزتين"},
        format="json",
    )
    assert response.status_code == 201, response.content
    data = response.json()
    assert data["status"] == "active"
    assert [(i["drug"]["code"], i["due"]) for i in data["items"]] == [
        ("AMOX-500", 2),
        ("PARA-500", 1),
    ]
    rx = Prescription.objects.get(pk=data["id"])
    assert len(rx.code) == 8
    assert abs(rx.valid_until - rx.issued_at - timedelta(days=30)) < timedelta(seconds=5)
    assert any(rx.code in text for phone, text in sms_outbox if phone == w.account.phone)
    assert any(rx.code in body for _, _, body in MemoryPushProvider.outbox)
    assert AuditLog.objects.filter(metadata__event="rx.issued", patient_id=w.patient.pk).exists()


def test_prescribing_needs_an_appointment_today(w: World) -> None:
    Appointment.objects.filter(patient=w.patient).update(date=timezone.localdate() - timedelta(1))
    with pytest.raises(prescriptions.RxError) as e:
        w.issue()
    assert e.value.code == "no_appointment"


@pytest.mark.parametrize(
    ("rows", "code"),
    [
        ([], "no_items"),
        ("dup", "duplicate_drug"),
        ([{"drug": 999999}], "unknown_drug"),
        ("many", "too_many_items"),
    ],
)
def test_items_are_checked(w: World, rows: Any, code: str) -> None:
    if rows == "dup":
        rows = [item(w.amox), item(w.amox)]
    elif rows == "many":
        rows = [item(d) for d in Drug.objects.all()[: prescriptions.MAX_ITEMS + 1]]
    elif rows and "dose" not in rows[0]:
        rows = [{**item(w.amox), **rows[0]}]
    with pytest.raises(prescriptions.RxError) as e:
        prescriptions.issue(w.doctor, w.patient, rows)
    assert e.value.code == code


def test_inactive_drug_cannot_be_prescribed(w: World) -> None:
    Drug.objects.filter(pk=w.amox.pk).update(is_active=False)
    with pytest.raises(prescriptions.RxError) as e:
        w.issue([item(w.amox)])
    assert e.value.code == "unknown_drug"


def test_quantity_limits_come_from_the_api(w: World) -> None:
    url = f"/api/v1/facilities/{w.clinic.pk}/patients/{w.patient.pk}/prescriptions/"
    bad = client_for(w.doctor_user).post(url, {"items": [item(w.amox, 100)]}, format="json")
    assert bad.status_code == 400


def test_note_and_instructions_are_encrypted(w: World) -> None:
    rx = w.issue()
    with connection.cursor() as cursor:
        cursor.execute("SELECT note FROM pharmacy_prescription WHERE id = %s", [rx.pk])
        assert "لوزتين" not in cursor.fetchone()[0]
        cursor.execute(
            "SELECT instructions FROM pharmacy_prescriptionitem WHERE prescription_id = %s",
            [rx.pk],
        )
        assert all("الأكل" not in row[0] for row in cursor.fetchall())


def test_only_the_prescribing_doctor_cancels(w: World) -> None:
    rx = w.issue()
    colleague = add_member(w.clinic, "doctor")
    url = f"/api/v1/facilities/{w.clinic.pk}/patients/{w.patient.pk}/prescriptions/{rx.pk}/cancel/"
    assert client_for(colleague).post(url).status_code == 404
    done = client_for(w.doctor_user).post(url, {"reason": "خطأ"})
    assert done.json()["status"] == "cancelled"
    assert client_for(w.doctor_user).post(url).status_code == 409


def test_doctor_templates(w: World) -> None:
    client = client_for(w.doctor_user)
    body = {"name": "التهاب اللوزتين للبالغين", "items": [item(w.amox, 1), item(w.para, 1)]}
    made = client.post("/api/v1/me/prescription-templates/", body, format="json")
    assert made.status_code == 201, made.content
    data = made.json()
    assert [d["code"] for d in data["drugs"]] == ["AMOX-500", "PARA-500"]
    url = f"/api/v1/me/prescription-templates/{data['id']}/"
    changed = client.put(url, {**body, "items": [item(w.salb, 1)]}, format="json")
    assert [d["code"] for d in changed.json()["drugs"]] == ["SALB-INH"]
    other = add_member(make_facility(), "doctor")
    assert client_for(other).get(url).status_code == 404
    assert client_for(other).get("/api/v1/me/prescription-templates/").json() == []
    assert client_for(w.account).get("/api/v1/me/prescription-templates/").status_code == 403
    dup = client.post(
        "/api/v1/me/prescription-templates/",
        {"name": "x", "items": [item(w.amox), item(w.amox)]},
        format="json",
    )
    assert dup.status_code == 400
    assert client.delete(url).status_code == 204
    assert PrescriptionTemplate.objects.count() == 0


# --- At the pharmacy --------------------------------------------------------------------------


def test_pharmacist_finds_by_code_and_phone(w: World) -> None:
    rx = w.issue()
    client = client_for(w.pharmacist)
    detail = w.ph_url(f"prescriptions/{rx.pk}/")
    assert client.get(detail).status_code == 404
    found = client.post(
        w.ph_url("prescriptions/lookup/"), {"code": rx.code.lower(), "phone_last4": w.last4()}
    )
    assert found.status_code == 200, found.content
    data = found.json()
    assert data["patient"]["full_name"] == "سعاد"
    assert data["note"] == "التهاب لوزتين"
    assert client.get(detail).status_code == 200
    assert AuditLog.objects.filter(metadata__event="rx.looked_up").exists()


def test_lookup_access_lasts_a_day(w: World) -> None:
    rx = w.looked_up()
    PrescriptionLookup.objects.update(at=timezone.now() - timedelta(hours=25))
    assert client_for(w.pharmacist).get(w.ph_url(f"prescriptions/{rx.pk}/")).status_code == 404


def test_wrong_phone_or_code_finds_nothing(w: World) -> None:
    rx = w.issue()
    client = client_for(w.pharmacist)
    url = w.ph_url("prescriptions/lookup/")
    assert client.post(url, {"code": rx.code, "phone_last4": "0000"}).status_code == 404
    assert client.post(url, {"code": "ZZZZZZZZ", "phone_last4": w.last4()}).status_code == 404
    assert client.post(url, {"code": rx.code, "phone_last4": "12"}).status_code == 404


def test_lookups_are_rate_limited_without_reset(w: World) -> None:
    rx = w.issue()
    for i in range(prescriptions.LOOKUPS_PER_WINDOW):
        code, last4 = (rx.code, w.last4()) if i % 2 else ("ZZZZZZZZ", "1234")
        with contextlib.suppress(prescriptions.RxError):
            prescriptions.lookup(w.pharmacy, code=code, phone_last4=last4, by=w.pharmacist)
    blocked = client_for(w.pharmacist).post(
        w.ph_url("prescriptions/lookup/"), {"code": rx.code, "phone_last4": w.last4()}
    )
    assert blocked.status_code == 429


def test_dependent_prescription_uses_the_family_phone(w: World) -> None:
    child = Patient.objects.create(
        manager=w.account, full_name="ليان", date_of_birth="2019-05-01", sex="female"
    )
    appointment_today(child, w.doctor, w.account)
    rx = prescriptions.issue(w.doctor, child, [item(Drug.objects.get(code="PARA-SYR"), 1)])
    found = prescriptions.lookup(w.pharmacy, code=rx.code, phone_last4=w.last4(), by=w.pharmacist)
    assert found.pk == rx.pk


def test_partial_then_full_dispensing_at_two_pharmacies(w: World) -> None:
    rx = w.looked_up()
    ids = w.items(rx)
    client = client_for(w.pharmacist)
    first = client.post(
        w.ph_url(f"prescriptions/{rx.pk}/dispense/"),
        {"lines": [{"item": ids["AMOX-500"], "quantity": 1}], "note": "علبة واحدة فقط"},
        format="json",
    )
    assert first.status_code == 200, first.content
    data = first.json()
    assert data["status"] == "partly_dispensed"
    assert {i["drug"]["code"]: i["due"] for i in data["items"]} == {"AMOX-500": 1, "PARA-500": 1}
    other = make_facility(kind="pharmacy")
    other_ph = add_member(other, "pharmacist")
    prescriptions.lookup(other, code=rx.code, phone_last4=w.last4(), by=other_ph)
    second = client_for(other_ph).post(
        w.ph_url(f"prescriptions/{rx.pk}/dispense/", other),
        {
            "lines": [
                {"item": ids["AMOX-500"], "quantity": 1},
                {"item": ids["PARA-500"], "quantity": 1},
            ]
        },
        format="json",
    )
    assert second.json()["status"] == "dispensed"
    assert len(second.json()["dispenses"]) == 2
    third = client.post(
        w.ph_url(f"prescriptions/{rx.pk}/dispense/"),
        {"lines": [{"item": ids["PARA-500"], "quantity": 1}]},
        format="json",
    )
    assert third.status_code == 409
    assert third.json()["code"] == "already_dispensed"
    listed = client.get(w.ph_url("dispenses/")).json()["results"]
    assert [r["id"] for r in listed] == [rx.pk]


def test_more_than_due_is_refused(w: World) -> None:
    rx = w.looked_up()
    ids = w.items(rx)
    with pytest.raises(prescriptions.RxError) as e:
        prescriptions.dispense(rx, w.pharmacy, {ids["AMOX-500"]: 3}, by=w.pharmacist)
    assert e.value.code == "more_than_due"
    assert Dispense.objects.count() == 0


@pytest.mark.parametrize(
    ("lines", "code"),
    [({}, "nothing_to_dispense"), ({"x": 0}, "nothing_to_dispense"), ({"bad": 1}, "bad_item")],
)
def test_dispense_input_is_checked(w: World, lines: dict[str, int], code: str) -> None:
    rx = w.looked_up()
    real = {(999999 if k == "bad" else w.items(rx)["AMOX-500"]): v for k, v in lines.items()}
    with pytest.raises(prescriptions.RxError) as e:
        prescriptions.dispense(rx, w.pharmacy, real, by=w.pharmacist)
    assert e.value.code == code


@pytest.mark.parametrize("status", [S.CANCELLED, S.EXPIRED])
def test_closed_prescriptions_cannot_be_dispensed_or_found(w: World, status: str) -> None:
    rx = w.looked_up()
    Prescription.objects.filter(pk=rx.pk).update(status=status)
    with pytest.raises(prescriptions.RxError) as e:
        prescriptions.dispense(rx, w.pharmacy, {w.items(rx)["AMOX-500"]: 1}, by=w.pharmacist)
    assert e.value.code == "not_open"
    with pytest.raises(prescriptions.RxError):
        prescriptions.lookup(w.pharmacy, code=rx.code, phone_last4=w.last4(), by=w.pharmacist)


def test_past_validity_cannot_be_dispensed(w: World) -> None:
    rx = w.looked_up()
    Prescription.objects.filter(pk=rx.pk).update(valid_until=timezone.now())
    with pytest.raises(prescriptions.RxError) as e:
        prescriptions.dispense(rx, w.pharmacy, {w.items(rx)["AMOX-500"]: 1}, by=w.pharmacist)
    assert e.value.code == "not_open"


def test_other_pharmacy_and_owner_cannot_see_prescriptions(w: World) -> None:
    rx = w.looked_up()
    other = make_facility(kind="pharmacy")
    staff = add_member(other, "pharmacist")
    assert client_for(staff).get(w.ph_url(f"prescriptions/{rx.pk}/", other)).status_code == 404
    dispense = client_for(staff).post(
        w.ph_url(f"prescriptions/{rx.pk}/dispense/", other), {"lines": []}, format="json"
    )
    assert dispense.status_code == 404
    owner = client_for(w.pharmacy.created_by)
    assert owner.get(w.ph_url(f"prescriptions/{rx.pk}/")).status_code == 403
    assert owner.post(w.ph_url("prescriptions/lookup/"), {}).status_code == 403


def test_dispensing_tells_the_patient(w: World) -> None:
    DeviceToken.objects.create(user=w.account, token="tok-1", platform="android")
    rx = w.looked_up()
    MemoryPushProvider.outbox.clear()
    prescriptions.dispense(rx, w.pharmacy, {w.items(rx)["AMOX-500"]: 1}, by=w.pharmacist)
    assert [title for _, title, _ in MemoryPushProvider.outbox] == ["صُرف جزء من الوصفة"]


@pytest.mark.django_db(transaction=True, serialized_rollback=True)
@pytest.mark.usefixtures("concurrent_db")
def test_two_pharmacists_at_once_never_dispense_twice() -> None:
    world = World()
    rx = world.issue([item(world.amox, 1)])
    other = make_facility(kind="pharmacy")
    staff = [(world.pharmacy, world.pharmacist), (other, add_member(other, "pharmacist"))]
    for pharmacy, user in staff:
        prescriptions.lookup(pharmacy, code=rx.code, phone_last4=world.last4(), by=user)
    item_id = world.items(rx)["AMOX-500"]
    results: list[int] = []
    barrier = threading.Barrier(len(staff))

    def attempt(pharmacy: Facility, user: User) -> None:
        try:
            barrier.wait()
            response = client_for(user).post(
                f"/api/v1/facilities/{pharmacy.pk}/prescriptions/{rx.pk}/dispense/",
                {"lines": [{"item": item_id, "quantity": 1}]},
                format="json",
            )
            results.append(response.status_code)
        finally:
            connection.close()

    threads = [threading.Thread(target=attempt, args=pair) for pair in staff]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert sorted(results) == [200, 409]
    assert Dispense.objects.filter(prescription=rx).count() == 1
    rx.refresh_from_db()
    assert rx.status == S.DISPENSED
    assert rx.items.get().dispensed == 1


# --- Patient side -----------------------------------------------------------------------------


def test_patient_sees_pharmacies_with_stock(w: World) -> None:
    rx = w.issue()
    full = w.pharmacy
    stock.set_status(full, w.amox, "available", by=w.pharmacist)
    stock.set_status(full, w.para, "limited", by=w.pharmacist)
    half = make_facility(kind="pharmacy")
    stock.set_status(half, w.amox, "available", by=half.created_by)
    empty = make_facility(kind="pharmacy")
    stock.set_status(empty, w.amox, "unavailable", by=empty.created_by)
    pending = make_facility(kind="pharmacy", status=Facility.Status.PENDING)
    stock.set_status(pending, w.amox, "available", by=pending.created_by)
    rows = client_for(w.account).get(f"/api/v1/me/prescriptions/{rx.pk}/pharmacies/").json()
    assert [r["id"] for r in rows] == [full.pk, half.pk]
    assert rows[0]["available"] == [w.amox.pk]
    assert rows[0]["limited"] == [w.para.pk]
    assert rows[1]["missing"] == [w.para.pk]


def test_pharmacies_only_for_what_is_still_due(w: World) -> None:
    rx = w.looked_up()
    stock.set_status(w.pharmacy, w.amox, "available", by=w.pharmacist)
    prescriptions.dispense(rx, w.pharmacy, {w.items(rx)["AMOX-500"]: 2}, by=w.pharmacist)
    rows = client_for(w.account).get(f"/api/v1/me/prescriptions/{rx.pk}/pharmacies/").json()
    assert rows == []


def test_patient_lists_and_reads_own_prescriptions(w: World) -> None:
    rx = w.issue()
    client = client_for(w.account)
    listed = client.get("/api/v1/me/prescriptions/").json()["results"]
    assert [r["id"] for r in listed] == [rx.pk]
    assert client.get(f"/api/v1/me/prescriptions/{rx.pk}/").json()["code"] == rx.code
    stranger = client_for(make_user())
    assert stranger.get(f"/api/v1/me/prescriptions/{rx.pk}/").status_code == 404
    assert stranger.get(f"/api/v1/me/prescriptions/{rx.pk}/pharmacies/").status_code == 404


def test_family_account_sees_dependent_prescriptions_with_patient_param(w: World) -> None:
    child = Patient.objects.create(
        manager=w.account, full_name="ليان", date_of_birth="2019-05-01", sex="female"
    )
    appointment_today(child, w.doctor, w.account)
    rx = prescriptions.issue(w.doctor, child, [item(w.para, 1)])
    client = client_for(w.account)
    assert client.get("/api/v1/me/prescriptions/").json()["results"] == []
    rows = client.get("/api/v1/me/prescriptions/", {"patient": child.pk}).json()["results"]
    assert [r["id"] for r in rows] == [rx.pk]


def test_other_doctors_follow_record_rules(w: World) -> None:
    rx = w.issue()
    other_clinic = make_facility()
    other_doctor_user = add_member(other_clinic, "doctor")
    url = f"/api/v1/facilities/{other_clinic.pk}/patients/{w.patient.pk}/prescriptions/"
    assert client_for(other_doctor_user).get(url).status_code == 404
    Consent.objects.create(
        patient=w.patient, facility=other_clinic, method="app", starts_at=timezone.now()
    )
    listed = client_for(other_doctor_user).get(url).json()
    assert [r["id"] for r in listed] == [rx.pk]


def test_prescriptions_appear_in_the_record_and_access_log(w: World) -> None:
    rx = w.looked_up()
    prescriptions.dispense(rx, w.pharmacy, {w.items(rx)["AMOX-500"]: 2}, by=w.pharmacist)
    record = client_for(w.account).get("/api/v1/me/record/").json()
    assert [r["id"] for r in record["prescriptions"]] == [rx.pk]
    doctor_view = (
        client_for(w.doctor_user)
        .get(f"/api/v1/facilities/{w.clinic.pk}/patients/{w.patient.pk}/record/")
        .json()
    )
    assert [r["id"] for r in doctor_view["prescriptions"]] == [rx.pk]
    rows = client_for(w.account).get("/api/v1/me/record/access-log/").json()["results"]
    labels = {r["label"] for r in rows}
    assert {"كتب وصفة طبية", "فتح الوصفة في الصيدلية", "صرف جزءًا من الوصفة"} <= labels


def test_expiry_task(w: World) -> None:
    from apps.pharmacy.tasks import expire_prescriptions

    rx = w.issue()
    done = w.issue([item(w.salb, 1)])
    Prescription.objects.filter(pk=done.pk).update(status=S.DISPENSED)
    Prescription.objects.update(valid_until=timezone.now())
    assert expire_prescriptions() == 1
    rx.refresh_from_db()
    assert rx.status == S.EXPIRED


def _controlled_rx(w: World) -> tuple[Prescription, dict[str, int]]:
    tram = Drug.objects.get(code="TRAM-50")
    assert tram.controlled  # flagged by the migration
    rx = w.issue([item(tram, 2), item(w.para, 1)])
    prescriptions.lookup(w.pharmacy, code=rx.code, phone_last4=w.last4(), by=w.pharmacist)
    return rx, w.items(rx)


def test_controlled_medicine_needs_the_id_check(w: World) -> None:
    rx, ids = _controlled_rx(w)
    client = client_for(w.pharmacist)
    url = w.ph_url(f"prescriptions/{rx.pk}/dispense/")
    refused = client.post(url, {"lines": [{"item": ids["TRAM-50"], "quantity": 2}]}, format="json")
    assert refused.status_code == 400
    assert refused.json()["code"] == "id_check_required"
    ok = client.post(
        url, {"lines": [{"item": ids["TRAM-50"], "quantity": 2}], "id_checked": True}, format="json"
    )
    assert ok.status_code == 200, ok.content
    assert ok.json()["dispenses"][0]["id_checked"] is True
    log = AuditLog.objects.get(metadata__event="rx.partly_dispensed")
    assert log.metadata["controlled"] == 1 and log.metadata["id_checked"] is True


def test_controlled_medicine_is_dispensed_whole_only(w: World) -> None:
    rx, ids = _controlled_rx(w)
    with pytest.raises(prescriptions.RxError) as e:
        prescriptions.dispense(
            rx, w.pharmacy, {ids["TRAM-50"]: 1}, by=w.pharmacist, id_checked=True
        )
    assert e.value.code == "controlled_whole_only"
    assert Dispense.objects.count() == 0


def test_other_medicines_on_the_same_prescription_stay_flexible(w: World) -> None:
    rx, ids = _controlled_rx(w)
    d = prescriptions.dispense(rx, w.pharmacy, {ids["PARA-500"]: 1}, by=w.pharmacist)
    assert d.id_checked is False  # no controlled medicine in this hand-over
    d = prescriptions.dispense(
        rx, w.pharmacy, {ids["TRAM-50"]: 2}, by=w.pharmacist, id_checked=True
    )
    assert d.id_checked is True
    rx.refresh_from_db()
    assert rx.status == S.DISPENSED


def test_admin_can_flag_a_drug_as_controlled(w: World) -> None:
    admin = make_user(is_platform_admin=True)
    response = client_for(admin).patch(
        f"/api/v1/admin/drugs/{w.amox.pk}/", {"controlled": True}, format="json"
    )
    assert response.status_code == 200, response.content
    w.amox.refresh_from_db()
    assert w.amox.controlled is True
    found = client_for(w.doctor_user).get("/api/v1/drugs/", {"q": "ترامادول"}).json()
    assert found["results"][0]["controlled"] is True
