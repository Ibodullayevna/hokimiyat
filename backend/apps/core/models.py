import uuid

from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils import timezone


class TimeStampedModel(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


def default_working_days():
    return [1, 2, 3, 4, 5]


class PlatformSettings(models.Model):
    """Singleton with platform-wide settings (row id is always 1)."""

    working_days = models.JSONField(
        default=default_working_days,
        help_text="ISO hafta kunlari: 1=Dushanba ... 7=Yakshanba",
    )
    holidays = models.JSONField(default=list, blank=True, help_text="YYYY-MM-DD formatidagi sanalar")
    file_limit_mb = models.PositiveIntegerField(default=100, validators=[MinValueValidator(1), MaxValueValidator(100)])
    reminder_enabled = models.BooleanField(default=True)
    morning_report = models.BooleanField(default=True)
    reminder_time = models.TimeField(default="09:00")
    report_time = models.TimeField(default="08:00")
    group_rating = models.BooleanField(default=True, help_text="Monitoring guruhlariga kunlik reyting")
    rating_time = models.TimeField(default="19:00")
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Platforma sozlamalari"
        verbose_name_plural = "Platforma sozlamalari"

    def __str__(self):
        return "Platforma sozlamalari"

    def save(self, *args, **kwargs):
        self.pk = 1
        super().save(*args, **kwargs)

    @classmethod
    def load(cls) -> "PlatformSettings":
        obj, _ = cls.objects.get_or_create(pk=1)
        return obj


class Deployment(models.Model):
    """One row per version uploaded to the server (written by ``record_deployment`` at start-up)."""

    version = models.CharField(max_length=32)
    commit = models.CharField(max_length=64, blank=True)
    built_at = models.DateTimeField(null=True, blank=True)
    deployed_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["-deployed_at"]
        verbose_name = "Serverga yuklash"
        verbose_name_plural = "Serverga yuklashlar"

    def __str__(self):
        return f"{self.version} ({self.deployed_at:%Y-%m-%d %H:%M})"
