"""Public Arabic-aware search over approved facilities and their doctors (SPEC §4.2)."""

from datetime import date

from django.contrib.postgres.search import TrigramWordSimilarity
from django.db.models import Exists, OuterRef, Q, QuerySet
from django.db.models.functions import Greatest

from apps.core.text import normalize_arabic
from apps.facilities.models import Facility
from apps.staff.models import Role, StaffMembership, WorkingHours


def our_weekday(day: date) -> int:
    """Python Monday=0 -> Sehati Saturday=0 (Yemeni week)."""
    return (day.weekday() + 2) % 7


def _compact(text: str) -> str:
    return text.replace(" ", "")


def doctors(
    q: str = "",
    specialty: int | None = None,
    district: int | None = None,
    facility: int | None = None,
    available_on: date | None = None,
) -> QuerySet[StaffMembership]:
    qs = (
        StaffMembership.objects.filter(
            role=Role.DOCTOR,
            is_active=True,
            user__is_active=True,
            facility__status=Facility.Status.APPROVED,
        )
        .select_related("user", "user__doctor_profile", "facility", "facility__district")
        .prefetch_related("user__doctor_profile__specialties", "working_hours")
    )
    if specialty:
        qs = qs.filter(user__doctor_profile__specialties=specialty)
    if district:
        qs = qs.filter(facility__district_id=district)
    if facility:
        qs = qs.filter(facility_id=facility)
    if available_on:
        qs = qs.filter(
            Exists(
                WorkingHours.objects.filter(
                    membership=OuterRef("pk"), weekday=our_weekday(available_on)
                )
            )
        )
    term = normalize_arabic(q)
    if term:
        compact = _compact(term)
        qs = qs.annotate(
            score=Greatest(
                TrigramWordSimilarity(term, "user__name_normalized"),
                TrigramWordSimilarity(term, "facility__name_normalized"),
                TrigramWordSimilarity(term, "user__doctor_profile__specialties__name_normalized"),
            )
        ).filter(
            Q(score__gte=0.4)
            | Q(user__name_normalized__icontains=term)
            | Q(user__name_normalized__icontains=compact)
            | Q(user__doctor_profile__specialties__name_normalized__icontains=term)
            | Q(facility__name_normalized__icontains=term)
        )
        qs = qs.order_by("-score", "user__full_name", "id")
    else:
        qs = qs.order_by("user__full_name", "id")
    return qs


def facilities(
    q: str = "", kind: str | None = None, district: int | None = None
) -> QuerySet[Facility]:
    qs = Facility.objects.filter(status=Facility.Status.APPROVED).select_related("district")
    if kind:
        qs = qs.filter(kind=kind)
    if district:
        qs = qs.filter(district_id=district)
    term = normalize_arabic(q)
    if term:
        qs = (
            qs.annotate(score=TrigramWordSimilarity(term, "name_normalized"))
            .filter(Q(score__gte=0.4) | Q(name_normalized__icontains=term))
            .order_by("-score", "name")
        )
    else:
        qs = qs.order_by("name")
    return qs
