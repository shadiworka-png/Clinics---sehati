"""Fake Arabic demo data. Never real people: phones use the reserved-looking +96770000xxxx range."""

from datetime import date, time, timedelta
from typing import Any

from django.conf import settings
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
        if not settings.DEBUG:
            raise CommandError("seed_demo only runs with DEBUG on")
        with transaction.atomic():
            self._seed()
        self.stdout.write(self.style.SUCCESS("Demo data loaded. Admin phone: " + fake_phone(1)))

    def _user(self, n: int, name: str, **extra: Any) -> User:
        user, _ = User.objects.get_or_create(phone=fake_phone(n), defaults={"full_name": name})
        # Demo accounts have read the legal texts, so demos open straight to the feature.
        now = timezone.now()
        user.terms_version, user.terms_accepted_at = settings.LEGAL_TERMS_VERSION, now
        user.record_consent_version, user.record_consent_at = settings.RECORD_CONSENT_VERSION, now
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
        # An emergency doctor on duty around the clock: lets demos and E2E tests use today's
        # queue at any hour.
        er_user = self._user(23, "د. أنور ناجي الأغبري")
        er, _ = StaffMembership.objects.get_or_create(
            user=er_user, facility=clinic, role=Role.DOCTOR
        )
        er_doctor, _ = Doctor.objects.get_or_create(user=er_user)
        er_doctor.specialties.add(spec["الطوارئ"])
        if not er.working_hours.exists():
            for weekday in range(7):
                WorkingHours.objects.create(
                    membership=er, weekday=weekday, start_time=time(0), end_time=time(23, 59)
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

        # A patient account with a child, and a few bookings for the demo day.
        mother = self._user(50, "سارة محمد الشميري")
        Patient.objects.get_or_create(
            user=mother,
            defaults={
                "full_name": mother.full_name,
                "date_of_birth": date(1990, 4, 12),
                "sex": "female",
                "phone": mother.phone,
            },
        )
        Patient.objects.get_or_create(
            manager=mother,
            full_name="يوسف عبدالله",
            defaults={"date_of_birth": date(2019, 3, 3), "sex": "male", "relationship": "ابن"},
        )
        self._demo_bookings(clinic, er)
        self._second_clinic(district, spec)
        self._demo_record(clinic, mother)
        self._demo_labs(district, clinic, mother)
        self._demo_pharmacies(district, clinic, mother)
        self._demo_billing(clinic, mother, receptionist)

    def _second_clinic(self, district: dict[str, Any], spec: dict[str, Any]) -> None:
        """Another clinic, so consent between facilities can be shown (Phase 4)."""
        owner = self._user(12, "توفيق أحمد العريقي")
        clinic, _ = Facility.objects.get_or_create(
            name="مستوصف السلام",
            defaults={
                "kind": Facility.Kind.CLINIC,
                "district": district["صالة"],
                "address": "جولة المرور",
                "phone": "04230000",
                "status": Facility.Status.APPROVED,
                "created_by": owner,
                "approved_at": timezone.now(),
            },
        )
        StaffMembership.objects.get_or_create(user=owner, facility=clinic, role=Role.OWNER)
        user = self._user(24, "د. هشام علي الصلوي")
        membership, _ = StaffMembership.objects.get_or_create(
            user=user, facility=clinic, role=Role.DOCTOR
        )
        doctor, _ = Doctor.objects.get_or_create(user=user)
        doctor.specialties.add(spec["الطوارئ"])
        if not membership.working_hours.exists():
            for weekday in range(7):
                WorkingHours.objects.create(
                    membership=membership,
                    weekday=weekday,
                    start_time=time(0),
                    end_time=time(23, 59),
                )
        receptionist = self._user(31, "منيرة سالم الذبحاني")
        StaffMembership.objects.get_or_create(
            user=receptionist, facility=clinic, role=Role.RECEPTIONIST
        )

    def _demo_record(self, clinic: Facility, mother: User) -> None:
        """A short medical history for the demo patient: profile and one past visit."""
        from apps.records.models import Diagnosis, Icd10Code, MedicalProfile, Visit

        patient = Patient.objects.get(user=mother)
        MedicalProfile.objects.get_or_create(
            patient=patient,
            defaults={
                "blood_type": "O+",
                "allergies": "حساسية من البنسلين",
                "chronic_conditions": "ربو خفيف",
                "medications": "بخاخ سالبيوتامول عند الحاجة",
            },
        )
        doctor = StaffMembership.objects.get(user__phone=fake_phone(21), facility=clinic)
        if Visit.objects.filter(patient=patient).exists():
            return
        visit = Visit.objects.create(
            patient=patient,
            facility=clinic,
            doctor=doctor,
            visit_date=timezone.localdate() - timedelta(days=30),
            complaint="سعال وضيق تنفس منذ يومين",
            examination="صفير خفيف في الصدر، الحرارة 37.8",
            plan="بخاخ سالبيوتامول، سوائل وراحة، مراجعة عند الحاجة",
        )
        for code, primary in (("J45.9", True), ("J06.9", False)):
            Diagnosis.objects.create(
                visit=visit, code=Icd10Code.objects.get(code=code), is_primary=primary
            )

    LAB_PRICES = {  # fake YER prices
        "CBC-HB": 1500,
        "CBC-WBC": 1500,
        "CBC-PLT": 1500,
        "ESR": 1000,
        "FBS": 800,
        "RBS": 800,
        "HBA1C": 4000,
        "CHOL": 2000,
        "TG": 2000,
        "CREAT": 2000,
        "UREA": 1500,
        "ALT": 2000,
        "AST": 2000,
        "TSH": 5000,
        "VITD": 9000,
        "CRP": 3000,
        "MAL-RDT": 2000,
        "WIDAL": 1500,
        "HBSAG": 2500,
        "URINE": 1000,
        "STOOL": 1000,
        "UPT": 1000,
    }

    def _lab(
        self, name: str, owner_n: int, owner_name: str, district: Any, prices: dict[str, int]
    ) -> Facility:
        from apps.labs.models import LabOffer, LabTest

        owner = self._user(owner_n, owner_name)
        lab, _ = Facility.objects.get_or_create(
            name=name,
            defaults={
                "kind": Facility.Kind.LAB,
                "district": district,
                "address": "شارع التحرير",
                "phone": f"0425{owner_n:04d}",
                "status": Facility.Status.APPROVED,
                "created_by": owner,
                "approved_at": timezone.now(),
            },
        )
        StaffMembership.objects.get_or_create(user=owner, facility=lab, role=Role.OWNER)
        for code, price in prices.items():
            LabOffer.objects.get_or_create(
                lab=lab, test=LabTest.objects.get(code=code), defaults={"price": price}
            )
        return lab

    def _demo_labs(self, district: dict[str, Any], clinic: Facility, mother: User) -> None:
        """Two labs with prices, lab staff, and one finished result for the demo patient."""
        from apps.labs.models import LabOrder, LabOrderEvent, LabOrderItem, LabTest
        from apps.labs.orders import _flag

        lab = self._lab(
            "مختبر النور الطبي", 13, "فؤاد ناصر القدسي", district["القاهرة"], self.LAB_PRICES
        )
        cheaper = {code: price - 200 for code, price in self.LAB_PRICES.items()}
        for code in ("VITD", "TSH", "HBA1C"):
            cheaper.pop(code)
        self._lab("مختبرات البرج", 14, "ماجد سعيد الحكيمي", district["المظفر"], cheaper)
        staff = self._user(40, "نادية عبده المخلافي")
        StaffMembership.objects.get_or_create(user=staff, facility=lab, role=Role.LAB_STAFF)

        patient = Patient.objects.get(user=mother)
        if LabOrder.objects.filter(patient=patient).exists():
            return
        doctor = StaffMembership.objects.get(user__phone=fake_phone(21), facility=clinic)
        ordered = timezone.now() - timedelta(days=29)
        order = LabOrder.objects.create(
            patient=patient,
            doctor=doctor,
            facility=clinic,
            note="ضيق تنفس، استبعاد فقر الدم",
            lab=lab,
            code="DEMO2468",
            status=LabOrder.Status.READY,
            expires_at=ordered + timedelta(days=30),
            received_at=ordered,
            ready_at=ordered + timedelta(hours=5),
        )
        for code, value in (("CBC-HB", "11.2"), ("CBC-WBC", "7.4"), ("FBS", "92")):
            test = LabTest.objects.get(code=code)
            LabOrderItem.objects.create(
                order=order,
                test=test,
                price=self.LAB_PRICES[code],
                value=value,
                flag=_flag(test, value),
                entered_by=staff,
                entered_at=order.ready_at,
            )
        for status in ("ordered", "received", "sample_taken", "in_progress", "ready"):
            LabOrderEvent.objects.create(order=order, status=status, actor=staff)
        LabOrder.objects.filter(pk=order.pk).update(created_at=ordered)  # auto_now_add on create
        LabOrderEvent.objects.filter(order=order).update(at=ordered)

    def _pharmacy(
        self, name: str, owner_n: int, owner_name: str, district: Any, stock: dict[str, str]
    ) -> Facility:
        from apps.pharmacy.models import Drug, PharmacyStock

        owner = self._user(owner_n, owner_name)
        pharmacy, _ = Facility.objects.get_or_create(
            name=name,
            defaults={
                "kind": Facility.Kind.PHARMACY,
                "district": district,
                "address": "شارع 26 سبتمبر",
                "phone": f"0426{owner_n:04d}",
                "status": Facility.Status.APPROVED,
                "created_by": owner,
                "approved_at": timezone.now(),
            },
        )
        StaffMembership.objects.get_or_create(user=owner, facility=pharmacy, role=Role.OWNER)
        for code, status in stock.items():
            PharmacyStock.objects.get_or_create(
                pharmacy=pharmacy,
                drug=Drug.objects.get(code=code),
                defaults={"status": status, "updated_by": owner},
            )
        return pharmacy

    def _demo_pharmacies(self, district: dict[str, Any], clinic: Facility, mother: User) -> None:
        """Two pharmacies with stock, a pharmacist, and one open prescription for the demo
        patient (no penicillin: the demo profile lists a penicillin allergy)."""
        from apps.pharmacy.models import Drug, Prescription, PrescriptionItem

        common = ("PARA-500", "PARA-SYR", "IBU-400", "AZI-500", "OMEP-20", "METF-500", "AMLO-5")
        full = dict.fromkeys(common, "available") | {"SALB-INH": "limited", "ORS": "available"}
        pharmacy = self._pharmacy(
            "صيدلية الشفاء", 15, "هاني عبدالله الأغبري", district["القاهرة"], full
        )
        self._pharmacy(
            "صيدلية ابن سينا",
            16,
            "رشاد محمد الشميري",
            district["المظفر"],
            {"PARA-500": "available", "AZI-500": "unavailable", "SALB-INH": "available"},
        )
        staff = self._user(41, "سامية علي الحميري")
        StaffMembership.objects.get_or_create(user=staff, facility=pharmacy, role=Role.PHARMACIST)

        patient = Patient.objects.get(user=mother)
        if Prescription.objects.filter(patient=patient).exists():
            return
        doctor = StaffMembership.objects.get(user__phone=fake_phone(21), facility=clinic)
        rx = Prescription.objects.create(
            patient=patient,
            doctor=doctor,
            facility=clinic,
            note="التهاب قصبات، المريضة لديها حساسية من البنسلين",
            code="RXDEMO35",
            valid_until=timezone.now() + timedelta(days=29),
        )
        for code, dose, frequency, duration, quantity, instructions in (
            ("AZI-500", "قرص واحد", "مرة يوميًا", "3 أيام", 1, "قبل الأكل بساعة"),
            ("PARA-500", "قرص واحد", "عند الحاجة، حتى 4 مرات يوميًا", "", 1, ""),
            ("SALB-INH", "بختان", "عند ضيق التنفس", "", 1, "رجّ البخاخ قبل الاستعمال"),
        ):
            PrescriptionItem.objects.create(
                prescription=rx,
                drug=Drug.objects.get(code=code),
                dose=dose,
                frequency=frequency,
                duration=duration,
                quantity=quantity,
                instructions=instructions,
            )
        Prescription.objects.filter(pk=rx.pk).update(issued_at=timezone.now() - timedelta(days=1))

    def _demo_billing(self, clinic: Facility, mother: User, receptionist: User) -> None:
        """Plans, an active subscription for the main clinic, and two invoices for the demo
        patient: one paid in cash and one waiting (to try the mock wallet)."""
        from apps.billing import invoices
        from apps.billing.models import Invoice, Plan, Subscription

        plans = {}
        for name, price, doctors, staff in (
            ("أساسية", 15000, 3, 6),
            ("متوسطة", 30000, 10, 20),
            ("موسّعة", 60000, 40, 80),
        ):
            plans[name], _ = Plan.objects.get_or_create(
                name=name,
                defaults={"monthly_price": price, "max_doctors": doctors, "max_staff": staff},
            )
        if not Subscription.objects.filter(facility=clinic).exists():
            today = timezone.localdate()
            Subscription.objects.create(
                facility=clinic,
                plan=plans["متوسطة"],
                starts_on=today.replace(day=1),
                ends_on=today.replace(day=1) + timedelta(days=364),
                monthly_price=plans["متوسطة"].monthly_price,
                note="اشتراك تجريبي",
                created_by=User.objects.get(phone=fake_phone(1)),
            )
        self._demo_commissions(clinic)
        patient = Patient.objects.get(user=mother)
        if Invoice.objects.filter(patient=patient).exists():
            return
        follow_up = Service.objects.get(facility=clinic, name="متابعة")
        general = Service.objects.get(facility=clinic, name="كشف عام")
        paid = invoices.issue(
            invoices.save_draft(
                clinic, by=receptionist, lines=[{"service": follow_up.pk}], patient=patient
            ),
            by=receptionist,
        )
        invoices.record_cash(paid, paid.total, by=receptionist)
        invoices.issue(
            invoices.save_draft(
                clinic,
                by=receptionist,
                lines=[
                    {"service": general.pk},
                    {"description": "قياس سكر عشوائي", "unit_price": 500},
                ],
                patient=patient,
            ),
            by=receptionist,
        )

    def _demo_commissions(self, clinic: Facility) -> None:
        """Platform defaults per service, borne by the facility so invoice totals don't change."""
        from apps.billing.models import CommissionRule, ServiceType

        if CommissionRule.objects.exists():
            return
        admin = User.objects.get(phone=fake_phone(1))
        start = timezone.localdate().replace(day=1)
        for service_type, percent in (
            (ServiceType.BOOKING, "5"),
            (ServiceType.CLINIC_SERVICE, "5"),
            (ServiceType.LAB, "4"),
            (ServiceType.PHARMACY, "2"),
        ):
            CommissionRule.objects.create(
                service_type=service_type,
                percent=percent,
                effective_from=start,
                note="نسبة تجريبية",
                created_by=admin,
            )

    def _demo_bookings(self, clinic: Facility, er: StaffMembership) -> None:
        from apps.booking import queue
        from apps.booking.models import Appointment, FacilityPolicy

        FacilityPolicy.objects.get_or_create(facility=clinic)
        today = timezone.localdate()
        if Appointment.objects.filter(doctor=er, date=today).exists():
            return
        desk = User.objects.get(phone=fake_phone(30))
        for name, dob, sex in [
            ("عبدالله سعيد المقطري", date(1970, 1, 20), "male"),
            ("هدى علي الحميري", date(1995, 6, 6), "female"),
        ]:
            patient, _ = Patient.objects.get_or_create(
                full_name=name,
                date_of_birth=dob,
                defaults={"sex": sex, "registered_by_facility": clinic},
            )
            queue.join(
                patient=patient,
                doctor=er,
                service_id=None,
                source=Appointment.Source.DESK,
                by=desk,
                online=False,
            )
