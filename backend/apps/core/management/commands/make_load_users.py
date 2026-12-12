"""Fake accounts and access tokens for load tests (docs/ops/load-test.md). DEBUG only."""

import json
from datetime import date
from pathlib import Path
from typing import Any

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError, CommandParser
from django.utils import timezone

from apps.accounts.models import User
from apps.accounts.tokens import issue_tokens
from apps.patients.models import Patient
from apps.staff.models import Role, StaffMembership


class Command(BaseCommand):
    help = "Create fake patients for a load test and write their tokens to a JSON file."

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument("--count", type=int, default=200)
        parser.add_argument("--out", default="load-users.json")

    def handle(self, *args: Any, **options: Any) -> None:
        if not settings.DEBUG:
            raise CommandError("make_load_users only runs with DEBUG on (never on real data)")
        now = timezone.now()
        patients = []
        for n in range(options["count"]):
            user, _ = User.objects.get_or_create(
                phone=f"+96771{n:07d}", defaults={"full_name": f"مستخدم حمل {n}"}
            )
            user.terms_version, user.terms_accepted_at = settings.LEGAL_TERMS_VERSION, now
            user.record_consent_version = settings.RECORD_CONSENT_VERSION
            user.record_consent_at = now
            user.save()
            Patient.objects.get_or_create(
                user=user,
                defaults={
                    "full_name": user.full_name,
                    "date_of_birth": date(1990, 1, 1),
                    "sex": Patient.Sex.MALE,
                    "phone": user.phone,
                },
            )
            patients.append(issue_tokens(user, mfa=False)["access"])
        desk = (
            StaffMembership.objects.filter(role=Role.RECEPTIONIST, facility__status="approved")
            .select_related("user")
            .first()
        )
        # Public doctor ids are memberships: bookable ones have working hours.
        doctors = list(
            StaffMembership.objects.filter(
                role=Role.DOCTOR,
                facility__status="approved",
                is_active=True,
                working_hours__isnull=False,
            )
            .distinct()
            .values_list("pk", flat=True)
        )
        data = {
            "patients": patients,
            "doctors": doctors,
            "receptionist": (
                {
                    "access": issue_tokens(desk.user, mfa=True)["access"],
                    "facility": desk.facility_id,
                }
                if desk
                else None
            ),
        }
        Path(options["out"]).write_text(json.dumps(data))
        self.stdout.write(f"{len(patients)} patients, {len(doctors)} doctors -> {options['out']}")
