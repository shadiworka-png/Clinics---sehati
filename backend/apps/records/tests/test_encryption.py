"""Medical free text must never reach the database in plain text."""

from datetime import date

import pytest
from django.db import connection

from apps.patients.models import Patient
from apps.records.models import Diagnosis, Icd10Code, MedicalProfile, Visit
from apps.staff.models import StaffMembership
from conftest import add_member, make_facility, make_user

pytestmark = pytest.mark.django_db


def raw(table: str, column: str, pk: int) -> str:
    with connection.cursor() as cursor:
        cursor.execute(f"SELECT {column} FROM {table} WHERE id = %s", [pk])  # noqa: S608
        return str(cursor.fetchone()[0])


def test_profile_visit_and_diagnosis_text_are_encrypted() -> None:
    facility = make_facility(make_user())
    doctor = StaffMembership.objects.get(user=add_member(facility, "doctor"), role="doctor")
    patient = Patient.objects.create(full_name="مريض", date_of_birth=date(1990, 1, 1), sex="male")
    profile = MedicalProfile.objects.create(
        patient=patient, blood_type="O+", allergies="حساسية من البنسلين"
    )
    visit = Visit.objects.create(
        patient=patient,
        facility=facility,
        doctor=doctor,
        visit_date=date(2026, 12, 11),
        complaint="سعال منذ أسبوع",
        plan="مضاد حيوي",
    )
    diagnosis = Diagnosis.objects.create(
        visit=visit, code=Icd10Code.objects.get(code="J20.9"), is_primary=True, note="خفيف"
    )

    assert "البنسلين" not in raw("records_medicalprofile", "allergies", profile.pk)
    assert "سعال" not in raw("records_visit", "complaint", visit.pk)
    assert "مضاد" not in raw("records_visit", "plan", visit.pk)
    assert "خفيف" not in raw("records_diagnosis", "note", diagnosis.pk)
    # Read back through the model: decrypted.
    assert MedicalProfile.objects.get(pk=profile.pk).allergies == "حساسية من البنسلين"
    assert Visit.objects.get(pk=visit.pk).complaint == "سعال منذ أسبوع"
