"""Possible-duplicate detection (SPEC Phase 1): normalized name + date of birth + phone.

A pair is flagged when the normalized names match and at least one of date of birth or phone
also matches. Nothing is merged automatically; an admin reviews each pair.
"""

from django.db.models import Q

from .models import Patient, PossibleDuplicate


def find_matches(patient: Patient) -> list[tuple[Patient, list[str]]]:
    query = Q(date_of_birth=patient.date_of_birth)
    if patient.phone:
        query |= Q(phone=patient.phone)
    candidates = (
        Patient.objects.filter(name_normalized=patient.name_normalized)
        .filter(query)
        .exclude(pk=patient.pk)
    )
    results = []
    for other in candidates:
        reasons = ["name"]
        if other.date_of_birth == patient.date_of_birth:
            reasons.append("date_of_birth")
        if patient.phone and other.phone == patient.phone:
            reasons.append("phone")
        results.append((other, reasons))
    return results


def flag_duplicates(patient: Patient) -> list[PossibleDuplicate]:
    flagged = []
    for other, reasons in find_matches(patient):
        a, b = sorted([patient, other], key=lambda p: p.pk)
        dup, _ = PossibleDuplicate.objects.get_or_create(
            patient_a=a, patient_b=b, defaults={"reasons": reasons}
        )
        flagged.append(dup)
    return flagged
