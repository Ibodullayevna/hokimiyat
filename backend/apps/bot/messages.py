"""Journal of report messages received from Telegram groups."""

from django.utils import timezone

from apps.accounts.models import User
from apps.organization.models import TelegramGroup

from .models import TelegramMessage


def kind_of(mime_type: str) -> str:
    if mime_type.startswith("image/"):
        return TelegramMessage.Kind.PHOTO
    if mime_type.startswith("video/"):
        return TelegramMessage.Kind.VIDEO
    return TelegramMessage.Kind.DOCUMENT


def seen(chat_id: str, message_id: int | None) -> TelegramMessage | None:
    """The bot may repeat a request after a lost answer; the message is then already stored."""
    if not message_id:
        return None
    return (
        TelegramMessage.objects.select_related("task", "document")
        .filter(chat_id=chat_id, message_id=message_id)
        .first()
    )


def log_message(
    *,
    chat_id: str,
    message_id: int | None,
    sender_id: str,
    sender_name: str,
    media_group_id: str = "",
    text: str = "",
    sent_at=None,
    task=None,
    document=None,
    inbox_document=None,
) -> TelegramMessage | None:
    if not chat_id or not message_id:
        return None
    stored = document or inbox_document
    message, _ = TelegramMessage.objects.update_or_create(
        chat_id=chat_id,
        message_id=message_id,
        defaults={
            "telegram_user_id": sender_id or "",
            "sender_name": sender_name or "",
            "user": User.objects.filter(telegram_id=sender_id).first() if sender_id else None,
            "group": TelegramGroup.objects.filter(telegram_id=chat_id).first(),
            "media_group_id": media_group_id,
            "kind": kind_of(stored.mime_type) if stored else TelegramMessage.Kind.TEXT,
            "text": text,
            "task": task,
            "document": document,
            "inbox_document": inbox_document,
            "sent_at": sent_at or timezone.now(),
        },
    )
    return message
