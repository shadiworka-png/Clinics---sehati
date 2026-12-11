"""Who may read or write which part of a medical record (SPEC §10). One place for every check.

- The patient, or the account that manages a dependent, sees everything.
- A doctor writes a visit only for a patient with an appointment with them today.
- A doctor reads visits written at their own facility, for patients the facility cares for.
- A doctor reads the whole record (all facilities) only with an active consent for them or
  their facility, or during an emergency access they opened.
- Nobody else (receptionists, owners, lab, pharmacy, admins) reads medical content.
"""

from dataclasses import dataclass
from datetime import datetime

from django.db.models import Q, QuerySet
from django.http import Http404
from django.utils import timezone

from apps.accounts.models import User
from apps.booking.models import Appointment
from apps.patients.models import Patient
from apps.staff.models import Role, StaffMembership

from .models import Consent, EmergencyAccess, Visit

WRITE_STATUSES = (
    Appointment.Status.BOOKED,
    Appointment.Status.CHECKED_IN,
    Appointment.Status.CALLED,
    Appointment.Status.IN_CONSULTATION,
    Appointment.Status.DONE,
)


def account_for(patient: Patient) -> User | None:
    """The account that speaks for the patient: their own, or the family account."""
    return patient.user or patient.manager


def patients_of(user: User) -> QuerySet[Patient]:
    """The patient records this account may see: its own and its dependents'."""
    return Patient.objects.filter(Q(user=user) | Q(manager=user))


def patient_for(user: User, patient_id: int | str | None) -> Patient:
    """The account's own patient, or one of its dependents. 404 for anything else."""
    qs = patients_of(user)
    if patient_id in (None, ""):
        patient = qs.filter(user=user).first()
    else:
        try:
            patient = qs.filter(pk=int(patient_id)).first()
        except (TypeError, ValueError):
            patient = None
    if patient is None:
        raise Http404
    return patient


def active_consents(patient: Patient, at: datetime | None = None) -> QuerySet[Consent]:
    at = at or timezone.now()
    return Consent.objects.filter(
        patient=patient, revoked_at__isnull=True, starts_at__lte=at
    ).filter(Q(ends_at__isnull=True) | Q(ends_at__gt=at))


def active_emergency(
    doctor: StaffMembership, patient: Patient, at: datetime | None = None
) -> EmergencyAccess | None:
    at = at or timezone.now()
    return EmergencyAccess.objects.filter(
        doctor=doctor, patient=patient, starts_at__lte=at, ends_at__gt=at
    ).first()


def doctor_membership(user: User, facility_id: int) -> StaffMembership | None:
    return StaffMembership.objects.filter(
        user=user, facility_id=facility_id, role=Role.DOCTOR, is_active=True
    ).first()


def cared_for_by(patient: Patient, facility_id: int) -> bool:
    """The facility has a relationship with the patient: an appointment or a visit there."""
    return (
        Appointment.objects.filter(patient=patient, facility_id=facility_id).exists()
        or Visit.objects.filter(patient=patient, facility_id=facility_id).exists()
        or patient.registered_by_facility_id == facility_id
    )


@dataclass(frozen=True)
class DoctorAccess:
    """What one doctor may see of one patient's record right now."""

    own_facility: bool  # visits written at the doctor's facility
    full: bool  # the whole record, all facilities
    emergency: EmergencyAccess | None
    consent: Consent | None

    @property
    def level(self) -> str:
        if self.emergency is not None and self.consent is None:
            return "emergency"
        if self.full:
            return "full"
        if self.own_facility:
            return "facility"
        return "none"


def doctor_access(doctor: StaffMembership, patient: Patient) -> DoctorAccess:
    consent = (
        active_consents(patient)
        .filter(facility_id=doctor.facility_id)
        .filter(Q(doctor__isnull=True) | Q(doctor=doctor))
        .first()
    )
    emergency = active_emergency(doctor, patient)
    return DoctorAccess(
        own_facility=cared_for_by(patient, doctor.facility_id),
        full=consent is not None or emergency is not None,
        emergency=emergency,
        consent=consent,
    )


def visible_visits(doctor: StaffMembership, patient: Patient) -> QuerySet[Visit]:
    access = doctor_access(doctor, patient)
    qs = Visit.objects.filter(patient=patient)
    if access.full:
        return qs
    if access.own_facility:
        return qs.filter(facility_id=doctor.facility_id)
    return qs.none()


def todays_appointment(doctor: StaffMembership, patient: Patient) -> Appointment | None:
    """The appointment that lets this doctor write a visit today, if any."""
    return (
        Appointment.objects.filter(
            doctor=doctor,
            patient=patient,
            date=timezone.localdate(),
            status__in=WRITE_STATUSES,
        )
        .order_by("-id")
        .first()
    )
