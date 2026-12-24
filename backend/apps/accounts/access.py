"""Who may change whose role and permissions."""

from apps.core.exceptions import WorkflowError, WorkflowForbidden
from apps.core.permissions import (
    ALL_PERMISSIONS,
    CABINET_GRANTABLE,
    LOCKED_PERMISSIONS,
    SENSITIVE_PERMISSIONS,
    Perm,
    combine,
    effective_permissions,
    has_permission,
    role_permission_map,
)

from .models import AccessRole, User

ACCESS_FIELDS = ("role", "extra_permissions", "denied_permissions")


def _exceeds(actor: User, permissions) -> bool:
    """Do ``permissions`` contain anything only a role manager may handle?"""
    return not has_permission(actor, Perm.MANAGE_ROLES) and bool(set(permissions) & SENSITIVE_PERMISSIONS)


def ensure_can_manage(actor: User, target: User) -> None:
    """Editing an account (phone, Telegram, password) is as good as owning it."""
    if target.pk != actor.pk and not has_permission(actor, Perm.MANAGE_USERS):
        # Cabinet manager: only ordinary staff of the own cabinet.
        from apps.organization.scope import managed_direction

        if target.direction_id != managed_direction(actor).pk:
            raise WorkflowForbidden("Bu xodim sizning kabinetingizga biriktirilmagan.")
        if effective_permissions(target) - CABINET_GRANTABLE:
            raise WorkflowForbidden("Bu xodimning vakolatlari kabinetingiz doirasidan keng.")
    if target.pk != actor.pk and _exceeds(actor, effective_permissions(target)):
        raise WorkflowForbidden(
            "Bu xodimning vakolatlari yuqori. Uni faqat rollarni boshqaruvchi administrator o'zgartiradi."
        )


def check_user_change(actor: User, attrs: dict, target: User | None = None) -> None:
    """Validate a create/update of an employee by ``actor`` before it is saved."""
    if target is not None:
        ensure_can_manage(actor, target)

    before = {field: getattr(target, field) for field in ACCESS_FIELDS} if target else {"role": None}
    after = {**before, **{field: attrs[field] for field in ACCESS_FIELDS if field in attrs}}
    if target is None:
        after["role"] = after["role"] or User._meta.get_field("role").default

    def overrides(values):
        return [set(values.get(field) or []) for field in ("extra_permissions", "denied_permissions")]

    role_changed = before["role"] != after["role"]
    overrides_changed = overrides(before) != overrides(after)

    if target is not None and target.pk == actor.pk:
        if role_changed or overrides_changed:
            raise WorkflowError("O'zingizning rol va ruxsatlaringizni o'zgartira olmaysiz.")
        if attrs.get("is_active") is False or attrs.get("is_blocked"):
            raise WorkflowError("O'zingizni faolsizlantira olmaysiz.")
        return
    if overrides_changed and not has_permission(actor, Perm.MANAGE_ROLES):
        raise WorkflowForbidden("Shaxsiy ruxsatlarni o'zgartirishga ruxsat yo'q.")
    if role_changed or overrides_changed:
        granted = combine(
            role_permission_map().get(after["role"], ()),
            after.get("extra_permissions"),
            after.get("denied_permissions"),
        )
        if not has_permission(actor, Perm.MANAGE_USERS) and granted - CABINET_GRANTABLE:
            raise WorkflowForbidden("Bu rol vakolatlari kabinetingiz doirasidan keng. Uni administrator beradi.")
        if _exceeds(actor, granted):
            raise WorkflowForbidden("Bu rolni berishga ruxsatingiz yo'q: unda boshqaruv yoki imzo vakolatlari bor.")


def clean_permissions(values) -> list[str]:
    """Known codes only, without duplicates, in catalogue order."""
    selected = set(values)
    return [code for code in ALL_PERMISSIONS if code in selected]


def check_role_change(actor: User, role: AccessRole, permissions: list[str]) -> None:
    missing = LOCKED_PERMISSIONS.get(role.code, frozenset()) - set(permissions)
    if missing:
        raise WorkflowError("Administrator rolidan xodim va rollarni boshqarish ruxsatlarini olib bo'lmaydi.")
    if role.code == actor.role:
        remaining = combine(permissions, actor.extra_permissions, actor.denied_permissions)
        if Perm.MANAGE_ROLES not in remaining:
            raise WorkflowError("O'zingizdan rollarni boshqarish ruxsatini olib tashlay olmaysiz.")
