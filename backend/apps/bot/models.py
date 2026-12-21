from django.conf import settings
from django.db import models
from django.utils import timezone


class TelegramGroupMember(models.Model):
    """A Telegram user seen in a registered group (reported by the bot).

    Members may upload photos/documents to the group's tasks: by replying to the task
    message in the group, or — when their Telegram account is linked to an employee
    profile — through the Mini App.
    """

    group = models.ForeignKey("organization.TelegramGroup", on_delete=models.CASCADE, related_name="members")
    telegram_id = models.CharField(max_length=64, db_index=True)
    full_name = models.CharField(max_length=255, blank=True)
    username = models.CharField(max_length=64, blank=True)
    is_active = models.BooleanField(default=True)
    joined_at = models.DateTimeField(default=timezone.now)
    last_seen_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["full_name"]
        constraints = [models.UniqueConstraint(fields=["group", "telegram_id"], name="unique_group_member")]
        verbose_name = "Guruh a'zosi"
        verbose_name_plural = "Guruh a'zolari"

    def __str__(self):
        return f"{self.full_name or self.telegram_id} @ {self.group}"


class TaskGroupMessage(models.Model):
    """Message the bot posted about a task in a group; replies to it are attached to the task."""

    task = models.ForeignKey("tasks.Task", on_delete=models.CASCADE, related_name="group_messages")
    chat_id = models.CharField(max_length=64)
    message_id = models.BigIntegerField()
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["chat_id", "message_id"], name="unique_group_message")]

    def __str__(self):
        return f"{self.task_id} → {self.chat_id}/{self.message_id}"


class Notification(models.Model):
    class Kind(models.TextChoices):
        TASK_ASSIGNED = "TASK_ASSIGNED", "Yangi topshiriq"
        TASK_ACCEPTED = "TASK_ACCEPTED", "Topshiriq qabul qilindi"
        REPORT_SUBMITTED = "REPORT_SUBMITTED", "Hisobot topshirildi"
        SIGN_REQUIRED = "SIGN_REQUIRED", "Imzo kutilmoqda"
        TASK_COMPLETED = "TASK_COMPLETED", "Topshiriq bajarildi"
        TASK_RETURNED = "TASK_RETURNED", "Topshiriq qaytarildi"
        TASK_CANCELLED = "TASK_CANCELLED", "Topshiriq bekor qilindi"
        DEADLINE_CHANGED = "DEADLINE_CHANGED", "Muddat o'zgardi"
        EXTENSION_REQUESTED = "EXTENSION_REQUESTED", "Muddat so'rovi"
        EXTENSION_DECIDED = "EXTENSION_DECIDED", "Muddat so'roviga javob"
        DOCUMENT_ADDED = "DOCUMENT_ADDED", "Yangi hujjat"

    recipient = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="notifications")
    task = models.ForeignKey(
        "tasks.Task", null=True, blank=True, on_delete=models.CASCADE, related_name="notifications"
    )
    kind = models.CharField(max_length=32, choices=Kind.choices)
    title = models.CharField(max_length=255)
    body = models.TextField(blank=True)
    created_at = models.DateTimeField(default=timezone.now, db_index=True)
    read_at = models.DateTimeField(null=True, blank=True)
    telegram_sent = models.BooleanField(default=False)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["recipient", "read_at"])]
        verbose_name = "Bildirishnoma"
        verbose_name_plural = "Bildirishnomalar"

    def __str__(self):
        return f"{self.recipient} — {self.title}"
