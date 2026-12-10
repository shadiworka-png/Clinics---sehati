"""Fake Arabic demo data. Never real people: phones use the reserved-looking +96770000xxxx range."""

from datetime import date, time
from typing import Any

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from apps.accounts.models import User
from apps.facilities.models import District, Facility, Service, Specialty
from apps.patients.duplicates import flag_duplicates
from apps.patients.models import Patient
from apps.staff.models import Doctor, Role, StaffMembership, WorkingHours


def fake_phone(n: int) -> str:
    return f"+96770000{n:04d}"


class Command(BaseCommand):
    help = "Load fake demo data (admin, facilities, staff, patients). Development only."

    def handle(self, *args: Any, **options: Any) -> None:
        from django.conf import settings

        if not settings.DEBUG:
            raise CommandError("seed_demo only runs with DEBUG on")
        with transaction.atomic():
            self._seed()
        self.stdout.write(self.style.SUCCESS("Demo data loaded. Admin phone: " + fake_phone(1)))

    def _user(self, n: int, name: str, **extra: Any) -> User:
        user, _ = User.objects.get_or_create(phone=fake_phone(n), defaults={"full_name": name})
        for key, value in extra.items():
            setattr(user, key, value)
        user.save()
        return user

    def _seed(self) -> None:
        self._user(1, "مدير المنصة", is_platform_admin=True)
        district = {d.name: d for d in District.objects.all()}
        spec = {s.name: s for s in Specialty.objects.all()}

        owner = self._user(10, "عبدالرحمن سعيد الشرعبي")
        clinic, _ = Facility.objects.get_or_create(
            name="مجمع الأمل الطبي",
            defaults={
                "kind": Facility.Kind.CLINIC,
                "district": district["القاهرة"],
                "address": "شارع جمال، بجوار البريد",
                "phone": "04210000",
                "status": Facility.Status.APPROVED,
                "created_by": owner,
                "approved_at": timezone.now(),
            },
        )
        StaffMembership.objects.get_or_create(user=owner, facility=clinic, role=Role.OWNER)

        doctors = [
            (20, "د. منى أحمد العبسي", "طب الأطفال"),
            (21, "د. خالد محمد الحكيمي", "الباطنية"),
            (22, "د. سلوى عبدالله القدسي", "النساء والولادة"),
        ]
        for n, name, specialty in doctors:
            user = self._user(n, name)
            membership, _ = StaffMembership.objects.get_or_create(
                user=user, facility=clinic, role=Role.DOCTOR
            )
            doctor, _ = Doctor.objects.get_or_create(user=user)
            doctor.specialties.add(spec[specialty])
            if not membership.working_hours.exists():
                for weekday in range(0, 5):
                    WorkingHours.objects.create(
                        membership=membership,
                        weekday=weekday,
                        start_time=time(8),
                        end_time=time(13),
                    )
        receptionist = self._user(30, "أمل علي الصبري")
        StaffMembership.objects.get_or_create(
            user=receptionist, facility=clinic, role=Role.RECEPTIONIST
        )
        for name, price in [("كشف عام", 3000), ("كشف أخصائي", 5000), ("متابعة", 1500)]:
            Service.objects.get_or_create(
                facility=clinic, name=name, defaults={"price_yer": price, "duration_minutes": 15}
            )

        pending_owner = self._user(11, "نبيل عبده المخلافي")
        lab, _ = Facility.objects.get_or_create(
            name="مختبر الثقة للتحاليل",
            defaults={
                "kind": Facility.Kind.LAB,
                "district": district["المظفر"],
                "address": "شارع 26 سبتمبر",
                "phone": "04220000",
                "status": Facility.Status.PENDING,
                "created_by": pending_owner,
            },
        )
        StaffMembership.objects.get_or_create(user=pending_owner, facility=lab, role=Role.OWNER)

        patients = [
            ("فاطمة أحمد سعيد", date(1985, 2, 2), "female", 40),
            ("فاطمه احمد سعيد", date(1985, 2, 2), "female", 40),
            ("محمد عبده قاسم", date(1979, 7, 15), "male", 41),
            ("ريم خالد", date(2016, 9, 1), "female", None),
        ]
        for name, dob, sex, phone_n in patients:
            patient, created = Patient.objects.get_or_create(
                full_name=name,
                date_of_birth=dob,
                defaults={
                    "sex": sex,
                    "phone": fake_phone(phone_n) if phone_n else "",
                    "registered_by_facility": clinic,
                },
            )
            if created:
                flag_duplicates(patient)
