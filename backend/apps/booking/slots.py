"""Slot generation from a doctor's working hours and the service duration."""

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta

from django.utils import timezone

from apps.directory.search import our_weekday
from apps.staff.models import StaffMembership

from .models import Appointment

DEFAULT_SLOT_MINUTES = 15  # used when no service is chosen (same as Service.duration_minutes)


@dataclass(frozen=True)
class Slot:
    start: time
    end: time
    available: bool


def add_minutes(t: time, minutes: int) -> time | None:
    """t + minutes on the same day, or None when it runs past midnight."""
    moment = datetime.combine(date.min, t) + timedelta(minutes=minutes)
    return moment.time() if moment.date() == date.min else None


def taken_ranges(doctor: StaffMembership, day: date) -> list[tuple[time, time]]:
    return [
        (start, end)
        for start, end in Appointment.objects.filter(
            doctor=doctor,
            date=day,
            kind=Appointment.Kind.SCHEDULED,
            status__in=Appointment.ACTIVE,
        ).values_list("slot_start", "slot_end")
        if start is not None and end is not None
    ]


def overlaps(start: time, end: time, ranges: list[tuple[time, time]]) -> bool:
    return any(start < other_end and other_start < end for other_start, other_end in ranges)


def generate(doctor: StaffMembership, day: date, minutes: int) -> list[Slot]:
    """All slots of `minutes` length inside the doctor's hours that day, marked free or taken.

    Slots that already started (today) are left out.
    """
    weekday = our_weekday(day)
    taken = taken_ranges(doctor, day)
    now = timezone.localtime()
    cutoff = now.time() if day == now.date() else None
    slots: list[Slot] = []
    for hours in doctor.working_hours.filter(weekday=weekday).order_by("start_time"):
        start: time | None = hours.start_time
        while start is not None:
            end = add_minutes(start, minutes)
            if end is None or end > hours.end_time:
                break
            if cutoff is None or start > cutoff:
                slots.append(Slot(start, end, not overlaps(start, end, taken)))
            start = end
    return slots


def fits_working_hours(doctor: StaffMembership, day: date, start: time, minutes: int) -> bool:
    """True when [start, start+minutes) is exactly one of the generated slots."""
    return any(slot.start == start for slot in generate(doctor, day, minutes))
