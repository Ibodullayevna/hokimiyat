"""Permission catalogue and access checks.

Roles live in the database (``accounts.AccessRole``) and are edited by administrators.
A user's effective permissions are: role permissions + ``extra_permissions`` - ``denied_permissions``.
Rules must check permissions, never role codes; :class:`Role` only names the built-in roles.
"""

from dataclasses import dataclass

from django.db import models
from rest_framework.permissions import SAFE_METHODS, BasePermission


class Role(models.TextChoices):
    """Codes of the built-in roles (seeded by migration, cannot be deleted)."""

    MAYOR = "MAYOR", "Hokim"
    FINAL_SIGNER = "FINAL_SIGNER", "Yakuniy imzochi"
    DEPUTY = "DEPUTY", "Hokim o'rinbosari"
    EXECUTOR = "EXECUTOR", "Ijrochi"
    ADMIN = "ADMIN", "Administrator"
    SECTOR_HEAD = "SECTOR_HEAD", "Yo'nalish rahbari"
    MAHALLA_HEAD = "MAHALLA_HEAD", "Mahalla raisi"
    REVIEWER = "REVIEWER", "Tekshiruvchi xodim"


class Perm:
    VIEW_ALL_TASKS = "VIEW_ALL_TASKS"
    VIEW_DIRECTION_TASKS = "VIEW_DIRECTION_TASKS"
    CREATE_TASK = "CREATE_TASK"
    ACCEPT_TASK = "ACCEPT_TASK"
    SUBMIT_REPORT = "SUBMIT_REPORT"
    COMMENT = "COMMENT"
    CHANGE_DEADLINE = "CHANGE_DEADLINE"
    CANCEL_TASK = "CANCEL_TASK"
    FIRST_SIGN = "FIRST_SIGN"
    FINAL_SIGN = "FINAL_SIGN"
    RETURN_TASK = "RETURN_TASK"
    REQUEST_EXTENSION = "REQUEST_EXTENSION"
    REVIEW_EXTENSION = "REVIEW_EXTENSION"
    APPROVE_EXTENSION = "APPROVE_EXTENSION"
    CLASSIFY_DOCUMENTS = "CLASSIFY_DOCUMENTS"
    VIEW_ANALYTICS = "VIEW_ANALYTICS"
    EXPORT_DATA = "EXPORT_DATA"
    VIEW_AUDIT = "VIEW_AUDIT"
    VIEW_USERS = "VIEW_USERS"
    MANAGE_USERS = "MANAGE_USERS"
    MANAGE_ROLES = "MANAGE_ROLES"
    MANAGE_DELEGATIONS = "MANAGE_DELEGATIONS"
    MANAGE_DIRECTIONS = "MANAGE_DIRECTIONS"
    MANAGE_MAHALLAS = "MANAGE_MAHALLAS"
    MANAGE_GROUPS = "MANAGE_GROUPS"
    MANAGE_SETTINGS = "MANAGE_SETTINGS"
    VIEW_SYSTEM = "VIEW_SYSTEM"
    VIEW_UNIT_TASKS = "VIEW_UNIT_TASKS"
    REVIEW_EVIDENCE = "REVIEW_EVIDENCE"
    MANAGE_CABINET = "MANAGE_CABINET"
    MANAGE_AI = "MANAGE_AI"


@dataclass(frozen=True)
class PermissionInfo:
    code: str
    label: str
    description: str


PERMISSION_GROUPS: list[tuple[str, list[PermissionInfo]]] = [
    (
        "Topshiriqlarni ko'rish",
        [
            PermissionInfo(
                Perm.VIEW_ALL_TASKS,
                "Barcha topshiriqlarni ko'rish",
                "Hamma yo'nalishlar bo'yicha. Yoqilmasa, xodim faqat o'ziga berilgan va o'zi yaratganlarini ko'radi.",
            ),
            PermissionInfo(
                Perm.VIEW_DIRECTION_TASKS,
                "O'z yo'nalishi topshiriqlarini ko'rish",
                "Xodim biriktirilgan yo'nalishdagi barcha topshiriqlar.",
            ),
            PermissionInfo(
                Perm.VIEW_UNIT_TASKS,
                "O'z mahallasi yoki tashkiloti topshiriqlarini ko'rish",
                "Xodim biriktirilgan mahalla va tashkilotga berilgan barcha topshiriqlar.",
            ),
        ],
    ),
    (
        "Topshiriq va ijro",
        [
            PermissionInfo(
                Perm.CREATE_TASK,
                "Topshiriq yaratish",
                "Web va Telegram bot orqali. Barcha topshiriqlarni ko'rmaydigan xodim faqat o'z yo'nalishida yaratadi.",
            ),
            PermissionInfo(Perm.ACCEPT_TASK, "Ijrochi bo'lish", "Xodimga topshiriq berish va uni qabul qilish mumkin."),
            PermissionInfo(
                Perm.SUBMIT_REPORT,
                "Hisobot va hujjat yuklash",
                "Ko'rinadigan topshiriqlarga hujjat biriktirish, o'z topshirig'i hisobotini topshirish.",
            ),
            PermissionInfo(Perm.COMMENT, "Izoh yozish", "Ko'rinadigan topshiriqlarga izoh qoldirish."),
            PermissionInfo(Perm.CHANGE_DEADLINE, "Ijro muddatini o'zgartirish", "So'rovsiz, to'g'ridan-to'g'ri."),
            PermissionInfo(Perm.CANCEL_TASK, "Topshiriqni bekor qilish", "Yakunlanmagan topshiriqni sabab bilan."),
        ],
    ),
    (
        "Imzo va kelishish",
        [
            PermissionInfo(Perm.FIRST_SIGN, "Birinchi imzo", "Topshirilgan hisobotni tekshirib imzolash."),
            PermissionInfo(Perm.FINAL_SIGN, "Yakuniy imzo", "Topshiriqni bajarildi deb tasdiqlash, ommaviy imzolash."),
            PermissionInfo(
                Perm.RETURN_TASK, "Tuzatishga qaytarish", "O'zi imzolaydigan bosqichda hisobotni ijrochiga qaytarish."
            ),
            PermissionInfo(
                Perm.REVIEW_EVIDENCE,
                "Hisobotlarni qo'lda tekshirish",
                "AI ishonch bilan hal qila olmagan hisobotni tasdiqlash yoki rad etish.",
            ),
            PermissionInfo(Perm.REQUEST_EXTENSION, "Muddat uzaytirishni so'rash", "Ijrodagi topshiriq bo'yicha."),
            PermissionInfo(Perm.REVIEW_EXTENSION, "Muddat so'roviga fikr bildirish", "Birinchi bosqich ko'rigi."),
            PermissionInfo(Perm.APPROVE_EXTENSION, "Muddat so'rovini hal qilish", "Tasdiqlash yoki rad etish."),
        ],
    ),
    (
        "Hujjat va monitoring",
        [
            PermissionInfo(
                Perm.CLASSIFY_DOCUMENTS, "Saralanmagan hujjatlar", "Telegramdan kelgan hujjatlarni biriktirish."
            ),
            PermissionInfo(Perm.VIEW_ANALYTICS, "Tahlil va hisobotlar", "Tahlil bo'limini ko'rish."),
            PermissionInfo(Perm.EXPORT_DATA, "Ma'lumotlarni eksport qilish", "Excel, Word va PDF yuklab olish."),
            PermissionInfo(Perm.VIEW_AUDIT, "Harakatlar jurnali", "Kim qachon nima qilganini ko'rish."),
        ],
    ),
    (
        "Boshqaruv",
        [
            PermissionInfo(
                Perm.VIEW_USERS, "Xodimlar va tuzilmani ko'rish", "Xodimlar, mahallalar va Telegram guruhlari."
            ),
            PermissionInfo(
                Perm.MANAGE_USERS, "Xodimlarni boshqarish", "Qo'shish, tahrirlash, bloklash, Telegram arizalari."
            ),
            PermissionInfo(
                Perm.MANAGE_ROLES, "Rol va ruxsatlarni boshqarish", "Eng kuchli ruxsat: egasi istalgan ruxsatni beradi."
            ),
            PermissionInfo(
                Perm.MANAGE_DELEGATIONS, "Vaqtinchalik vakolat berish", "Vakolatni boshqa xodimga o'tkazish."
            ),
            PermissionInfo(Perm.MANAGE_DIRECTIONS, "Yo'nalishlarni boshqarish", "Qo'shish, tahrirlash, o'chirish."),
            PermissionInfo(Perm.MANAGE_MAHALLAS, "Mahallalarni boshqarish", "Qo'shish, tahrirlash, mas'ul belgilash."),
            PermissionInfo(
                Perm.MANAGE_GROUPS, "Telegram guruhlarini boshqarish", "Yo'nalishga ulash va faollashtirish."
            ),
            PermissionInfo(
                Perm.MANAGE_CABINET,
                "O'z kabinetini boshqarish",
                "Faqat o'z yo'nalishidagi xodim, tashkilot, mahalla va Telegram guruhlarini biriktirish.",
            ),
            PermissionInfo(
                Perm.MANAGE_AI, "AI sozlamalari", "Provayder, avtomatik qaror, oylik byudjet va AI xarajatlari."
            ),
            PermissionInfo(Perm.MANAGE_SETTINGS, "Platforma sozlamalari", "Ish kunlari, bayramlar, fayl limiti."),
            PermissionInfo(Perm.VIEW_SYSTEM, "Tizim ma'lumotlari", "Versiya, yuklangan vaqt va server holati."),
        ],
    ),
]

ALL_PERMISSIONS: list[str] = [item.code for _, items in PERMISSION_GROUPS for item in items]
PERMISSION_CHOICES = [(code, code) for code in ALL_PERMISSIONS]

# Only holders of MANAGE_ROLES may hand these out or edit employees who have them; otherwise
# MANAGE_USERS alone would be enough to take over an administrator's or a signer's account.
SENSITIVE_PERMISSIONS = frozenset(
    {
        Perm.FIRST_SIGN,
        Perm.FINAL_SIGN,
        Perm.APPROVE_EXTENSION,
        Perm.MANAGE_USERS,
        Perm.MANAGE_ROLES,
        Perm.MANAGE_DELEGATIONS,
        Perm.MANAGE_DIRECTIONS,
        Perm.MANAGE_MAHALLAS,
        Perm.MANAGE_GROUPS,
        Perm.MANAGE_SETTINGS,
        Perm.MANAGE_CABINET,
        Perm.MANAGE_AI,
    }
)

# All a cabinet manager may hand out: nothing that reaches beyond the own direction.
CABINET_GRANTABLE = frozenset(
    {
        Perm.VIEW_DIRECTION_TASKS,
        Perm.VIEW_UNIT_TASKS,
        Perm.CREATE_TASK,
        Perm.ACCEPT_TASK,
        Perm.SUBMIT_REPORT,
        Perm.COMMENT,
        Perm.REVIEW_EVIDENCE,
        Perm.REQUEST_EXTENSION,
        Perm.REVIEW_EXTENSION,
        Perm.CLASSIFY_DOCUMENTS,
        Perm.VIEW_ANALYTICS,
        Perm.EXPORT_DATA,
    }
)

# The administrator role always keeps these, so the system cannot be locked out.
LOCKED_PERMISSIONS: dict[str, frozenset[str]] = {
    Role.ADMIN: frozenset({Perm.VIEW_USERS, Perm.MANAGE_USERS, Perm.MANAGE_ROLES}),
}


def role_permission_map() -> dict[str, frozenset[str]]:
    from apps.accounts.models import AccessRole

    return {code: frozenset(perms) for code, perms in AccessRole.objects.values_list("code", "permissions")}


def combine(role_permissions, extra, denied) -> frozenset[str]:
    return frozenset((set(role_permissions) | set(extra or [])) - set(denied or [])) & frozenset(ALL_PERMISSIONS)


def effective_permissions(user, role_map: dict[str, frozenset[str]] | None = None) -> frozenset[str]:
    """Permissions of ``user``. Pass ``role_map`` when checking many users to avoid a query each."""
    if role_map is not None:
        return combine(role_map.get(user.role, ()), user.extra_permissions, user.denied_permissions)
    key = (user.role, tuple(user.extra_permissions or ()), tuple(user.denied_permissions or ()))
    cached = getattr(user, "_permission_cache", None)
    if cached is None or cached[0] != key:
        from apps.accounts.models import AccessRole

        role = AccessRole.objects.filter(code=user.role).first()
        cached = (key, combine(role.permissions if role else (), key[1], key[2]))
        user._permission_cache = cached
    return cached[1]


def has_permission(user, permission: str) -> bool:
    if not user or not user.is_authenticated:
        return False
    return permission in effective_permissions(user)


def users_with_permission(permission: str, queryset=None) -> list:
    """Active users holding ``permission`` through their role or personally."""
    from apps.accounts.models import User

    if queryset is None:
        queryset = User.objects.filter(is_active=True)
    role_map = role_permission_map()
    return [user for user in queryset if permission in effective_permissions(user, role_map)]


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


class IsTelegramBot(BasePermission):
    """Allows requests that carry the shared Telegram bot secret."""

    message = "Telegram bot kaliti noto'g'ri."

    def has_permission(self, request, view):
        import hmac

        from django.conf import settings

        secret = settings.TELEGRAM_BOT_SECRET
        provided = request.headers.get("X-Bot-Secret", "")
        return bool(secret) and hmac.compare_digest(secret, provided)
