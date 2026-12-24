"""Create (or re-activate) the first administrator, who logs in by phone + SMS code."""

from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError

from apps.accounts.models import User
from apps.accounts.phone import normalize_phone
from apps.core.permissions import Role


class Command(BaseCommand):
    help = "Administrator xodimni telefon raqami bo'yicha yaratadi yoki faollashtiradi (idempotent)."

    def add_arguments(self, parser):
        parser.add_argument("--phone", required=True)
        parser.add_argument("--full-name", default="Tizim administratori")

    def handle(self, *args, phone, full_name, **options):
        try:
            phone = normalize_phone(phone)
        except ValidationError as exc:
            raise CommandError(exc.messages[0]) from exc

        user = User.objects.filter(phone=phone).first()
        if user is None:
            user = User(username=f"admin{phone[-9:]}", phone=phone, full_name=full_name, position="Administrator")
            user.set_unusable_password()
            created = True
        else:
            created = False
        user.role = Role.ADMIN
        user.denied_permissions = []
        user.set_access(active=True)
        user.is_staff = True
        user.save()
        self.stdout.write(self.style.SUCCESS(f"Administrator {'yaratildi' if created else 'yangilandi'}: {phone}"))
