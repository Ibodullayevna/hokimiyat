from django.conf import settings
from django.db import models

from apps.core.models import TimeStampedModel


class Direction(TimeStampedModel):
    """Yo'nalish (e.g. Moliya va iqtisodiyot), supervised by a deputy."""

    code = models.SlugField(max_length=50, unique=True)
    name = models.CharField(max_length=255)
    deputy = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="supervised_directions",
    )
    archive_group = models.ForeignKey(
        "organization.TelegramGroup",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="+",
        help_text="Tasdiqlangan hisobotlar shu Telegram guruhga ham yuboriladi",
    )

    class Meta:
        ordering = ["name"]
        verbose_name = "Yo'nalish"
        verbose_name_plural = "Yo'nalishlar"

    def __str__(self):
        return self.name


class Mahalla(TimeStampedModel):
    name = models.CharField(max_length=255, unique=True)
    active = models.BooleanField(default=True)
    manager = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="managed_mahallas",
    )
    # Several cabinets may work with one mahalla; each still sees only its own tasks there.
    directions = models.ManyToManyField(Direction, blank=True, related_name="mahallas")

    class Meta:
        ordering = ["name"]
        verbose_name = "Mahalla"
        verbose_name_plural = "Mahallalar"

    def __str__(self):
        return self.name


class Organization(TimeStampedModel):
    """Tashkilot (maktab, poliklinika, bo'lim...), attached to one or more cabinets."""

    class Kind(models.TextChoices):
        SCHOOL = "SCHOOL", "Maktab"
        KINDERGARTEN = "KINDERGARTEN", "Bog'cha"
        MEDICAL = "MEDICAL", "Tibbiyot muassasasi"
        DEPARTMENT = "DEPARTMENT", "Bo'lim yoki boshqarma"
        ENTERPRISE = "ENTERPRISE", "Korxona"
        OTHER = "OTHER", "Boshqa"

    name = models.CharField(max_length=255, unique=True)
    kind = models.CharField(max_length=16, choices=Kind.choices, default=Kind.OTHER)
    active = models.BooleanField(default=True)
    head = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="headed_organizations",
    )
    directions = models.ManyToManyField(Direction, blank=True, related_name="organizations")

    class Meta:
        ordering = ["name"]
        verbose_name = "Tashkilot"
        verbose_name_plural = "Tashkilotlar"

    def __str__(self):
        return self.name


class TelegramGroup(TimeStampedModel):
    class Status(models.TextChoices):
        ACTIVE = "ACTIVE", "Faol"
        PENDING = "PENDING", "Kutilmoqda"
        DISABLED = "DISABLED", "O'chirilgan"

    name = models.CharField(max_length=255)
    telegram_id = models.CharField(max_length=64, unique=True)
    direction = models.ForeignKey(Direction, null=True, blank=True, on_delete=models.SET_NULL, related_name="groups")
    mahalla = models.ForeignKey(Mahalla, null=True, blank=True, on_delete=models.SET_NULL, related_name="groups")
    organization = models.ForeignKey(
        Organization, null=True, blank=True, on_delete=models.SET_NULL, related_name="groups"
    )
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.PENDING)
    monitoring = models.BooleanField(
        "AI-monitoring", default=False, help_text="Rasmlar raisning mahallasiga o'zi bog'lanadi, kunlik reyting chiqadi"
    )

    class Meta:
        ordering = ["name"]
        verbose_name = "Telegram guruh"
        verbose_name_plural = "Telegram guruhlar"

    def __str__(self):
        return self.name
