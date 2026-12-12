"""Arabic notification texts. Kept short: SMS is billed per 70 Arabic characters."""

from apps.booking.models import Appointment
from apps.core.text import time_12h

from .models import Notification

TITLES = {
    Notification.Kind.BOOKED: "تم الحجز",
    Notification.Kind.REMINDER: "تذكير بموعدك",
    Notification.Kind.THREE_AHEAD: "اقترب دورك",
    Notification.Kind.YOUR_TURN: "حان دورك",
    Notification.Kind.FACILITY_CANCELLED: "أُلغي حجزك",
}


def text(kind: str, appointment: Appointment) -> str:
    doctor = appointment.doctor.user.full_name
    facility = appointment.facility.name
    when = (
        f"{appointment.date:%d/%m} الساعة {time_12h(appointment.slot_start)}"
        if appointment.slot_start
        else f"{appointment.date:%d/%m} رقم {appointment.queue_number}"
    )
    match kind:
        case Notification.Kind.BOOKED:
            return f"صحتي: تم حجزك عند {doctor} في {facility} يوم {when}."
        case Notification.Kind.REMINDER:
            return f"صحتي: تذكير بموعدك عند {doctor} في {facility} {when}."
        case Notification.Kind.THREE_AHEAD:
            return f"صحتي: اقترب دورك عند {doctor}. أمامك 3 مرضى أو أقل، رقمك {appointment.queue_number}."
        case Notification.Kind.YOUR_TURN:
            return f"صحتي: حان دورك الآن عند {doctor}، رقمك {appointment.queue_number}."
        case Notification.Kind.FACILITY_CANCELLED:
            return (
                f"صحتي: ألغت {facility} حجزك عند {doctor} يوم {when}. نعتذر، تواصل معهم لموعد آخر."
            )
    raise ValueError(kind)
