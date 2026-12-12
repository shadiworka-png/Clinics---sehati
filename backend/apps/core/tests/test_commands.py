import json
from pathlib import Path

import pytest
from django.core.management import CommandError, call_command
from django.test import override_settings

from apps.accounts.models import User
from apps.accounts.sms import FileSMSProvider
from apps.facilities.models import Facility
from apps.patients.models import PossibleDuplicate

pytestmark = pytest.mark.django_db


def test_create_platform_admin_is_idempotent() -> None:
    call_command("create_platform_admin", phone="0771112222", name="المدير")
    call_command("create_platform_admin", phone="771112222")
    user = User.objects.get(phone="+967771112222")
    assert user.is_platform_admin and user.full_name == "المدير"
    assert not user.has_usable_password()


def test_seed_demo_refuses_without_debug() -> None:
    with pytest.raises(CommandError):
        call_command("seed_demo")


@override_settings(DEBUG=True)
def test_seed_demo_loads_fake_data_and_is_rerunnable() -> None:
    call_command("seed_demo")
    call_command("seed_demo")
    assert Facility.objects.filter(status="approved").count() == 6
    assert Facility.objects.filter(status="pending").count() == 1
    assert PossibleDuplicate.objects.count() == 1
    # Phase 4: a short fake medical history for the demo patient, not duplicated on rerun.
    from apps.records.models import MedicalProfile, Visit

    assert Visit.objects.count() == 1 and MedicalProfile.objects.count() == 1
    # Phase 5: two labs with prices and one finished result.
    from apps.labs.models import LabOffer, LabOrder

    assert Facility.objects.filter(kind="lab", status="approved").count() == 2
    assert LabOffer.objects.count() > 30
    assert LabOrder.objects.get().items.filter(flag="low").count() == 1
    # Phase 6: two pharmacies with stock and one open prescription.
    from apps.pharmacy.models import PharmacyStock, Prescription

    assert Facility.objects.filter(kind="pharmacy", status="approved").count() == 2
    assert PharmacyStock.objects.count() > 5
    assert Prescription.objects.get().items.count() == 3
    # Phase 7: plans, one active subscription and two invoices (one still open).
    from apps.billing.models import Invoice, Plan, Subscription

    assert Plan.objects.count() == 3 and Subscription.objects.count() == 1
    assert sorted(Invoice.objects.values_list("status", flat=True)) == ["issued", "paid"]
    assert all(u.phone.startswith("+96770000") for u in User.objects.all())


def test_file_sms_provider_requires_debug(tmp_path: Path) -> None:
    with override_settings(DEBUG=False), pytest.raises(RuntimeError):
        FileSMSProvider().send("+967777000000", "x")
    outbox = tmp_path / "sms.jsonl"
    with override_settings(DEBUG=True, SMS_OUTBOX_FILE=str(outbox)):
        FileSMSProvider().send("+967777000000", "رمز 123456")
    assert json.loads(outbox.read_text().strip()) == {
        "phone": "+967777000000",
        "message": "رمز 123456",
    }


def test_make_load_users_refuses_without_debug(tmp_path: Path) -> None:
    with pytest.raises(CommandError):
        call_command("make_load_users", count=1, out=str(tmp_path / "u.json"))


@override_settings(DEBUG=True)
def test_make_load_users_writes_tokens_for_fake_patients(tmp_path: Path) -> None:
    call_command("seed_demo")
    out = tmp_path / "u.json"
    call_command("make_load_users", count=3, out=str(out))
    data = json.loads(out.read_text())
    assert len(data["patients"]) == 3 and data["doctors"]
    assert data["receptionist"]["facility"]
    users = User.objects.filter(phone__startswith="+96771")
    assert users.count() == 3
    assert all(u.terms_current and u.patient_profile for u in users)
