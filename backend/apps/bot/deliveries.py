"""Outbox for group messages: every message has a unique key and is sent at most once.

Clear failures (no connection, 429, 5xx) are retried by the worker. When Telegram may already
have accepted the message (the answer was lost), it is marked UNKNOWN and not sent again.
"""

import logging
from datetime import timedelta

from django.utils import timezone

from . import telegram_api as tg
from .models import TaskGroupMessage, TelegramDelivery

logger = logging.getLogger(__name__)

MAX_ATTEMPTS = 8
STALE = timedelta(minutes=10)
Status = TelegramDelivery.Status
TASK_KEYS = ("task:", "result:", "batch:", "intake:", "protocol:")


def queue(
    key: str, chat_id, payload: dict, *, task=None, document=None, batch=None, portfolio=None
) -> TelegramDelivery | None:
    """Send once. A second call with the same ``key`` does nothing."""
    if not tg.enabled():
        return None
    delivery, created = TelegramDelivery.objects.get_or_create(
        key=key,
        defaults={
            "chat_id": str(chat_id),
            "payload": payload,
            "task": task,
            "document": document,
            "batch": batch,
            "portfolio": portfolio,
        },
    )
    if created:
        tg.run_later(send, delivery.pk)
    return delivery


def send(pk) -> None:
    claimed = TelegramDelivery.objects.filter(pk=pk, status=Status.PENDING).update(
        status=Status.SENDING, updated_at=timezone.now()
    )
    if not claimed:
        return
    item = TelegramDelivery.objects.select_related("document", "task", "batch", "portfolio__task").get(pk=pk)
    item.attempts += 1
    try:
        attachment = item.document or item.portfolio
        if attachment:
            with attachment.file.open("rb") as source:
                result = tg.send_document(item.chat_id, attachment.name, source.read(), item.payload)
        else:
            result = tg.call("sendMessage", {"chat_id": item.chat_id, **item.payload})
    except tg.TelegramError as exc:
        _failed(item, exc)
        return
    except Exception as exc:  # noqa: BLE001
        item.status, item.error = Status.FAILED, str(exc)[:1000]
        item.save()
        raise
    item.status, item.error = Status.SENT, ""
    item.message_id = result.get("message_id")
    item.save()
    if item.message_id and (item.task_id or item.batch_id) and item.key.startswith(TASK_KEYS):
        # Replies to these messages are attached to the task.
        TaskGroupMessage.objects.get_or_create(
            chat_id=item.chat_id, message_id=item.message_id, defaults={"task": item.task, "batch": item.batch}
        )


def _failed(item: TelegramDelivery, exc: tg.TelegramError) -> None:
    item.error = str(exc)[:1000]
    temporary = exc.code is None or exc.code == 429 or exc.code >= 500
    if exc.ambiguous:
        item.status = Status.UNKNOWN
    elif temporary and item.attempts < MAX_ATTEMPTS:
        item.status = Status.PENDING
        delay = exc.retry_after or min(2**item.attempts * 15, 3600)
        item.next_attempt_at = timezone.now() + timedelta(seconds=delay)
    else:
        item.status = Status.FAILED
    item.save()
    logger.info("Telegram xabari yuborilmadi (%s, %s): %s", item.key, item.status, exc)


def retry_due() -> int:
    """Called by the worker."""
    if not tg.enabled():
        return 0
    now = timezone.now()
    TelegramDelivery.objects.filter(status=Status.SENDING, updated_at__lt=now - STALE).update(
        status=Status.UNKNOWN, error="Yuborish jarayoni uzilib qolgan."
    )
    # A minute of grace: a fresh message is being sent by the thread that created it.
    due = TelegramDelivery.objects.filter(
        status=Status.PENDING, next_attempt_at__lte=now, created_at__lt=now - timedelta(minutes=1)
    )
    pks = list(due.values_list("pk", flat=True)[:50])
    for pk in pks:
        try:
            send(pk)
        except Exception:  # noqa: BLE001
            logger.exception("Telegram yuborishda xato")
    return len(pks)
