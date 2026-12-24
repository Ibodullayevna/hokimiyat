"""Task workflow → in-app notifications, Telegram DMs and group posts.

Services call :func:`emit` inside their transaction; the work runs after commit, and
any failure is logged instead of breaking the workflow.
"""

import html
import logging

from django.db import transaction
from django.utils import timezone

from apps.accounts.models import User
from apps.core.permissions import Perm, users_with_permission
from apps.organization.models import TelegramGroup

from . import telegram_api as tg
from .models import Notification, TaskGroupMessage

logger = logging.getLogger(__name__)

REQUIREMENT_HINTS = {
    "EXCEL": "Excel jadval (.xlsx)",
    "SIGNED_PDF": "Imzolangan PDF",
    "PHOTO": "Foto",
    "LIVE_PHOTO": "Jonli kamera fotosi",
    "DOCUMENT": "Hujjat",
    "TEXT_ONLY": "Faqat matnli hisobot",
}


def emit(event: str, task_id, **extra) -> None:
    """Schedule ``event`` for ``task_id`` once the current transaction commits."""

    def run():
        try:
            HANDLERS[event](task_id, **extra)
        except Exception:  # noqa: BLE001
            logger.exception("Bildirishnoma xatosi: %s", event)

    transaction.on_commit(run)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def _task(task_id):
    from apps.tasks.models import Task

    return Task.objects.select_related("executor", "creator", "direction__deputy", "mahalla", "group").get(pk=task_id)


def _fmt(dt) -> str:
    return timezone.localtime(dt).strftime("%d.%m.%Y %H:%M")


def _e(value) -> str:
    return html.escape(str(value or ""), quote=False)


def _short(text: str, limit: int = 700) -> str:
    text = (text or "").strip()
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "…"


def _reviewers(task, permission: str) -> list[User]:
    """Employees who hold ``permission`` and can see ``task``."""
    from apps.tasks.services import can_view

    return [user for user in users_with_permission(permission) if can_view(task, user)]


def first_reviewers(task, permission: str) -> list[User]:
    """The direction's deputy, or everyone able to review when no suitable deputy is assigned."""
    reviewers = _reviewers(task, permission)
    deputy = [user for user in reviewers if user.pk == task.direction.deputy_id]
    return deputy or reviewers


def final_reviewers(task, permission: str) -> list[User]:
    return _reviewers(task, permission)


def notify(users, *, kind: str, title: str, body: str = "", task=None, exclude=None) -> list[Notification]:
    """Create in-app notifications and send them as Telegram DMs to linked users."""
    seen: set = set()
    created: list[Notification] = []
    for user in users:
        if user is None or not user.is_active or user.pk in seen or (exclude is not None and user.pk == exclude):
            continue
        seen.add(user.pk)
        created.append(Notification.objects.create(recipient=user, task=task, kind=kind, title=title, body=body))

    if not tg.enabled():
        return created
    outgoing = [
        (
            n.pk,
            n.recipient.telegram_id,
            _dm_text(n, task),
            tg.keyboard(tg.private_task_button(task.pk)) if task else None,
        )
        for n in created
        if n.recipient.telegram_id
    ]
    if outgoing:
        tg.run_later(_send_dms, outgoing)
    return created


def _dm_text(notification: Notification, task) -> str:
    lines = [f"🔔 <b>{_e(notification.title)}</b>"]
    if task is not None:
        lines.append(f"<b>{_e(task.number)}</b> — {_e(task.title)}")
    if notification.body:
        lines.append(_e(notification.body))
    return "\n".join(lines)


def _send_dms(outgoing) -> None:
    for notification_id, chat_id, text, markup in outgoing:
        payload = {"chat_id": chat_id, "text": text, "parse_mode": "HTML", "disable_web_page_preview": True}
        if markup:
            payload["reply_markup"] = markup
        try:
            tg.call("sendMessage", payload)
        except tg.TelegramError as exc:
            # 403: the user never started the bot or blocked it — nothing to do.
            logger.info("DM yuborilmadi (%s): %s", chat_id, exc)
            continue
        Notification.objects.filter(pk=notification_id).update(telegram_sent=True)


# ---------------------------------------------------------------------------
# Group posts
# ---------------------------------------------------------------------------
def group_task_text(task) -> str:
    lines = [
        f"🆕 <b>Yangi topshiriq {_e(task.number)}</b>",
        "",
        f"<b>{_e(task.title)}</b>",
        _e(_short(task.description)),
        "",
        f"👤 Ijrochi: {_e(task.executor.full_name)}",
        f"📂 Yo'nalish: {_e(task.direction.name)}",
    ]
    if task.mahalla:
        lines.append(f"📍 Mahalla: {_e(task.mahalla.name)}")
    lines.append(f"⏰ Muddat: {_fmt(task.due_at)}")
    lines.append(f"📎 Talab: {_e(REQUIREMENT_HINTS.get(task.requirement, task.requirement))}")
    lines.append("")
    if task.requirement == "LIVE_PHOTO":
        lines.append(
            "📸 Bu topshiriq <b>jonli foto</b> talab qiladi. Pastdagi tugma orqali ilovani oching va "
            "kameradan rasm yuboring."
        )
    elif task.requirement != "TEXT_ONLY":
        lines.append(
            "📷 Rasm yoki hujjatni shu xabarga <b>javob (reply)</b> qilib yuboring — topshiriqqa biriktiriladi."
        )
    return "\n".join(lines)


def group_task_keyboard(task):
    label = "📸 Jonli foto yuborish" if task.requirement == "LIVE_PHOTO" else "📱 Topshiriqni ochish"
    return tg.keyboard(tg.group_task_button(task.pk, label))


def post_task_to_group(task_id) -> None:
    task = _task(task_id)
    group = task.group
    if group is None or group.status != TelegramGroup.Status.ACTIVE:
        return
    payload = {
        "chat_id": group.telegram_id,
        "text": group_task_text(task),
        "parse_mode": "HTML",
        "disable_web_page_preview": True,
    }
    markup = group_task_keyboard(task)
    if markup:
        payload["reply_markup"] = markup
    result = tg.call("sendMessage", payload)
    if result.get("message_id"):
        TaskGroupMessage.objects.get_or_create(
            chat_id=str(group.telegram_id), message_id=result["message_id"], defaults={"task": task}
        )


def _reply_in_group(task_id, text: str) -> None:
    for message in TaskGroupMessage.objects.filter(task_id=task_id):
        try:
            tg.call(
                "sendMessage",
                {
                    "chat_id": message.chat_id,
                    "text": text,
                    "parse_mode": "HTML",
                    "reply_parameters": {"message_id": message.message_id, "allow_sending_without_reply": True},
                },
            )
        except tg.TelegramError as exc:
            logger.info("Guruhga javob yuborilmadi (%s): %s", message.chat_id, exc)


# ---------------------------------------------------------------------------
# Event handlers
# ---------------------------------------------------------------------------
def on_created(task_id):
    task = _task(task_id)
    notify(
        [task.executor],
        kind=Notification.Kind.TASK_ASSIGNED,
        title="Sizga yangi topshiriq berildi",
        body=f"Muddat: {_fmt(task.due_at)}. Talab: {REQUIREMENT_HINTS.get(task.requirement, task.requirement)}.",
        task=task,
    )
    if tg.enabled() and task.group_id:
        tg.run_later(post_task_to_group, task.pk)


def on_accepted(task_id, actor_id=None):
    task = _task(task_id)
    notify(
        [task.creator],
        kind=Notification.Kind.TASK_ACCEPTED,
        title="Topshiriq qabul qilindi",
        body=f"Ijrochi: {task.executor.full_name}",
        task=task,
        exclude=actor_id,
    )


def on_submitted(task_id, actor_id=None):
    task = _task(task_id)
    notify(
        first_reviewers(task, Perm.FIRST_SIGN),
        kind=Notification.Kind.REPORT_SUBMITTED,
        title="Hisobot topshirildi — imzongiz kutilmoqda",
        body=f"Ijrochi: {task.executor.full_name}",
        task=task,
        exclude=actor_id,
    )


def on_signed(task_id, actor_id=None):
    task = _task(task_id)
    if task.status == "FINAL_REVIEW":
        notify(
            final_reviewers(task, Perm.FINAL_SIGN),
            kind=Notification.Kind.SIGN_REQUIRED,
            title="Yakuniy imzo kutilmoqda",
            task=task,
            exclude=actor_id,
        )
    elif task.status == "COMPLETED":
        notify(
            [task.executor, task.creator],
            kind=Notification.Kind.TASK_COMPLETED,
            title="Topshiriq bajarildi",
            task=task,
            exclude=actor_id,
        )
        if tg.enabled():
            tg.run_later(_reply_in_group, task.pk, f"✅ <b>{_e(task.number)}</b> bajarildi va imzolandi.")


def on_returned(task_id, actor_id=None):
    task = _task(task_id)
    notify(
        [task.executor],
        kind=Notification.Kind.TASK_RETURNED,
        title="Topshiriq tuzatish uchun qaytarildi",
        body=f"Sabab: {task.return_reason}\nYangi muddat: {_fmt(task.due_at)}",
        task=task,
        exclude=actor_id,
    )


def on_cancelled(task_id, actor_id=None):
    task = _task(task_id)
    notify(
        [task.executor],
        kind=Notification.Kind.TASK_CANCELLED,
        title="Topshiriq bekor qilindi",
        body=f"Sabab: {task.cancellation_reason}",
        task=task,
        exclude=actor_id,
    )
    if tg.enabled():
        tg.run_later(_reply_in_group, task.pk, f"🚫 <b>{_e(task.number)}</b> bekor qilindi.")


def on_deadline_changed(task_id, actor_id=None):
    task = _task(task_id)
    notify(
        [task.executor],
        kind=Notification.Kind.DEADLINE_CHANGED,
        title="Ijro muddati o'zgartirildi",
        body=f"Yangi muddat: {_fmt(task.due_at)}",
        task=task,
        exclude=actor_id,
    )


def on_extension_requested(task_id, actor_id=None, extension_id=None):
    from apps.tasks.models import ExtensionRequest, ExtensionStatus

    task = _task(task_id)
    request = ExtensionRequest.objects.get(pk=extension_id)
    recipients = (
        first_reviewers(task, Perm.REVIEW_EXTENSION)
        if request.status == ExtensionStatus.DEPUTY_REVIEW
        else final_reviewers(task, Perm.APPROVE_EXTENSION)
    )
    notify(
        recipients,
        kind=Notification.Kind.EXTENSION_REQUESTED,
        title="Muddatni uzaytirish so'rovi",
        body=f"{request.requested_by_name}: {_fmt(request.requested_due_at)} gacha. Sabab: {request.reason}",
        task=task,
        exclude=actor_id,
    )


def on_extension_decided(task_id, actor_id=None, extension_id=None):
    from apps.tasks.models import ExtensionRequest, ExtensionStatus

    task = _task(task_id)
    request = ExtensionRequest.objects.select_related("requested_by").get(pk=extension_id)
    approved = request.status == ExtensionStatus.APPROVED
    notify(
        [request.requested_by],
        kind=Notification.Kind.EXTENSION_DECIDED,
        title="Muddat uzaytirildi" if approved else "Muddat so'rovi rad etildi",
        body=(f"Yangi muddat: {_fmt(task.due_at)}. " if approved else "") + f"Izoh: {request.decision_reason}",
        task=task,
        exclude=actor_id,
    )


def on_document_added(task_id, actor_id=None, uploader_name: str = "", name: str = ""):
    task = _task(task_id)
    notify(
        [task.executor],
        kind=Notification.Kind.DOCUMENT_ADDED,
        title="Topshiriqqa yangi fayl qo'shildi",
        body=f"{uploader_name}: {name}",
        task=task,
        exclude=actor_id,
    )


HANDLERS = {
    "created": on_created,
    "accepted": on_accepted,
    "submitted": on_submitted,
    "signed": on_signed,
    "returned": on_returned,
    "cancelled": on_cancelled,
    "deadline_changed": on_deadline_changed,
    "extension_requested": on_extension_requested,
    "extension_decided": on_extension_decided,
    "document_added": on_document_added,
}
