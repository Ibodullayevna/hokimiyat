from django.db import migrations, models
from django.db.models import Q
from django.utils import timezone


def mark_blocked(apps, schema_editor):
    """Tell apart existing inactive employees: blocked by an admin or never activated.

    Anyone who has logged in, has Telegram linked or was deactivated through the API had
    been active before, so they stay locked out. The rest are waiting for a first login.
    """
    User = apps.get_model("accounts", "User")
    AuditEntry = apps.get_model("audit", "AuditEntry")
    deactivated = set(AuditEntry.objects.filter(action="Xodim faolsizlantirildi").values_list("reference", flat=True))
    inactive = User.objects.filter(is_active=False)
    ids = [pk for pk in inactive.values_list("pk", flat=True) if str(pk) in deactivated]
    inactive.filter(Q(last_login__isnull=False) | Q(telegram_id__isnull=False) | Q(pk__in=ids)).update(
        deactivated_at=timezone.now()
    )


class Migration(migrations.Migration):
    dependencies = [
        ("accounts", "0003_otp_login_phone_unique"),
        ("audit", "0001_initial"),
    ]

    operations = [
        migrations.AddField(
            model_name="user",
            name="deactivated_at",
            field=models.DateTimeField(blank=True, editable=False, null=True, verbose_name="Bloklangan vaqti"),
        ),
        migrations.RunPython(mark_blocked, migrations.RunPython.noop),
    ]
