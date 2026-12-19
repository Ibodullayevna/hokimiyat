import uuid
from pathlib import Path

from django.conf import settings
from django.db import models
from django.utils import timezone

from apps.core.models import TimeStampedModel


class TaskStatus(models.TextChoices):
    NEW = "NEW", "Yangi"
    IN_PROGRESS = "IN_PROGRESS", "Ijroda"
    DEPUTY_REVIEW = "DEPUTY_REVIEW", "Zam imzosida"
    FINAL_REVIEW = "FINAL_REVIEW", "Yakuniy imzoda"
    COMPLETED = "COMPLETED", "Bajarildi"
    RETURNED = "RETURNED", "Qaytarildi"
    CANCELLED = "CANCELLED", "Bekor qilindi"


CLOSED_STATUSES = {TaskStatus.COMPLETED, TaskStatus.CANCELLED}
EXECUTION_STATUSES = {TaskStatus.IN_PROGRESS, TaskStatus.RETURNED}


class DocumentRequirement(models.TextChoices):
    EXCEL = "EXCEL", "Excel jadval"
    SIGNED_PDF = "SIGNED_PDF", "Imzolangan PDF"
    PHOTO = "PHOTO", "Foto"
    LIVE_PHOTO = "LIVE_PHOTO", "Jonli kamera fotosi"
    DOCUMENT = "DOCUMENT", "Hujjat"
    TEXT_ONLY = "TEXT_ONLY", "Faqat matn"


class DocumentChannel(models.TextChoices):
    TELEGRAM = "TELEGRAM", "Telegram"
    WEB = "WEB", "Veb"
    TABLET = "TABLET", "Planshet"


class ScanStatus(models.TextChoices):
    PENDING = "PENDING", "Tekshirilmoqda"
    SAFE = "SAFE", "Xavfsiz"
    REJECTED = "REJECTED", "Rad etildi"


class Task(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    sequence = models.PositiveIntegerField(unique=True, editable=False)
    number = models.CharField(max_length=16, unique=True, editable=False)
    title = models.CharField(max_length=500)
    description = models.TextField()

    creator = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="created_tasks")
    executor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="assigned_tasks")
    direction = models.ForeignKey("organization.Direction", on_delete=models.PROTECT, related_name="tasks")
    mahalla = models.ForeignKey(
        "organization.Mahalla", null=True, blank=True, on_delete=models.SET_NULL, related_name="tasks"
    )
    group = models.ForeignKey(
        "organization.TelegramGroup", null=True, blank=True, on_delete=models.SET_NULL, related_name="tasks"
    )

    status = models.CharField(max_length=16, choices=TaskStatus.choices, default=TaskStatus.NEW, db_index=True)
    requirement = models.CharField(max_length=16, choices=DocumentRequirement.choices)
    approval_round = models.PositiveIntegerField(default=1)
    report_text = models.TextField(blank=True)

    created_at = models.DateTimeField(default=timezone.now, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)
    due_at = models.DateTimeField(db_index=True)
    original_due_at = models.DateTimeField()
    stage_due_at = models.DateTimeField()
    completed_at = models.DateTimeField(null=True, blank=True)

    is_mayor_task = models.BooleanField(default=False)
    is_extended = models.BooleanField(default=False)
    has_document_problem = models.BooleanField(default=False)

    return_reason = models.TextField(blank=True)
    cancellation_reason = models.TextField(blank=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Topshiriq"
        verbose_name_plural = "Topshiriqlar"
        indexes = [models.Index(fields=["direction", "status"]), models.Index(fields=["executor", "status"])]

    def __str__(self):
        return f"{self.number} — {self.title}"

    @property
    def is_overdue(self) -> bool:
        return self.status not in CLOSED_STATUSES and self.due_at < timezone.now()

    def current_documents(self):
        """Latest version of every document (by file name)."""
        latest: dict[str, TaskDocument] = {}
        for document in self.documents.all():
            previous = latest.get(document.name)
            if previous is None or previous.version < document.version:
                latest[document.name] = document
        return list(latest.values())

    def current_signatures(self):
        return [s for s in self.signatures.all() if s.round == self.approval_round]


def document_upload_to(instance, filename):
    suffix = Path(filename).suffix.lower()
    return f"tasks/{instance.task_id}/{uuid.uuid4().hex}{suffix}"


class TaskDocument(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    task = models.ForeignKey(Task, on_delete=models.CASCADE, related_name="documents")
    file = models.FileField(upload_to=document_upload_to, max_length=500)
    original_file = models.FileField(upload_to=document_upload_to, max_length=500, null=True, blank=True)
    name = models.CharField(max_length=255)
    mime_type = models.CharField(max_length=255)
    size = models.PositiveBigIntegerField()
    version = models.PositiveIntegerField(default=1)
    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    uploaded_by_name = models.CharField(max_length=255)
    uploaded_at = models.DateTimeField(default=timezone.now)
    channel = models.CharField(max_length=16, choices=DocumentChannel.choices, default=DocumentChannel.WEB)
    checksum = models.CharField(max_length=64, db_index=True)
    scan_status = models.CharField(max_length=16, choices=ScanStatus.choices, default=ScanStatus.SAFE)
    live_photo = models.BooleanField(default=False)
    captured_at = models.DateTimeField(null=True, blank=True)
    capture_location = models.CharField(max_length=255, blank=True)
    viewed_by = models.ManyToManyField(settings.AUTH_USER_MODEL, blank=True, related_name="viewed_documents")

    class Meta:
        ordering = ["uploaded_at"]
        verbose_name = "Hujjat"
        verbose_name_plural = "Hujjatlar"

    def __str__(self):
        return f"{self.name} v{self.version}"


class Signature(models.Model):
    class Stage(models.TextChoices):
        DEPUTY = "DEPUTY", "Birinchi imzo"
        FINAL = "FINAL", "Yakuniy imzo"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    task = models.ForeignKey(Task, on_delete=models.CASCADE, related_name="signatures")
    signer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="signatures")
    signer_name = models.CharField(max_length=255)
    on_behalf_of = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    stage = models.CharField(max_length=8, choices=Stage.choices)
    round = models.PositiveIntegerField(default=1)
    document_hashes = models.JSONField(default=list)
    signed_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["signed_at"]
        verbose_name = "Imzo"
        verbose_name_plural = "Imzolar"

    def __str__(self):
        return f"{self.signer_name} ({self.stage}, {self.round}-bosqich)"


class TimelineEvent(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    task = models.ForeignKey(Task, on_delete=models.CASCADE, related_name="timeline")
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    actor_name = models.CharField(max_length=255)
    action = models.CharField(max_length=255)
    from_status = models.CharField(max_length=16, choices=TaskStatus.choices, blank=True)
    to_status = models.CharField(max_length=16, choices=TaskStatus.choices, blank=True)
    reason = models.TextField(blank=True)
    occurred_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["occurred_at"]

    def __str__(self):
        return f"{self.actor_name}: {self.action}"


class TaskComment(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    task = models.ForeignKey(Task, on_delete=models.CASCADE, related_name="comments")
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    author_name = models.CharField(max_length=255)
    text = models.TextField()
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["created_at"]

    def __str__(self):
        return f"{self.author_name}: {self.text[:50]}"


class TaskDelay(models.Model):
    class Stage(models.TextChoices):
        ACCEPTANCE = "ACCEPTANCE", "Qabul qilish"
        EXECUTION = "EXECUTION", "Ijro"
        DEPUTY = "DEPUTY", "Zam imzosi"
        FINAL = "FINAL", "Yakuniy imzo"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    task = models.ForeignKey(Task, on_delete=models.CASCADE, related_name="delays")
    stage = models.CharField(max_length=16, choices=Stage.choices)
    responsible = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    responsible_name = models.CharField(max_length=255)
    minutes = models.PositiveIntegerField()
    recorded_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["recorded_at"]

    def __str__(self):
        return f"{self.responsible_name}: {self.minutes} daqiqa ({self.stage})"


class ExtensionStatus(models.TextChoices):
    DEPUTY_REVIEW = "DEPUTY_REVIEW", "O'rinbosar ko'rib chiqmoqda"
    FINAL_REVIEW = "FINAL_REVIEW", "Yakuniy qaror kutilmoqda"
    APPROVED = "APPROVED", "Tasdiqlandi"
    REJECTED = "REJECTED", "Rad etildi"


class ExtensionRequest(TimeStampedModel):
    task = models.ForeignKey(Task, on_delete=models.CASCADE, related_name="extension_requests")
    requested_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    requested_by_name = models.CharField(max_length=255)
    original_due_at = models.DateTimeField()
    requested_due_at = models.DateTimeField()
    reason = models.TextField()
    status = models.CharField(max_length=16, choices=ExtensionStatus.choices, db_index=True)

    deputy = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    deputy_name = models.CharField(max_length=255, blank=True)
    deputy_opinion = models.TextField(blank=True)
    deputy_at = models.DateTimeField(null=True, blank=True)

    decision_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    decision_by_name = models.CharField(max_length=255, blank=True)
    decision_reason = models.TextField(blank=True)
    decision_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Muddat uzaytirish so'rovi"
        verbose_name_plural = "Muddat uzaytirish so'rovlari"

    def __str__(self):
        return f"{self.task.number}: {self.requested_due_at:%Y-%m-%d}"


def inbox_upload_to(instance, filename):
    suffix = Path(filename).suffix.lower()
    return f"inbox/{uuid.uuid4().hex}{suffix}"


class InboxDocument(TimeStampedModel):
    """Document received through Telegram that is not yet linked to a task."""

    file = models.FileField(upload_to=inbox_upload_to, max_length=500)
    name = models.CharField(max_length=255)
    mime_type = models.CharField(max_length=255)
    size = models.PositiveBigIntegerField()
    checksum = models.CharField(max_length=64)
    sender_name = models.CharField(max_length=255)
    sender_telegram_id = models.CharField(max_length=64, blank=True)
    group = models.ForeignKey(
        "organization.TelegramGroup", null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    direction = models.ForeignKey("organization.Direction", on_delete=models.PROTECT, related_name="+")
    received_at = models.DateTimeField(default=timezone.now)
    attached_task = models.ForeignKey(Task, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    attached_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    attached_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-received_at"]
        verbose_name = "Tasniflanmagan hujjat"
        verbose_name_plural = "Tasniflanmagan hujjatlar"

    def __str__(self):
        return self.name
