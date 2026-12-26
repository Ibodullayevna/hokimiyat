"""Roles of the deputy cabinets and the AI report check.

Permissions are only added, never removed, so changes made on the roles page are kept.
"""

from django.db import migrations

NEW_ROLES = [
    (
        "SECTOR_HEAD",
        "Yo'nalish rahbari",
        "Mahallalar uyushmasi raisi yoki yo'nalish rahbari. O'z kabinetidagi mahalla va tashkilotlarga topshiriq beradi.",
        [
            "VIEW_DIRECTION_TASKS",
            "CREATE_TASK",
            "ACCEPT_TASK",
            "SUBMIT_REPORT",
            "COMMENT",
            "REVIEW_EVIDENCE",
            "REQUEST_EXTENSION",
            "CLASSIFY_DOCUMENTS",
            "VIEW_ANALYTICS",
            "EXPORT_DATA",
        ],
    ),
    (
        "MAHALLA_HEAD",
        "Mahalla raisi",
        "O'z mahallasi yoki tashkilotiga berilgan topshiriqlarni ko'radi va hisobot yuboradi.",
        ["VIEW_UNIT_TASKS", "ACCEPT_TASK", "SUBMIT_REPORT", "COMMENT", "REQUEST_EXTENSION", "EXPORT_DATA"],
    ),
    (
        "REVIEWER",
        "Tekshiruvchi xodim",
        "AI ishonch bilan hal qila olmagan hisobotlarni tekshiradi, tasdiqlaydi yoki qaytaradi.",
        ["VIEW_DIRECTION_TASKS", "REVIEW_EVIDENCE", "COMMENT", "EXPORT_DATA"],
    ),
]

ADDED = {
    "DEPUTY": ["MANAGE_CABINET", "REVIEW_EVIDENCE"],
    "FINAL_SIGNER": ["REVIEW_EVIDENCE"],
    "ADMIN": ["MANAGE_AI"],
}


def forwards(apps, schema_editor):
    AccessRole = apps.get_model("accounts", "AccessRole")
    for code, name, description, permissions in NEW_ROLES:
        if AccessRole.objects.filter(name=name).exclude(code=code).exists():
            name = f"{name} (kabinet)"  # the organization already made its own role with this name
        AccessRole.objects.get_or_create(
            code=code,
            defaults={"name": name, "description": description, "permissions": permissions, "is_system": True},
        )
    for code, permissions in ADDED.items():
        for role in AccessRole.objects.filter(code=code):
            role.permissions = [*role.permissions, *(p for p in permissions if p not in role.permissions)]
            role.save(update_fields=["permissions"])


class Migration(migrations.Migration):
    dependencies = [("accounts", "0007_user_organization")]

    operations = [migrations.RunPython(forwards, migrations.RunPython.noop)]
