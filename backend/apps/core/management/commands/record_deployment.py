"""Remember when each version reached the server (shown on the "Tizim ma'lumotlari" page)."""

from django.core.management.base import BaseCommand

from apps.core import build
from apps.core.models import Deployment


class Command(BaseCommand):
    help = "Yangi versiya yuklangan bo'lsa, uni qayd etadi. Oddiy qayta ishga tushirishda hech narsa yozmaydi."

    def handle(self, *args, **options):
        current = {"version": build.app_version(), "commit": build.commit(), "built_at": build.built_at()}
        last = Deployment.objects.first()
        if last and all(getattr(last, field) == value for field, value in current.items()):
            self.stdout.write(f"Versiya o'zgarmagan: {last}")
            return
        self.stdout.write(self.style.SUCCESS(f"Yangi versiya qayd etildi: {Deployment.objects.create(**current)}"))
