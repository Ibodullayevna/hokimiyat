import uuid

from django.conf import settings
from django.db import models


class AuditCategory(models.TextChoices):
    TASK = "TASK", "Topshiriq"
    DOCUMENT = "DOCUMENT", "Hujjat"
    SIGNATURE = "SIGNATURE", "Imzo"
    USER = "USER", "Foydalanuvchi"
    GROUP = "GROUP", "Guruh"
    MAHALLA = "MAHALLA", "Mahalla"
    DELEGATION = "DELEGATION", "Vakolat"
    SETTINGS = "SETTINGS", "Sozlamalar"
    AUTH = "AUTH", "Avtorizatsiya"
    REVIEW = "REVIEW", "Tekshiruv"


class AuditEntry(models.Model):
    """Append-only audit journal entry."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    actor_name = models.CharField(max_length=255)
    action = models.CharField(max_length=255)
    category = models.CharField(max_length=16, choices=AuditCategory.choices)
    description = models.TextField(blank=True)
    reference = models.CharField(max_length=255, blank=True)
    channel = models.CharField(max_length=32, default="WEB")
    task = models.ForeignKey(
        "tasks.Task", null=True, blank=True, on_delete=models.SET_NULL, related_name="audit_entries"
    )
    direction = models.ForeignKey(
        "organization.Direction", null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    from_status = models.CharField(max_length=32, blank=True)
    to_status = models.CharField(max_length=32, blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    occurred_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-occurred_at"]
        verbose_name = "Audit yozuvi"
        verbose_name_plural = "Audit jurnali"

    def __str__(self):
        return f"{self.actor_name}: {self.action}"
