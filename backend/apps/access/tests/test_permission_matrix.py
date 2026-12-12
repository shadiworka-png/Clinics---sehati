"""Every endpoint x every role. Proves each role reaches only what it should (SPEC §4.1).

A request is "allowed" when it is not refused with 401/403/404; business-rule errors
(400/409) still count as allowed because the permission layer let the request through.
"""

import inspect
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from apps.billing import invoices, payments
from apps.billing.models import Plan
from apps.booking.models import Appointment
from apps.core.files import save_encrypted
from apps.facilities.models import Facility
from apps.labs import orders as lab_orders
from apps.labs.models import LabOffer, LabOrder, LabTest
from apps.patients.models import Patient
from apps.pharmacy import prescriptions
from apps.pharmacy.models import Drug, PrescriptionTemplate
from apps.records import consents
from apps.records.models import Attachment, EmergencyAccess, Icd10Code, Visit, VisitTemplate
from apps.staff.models import StaffMembership
from conftest import add_member, client_for, make_facility, make_user

pytestmark = pytest.mark.django_db

ACTORS = (
    "anonymous",
    "patient",
    "owner",
    "receptionist",
    "doctor",
    "lab_staff",
    "pharmacist",
    "other_owner",
    "admin",
)
STAFF = {"owner", "receptionist", "doctor", "lab_staff", "pharmacist"}
EVERYONE_SIGNED_IN = set(ACTORS) - {"anonymous"}
DENIED = {401, 403, 404}


@dataclass
class World:
    facility_id: int
    doctor_membership: int
    receptionist_membership: int
    clients: dict[str, APIClient]
    extra: dict[str, int]  # more ids for paths, e.g. {icd}
    values: dict[str, str]  # request values that must match the world, e.g. an order code


@pytest.fixture
def world() -> World:
    owner = make_user(full_name="owner")
    facility = make_facility(owner)
    other_owner = make_user(full_name="other")
    make_facility(other_owner)
    users = {
        "owner": owner,
        "receptionist": add_member(facility, "receptionist"),
        "doctor": add_member(facility, "doctor"),
        "lab_staff": add_member(facility, "lab_staff"),
        "pharmacist": add_member(facility, "pharmacist"),
        "patient": make_user(full_name="patient"),
        "other_owner": other_owner,
        "admin": make_user(is_platform_admin=True),
    }
    clients = {name: client_for(user) for name, user in users.items()}
    clients["anonymous"] = client_for(None)
    doctor = StaffMembership.objects.get(user=users["doctor"])
    # The "patient" actor has a profile; the facility has registered them, so its doctor may ask.
    me = Patient.objects.create(
        user=users["patient"],
        full_name="مريض",
        date_of_birth="1990-01-01",
        sex="male",
        registered_by_facility=facility,
    )
    consent = consents.grant(me, facility, by=users["patient"], method="app")
    creq = consents.request_access(doctor, me, scope="facility", duration="until_revoked")
    Appointment.objects.create(
        patient=me,
        facility=facility,
        doctor=doctor,
        date=timezone.localdate(),
        kind="queue",
        source="desk",
        status="checked_in",
        booked_by=users["receptionist"],
    )
    visit = Visit.objects.create(
        patient=me, facility=facility, doctor=doctor, visit_date=timezone.localdate()
    )
    template = VisitTemplate.objects.create(owner=users["doctor"], name="قالب")
    attachment = Attachment.objects.create(
        patient=me,
        facility=facility,
        title="تقرير",
        storage_key=save_encrypted("records/test", b"%PDF-1.4 test", "application/pdf"),
        content_type="application/pdf",
        size=13,
        uploaded_by=users["doctor"],
    )
    lab = make_facility(owner, kind=Facility.Kind.LAB)
    add_member(lab, "lab_staff", users["lab_staff"])
    tests = list(LabTest.objects.order_by("pk")[:2])
    offers = [LabOffer.objects.create(lab=lab, test=t, price=1000) for t in tests]
    open_order = lab_orders.create_order(doctor, me, [t.pk for t in tests])
    done_order = lab_orders.create_order(doctor, me, [t.pk for t in tests])
    LabOrder.objects.filter(pk=done_order.pk).update(
        lab=lab, status=LabOrder.Status.READY, report=attachment, ready_at=timezone.now()
    )
    pharmacy = make_facility(owner, kind=Facility.Kind.PHARMACY)
    add_member(pharmacy, "pharmacist", users["pharmacist"])
    drugs = list(Drug.objects.order_by("pk")[:2])
    rx_items = [{"drug": d.pk, "dose": "1", "frequency": "مرتين", "quantity": 1} for d in drugs]
    rx = prescriptions.issue(doctor, me, rx_items)
    prescriptions.lookup(
        pharmacy, code=rx.code, phone_last4=users["patient"].phone[-4:], by=users["pharmacist"]
    )
    rx_template = PrescriptionTemplate.objects.create(
        owner=users["doctor"], name="قالب", items=rx_items
    )
    clinic = Facility.objects.get(pk=facility.pk)
    bill = [{"description": "كشف", "unit_price": 3000}]
    draft = invoices.save_draft(clinic, by=users["receptionist"], lines=bill, customer_name="زائر")
    issued = invoices.issue(
        invoices.save_draft(clinic, by=users["receptionist"], lines=bill, patient=me),
        by=users["receptionist"],
    )
    wallet = payments.start_wallet(
        issued, by=users["patient"], provider_name="mock", phone="777123456"
    )
    plan = Plan.objects.create(name="أساسية", monthly_price=20000)
    return World(
        facility_id=facility.pk,
        doctor_membership=doctor.pk,
        receptionist_membership=StaffMembership.objects.get(user=users["receptionist"]).pk,
        clients=clients,
        extra={
            "icd": Icd10Code.objects.order_by("pk").values_list("pk", flat=True).first() or 0,
            "pid": me.pk,
            "consent": consent.pk,
            "creq": creq.pk,
            "vid": visit.pk,
            "tpl": template.pk,
            "att": attachment.pk,
            "lab": lab.pk,
            "offer": offers[0].pk,
            "ltest": tests[0].pk,
            "mlo": open_order.pk,
            "loid": done_order.pk,
            "dlo": open_order.pk,
            "ph": pharmacy.pk,
            "rx": rx.pk,
            "drx": prescriptions.issue(doctor, me, rx_items).pk,
            "mrx": rx.pk,
            "drug": drugs[0].pk,
            "ptpl": rx_template.pk,
            "inv": draft.pk,
            "iinv": issued.pk,
            "minv": issued.pk,
            "plan": plan.pk,
            "emg": EmergencyAccess.objects.create(
                patient=me,
                facility=facility,
                doctor=doctor,
                reason="فاقد الوعي",
                starts_at=timezone.now(),
                ends_at=timezone.now(),
            ).pk,
        },
        values={
            "code": open_order.code,
            "rx_code": rx.code,
            "last4": users["patient"].phone[-4:],
            "ref": wallet.reference,
        },
    )


@dataclass(frozen=True)
class Endpoint:
    method: str
    path: str  # formatted with {f}, {doc}, {rec}
    allowed: frozenset[str]
    body: Callable[..., dict[str, Any] | list[Any]] | None = None

    def __str__(self) -> str:
        return f"{self.method} {self.path}"


def E(method: str, path: str, allowed: set[str], body: Any = None) -> Endpoint:  # noqa: N802
    return Endpoint(method, path, frozenset(allowed), body)


FAC = "/api/v1/facilities/{f}"
LAB = "/api/v1/facilities/{lab}"
PH = "/api/v1/facilities/{ph}"
BILLING = {"owner", "receptionist", "lab_staff", "pharmacist"}
DRAFT = {"lines": [{"description": "كشف", "unit_price": 1000}], "customer_name": "زائر"}
RX_ITEM = {"drug": 1, "dose": "1", "frequency": "مرتين", "quantity": 1}
ENDPOINTS = [
    E("GET", "/api/v1/me/", EVERYONE_SIGNED_IN),
    E("GET", "/api/v1/me/facilities/", EVERYONE_SIGNED_IN),
    E("GET", "/api/v1/me/dependents/", EVERYONE_SIGNED_IN),
    E("GET", "/api/v1/legal/", set(ACTORS)),
    E("POST", "/api/v1/me/terms/", EVERYONE_SIGNED_IN),
    E("POST", "/api/v1/me/record-consent/", EVERYONE_SIGNED_IN),
    E("GET", "/api/v1/app/config/", set(ACTORS)),
    E("GET", "/api/v1/districts/", set(ACTORS)),
    E("GET", "/api/v1/specialties/", set(ACTORS)),
    E("GET", "/api/v1/search/doctors/", set(ACTORS)),
    E("GET", "/api/v1/search/facilities/", set(ACTORS)),
    E("GET", f"{FAC}/", STAFF),
    E("PATCH", f"{FAC}/", {"owner"}, lambda: {"address": "عنوان"}),
    E("POST", f"{FAC}/resubmit/", {"owner"}),
    E("GET", f"{FAC}/licenses/", {"owner"}),
    E("POST", f"{FAC}/licenses/", {"owner"}),
    E("GET", f"{FAC}/services/", STAFF),
    E("POST", f"{FAC}/services/", {"owner"}, lambda: {"name": "كشف", "price_yer": 1000}),
    E("GET", f"{FAC}/staff/", {"owner"}),
    E(
        "POST",
        f"{FAC}/staff/",
        {"owner"},
        lambda: {"phone": "779999999", "full_name": "x", "role": "receptionist"},
    ),
    E("DELETE", f"{FAC}/staff/{{rec}}/", {"owner"}),
    E("GET", f"{FAC}/doctors/", STAFF),
    E("GET", f"{FAC}/doctors/{{doc}}/", STAFF),
    E("PATCH", f"{FAC}/doctors/{{doc}}/", {"owner", "doctor"}, lambda: {"bio": "x"}),
    E("GET", f"{FAC}/doctors/{{doc}}/hours/", STAFF),
    E("PUT", f"{FAC}/doctors/{{doc}}/hours/", {"owner"}, lambda: []),
    E("GET", f"{FAC}/patients/", {"owner", "receptionist"}),
    E(
        "POST",
        f"{FAC}/patients/",
        {"owner", "receptionist"},
        lambda: {"full_name": "م", "date_of_birth": "2000-01-01", "sex": "male"},
    ),
    E("GET", f"{FAC}/policy/", {"owner", "receptionist"}),
    E("PUT", f"{FAC}/policy/", {"owner"}, lambda: {"booking_window_days": 10}),
    E("GET", f"{FAC}/queues/", {"owner", "receptionist"}),
    E("POST", f"{FAC}/appointments/", {"owner", "receptionist"}),
    E("POST", f"{FAC}/sync/", {"owner", "receptionist"}),
    E("GET", f"{FAC}/dashboard/", {"owner"}),
    E("GET", f"{FAC}/doctors/{{doc}}/queue/", {"owner", "receptionist", "doctor"}),
    E("POST", "/api/v1/appointments/", EVERYONE_SIGNED_IN),
    E("GET", "/api/v1/me/appointments/", EVERYONE_SIGNED_IN),
    E("POST", "/api/v1/ws-ticket/", EVERYONE_SIGNED_IN),
    E("POST", "/api/v1/me/devices/", EVERYONE_SIGNED_IN),
    E("DELETE", "/api/v1/me/devices/", EVERYONE_SIGNED_IN),
    E("GET", "/api/v1/admin/facilities/", {"admin"}),
    E("GET", "/api/v1/admin/facilities/{f}/", {"admin"}),
    E("POST", "/api/v1/admin/facilities/{f}/approve/", {"admin"}),
    E("POST", "/api/v1/admin/facilities/{f}/reject/", {"admin"}, lambda: {"message": "x"}),
    E("POST", "/api/v1/admin/facilities/{f}/request-info/", {"admin"}, lambda: {"message": "x"}),
    E("GET", "/api/v1/admin/users/", {"admin"}),
    E("GET", "/api/v1/admin/stats/", {"admin"}),
    E("GET", "/api/v1/admin/duplicates/", {"admin"}),
    # Phase 4: medical record and consent
    E("GET", "/api/v1/icd10/", EVERYONE_SIGNED_IN),
    E("GET", "/api/v1/admin/icd10/", {"admin"}),
    E(
        "POST",
        "/api/v1/admin/icd10/",
        {"admin"},
        lambda: {"code": "Z99.8", "label_ar": "حالة أخرى", "label_en": "Other"},
    ),
    E("GET", "/api/v1/admin/icd10/{icd}/", {"admin"}),
    E("PATCH", "/api/v1/admin/icd10/{icd}/", {"admin"}, lambda: {"label_ar": "تسمية"}),
    # Consent: the patient side. Accounts without a patient profile have nothing to manage.
    E("GET", "/api/v1/me/record/", {"patient"}),
    E("GET", "/api/v1/me/record/attachments/", {"patient"}),
    E("POST", "/api/v1/me/record/attachments/", {"patient"}),
    E("GET", "/api/v1/me/record/attachments/{att}/", {"patient"}),
    E("GET", "/api/v1/me/record/access-log/", {"patient"}),
    E("GET", "/api/v1/me/consents/", {"patient"}),
    E("POST", "/api/v1/me/consents/", {"patient"}),
    E("POST", "/api/v1/me/consents/{consent}/revoke/", {"patient"}),
    E("GET", "/api/v1/me/consent-requests/", EVERYONE_SIGNED_IN),
    E("POST", "/api/v1/me/consent-requests/{creq}/accept/", {"patient"}),
    E("POST", "/api/v1/me/consent-requests/{creq}/decline/", {"patient"}),
    # Consent: the doctor side, only for a patient the facility cares for.
    E("GET", f"{FAC}/patients/{{pid}}/access/", {"doctor"}),
    E("POST", f"{FAC}/patients/{{pid}}/consent-request/", {"doctor"}),
    E(
        "POST",
        f"{FAC}/patients/{{pid}}/consent-request/verify/",
        {"doctor"},
        lambda: {"code": "000000"},
    ),
    # Record: the doctor side.
    E("GET", f"{FAC}/patients/{{pid}}/record/", {"doctor"}),
    E("PUT", f"{FAC}/patients/{{pid}}/profile/", {"doctor"}, lambda: {"allergies": "بنسلين"}),
    E("POST", f"{FAC}/patients/{{pid}}/visits/", {"doctor"}, lambda: {"complaint": "صداع"}),
    E("PATCH", f"{FAC}/patients/{{pid}}/visits/{{vid}}/", {"doctor"}, lambda: {"plan": "راحة"}),
    E("POST", f"{FAC}/patients/{{pid}}/visits/{{vid}}/addenda/", {"doctor"}, lambda: {"text": "x"}),
    E("GET", f"{FAC}/patients/{{pid}}/attachments/", {"doctor"}),
    E("POST", f"{FAC}/patients/{{pid}}/attachments/", {"doctor"}),
    E("GET", f"{FAC}/patients/{{pid}}/attachments/{{att}}/", {"doctor"}),
    E(
        "POST",
        f"{FAC}/patients/{{pid}}/emergency-access/",
        {"doctor"},
        lambda: {"reason": "فاقد الوعي بعد حادث سير"},
    ),
    E("GET", f"{FAC}/emergency-access/", {"owner"}),
    E("GET", "/api/v1/admin/emergency-access/", {"admin"}),
    E(
        "POST",
        "/api/v1/admin/emergency-access/{emg}/review/",
        {"admin"},
        lambda: {"outcome": "justified"},
    ),
    E("GET", "/api/v1/me/visit-templates/", {"doctor"}),
    E("POST", "/api/v1/me/visit-templates/", {"doctor"}, lambda: {"name": "زكام"}),
    E("GET", "/api/v1/me/visit-templates/{tpl}/", {"doctor"}),
    E("PATCH", "/api/v1/me/visit-templates/{tpl}/", {"doctor"}, lambda: {"plan": "سوائل"}),
    E("DELETE", "/api/v1/me/visit-templates/{tpl}/", {"doctor"}),
    # Labs: catalog.
    E("GET", "/api/v1/lab-tests/", EVERYONE_SIGNED_IN),
    E("GET", "/api/v1/admin/lab-tests/", {"admin"}),
    E(
        "POST",
        "/api/v1/admin/lab-tests/",
        {"admin"},
        lambda: {"code": "NEW-1", "name_ar": "تحليل", "name_en": "Test", "sample": "دم"},
    ),
    E("GET", "/api/v1/admin/lab-tests/{ltest}/", {"admin"}),
    E("PATCH", "/api/v1/admin/lab-tests/{ltest}/", {"admin"}, lambda: {"unit": "mg/dL"}),
    # Labs: the lab's prices.
    E("GET", f"{LAB}/lab-offers/", {"owner", "lab_staff"}),
    E("POST", f"{LAB}/lab-offers/", {"owner", "lab_staff"}, lambda: {"price": 1}),
    E("GET", f"{LAB}/lab-offers/{{offer}}/", {"owner", "lab_staff"}),
    E("PATCH", f"{LAB}/lab-offers/{{offer}}/", {"owner", "lab_staff"}, lambda: {"price": 900}),
    E("DELETE", f"{LAB}/lab-offers/{{offer}}/", {"owner", "lab_staff"}),
    # Labs: the work list (lab staff only; the owner sees no results).
    E("GET", f"{LAB}/lab-orders/", {"lab_staff"}),
    E(
        "POST",
        f"{LAB}/lab-orders/lookup/",
        {"lab_staff"},
        lambda w: {"code": w.values["code"], "phone_last4": w.values["last4"]},
    ),
    E(
        "POST",
        f"{LAB}/lab-orders/receive/",
        {"lab_staff"},
        lambda w: {"code": w.values["code"], "phone_last4": w.values["last4"]},
    ),
    E("GET", f"{LAB}/lab-orders/{{loid}}/", {"lab_staff"}),
    E("POST", f"{LAB}/lab-orders/{{loid}}/receive/", {"lab_staff"}),
    E("POST", f"{LAB}/lab-orders/{{loid}}/sample-taken/", {"lab_staff"}),
    E("POST", f"{LAB}/lab-orders/{{loid}}/start/", {"lab_staff"}),
    E("POST", f"{LAB}/lab-orders/{{loid}}/release/", {"lab_staff"}),
    E("POST", f"{LAB}/lab-orders/{{loid}}/results/", {"lab_staff"}, lambda: {"results": []}),
    E("GET", f"{LAB}/lab-orders/{{loid}}/report/", {"lab_staff"}),
    E("POST", f"{LAB}/lab-orders/{{loid}}/report/", {"lab_staff"}),
    # Labs: the doctor side.
    E("GET", f"{FAC}/patients/{{pid}}/lab-orders/", {"doctor"}),
    E("POST", f"{FAC}/patients/{{pid}}/lab-orders/", {"doctor"}, lambda: {"tests": []}),
    E("POST", f"{FAC}/patients/{{pid}}/lab-orders/{{dlo}}/cancel/", {"doctor"}),
    E("GET", f"{FAC}/patients/{{pid}}/lab-orders/{{loid}}/report/", {"doctor"}),
    E("GET", f"{FAC}/lab-results/", {"doctor"}),
    # Labs: the patient side.
    E("GET", "/api/v1/me/lab-orders/", {"patient"}),
    E("GET", "/api/v1/me/lab-orders/{mlo}/", {"patient"}),
    E("GET", "/api/v1/me/lab-orders/{mlo}/labs/", {"patient"}),
    E(
        "POST",
        "/api/v1/me/lab-orders/{mlo}/choose-lab/",
        {"patient"},
        lambda w: {"lab": w.extra["lab"]},
    ),
    E("POST", "/api/v1/me/lab-orders/{mlo}/cancel/", {"patient"}),
    # Drug catalog.
    E("GET", "/api/v1/drugs/", EVERYONE_SIGNED_IN),
    E("GET", "/api/v1/admin/drugs/", {"admin"}),
    E(
        "POST",
        "/api/v1/admin/drugs/",
        {"admin"},
        lambda: {"code": "ZZ-9", "generic_name": "Test", "name_ar": "دواء", "form": "أقراص"},
    ),
    E("GET", "/api/v1/admin/drugs/{drug}/", {"admin"}),
    E("PATCH", "/api/v1/admin/drugs/{drug}/", {"admin"}, lambda: {"strength": "10 mg"}),
    # Pharmacies: stock (owner and pharmacists; no patient data).
    E("GET", f"{PH}/stock/", {"owner", "pharmacist"}),
    E(
        "POST",
        f"{PH}/stock/",
        {"owner", "pharmacist"},
        lambda w: {"drug": w.extra["drug"], "status": "available"},
    ),
    E("GET", f"{PH}/stock/upload/", {"owner", "pharmacist"}),
    E("POST", f"{PH}/stock/upload/", {"owner", "pharmacist"}),
    # Pharmacies: prescriptions (pharmacists only; the owner sees no patient data).
    E(
        "POST",
        f"{PH}/prescriptions/lookup/",
        {"pharmacist"},
        lambda w: {"code": w.values["rx_code"], "phone_last4": w.values["last4"]},
    ),
    E("GET", f"{PH}/prescriptions/{{rx}}/", {"pharmacist"}),
    E("POST", f"{PH}/prescriptions/{{rx}}/dispense/", {"pharmacist"}, lambda: {"lines": []}),
    E("GET", f"{PH}/dispenses/", {"pharmacist"}),
    # Doctors: prescriptions and templates.
    E("GET", f"{FAC}/patients/{{pid}}/prescriptions/", {"doctor"}),
    E("POST", f"{FAC}/patients/{{pid}}/prescriptions/", {"doctor"}, lambda: {"items": []}),
    E("POST", f"{FAC}/patients/{{pid}}/prescriptions/{{drx}}/cancel/", {"doctor"}),
    E("GET", "/api/v1/me/prescription-templates/", {"doctor"}),
    E(
        "POST",
        "/api/v1/me/prescription-templates/",
        {"doctor"},
        lambda w: {"name": "قالب", "items": [{**RX_ITEM, "drug": w.extra["drug"]}]},
    ),
    E("GET", "/api/v1/me/prescription-templates/{ptpl}/", {"doctor"}),
    E(
        "PUT",
        "/api/v1/me/prescription-templates/{ptpl}/",
        {"doctor"},
        lambda w: {"name": "قالب", "items": [{**RX_ITEM, "drug": w.extra["drug"]}]},
    ),
    E("DELETE", "/api/v1/me/prescription-templates/{ptpl}/", {"doctor"}),
    # Patients: their prescriptions and pharmacies with stock.
    E("GET", "/api/v1/me/prescriptions/", {"patient"}),
    E("GET", "/api/v1/me/prescriptions/{mrx}/", {"patient"}),
    E("GET", "/api/v1/me/prescriptions/{mrx}/pharmacies/", {"patient"}),
    # Billing: invoices and cash (front desk roles; void and refund for the owner only).
    E("GET", f"{FAC}/invoices/", BILLING),
    E("POST", f"{FAC}/invoices/", BILLING, lambda: DRAFT),
    E("GET", f"{FAC}/invoices/suggest/", BILLING),
    E("GET", f"{FAC}/invoices/{{inv}}/", BILLING),
    E("PUT", f"{FAC}/invoices/{{inv}}/", BILLING, lambda: DRAFT),
    E("POST", f"{FAC}/invoices/{{inv}}/issue/", BILLING),
    E("POST", f"{FAC}/invoices/{{iinv}}/pay/", BILLING, lambda: {"amount": 1}),
    E("POST", f"{FAC}/invoices/{{iinv}}/void/", {"owner"}, lambda: {"reason": "خطأ"}),
    E("POST", f"{FAC}/invoices/{{iinv}}/refund/", {"owner"}, lambda: {"amount": 1, "reason": "x"}),
    E("GET", f"{FAC}/subscription/", {"owner"}),
    E("GET", f"{FAC}/settlements/", {"owner"}),
    E("GET", f"{FAC}/reports/summary/", {"owner"}),
    E("GET", f"{FAC}/reports/export/", {"owner"}),
    # Billing: patients pay their own invoices; the wallet calls a signed webhook.
    E("GET", "/api/v1/me/invoices/", {"patient"}),
    E("GET", "/api/v1/me/invoices/{minv}/", {"patient"}),
    E("POST", "/api/v1/me/invoices/{minv}/pay/", {"patient"}, lambda: {"phone": "777123456"}),
    E("POST", "/api/v1/payments/mock/{ref}/confirm/", {"patient"}),
    E("POST", "/api/v1/payments/webhook/mock/", set(ACTORS)),  # unsigned: 400, never applied
    # Billing: platform admin.
    E("GET", "/api/v1/admin/plans/", {"admin"}),
    E("POST", "/api/v1/admin/plans/", {"admin"}, lambda: {"name": "ب", "monthly_price": 1}),
    E("GET", "/api/v1/admin/plans/{plan}/", {"admin"}),
    E("PATCH", "/api/v1/admin/plans/{plan}/", {"admin"}, lambda: {"monthly_price": 2}),
    E("GET", "/api/v1/admin/subscriptions/", {"admin"}),
    E(
        "POST",
        "/api/v1/admin/subscriptions/",
        {"admin"},
        lambda w: {
            "facility": w.facility_id,
            "plan": w.extra["plan"],
            "starts_on": "2026-01-01",
            "ends_on": "2026-01-31",
        },
    ),
    E("GET", "/api/v1/admin/reports/summary/", {"admin"}),
    E("GET", "/api/v1/admin/reports/export/", {"admin"}),
    E("GET", "/api/v1/admin/health-stats/", {"admin"}),
    E("GET", "/api/v1/admin/commission-rules/", {"admin"}),
    E(
        "POST",
        "/api/v1/admin/commission-rules/",
        {"admin"},
        lambda: {
            "service_type": "booking",
            "percent": "5",
            "effective_from": timezone.localdate().isoformat(),
        },
    ),
    E("GET", "/api/v1/admin/commission-rules/effective/", {"admin"}),
    E("GET", "/api/v1/admin/reports/commissions/", {"admin"}),
    E("GET", "/api/v1/admin/settlements/overview/", {"admin"}),
    E("GET", "/api/v1/admin/settlements/", {"admin"}),
    E("POST", "/api/v1/admin/settlements/generate/", {"admin"}),
    E("GET", "/api/v1/admin/reports/commissions/export/", {"admin"}),
]

CASES = [(endpoint, actor) for endpoint in ENDPOINTS for actor in ACTORS]


@pytest.mark.parametrize(("endpoint", "actor"), CASES, ids=[f"{e} as {a}" for e, a in CASES])
def test_permission_matrix(world: World, endpoint: Endpoint, actor: str) -> None:
    path = endpoint.path.format(
        f=world.facility_id,
        doc=world.doctor_membership,
        rec=world.receptionist_membership,
        **world.extra,
        **world.values,
    )
    body: Any = {}
    if endpoint.body is not None:
        takes_world = bool(inspect.signature(endpoint.body).parameters)
        body = endpoint.body(world) if takes_world else endpoint.body()
    client = world.clients[actor]
    response = getattr(client, endpoint.method.lower())(path, body, format="json")
    if actor in endpoint.allowed:
        assert response.status_code not in DENIED, f"{actor} should reach {endpoint}"
    else:
        assert (
            response.status_code in DENIED
        ), f"{actor} must not reach {endpoint} (got {response.status_code})"


def test_every_v1_route_is_in_the_matrix() -> None:
    """Fails when a new endpoint is added without permission coverage."""
    from django.urls import get_resolver

    def walk(patterns: list[Any], prefix: str = "") -> list[str]:
        found = []
        for p in patterns:
            route = prefix + str(p.pattern)
            if hasattr(p, "url_patterns"):
                found += walk(p.url_patterns, route)
            else:
                found.append(route)
        return found

    routes = {r for r in walk(get_resolver().url_patterns) if r.startswith("api/v1/")}
    covered_paths = {
        "api/v1/"
        + e.path.removeprefix("/api/v1/")
        .replace("{f}", "<int:facility_pk>")
        .replace("{doc}", "<int:pk>")
        .replace("{rec}", "<int:pk>")
        .replace("{icd}", "<int:pk>")
        .replace("{consent}", "<int:pk>")
        .replace("{creq}", "<int:pk>")
        .replace("{pid}", "<int:pid>")
        .replace("{vid}", "<int:vid>")
        .replace("{tpl}", "<int:pk>")
        .replace("/attachments/{att}/", "/attachments/<int:aid>/")
        .replace("me/record/attachments/<int:aid>/", "me/record/attachments/<int:pk>/")
        .replace("{emg}", "<int:pk>")
        .replace("{lab}", "<int:facility_pk>")
        .replace("{offer}", "<int:pk>")
        .replace("{ltest}", "<int:pk>")
        .replace("{loid}", "<int:oid>")
        .replace("{dlo}", "<int:oid>")
        .replace("{mlo}", "<int:pk>")
        .replace("{ph}", "<int:facility_pk>")
        .replace("{rx}", "<int:rx>")
        .replace("{drx}", "<int:rx>")
        .replace("{mrx}", "<int:pk>")
        .replace("{drug}", "<int:pk>")
        .replace("{ptpl}", "<int:pk>")
        .replace("{inv}", "<int:pk>")
        .replace("{iinv}", "<int:pk>")
        .replace("{minv}", "<int:pk>")
        .replace("{plan}", "<int:pk>")
        .replace("{ref}", "<str:reference>")
        .replace("webhook/mock/", "webhook/<str:provider>/")
        for e in ENDPOINTS
    }
    # Routes tested elsewhere with dedicated tests (auth flow, object-level ids).
    covered_elsewhere = {
        "api/v1/auth/otp/request/",
        "api/v1/auth/otp/verify/",
        "api/v1/auth/2fa/setup/",
        "api/v1/auth/2fa/verify/",
        "api/v1/auth/token/refresh/",
        "api/v1/auth/logout/",
        # Deactivates the caller, so it can't share the matrix's actors: test_deletion.py.
        "api/v1/me/deletion-request/",
        "api/v1/me/patient/",
        "api/v1/me/dependents/<int:pk>/",
        "api/v1/facilities/",
        "api/v1/facilities/<int:facility_pk>/licenses/<int:pk>/",
        "api/v1/facilities/<int:facility_pk>/services/<int:pk>/",
        "api/v1/admin/facilities/<int:pk>/",
        "api/v1/admin/facilities/<int:pk>/approve/",
        "api/v1/admin/facilities/<int:pk>/reject/",
        "api/v1/admin/facilities/<int:pk>/request-info/",
        "api/v1/admin/facilities/<int:facility_pk>/licenses/<int:pk>/",
        "api/v1/admin/users/<int:pk>/",
        "api/v1/admin/duplicates/<int:pk>/resolve/",
        # Ending and deleting commission rules: apps/billing/tests/test_commissions.py.
        "api/v1/admin/commission-rules/<int:pk>/",
        "api/v1/admin/commission-rules/<int:pk>/end/",
        # Statements, payments and terms: apps/billing/tests/test_settlements.py.
        "api/v1/admin/settlements/<int:pk>/payments/",
        "api/v1/admin/settlement-terms/<int:pk>/",
        # Public, read-only profiles: apps/directory/tests/test_search.py.
        "api/v1/public/facilities/<int:pk>/",
        "api/v1/public/doctors/<int:pk>/",
        # Public slots and the patient's own appointments: apps/booking/tests/.
        "api/v1/public/doctors/<int:pk>/slots/",
        "api/v1/appointments/<int:pk>/",
        "api/v1/appointments/<int:pk>/cancel/",
        "api/v1/appointments/<int:pk>/live/",
        "api/v1/public/queues/<int:pk>/status/",  # public numbers only: test_live.py
        # Queue and appointment actions need real queue/appointment ids:
        # apps/booking/tests/test_queue.py (incl. cross-facility 404s).
        "api/v1/facilities/<int:facility_pk>/queues/<int:pk>/next/",
        "api/v1/facilities/<int:facility_pk>/queues/<int:pk>/open/",
        "api/v1/facilities/<int:facility_pk>/queues/<int:pk>/pause/",
        "api/v1/facilities/<int:facility_pk>/queues/<int:pk>/close/",
        *(
            f"api/v1/facilities/<int:facility_pk>/appointments/<int:pk>/{verb}/"
            for verb in ("check-in", "call", "start", "done", "no-show", "cancel")
        ),
    }
    missing = routes - covered_paths - covered_elsewhere
    assert not missing, f"Add these routes to the permission matrix: {sorted(missing)}"


def test_owner_actions_need_second_factor(world: World) -> None:
    owner = StaffMembership.objects.get(facility_id=world.facility_id, role="owner").user
    client = client_for(owner, mfa=False)
    response = client.get(f"/api/v1/facilities/{world.facility_id}/staff/")
    assert response.status_code == 403


def test_staff_of_unapproved_facility_have_no_access() -> None:
    facility = make_facility(status="pending")
    receptionist = add_member(facility, "receptionist")
    response = client_for(receptionist).get(f"/api/v1/facilities/{facility.pk}/doctors/")
    assert response.status_code == 403


def test_object_ids_from_another_facility_are_not_reachable() -> None:
    owner = make_user()
    mine = make_facility(owner)
    theirs = make_facility()
    their_doctor = add_member(theirs, "doctor")
    mid = StaffMembership.objects.get(user=their_doctor).pk
    client = client_for(owner)
    assert client.get(f"/api/v1/facilities/{mine.pk}/doctors/{mid}/").status_code == 404
    assert (
        client.put(
            f"/api/v1/facilities/{mine.pk}/doctors/{mid}/hours/", [], format="json"
        ).status_code
        == 404
    )
    assert client.delete(f"/api/v1/facilities/{mine.pk}/staff/{mid}/").status_code == 404
