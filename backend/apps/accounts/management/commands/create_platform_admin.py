from typing import Any

from django.core.management.base import BaseCommand, CommandParser

from apps.accounts.models import User
from apps.accounts.phone import normalize_phone


class Command(BaseCommand):
    help = "Create (or promote) a platform admin. They enroll 2FA at first login."

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument("--phone", required=True)
        parser.add_argument("--name", default="")

    def handle(self, *args: Any, **options: Any) -> None:
        phone = normalize_phone(options["phone"])
        user, created = User.objects.get_or_create(
            phone=phone, defaults={"full_name": options["name"]}
        )
        if created:
            user.set_unusable_password()
        user.is_platform_admin = True
        user.is_active = True
        user.save()
        self.stdout.write(f"{'Created' if created else 'Promoted'} platform admin {phone}")
