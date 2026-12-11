from django.db import transaction

from apps.accounts.tasks import send_sms

from .models import Facility

MESSAGES = {
    "approved": "تمت الموافقة على تسجيل منشأتكم «{name}» في صحتي. يمكنكم الآن إضافة الأطباء والموظفين.",
    "rejected": "نعتذر، تم رفض طلب تسجيل منشأتكم «{name}» في صحتي. راجعوا لوحة التحكم لمعرفة السبب.",
    "info_requested": "طلب تسجيل منشأتكم «{name}» في صحتي يحتاج معلومات إضافية. راجعوا لوحة التحكم.",
}


def facility_decision(facility: Facility, decision: str) -> None:
    message = MESSAGES[decision].format(name=facility.name)
    phone = facility.created_by.phone
    transaction.on_commit(lambda: send_sms.delay(phone, message))
