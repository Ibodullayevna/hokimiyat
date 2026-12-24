"""Create the built-in roles with the permissions they had while roles were hard-coded.

New in this step: administrators may also create and manage tasks.
"""

from django.db import migrations

ROLES = [
    (
        "MAYOR",
        "Hokim",
        "Topshiriq beradi va umumiy ijroni kuzatadi",
        [
            "VIEW_ALL_TASKS",
            "CREATE_TASK",
            "COMMENT",
            "CHANGE_DEADLINE",
            "CANCEL_TASK",
            "VIEW_ANALYTICS",
            "EXPORT_DATA",
            "VIEW_AUDIT",
            "VIEW_USERS",
        ],
    ),
    (
        "FINAL_SIGNER",
        "Yakuniy imzochi",
        "Yakuniy imzo qo'yadi va muddat so'rovlarini hal qiladi",
        [
            "VIEW_ALL_TASKS",
            "CREATE_TASK",
            "SUBMIT_REPORT",
            "COMMENT",
            "CHANGE_DEADLINE",
            "CANCEL_TASK",
            "FINAL_SIGN",
            "RETURN_TASK",
            "APPROVE_EXTENSION",
            "CLASSIFY_DOCUMENTS",
            "VIEW_ANALYTICS",
            "EXPORT_DATA",
            "VIEW_AUDIT",
            "VIEW_USERS",
        ],
    ),
    (
        "DEPUTY",
        "Hokim o'rinbosari",
        "O'z yo'nalishini boshqaradi va birinchi imzoni qo'yadi",
        [
            "VIEW_DIRECTION_TASKS",
            "CREATE_TASK",
            "SUBMIT_REPORT",
            "COMMENT",
            "FIRST_SIGN",
            "RETURN_TASK",
            "REQUEST_EXTENSION",
            "REVIEW_EXTENSION",
            "CLASSIFY_DOCUMENTS",
            "VIEW_ANALYTICS",
            "EXPORT_DATA",
            "VIEW_AUDIT",
        ],
    ),
    (
        "EXECUTOR",
        "Ijrochi",
        "O'ziga berilgan topshiriqlarni bajaradi",
        ["ACCEPT_TASK", "SUBMIT_REPORT", "COMMENT", "REQUEST_EXTENSION", "EXPORT_DATA"],
    ),
    (
        "ADMIN",
        "Administrator",
        "Tizim, xodimlar, rollar va topshiriqlarni boshqaradi",
        [
            "VIEW_ALL_TASKS",
            "CREATE_TASK",
            "COMMENT",
            "CHANGE_DEADLINE",
            "CANCEL_TASK",
            "VIEW_AUDIT",
            "VIEW_USERS",
            "MANAGE_USERS",
            "MANAGE_ROLES",
            "MANAGE_DELEGATIONS",
            "MANAGE_DIRECTIONS",
            "MANAGE_MAHALLAS",
            "MANAGE_GROUPS",
            "MANAGE_SETTINGS",
            "VIEW_SYSTEM",
        ],
    ),
]


def seed(apps, schema_editor):
    AccessRole = apps.get_model("accounts", "AccessRole")
    for code, name, description, permissions in ROLES:
        AccessRole.objects.get_or_create(
            code=code,
            defaults={"name": name, "description": description, "permissions": permissions, "is_system": True},
        )


class Migration(migrations.Migration):
    dependencies = [("accounts", "0005_access_roles")]

    operations = [migrations.RunPython(seed, migrations.RunPython.noop)]
