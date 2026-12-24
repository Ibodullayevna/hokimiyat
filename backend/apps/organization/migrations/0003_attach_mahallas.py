"""Put existing mahallas into the cabinets that already work with them."""

from django.db import migrations


def forwards(apps, schema_editor):
    Mahalla = apps.get_model("organization", "Mahalla")
    User = apps.get_model("accounts", "User")
    Task = apps.get_model("tasks", "Task")
    TelegramGroup = apps.get_model("organization", "TelegramGroup")
    pairs = set()
    for model in (User, Task, TelegramGroup):
        pairs |= set(
            model.objects.filter(mahalla__isnull=False, direction__isnull=False)
            .order_by()
            .values_list("mahalla_id", "direction_id")
            .distinct()
        )
    for mahalla in Mahalla.objects.filter(pk__in={pair[0] for pair in pairs}):
        mahalla.directions.add(*(direction for pk, direction in pairs if pk == mahalla.pk))


class Migration(migrations.Migration):
    dependencies = [
        ("organization", "0002_direction_archive_group_mahalla_directions_and_more"),
        ("accounts", "0007_user_organization"),
        ("tasks", "0002_taskcriterion_inboxdocument_caption_and_more"),
    ]

    operations = [migrations.RunPython(forwards, migrations.RunPython.noop)]
