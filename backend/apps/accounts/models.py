import uuid

from django.conf import settings
from django.contrib.auth.models import AbstractUser, UserManager
from django.db import models
from django.db.models import Q
from django.utils import timezone

from apps.core.models import TimeStampedModel
from apps.core.permissions import Role

from .phone import normalize_phone


class AccessRole(TimeStampedModel):
    """A role: a named, editable set of permissions. ``User.role`` stores its ``code``."""

    code = models.SlugField(max_length=64, unique=True)
    name = models.CharField(max_length=100, unique=True)
    description = models.CharField(max_length=255, blank=True)
    permissions = models.JSONField(default=list, blank=True)
    is_system = models.BooleanField(default=False, editable=False)

    class Meta:
        ordering = ["-is_system", "created_at", "name"]
        verbose_name = "Rol"
        verbose_name_plural = "Rollar"

    def __str__(self):
        return self.name


class User(AbstractUser):
    """Hokimiyat employee.

    ``is_active`` doubles as the employee's active flag. An inactive employee is either
    waiting for the first login (``deactivated_at`` is empty; the first verified login
    activates the account) or blocked by an administrator (``deactivated_at`` is set).
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    full_name = models.CharField(max_length=255)
    role = models.CharField("Rol", max_length=64, default=Role.EXECUTOR, db_index=True)
    extra_permissions = models.JSONField("Qo'shimcha ruxsatlar", default=list, blank=True)
    denied_permissions = models.JSONField("Olib qo'yilgan ruxsatlar", default=list, blank=True)
    position = models.CharField(max_length=255, blank=True)
    direction = models.ForeignKey(
        "organization.Direction",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="employees",
    )
    mahalla = models.ForeignKey(
        "organization.Mahalla",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="employees",
    )
    organization = models.ForeignKey(
        "organization.Organization",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="employees",
    )
    telegram_id = models.CharField(max_length=64, unique=True, null=True, blank=True)
    phone = models.CharField(max_length=32, blank=True)
    deactivated_at = models.DateTimeField("Bloklangan vaqti", null=True, blank=True, editable=False)

    objects = UserManager()

    REQUIRED_FIELDS = ["full_name"]

    class Meta:
        ordering = ["full_name"]
        verbose_name = "Xodim"
        verbose_name_plural = "Xodimlar"
        constraints = [
            models.UniqueConstraint(fields=["phone"], condition=~Q(phone=""), name="unique_user_phone"),
        ]

    def __str__(self):
        return self.full_name or self.username

    def save(self, *args, **kwargs):
        if not self.full_name:
            self.full_name = " ".join(filter(None, [self.first_name, self.last_name])) or self.username
        if self.telegram_id == "":
            self.telegram_id = None
        if self.phone:
            self.phone = normalize_phone(self.phone)
        super().save(*args, **kwargs)

    @classmethod
    def can_log_in(cls):
        """Active employees plus those still waiting for their first login."""
        return cls.objects.filter(Q(is_active=True) | Q(deactivated_at__isnull=True))

    @property
    def role_name(self) -> str:
        role = AccessRole.objects.filter(code=self.role).first()
        return role.name if role else self.role

    @property
    def is_blocked(self) -> bool:
        return not self.is_active and self.deactivated_at is not None

    def set_access(self, *, active: bool, blocked: bool = False):
        """Set the access fields without saving; blocked accounts cannot activate themselves."""
        self.is_active = active and not blocked
        self.deactivated_at = (self.deactivated_at or timezone.now()) if blocked else None


class Delegation(TimeStampedModel):
    """Temporary transfer of an employee's authority to a substitute."""

    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="delegations_given")
    substitute = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="delegations_received"
    )
    start = models.DateTimeField()
    end = models.DateTimeField()
    reason = models.TextField()
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+")
    revoked_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Vakolat berish"
        verbose_name_plural = "Vakolat berishlar"
        constraints = [
            models.CheckConstraint(condition=Q(end__gt=models.F("start")), name="delegation_end_after_start"),
            models.CheckConstraint(condition=~Q(owner=models.F("substitute")), name="delegation_distinct_users"),
        ]

    def __str__(self):
        return f"{self.owner} → {self.substitute}"

    @property
    def is_active(self) -> bool:
        now = timezone.now()
        return self.revoked_at is None and self.start <= now < self.end

    @classmethod
    def active(cls):
        now = timezone.now()
        return cls.objects.filter(revoked_at__isnull=True, start__lte=now, end__gt=now)


class RegistrationRequest(TimeStampedModel):
    """Self-registration request submitted through the Telegram bot."""

    class Status(models.TextChoices):
        PENDING = "PENDING", "Kutilmoqda"
        APPROVED = "APPROVED", "Tasdiqlandi"
        REJECTED = "REJECTED", "Rad etildi"

    telegram_id = models.CharField(max_length=64)
    full_name = models.CharField(max_length=255)
    phone = models.CharField(max_length=32)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.PENDING, db_index=True)
    employee = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    processed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    processed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Telegram ro'yxatdan o'tish so'rovi"
        verbose_name_plural = "Telegram ro'yxatdan o'tish so'rovlari"

    def __str__(self):
        return f"{self.full_name} ({self.telegram_id})"


class OtpCode(models.Model):
    """One-time SMS login code. Only a keyed hash of the code is stored."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    phone = models.CharField(max_length=16, db_index=True)
    code_hash = models.CharField(max_length=64)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.CASCADE, related_name="+"
    )
    attempts = models.PositiveSmallIntegerField(default=0)
    created_at = models.DateTimeField(default=timezone.now, db_index=True)
    expires_at = models.DateTimeField()
    used_at = models.DateTimeField(null=True, blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "SMS kod"
        verbose_name_plural = "SMS kodlar"

    def __str__(self):
        return f"{self.phone} ({self.created_at:%Y-%m-%d %H:%M})"
