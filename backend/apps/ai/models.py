import uuid
from decimal import Decimal

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import Sum
from django.utils import timezone


class AISettings(models.Model):
    """Singleton (row id is always 1). API keys are never stored here, only in the environment."""

    enabled = models.BooleanField("AI tekshiruvi yoqilgan", default=False)
    external_processing_allowed = models.BooleanField(
        "Hujjatlarni tashqi AI xizmatiga yuborishga ruxsat",
        default=False,
        help_text="Tashkilotning ma'lumotlarni qayta ishlash talablari tasdiqlangandan keyin yoqiladi",
    )
    provider = models.CharField(max_length=16, blank=True, help_text="Bo'sh — .env dagi AI_PROVIDER")
    model = models.CharField(max_length=64, blank=True, help_text="Bo'sh — .env dagi AI_MODEL")
    review_model = models.CharField(max_length=64, blank=True, help_text="Shubhali holat uchun ikkinchi model")
    auto_approve = models.BooleanField("Mos hisobotni AI o'zi tasdiqlaydi", default=True)
    auto_reject = models.BooleanField("Mos emas hisobotni AI o'zi rad etadi", default=True)
    min_confidence = models.PositiveSmallIntegerField(
        default=80, validators=[MinValueValidator(50), MaxValueValidator(100)]
    )
    monthly_budget_usd = models.DecimalField(
        max_digits=8, decimal_places=2, default=Decimal("50"), validators=[MinValueValidator(Decimal("0"))]
    )
    max_files = models.PositiveSmallIntegerField(default=20, validators=[MinValueValidator(1), MaxValueValidator(50)])
    auto_submit_minutes = models.PositiveSmallIntegerField(
        default=10, validators=[MaxValueValidator(1440)], help_text="0 — faqat tugma orqali yuboriladi"
    )
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "AI sozlamalari"
        verbose_name_plural = "AI sozlamalari"

    def __str__(self):
        return "AI sozlamalari"

    def save(self, *args, **kwargs):
        self.pk = 1
        super().save(*args, **kwargs)

    @classmethod
    def load(cls) -> "AISettings":
        obj, _ = cls.objects.get_or_create(pk=1)
        return obj


class AIJob(models.Model):
    """Queue entry: one per report. A report is never lost while the AI service is down."""

    class Status(models.TextChoices):
        QUEUED = "QUEUED", "Navbatda"
        RUNNING = "RUNNING", "Tekshirilmoqda"
        WAITING = "WAITING", "AI kutilmoqda"
        DONE = "DONE", "Bajarildi"
        CANCELLED = "CANCELLED", "Bekor qilindi"

    submission = models.OneToOneField("tasks.Submission", on_delete=models.CASCADE, related_name="job")
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.QUEUED, db_index=True)
    attempts = models.PositiveSmallIntegerField(default=0, help_text="Javobsiz yoki yaroqsiz urinishlar")
    run_after = models.DateTimeField(default=timezone.now, db_index=True)
    locked_at = models.DateTimeField(null=True, blank=True)
    note = models.TextField(blank=True, help_text="Kutish yoki xato sababi")
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["run_after"]
        verbose_name = "AI navbati"
        verbose_name_plural = "AI navbati"

    def __str__(self):
        return f"{self.submission_id}: {self.status}"


class AIAnalysis(models.Model):
    """One check of a report: conclusion, per-file findings, tokens and cost."""

    class Status(models.TextChoices):
        SUCCESS = "SUCCESS", "Muvaffaqiyatli"
        FAILED = "FAILED", "Xato"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    submission = models.ForeignKey("tasks.Submission", on_delete=models.CASCADE, related_name="analyses")
    status = models.CharField(max_length=8, choices=Status.choices)
    provider = models.CharField(max_length=16, blank=True)
    model = models.CharField(max_length=64, blank=True)
    decision = models.CharField(max_length=16, blank=True, help_text="Qoidalar asosidagi yakuniy xulosa")
    confidence = models.PositiveSmallIntegerField(null=True, blank=True)
    summary = models.TextField(blank=True)
    reason = models.TextField(blank=True)
    criteria = models.JSONField(default=list, blank=True)
    files = models.JSONField(default=list, blank=True)
    suspicious_files = models.PositiveSmallIntegerField(default=0)
    input_tokens = models.PositiveIntegerField(default=0)
    cached_tokens = models.PositiveIntegerField(default=0)
    output_tokens = models.PositiveIntegerField(default=0)
    cost_usd = models.DecimalField(max_digits=12, decimal_places=6, default=Decimal("0"))
    latency_ms = models.PositiveIntegerField(default=0)
    cache_key = models.CharField(max_length=64, blank=True, db_index=True)
    from_cache = models.BooleanField(default=False)
    raw = models.JSONField(default=dict, blank=True)
    error = models.TextField(blank=True)
    created_at = models.DateTimeField(default=timezone.now, db_index=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "AI tahlili"
        verbose_name_plural = "AI tahlillari"

    def __str__(self):
        return f"{self.submission_id}: {self.decision or self.status}"


class FileInsight(models.Model):
    """What a file contains. Reused when the same file is sent again, so it is not paid for twice."""

    checksum = models.CharField(max_length=64, unique=True)
    model = models.CharField(max_length=64)
    data = models.JSONField(default=dict)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        verbose_name = "Fayl mazmuni"
        verbose_name_plural = "Fayllar mazmuni"

    def __str__(self):
        return self.checksum[:12]


class AIReport(models.Model):
    """Periodic analytic report. ``facts`` come from the database, ``narrative`` only describes them."""

    class Kind(models.TextChoices):
        DAILY = "DAILY", "Kunlik"
        WEEKLY = "WEEKLY", "Haftalik"
        MONTHLY = "MONTHLY", "Oylik"
        CUSTOM = "CUSTOM", "Tanlangan davr"

    class Source(models.TextChoices):
        AI = "AI", "AI"
        TEMPLATE = "TEMPLATE", "Tizim shabloni"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    kind = models.CharField(max_length=8, choices=Kind.choices)
    direction = models.ForeignKey(
        "organization.Direction", null=True, blank=True, on_delete=models.CASCADE, related_name="+"
    )
    start = models.DateField()
    end = models.DateField()
    facts = models.JSONField(default=dict)
    narrative = models.TextField()
    source = models.CharField(max_length=8, choices=Source.choices)
    note = models.CharField(max_length=255, blank=True)
    model = models.CharField(max_length=64, blank=True)
    cost_usd = models.DecimalField(max_digits=12, decimal_places=6, default=Decimal("0"))
    schedule_key = models.CharField(max_length=80, unique=True, null=True, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    created_at = models.DateTimeField(default=timezone.now, db_index=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Tahliliy hisobot"
        verbose_name_plural = "Tahliliy hisobotlar"

    def __str__(self):
        return f"{self.get_kind_display()} {self.start} — {self.end}"


class AICall(models.Model):
    """A paid call outside report checks: sorting group photos, reading a protocol."""

    class Purpose(models.TextChoices):
        INTAKE = "INTAKE", "Guruh rasmini saralash"
        PROTOCOL = "PROTOCOL", "Bayonnomani o'qish"

    purpose = models.CharField(max_length=16, choices=Purpose.choices)
    provider = models.CharField(max_length=16)
    model = models.CharField(max_length=100)
    ok = models.BooleanField(default=True)
    input_tokens = models.PositiveIntegerField(default=0)
    cached_tokens = models.PositiveIntegerField(default=0)
    output_tokens = models.PositiveIntegerField(default=0)
    cost_usd = models.DecimalField(max_digits=12, decimal_places=6, default=Decimal("0"))
    latency_ms = models.PositiveIntegerField(default=0)
    error = models.TextField(blank=True)
    created_at = models.DateTimeField(default=timezone.now, db_index=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "AI so'rovi"
        verbose_name_plural = "AI so'rovlari"

    def __str__(self):
        return f"{self.purpose}: {self.model}"


def month_cost() -> Decimal:
    """What the AI has cost since the first day of this month (Tashkent time)."""
    start = timezone.localtime().replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    checks = AIAnalysis.objects.filter(created_at__gte=start).aggregate(s=Sum("cost_usd"))["s"] or Decimal("0")
    reports = AIReport.objects.filter(created_at__gte=start).aggregate(s=Sum("cost_usd"))["s"] or Decimal("0")
    calls = AICall.objects.filter(created_at__gte=start).aggregate(s=Sum("cost_usd"))["s"] or Decimal("0")
    return checks + reports + calls
