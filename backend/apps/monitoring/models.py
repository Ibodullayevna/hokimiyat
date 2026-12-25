"""Telegram group monitoring: incoming albums, bayonnomalar and PDF portfolios.

``tasks.Task`` already is the (order, mahalla) pair, so quantities and the protocol flag live there.
The tables here are the queues that fill those fields.
"""

import uuid
from datetime import timedelta
from pathlib import Path

from django.conf import settings
from django.db import models
from django.db.models import Q
from django.utils import timezone

STALE_LOCK = timedelta(minutes=15)
MAX_ATTEMPTS = 4


class Work(models.Model):
    """A queue row. ``claim`` hands it to exactly one worker, a crashed worker's row is taken again."""

    class Status(models.TextChoices):
        QUEUED = "QUEUED", "Navbatda"
        RUNNING = "RUNNING", "Ishlanmoqda"
        CONFIRM = "CONFIRM", "Tasdiq kutilmoqda"
        DONE = "DONE", "Bajarildi"
        REJECTED = "REJECTED", "Qabul qilinmadi"
        FAILED = "FAILED", "Xato"

    status = models.CharField(max_length=16, choices=Status.choices, default=Status.QUEUED, db_index=True)
    attempts = models.PositiveSmallIntegerField(default=0)
    run_after = models.DateTimeField(default=timezone.now, db_index=True)
    locked_at = models.DateTimeField(null=True, blank=True)
    note = models.TextField(blank=True, help_text="Natija yoki xato sababi")
    created_at = models.DateTimeField(default=timezone.now, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True

    @classmethod
    def claim(cls):
        now = timezone.now()
        due = Q(status=cls.Status.QUEUED, run_after__lte=now) | Q(
            status=cls.Status.RUNNING, locked_at__lt=now - STALE_LOCK
        )
        for pk in cls.objects.filter(due).order_by("run_after").values_list("pk", flat=True)[:10]:
            if cls.objects.filter(due, pk=pk).update(status=cls.Status.RUNNING, locked_at=now):
                return cls.objects.get(pk=pk)
        return None

    def finish(self, status: str, note: str = "") -> None:
        self.status, self.note, self.locked_at = status, note, None
        self.save()

    def retry(self, reason: str) -> bool:
        """Back to the queue with a growing delay. False when the attempts are used up."""
        self.attempts += 1
        self.note, self.locked_at = reason[:1000], None
        again = self.attempts < MAX_ATTEMPTS
        self.status = self.Status.QUEUED if again else self.Status.FAILED
        self.run_after = timezone.now() + timedelta(seconds=30 * 2**self.attempts)
        self.save()
        return again


class Intake(Work):
    """One message or album sent to a monitored group."""

    key = models.CharField(max_length=160, unique=True, help_text="Guruh va albom (yoki xabar) raqami")
    group = models.ForeignKey("organization.TelegramGroup", on_delete=models.CASCADE, related_name="intakes")
    message_id = models.BigIntegerField(help_text="Birinchi xabar: bot shunga javob yozadi")
    sender = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="+")
    sender_telegram_id = models.CharField(max_length=64)
    mahalla = models.ForeignKey("organization.Mahalla", null=True, on_delete=models.SET_NULL, related_name="intakes")
    caption = models.TextField(blank=True)
    hint_task = models.ForeignKey("tasks.Task", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    task = models.ForeignKey("tasks.Task", null=True, blank=True, on_delete=models.SET_NULL, related_name="intakes")
    confidence = models.PositiveSmallIntegerField(null=True, blank=True)
    is_valid_evidence = models.BooleanField(null=True, blank=True)
    estimated_qty = models.DecimalField(
        max_digits=12, decimal_places=2, null=True, blank=True, help_text="AI ning dastlabki bahosi"
    )
    reason = models.TextField(blank=True)
    result = models.JSONField(default=dict, blank=True, help_text="AI ning to'liq javobi")
    model = models.CharField(max_length=100, blank=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Guruhdan kelgan material"
        verbose_name_plural = "Guruhdan kelgan materiallar"

    def __str__(self):
        return self.key


class IntakeFile(models.Model):
    class Verdict(models.TextChoices):
        PENDING = "PENDING", "Kutilmoqda"
        ACCEPTED = "ACCEPTED", "Dalil"
        PROTOCOL = "PROTOCOL", "Bayonnoma"
        DUPLICATE = "DUPLICATE", "Takror"
        INVALID = "INVALID", "Dalil emas"

    intake = models.ForeignKey(Intake, on_delete=models.CASCADE, related_name="files")
    document = models.OneToOneField("tasks.InboxDocument", on_delete=models.CASCADE, related_name="intake_file")
    verdict = models.CharField(max_length=16, choices=Verdict.choices, default=Verdict.PENDING)
    reason = models.CharField(max_length=500, blank=True)

    class Meta:
        ordering = ["pk"]
        verbose_name = "Material fayli"
        verbose_name_plural = "Material fayllari"

    def __str__(self):
        return f"{self.document_id}: {self.verdict}"


class ImageFingerprint(models.Model):
    """Perceptual hashes by file content. A repeat must be close by both of them."""

    checksum = models.CharField(max_length=64, primary_key=True)
    dhash = models.CharField(max_length=16, blank=True)
    phash = models.CharField(max_length=16, blank=True)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        verbose_name = "Rasm izi"
        verbose_name_plural = "Rasm izlari"

    def __str__(self):
        return self.checksum[:12]


class Protocol(Work):
    """Bayonnoma: its text, its items and the tasks they prove."""

    class Method(models.TextChoices):
        TEXT = "TEXT", "Hujjat matni"
        OCR = "OCR", "Serverdagi OCR"
        AI = "AI", "AI o'qigan"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    intake = models.OneToOneField(Intake, null=True, blank=True, on_delete=models.SET_NULL, related_name="protocol")
    group = models.ForeignKey(
        "organization.TelegramGroup", null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    mahalla = models.ForeignKey(
        "organization.Mahalla", null=True, blank=True, on_delete=models.SET_NULL, related_name="protocols"
    )
    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    hint_task = models.ForeignKey("tasks.Task", null=True, blank=True, on_delete=models.CASCADE, related_name="+")
    recognized = models.BooleanField(null=True, blank=True, help_text="Bayonnoma ekani: ha, yo'q yoki noma'lum")
    number = models.CharField(max_length=64, blank=True)
    date = models.CharField(max_length=64, blank=True)
    unit_name = models.CharField(max_length=255, blank=True)
    summary = models.TextField(blank=True)
    text = models.TextField(blank=True)
    method = models.CharField(max_length=8, choices=Method.choices, blank=True)
    model = models.CharField(max_length=100, blank=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Bayonnoma"
        verbose_name_plural = "Bayonnomalar"

    def __str__(self):
        return f"Bayonnoma {self.number or self.pk}"


class ProtocolFile(models.Model):
    """A page or file of the protocol: from the group's inbox or from a task."""

    protocol = models.ForeignKey(Protocol, on_delete=models.CASCADE, related_name="files")
    inbox_document = models.ForeignKey(
        "tasks.InboxDocument", null=True, blank=True, on_delete=models.CASCADE, related_name="+"
    )
    task_document = models.ForeignKey(
        "tasks.TaskDocument", null=True, blank=True, on_delete=models.CASCADE, related_name="protocol_files"
    )
    checksum = models.CharField(max_length=64, db_index=True)

    class Meta:
        ordering = ["pk"]
        verbose_name = "Bayonnoma fayli"
        verbose_name_plural = "Bayonnoma fayllari"

    def __str__(self):
        return self.checksum[:12]

    @property
    def source(self):
        return self.inbox_document or self.task_document


class ProtocolItem(models.Model):
    """One band of the protocol. Only a confirmed link proves a task."""

    class LinkedBy(models.TextChoices):
        NUMBER = "NUMBER", "Topshiriq raqami"
        AI = "AI", "AI"
        SENDER = "SENDER", "Yuborgan rais"
        REVIEWER = "REVIEWER", "Tekshiruvchi"

    protocol = models.ForeignKey(Protocol, on_delete=models.CASCADE, related_name="items")
    position = models.PositiveSmallIntegerField()
    text = models.TextField()
    task = models.ForeignKey(
        "tasks.Task", null=True, blank=True, on_delete=models.CASCADE, related_name="protocol_items"
    )
    quantity = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    unit = models.CharField(max_length=32, blank=True)
    confidence = models.PositiveSmallIntegerField(null=True, blank=True)
    linked_by = models.CharField(max_length=8, choices=LinkedBy.choices, blank=True)
    confirmed = models.BooleanField(default=False)

    class Meta:
        ordering = ["position"]
        verbose_name = "Bayonnoma bandi"
        verbose_name_plural = "Bayonnoma bandlari"

    def __str__(self):
        return self.text[:60]


def portfolio_upload_to(instance, filename):
    return f"portfolios/{instance.task_id}/{uuid.uuid4().hex}{Path(filename).suffix.lower()}"


class Portfolio(Work):
    """The single PDF of a finished task: cover, protocol, photos."""

    task = models.OneToOneField("tasks.Task", on_delete=models.CASCADE, related_name="portfolio")
    version = models.PositiveIntegerField(default=1)
    file = models.FileField(upload_to=portfolio_upload_to, max_length=500, blank=True)
    size = models.PositiveBigIntegerField(default=0)
    pages = models.PositiveIntegerField(default=0)
    built_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "PDF jamlanma"
        verbose_name_plural = "PDF jamlanmalar"

    def __str__(self):
        return f"{self.task_id} v{self.version}"

    @property
    def name(self) -> str:
        return f"{self.task.number}.pdf"
