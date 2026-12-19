"""Role & permission matrix — mirrors src/shared/constants/permissions.ts."""

from django.db import models
from rest_framework.permissions import SAFE_METHODS, BasePermission


class Role(models.TextChoices):
    MAYOR = "MAYOR", "Hokim"
    FINAL_SIGNER = "FINAL_SIGNER", "Yakuniy imzochi"
    DEPUTY = "DEPUTY", "Hokim o'rinbosari"
    EXECUTOR = "EXECUTOR", "Ijrochi"
    ADMIN = "ADMIN", "Administrator"


class Perm:
    CREATE_TASK = "CREATE_TASK"
    ACCEPT_TASK = "ACCEPT_TASK"
    SUBMIT_REPORT = "SUBMIT_REPORT"
    FIRST_SIGN = "FIRST_SIGN"
    FINAL_SIGN = "FINAL_SIGN"
    RETURN_TASK = "RETURN_TASK"
    CANCEL_TASK = "CANCEL_TASK"
    CHANGE_DEADLINE = "CHANGE_DEADLINE"
    REQUEST_EXTENSION = "REQUEST_EXTENSION"
    APPROVE_EXTENSION = "APPROVE_EXTENSION"
    COMMENT = "COMMENT"
    VIEW_AUDIT = "VIEW_AUDIT"
    VIEW_USERS = "VIEW_USERS"
    MANAGE_USERS = "MANAGE_USERS"
    MANAGE_GROUPS = "MANAGE_GROUPS"
    MANAGE_SETTINGS = "MANAGE_SETTINGS"
    CLASSIFY_DOCUMENTS = "CLASSIFY_DOCUMENTS"
    EXPORT_DATA = "EXPORT_DATA"


ROLE_PERMISSIONS: dict[str, set[str]] = {
    Role.MAYOR: {
        Perm.CREATE_TASK,
        Perm.CANCEL_TASK,
        Perm.CHANGE_DEADLINE,
        Perm.COMMENT,
        Perm.VIEW_AUDIT,
        Perm.EXPORT_DATA,
    },
    Role.FINAL_SIGNER: {
        Perm.CREATE_TASK,
        Perm.SUBMIT_REPORT,
        Perm.FINAL_SIGN,
        Perm.RETURN_TASK,
        Perm.CANCEL_TASK,
        Perm.CHANGE_DEADLINE,
        Perm.APPROVE_EXTENSION,
        Perm.COMMENT,
        Perm.VIEW_USERS,
        Perm.VIEW_AUDIT,
        Perm.CLASSIFY_DOCUMENTS,
        Perm.EXPORT_DATA,
    },
    Role.DEPUTY: {
        Perm.CREATE_TASK,
        Perm.SUBMIT_REPORT,
        Perm.FIRST_SIGN,
        Perm.RETURN_TASK,
        Perm.REQUEST_EXTENSION,
        Perm.COMMENT,
        Perm.VIEW_AUDIT,
        Perm.CLASSIFY_DOCUMENTS,
        Perm.EXPORT_DATA,
    },
    Role.EXECUTOR: {
        Perm.ACCEPT_TASK,
        Perm.SUBMIT_REPORT,
        Perm.REQUEST_EXTENSION,
        Perm.COMMENT,
        Perm.EXPORT_DATA,
    },
    Role.ADMIN: {
        Perm.VIEW_USERS,
        Perm.MANAGE_USERS,
        Perm.MANAGE_GROUPS,
        Perm.MANAGE_SETTINGS,
        Perm.VIEW_AUDIT,
    },
}


def has_permission(user, permission: str) -> bool:
    if not user or not user.is_authenticated:
        return False
    return permission in ROLE_PERMISSIONS.get(user.role, set())


def permissions_for(role: str) -> list[str]:
    return sorted(ROLE_PERMISSIONS.get(role, set()))


def require(*permissions: str, read_any: bool = False):
    """Build a DRF permission class that requires any of the given permissions.

    With ``read_any=True`` safe (GET/HEAD/OPTIONS) requests are allowed for any
    authenticated user.
    """

    class _Required(BasePermission):
        message = "Ushbu amal uchun ruxsat mavjud emas."

        def has_permission(self, request, view):
            user = request.user
            if not user or not user.is_authenticated:
                return False
            if read_any and request.method in SAFE_METHODS:
                return True
            return any(has_permission(user, perm) for perm in permissions)

    _Required.__name__ = "Require_" + "_".join(permissions)
    return _Required


class IsAdminRole(BasePermission):
    message = "Faqat administrator uchun."

    def has_permission(self, request, view):
        user = request.user
        return bool(user and user.is_authenticated and user.role == Role.ADMIN)


class IsTelegramBot(BasePermission):
    """Allows requests that carry the shared Telegram bot secret."""

    message = "Telegram bot kaliti noto'g'ri."

    def has_permission(self, request, view):
        import hmac

        from django.conf import settings

        secret = settings.TELEGRAM_BOT_SECRET
        provided = request.headers.get("X-Bot-Secret", "")
        return bool(secret) and hmac.compare_digest(secret, provided)
