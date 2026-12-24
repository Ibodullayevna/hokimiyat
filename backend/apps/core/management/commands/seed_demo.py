"""Fill an empty database with demo data that matches the frontend mocks."""

from datetime import timedelta

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from apps.accounts.models import User
from apps.core.models import PlatformSettings
from apps.core.permissions import Role
from apps.organization.models import Direction, Mahalla, Organization, TelegramGroup
from apps.tasks import services
from apps.tasks.models import DocumentRequirement, Task

DIRECTIONS = [
    ("finance", "Moliya va iqtisodiyot"),
    ("investment", "Investitsiyalar"),
    ("social", "Ijtimoiy soha"),
    ("agriculture", "Qishloq xo'jaligi"),
    ("family", "Oila va xotin-qizlar"),
    ("mahalla", "Mahallalar uyushmasi"),
]

MAHALLAS = ["Bandikushod", "Qorako'l", "Sohibkor", "Yangiobod", "Navbahor"]

ORGANIZATIONS = [("1-sonli maktab", "social"), ("Markaziy poliklinika", "social")]

TASKS = [
    ("Aholi bandligi bo'yicha hisobot tayyorlash", "finance", DocumentRequirement.EXCEL),
    ("Investitsiya loyihalarini inventarizatsiya qilish", "investment", DocumentRequirement.SIGNED_PDF),
    ("Maktablardagi infratuzilmani o'rganish", "social", DocumentRequirement.PHOTO),
    ("Sug'orish tizimlari holatini tekshirish", "agriculture", DocumentRequirement.LIVE_PHOTO),
    ("Ijtimoiy yordam oluvchilar ro'yxatini yangilash", "family", DocumentRequirement.EXCEL),
    ("Mahalla obodonlashtirish ishlarini nazorat qilish", "mahalla", DocumentRequirement.DOCUMENT),
]


class Command(BaseCommand):
    help = "Demo yo'nalishlar, mahallalar, xodimlar va topshiriqlar yaratadi (bo'sh bazada)."

    def add_arguments(self, parser):
        parser.add_argument("--password", default="Hokimiyat2026!", help="Barcha demo foydalanuvchilar paroli")
        parser.add_argument("--force", action="store_true", help="Ma'lumotlar mavjud bo'lsa ham qo'shish")

    @transaction.atomic
    def handle(self, *args, password, force, **options):
        if User.objects.exists() and not force:
            raise CommandError("Bazada foydalanuvchilar mavjud. Qo'shish uchun --force bering.")

        PlatformSettings.load()

        directions = {
            code: Direction.objects.get_or_create(code=code, defaults={"name": name})[0] for code, name in DIRECTIONS
        }
        mahallas = [Mahalla.objects.get_or_create(name=name)[0] for name in MAHALLAS]

        phones = iter(range(1, 100))

        def make(username, full_name, role, position, direction=None, mahalla=None, organization=None):
            user, created = User.objects.get_or_create(
                username=username,
                defaults=dict(
                    full_name=full_name,
                    role=role,
                    position=position,
                    direction=direction,
                    mahalla=mahalla,
                    organization=organization,
                    phone=f"+9989000000{next(phones):02d}",
                ),
            )
            if created:
                user.set_password(password)
                user.save()
            return user

        admin = make("admin", "Tizim administratori", Role.ADMIN, "IT mutaxassisi")
        admin.is_staff = admin.is_superuser = True
        admin.save()
        mayor = make("hokim", "Tuman hokimi", Role.MAYOR, "Tuman hokimi")
        make("final", "Yakuniy imzochi", Role.FINAL_SIGNER, "Tashkiliy ishlar bo'yicha o'rinbosar")

        executors = {}
        for index, (code, name) in enumerate(DIRECTIONS, start=1):
            deputy = make(f"deputy{index}", f"{name} rahbari", Role.DEPUTY, "Hokim o'rinbosari", directions[code])
            directions[code].deputy = deputy
            directions[code].save()
            executors[code] = make(
                f"executor{index}",
                f"{name} ijrochisi",
                Role.EXECUTOR,
                "Mahalla mas'ul xodimi",
                directions[code],
                mahallas[(index - 1) % len(mahallas)],
            )
            TelegramGroup.objects.get_or_create(
                telegram_id=f"-100{index:09d}",
                defaults=dict(
                    name=f"{name} · Ishchi guruh",
                    direction=directions[code],
                    status=TelegramGroup.Status.ACTIVE,
                ),
            )

        # Every cabinet works with the mahallas; the association cabinet has their heads on its staff.
        for number, mahalla in enumerate(mahallas, start=1):
            mahalla.directions.add(*directions.values())
            if mahalla.manager_id is None:
                mahalla.manager = make(
                    f"rais{number}",
                    f"{mahalla.name} raisi",
                    Role.MAHALLA_HEAD,
                    "Mahalla raisi",
                    directions["mahalla"],
                    mahalla,
                )
                mahalla.save()
        for number, (name, code) in enumerate(ORGANIZATIONS, start=1):
            organization, _ = Organization.objects.get_or_create(name=name)
            organization.directions.add(directions[code])
            if organization.head_id is None:
                organization.head = make(
                    f"tashkilot{number}",
                    f"{name} rahbari",
                    Role.EXECUTOR,
                    "Tashkilot rahbari",
                    directions[code],
                    organization=organization,
                )
                organization.save()
        make("tekshiruvchi", "Tekshiruvchi xodim", Role.REVIEWER, "Bosh mutaxassis", directions["mahalla"])

        if not Task.objects.exists():
            for offset, (title, code, requirement) in enumerate(TASKS, start=2):
                services.create_task(
                    mayor,
                    {
                        "title": title,
                        "description": f"{title}. Natijalar bo'yicha hisobot taqdim etilsin.",
                        "direction": directions[code],
                        "executor": executors[code],
                        "group": directions[code].groups.first(),
                        "due_at": timezone.now() + timedelta(days=offset),
                        "requirement": requirement,
                    },
                )

        self.stdout.write(self.style.SUCCESS("Demo ma'lumotlar yaratildi."))
        self.stdout.write("Telefonlar (SMS kod bilan kirish uchun):")
        for user in User.objects.exclude(phone="").order_by("phone"):
            self.stdout.write(f"  {user.phone}  {user.username:<10} {user.role_name}")
        self.stdout.write(f"Parol (faqat AUTH_PASSWORD_LOGIN_ENABLED=true bo'lsa): {password}")
