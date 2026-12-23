"""Login flows: SMS one-time code (web) and Telegram Mini App initData (bot)."""

import hashlib
import hmac
import logging
import secrets
from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.utils import timezone
from rest_framework import status

from apps.audit.models import AuditCategory
from apps.audit.services import log_action
from apps.core.exceptions import WorkflowError

from .models import OtpCode, RegistrationRequest, User
from .phone import mask_phone
from .sms import SmsDeliveryError, get_sms_backend
from .telegram import InitDataError, validate_init_data

logger = logging.getLogger(__name__)

INVALID_CODE = "Kod noto'g'ri yoki muddati o'tgan."
BLOCKED = "Hisobingiz faol emas. Administratorga murojaat qiling."


class AuthError(WorkflowError):
    status_code = status.HTTP_401_UNAUTHORIZED

    def __init__(self, message: str, code: str = "auth_failed", status_code: int | None = None):
        super().__init__(message, status_code)
        self.code = code


class TooManyRequests(WorkflowError):
    status_code = status.HTTP_429_TOO_MANY_REQUESTS


def issue_tokens(user: User, *, channel: str, ip_address: str | None = None) -> dict:
    from .serializers import LoginSerializer, MeSerializer

    refresh = LoginSerializer.get_token(user)
    refresh["auth_channel"] = channel
    user.last_login = timezone.now()
    user.save(update_fields=["last_login"])
    log_action(user, "Tizimga kirdi", AuditCategory.AUTH, channel=channel, ip_address=ip_address)
    return {
        "access": str(refresh.access_token),
        "refresh": str(refresh),
        "user": MeSerializer(user).data,
    }


def activate_on_first_login(user: User, *, channel: str) -> None:
    """Activate an employee who has just proved who they are. Blocked accounts stay blocked."""
    if user.is_active:
        return
    # Conditional update: an administrator may have blocked the account in the meantime.
    if not User.objects.filter(pk=user.pk, deactivated_at__isnull=True).update(is_active=True):
        raise AuthError(BLOCKED, "inactive", status.HTTP_403_FORBIDDEN)
    user.is_active = True
    log_action(
        user,
        "Xodim birinchi kirishda faollashdi",
        AuditCategory.USER,
        description=user.full_name,
        reference=str(user.pk),
        channel=channel,
    )


# ---------------------------------------------------------------------------
# SMS OTP
# ---------------------------------------------------------------------------
def _hash_code(phone: str, code: str) -> str:
    return hmac.new(settings.SECRET_KEY.encode(), f"{phone}:{code}".encode(), hashlib.sha256).hexdigest()


def request_otp(phone: str, ip_address: str | None = None) -> dict:
    """Send a login code if ``phone`` belongs to an employee who may log in.

    That includes employees who have not logged in yet; blocked ones get no SMS.

    The response is identical whether or not the number is registered, so the
    endpoint cannot be used to discover which numbers exist in the system.
    """
    now = timezone.now()
    ttl = settings.OTP_TTL_SECONDS
    resend = settings.OTP_RESEND_SECONDS

    with transaction.atomic():
        recent = OtpCode.objects.select_for_update().filter(phone=phone, created_at__gte=now - timedelta(hours=1))
        last = recent.first()
        if last and (now - last.created_at).total_seconds() < resend:
            wait = int(resend - (now - last.created_at).total_seconds()) + 1
            raise TooManyRequests(f"Yangi kodni {wait} soniyadan keyin so'rashingiz mumkin.")
        if recent.count() >= settings.OTP_HOURLY_LIMIT:
            raise TooManyRequests("Kod so'rash limiti tugadi. Birozdan keyin qayta urinib ko'ring.")

        # Only one code may be valid at a time.
        OtpCode.objects.filter(phone=phone, used_at__isnull=True, expires_at__gt=now).update(expires_at=now)

        user = User.can_log_in().filter(phone=phone).first()
        code = f"{secrets.randbelow(10**settings.OTP_LENGTH):0{settings.OTP_LENGTH}d}"
        OtpCode.objects.create(
            phone=phone,
            code_hash=_hash_code(phone, code),
            user=user,
            expires_at=now + timedelta(seconds=ttl),
            ip_address=ip_address,
        )

    if user is not None:
        try:
            get_sms_backend().send(phone, settings.OTP_MESSAGE_TEMPLATE.format(code=code))
        except SmsDeliveryError as exc:
            logger.error("OTP SMS delivery failed for %s: %s", mask_phone(phone), exc)
            raise WorkflowError("SMS yuborib bo'lmadi. Birozdan keyin qayta urinib ko'ring.", 503) from exc
    else:
        logger.info("OTP requested for unknown phone %s", mask_phone(phone))

    return {
        "detail": "Agar raqam tizimda ro'yxatdan o'tgan bo'lsa, unga tasdiqlash kodi yuborildi.",
        "phone": mask_phone(phone),
        "expires_in": ttl,
        "resend_in": resend,
    }


def verify_otp(phone: str, code: str, ip_address: str | None = None) -> dict:
    now = timezone.now()
    # Errors are raised only after the atomic block so that the attempt counter
    # is committed instead of being rolled back with the failed request.
    error: AuthError | None = None
    user = None
    with transaction.atomic():
        otp = (
            OtpCode.objects.select_for_update()
            .filter(phone=phone, used_at__isnull=True, expires_at__gt=now)
            .order_by("-created_at")
            .first()
        )
        if otp is None:
            error = AuthError(INVALID_CODE, "invalid_code")
        else:
            otp.attempts += 1
            if otp.attempts > settings.OTP_MAX_ATTEMPTS:
                otp.expires_at = now
                otp.save(update_fields=["attempts", "expires_at"])
                error = AuthError("Urinishlar soni tugadi. Yangi kod so'rang.", "too_many_attempts")
            elif not hmac.compare_digest(otp.code_hash, _hash_code(phone, code)):
                otp.save(update_fields=["attempts"])
                error = AuthError(INVALID_CODE, "invalid_code")
            else:
                otp.used_at = now
                otp.save(update_fields=["attempts", "used_at"])
                user = User.can_log_in().filter(phone=phone).first()
                if user is None or (otp.user_id and otp.user_id != user.pk):
                    error = AuthError(INVALID_CODE, "invalid_code")
                else:
                    activate_on_first_login(user, channel="WEB")

    if error is not None:
        raise error
    return issue_tokens(user, channel="WEB", ip_address=ip_address)


# ---------------------------------------------------------------------------
# Telegram Mini App
# ---------------------------------------------------------------------------
def telegram_login(init_data: str, ip_address: str | None = None) -> dict:
    try:
        data = validate_init_data(init_data, settings.TELEGRAM_BOT_TOKEN, settings.TELEGRAM_INIT_DATA_MAX_AGE)
    except InitDataError as exc:
        raise AuthError(str(exc), "invalid_init_data") from exc

    telegram_id = str(data["user"]["id"])
    user = User.objects.filter(telegram_id=telegram_id).first()
    if user is None:
        raise AuthError(
            "Telegram hisobingiz tizimga bog'lanmagan. Botda telefon raqamingizni yuboring.",
            "telegram_not_linked",
            status.HTTP_403_FORBIDDEN,
        )
    activate_on_first_login(user, channel="TELEGRAM")
    return issue_tokens(user, channel="TELEGRAM", ip_address=ip_address)


def link_telegram_by_phone(telegram_id: str, phone: str) -> User:
    """Called by the bot after the user shares their own contact (request_contact)."""
    with transaction.atomic():
        user = User.objects.select_for_update().filter(phone=phone).first()
        if user is None:
            raise WorkflowError("Bu telefon raqami bilan xodim topilmadi.", status.HTTP_404_NOT_FOUND)
        if user.is_blocked:
            raise WorkflowError(BLOCKED, status.HTTP_403_FORBIDDEN)
        if user.telegram_id and user.telegram_id != telegram_id:
            raise WorkflowError(
                "Xodim boshqa Telegram hisobiga bog'langan. Administratorga murojaat qiling.",
                status.HTTP_409_CONFLICT,
            )
        if User.objects.filter(telegram_id=telegram_id).exclude(pk=user.pk).exists():
            raise WorkflowError("Bu Telegram hisobi boshqa xodimga bog'langan.", status.HTTP_409_CONFLICT)
        if user.telegram_id != telegram_id:
            user.telegram_id = telegram_id
            user.save(update_fields=["telegram_id"])
            log_action(
                None,
                "Telegram hisobi telefon orqali bog'landi",
                AuditCategory.AUTH,
                description=f"{user.full_name} ({mask_phone(phone)})",
                reference=str(user.pk),
                channel="TELEGRAM",
            )
        activate_on_first_login(user, channel="TELEGRAM")
        # A request sent before the employee was added is no longer needed.
        RegistrationRequest.objects.filter(
            telegram_id=telegram_id, phone=phone, status=RegistrationRequest.Status.PENDING
        ).update(status=RegistrationRequest.Status.APPROVED, employee=user, processed_at=timezone.now())
    return user
