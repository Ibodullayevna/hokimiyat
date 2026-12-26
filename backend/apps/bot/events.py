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

from . import deliveries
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

    return Task.objects.select_related(
        "executor",
        "creator",
        "direction__deputy",
        "direction__archive_group",
        "mahalla",
        "organization",
        "group",
        "batch",
    ).get(pk=task_id)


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
    if task.organization:
        lines.append(f"🏢 Tashkilot: {_e(task.organization.name)}")
    lines.append(f"⏰ Muddat: {_fmt(task.due_at)}")
    lines.append(f"📎 Talab: {_e(REQUIREMENT_HINTS.get(task.requirement, task.requirement))}")
    if task.review_mode == "AI":
        criteria = list(task.criteria.all())
        if criteria:
            lines += ["", "<b>Hisobotda bo'lishi kerak:</b>"]
            lines += [f"{item.position}. {_e(_short(item.text, 200))}" for item in criteria[:10]]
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
    if task.review_mode == "AI" and task.requirement != "LIVE_PHOTO":
        if task.requirement == "TEXT_ONLY":
            lines.append("✍️ Hisobot matnini shu xabarga <b>javob (reply)</b> qilib yozing.")
        lines.append("Hammasi tayyor bo'lgach, «📤 Hisobotni yuborish» tugmasini bosing.")
    return "\n".join(lines)


def shares_group(task) -> bool:
    """One monitored group of many mahallas: a common order is posted there once, not once per mahalla."""
    group = task.group
    return bool(task.batch_id and group and group.monitoring and not group.mahalla_id and not group.organization_id)


def group_batch_text(batch, task, count: int) -> str:
    lines = [
        f"🆕 <b>Yangi umumiy topshiriq {_e(batch.number)}</b>",
        "",
        f"<b>{_e(batch.title)}</b>",
        _e(_short(batch.description, 2000)),
        "",
        f"📍 Kimlarga: {count} ta mahalla va tashkilot",
        f"⏰ Muddat: {_fmt(batch.due_at)}",
        f"📎 Talab: {_e(REQUIREMENT_HINTS.get(task.requirement, task.requirement))}",
    ]
    if task.target_qty:
        from apps.monitoring.progress import show

        lines.append(f"📐 Hajm: har biriga {show(task.target_qty)} {_e(task.unit)}".rstrip())
    if task.requires_protocol:
        lines.append("📄 Bayonnoma kerak: usiz topshiriq 100% yopilmaydi")
    lines.append("")
    if task.requirement == "LIVE_PHOTO":
        lines.append("📸 <b>Jonli foto</b> talab qilinadi: o'z topshirig'ingizni ilovada ochib, kameradan yuboring.")
    elif task.requirement == "TEXT_ONLY":
        lines.append("✍️ Hisobot matnini shu xabarga <b>javob (reply)</b> qilib yozing.")
    else:
        lines.append(
            "📷 Rasm va hujjatlarni shu guruhga tashlang. Mahallangiz va topshiriq o'zi aniqlanadi, "
            "noaniq bo'lsa bot tugma bilan so'raydi."
        )
    return "\n".join(lines)


def _post_batch(task) -> None:
    group, batch = task.group, task.batch
    payload = {
        "text": group_batch_text(batch, task, batch.tasks.filter(group=group).count()),
        "parse_mode": "HTML",
        "disable_web_page_preview": True,
    }
    deliveries.queue(f"batch:{batch.pk}:{group.pk}", group.telegram_id, payload, batch=batch)


def group_task_keyboard(task):
    label = "📸 Jonli foto yuborish" if task.requirement == "LIVE_PHOTO" else "📱 Topshiriqni ochish"
    send = tg.submit_button(task.pk) if task.review_mode == "AI" and task.requirement != "LIVE_PHOTO" else None
    return tg.keyboard(send, tg.group_task_button(task.pk, label))


def post_task_to_group(task) -> None:
    group = task.group
    if group is None or group.status != TelegramGroup.Status.ACTIVE:
        return
    if shares_group(task):
        _post_batch(task)
        return
    payload = {"text": group_task_text(task), "parse_mode": "HTML", "disable_web_page_preview": True}
    markup = group_task_keyboard(task)
    if markup:
        payload["reply_markup"] = markup
    deliveries.queue(f"task:{task.pk}", group.telegram_id, payload, task=task)


def _reply_in_group(task, key: str, text: str, *, submission=None) -> None:
    """Answer under the report's own Telegram message, or under the task post."""
    group = task.group
    if group is None or group.status != TelegramGroup.Status.ACTIVE:
        return
    message_id = None
    if submission is not None:
        source = (
            task.telegram_messages.filter(chat_id=group.telegram_id, sent_at__lte=submission.created_at)
            .order_by("-sent_at")
            .first()
        )
        message_id = source.message_id if source else None
    if message_id is None:
        posts = TaskGroupMessage.objects.filter(chat_id=group.telegram_id).order_by("created_at")
        post = posts.filter(task=task).first() or (posts.filter(batch=task.batch_id).first() if task.batch_id else None)
        message_id = post.message_id if post else None
    payload = {"text": text, "parse_mode": "HTML"}
    if message_id:
        payload["reply_parameters"] = {"message_id": message_id, "allow_sending_without_reply": True}
    deliveries.queue(key, group.telegram_id, payload, task=task)


def _place(task) -> list[str]:
    lines = []
    if task.mahalla:
        lines.append(f"Mahalla: {_e(task.mahalla.name)}")
    if task.organization:
        lines.append(f"Tashkilot: {_e(task.organization.name)}")
    return lines


def approved_text(task, comment: str, by_ai: bool) -> str:
    return "\n".join(
        [
            "✅ <b>TOPSHIRIQ TASDIQLANDI</b>",
            "",
            f"Topshiriq ID: <b>{_e(task.number)}</b>",
            *_place(task),
            f"Topshiriq: {_e(_short(task.title, 200))}",
            f"{'AI xulosasi' if by_ai else 'Tekshiruvchi xulosasi'}: {_e(_short(comment) or 'mos')}",
            "Holat: Bajarildi",
        ]
    )


def rejected_text(task, comment: str) -> str:
    return "\n".join(
        [
            "❌ <b>HISOBOT RAD ETILDI</b>",
            "",
            f"Topshiriq ID: <b>{_e(task.number)}</b>",
            f"Sabab: {_e(_short(comment))}",
            "",
            "Iltimos, topshiriq talabiga mos hisobotni qayta yuboring.",
            "Holat: Bajarilmagan",
        ]
    )


def manual_text(task, comment: str) -> str:
    return "\n".join(
        [
            "⚠️ <b>QO'LDA TEKSHIRISHGA YUBORILDI</b>",
            "",
            f"Topshiriq ID: <b>{_e(task.number)}</b>",
            f"Sabab: {_e(_short(comment))}",
            "Holat: Tekshiruv jarayonida",
        ]
    )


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
    post_task_to_group(task)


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
        text = f"✅ <b>{_e(task.number)}</b> bajarildi va imzolandi."
        _reply_in_group(task, f"signed:{task.pk}:{task.approval_round}", text)
        forward_to_archive(task, f"{task.pk}:{task.approval_round}")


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
    _reply_in_group(task, f"cancelled:{task.pk}", f"🚫 <b>{_e(task.number)}</b> bekor qilindi.")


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


# ---------------------------------------------------------------------------
# Report review
# ---------------------------------------------------------------------------
def _submission(submission_id):
    from apps.tasks.models import Submission

    return Submission.objects.prefetch_related("decisions", "documents").get(pk=submission_id)


def _reporters(task, submission) -> list[User]:
    return [task.executor, submission.submitted_by]


def _evidence_reviewers(task) -> list[User]:
    """Reviewers of the task's own direction; only when there are none, those who see everything."""
    people = [user for user in _reviewers(task, Perm.REVIEW_EVIDENCE) if user.pk != task.executor_id]
    return [user for user in people if user.direction_id == task.direction_id] or people


def on_report_approved(task_id, submission_id=None):
    task, submission = _task(task_id), _submission(submission_id)
    by_ai = submission.decisions.filter(decision="APPROVED").last().source == "AI"
    comment = submission.reason or task.archive.summary
    notify(
        [*_reporters(task, submission), task.creator],
        kind=Notification.Kind.TASK_COMPLETED,
        title="Hisobot tasdiqlandi, topshiriq bajarildi",
        body=comment,
        task=task,
    )
    text = approved_text(task, comment, by_ai)
    _reply_in_group(task, f"result:{submission.pk}:APPROVED", text, submission=submission)
    forward_to_archive(task, str(submission.pk), submission.documents.all())


def on_report_rejected(task_id, submission_id=None):
    task, submission = _task(task_id), _submission(submission_id)
    notify(
        _reporters(task, submission),
        kind=Notification.Kind.REPORT_REJECTED,
        title="Hisobot rad etildi",
        body=f"Sabab: {submission.reason}",
        task=task,
    )
    _reply_in_group(
        task, f"result:{submission.pk}:REJECTED", rejected_text(task, submission.reason), submission=submission
    )


def on_review_required(task_id, submission_id=None):
    task, submission = _task(task_id), _submission(submission_id)
    notify(
        _evidence_reviewers(task),
        kind=Notification.Kind.REVIEW_REQUIRED,
        title="Hisobotni qo'lda tekshirish kerak",
        body=submission.reason,
        task=task,
    )
    _reply_in_group(
        task, f"result:{submission.pk}:MANUAL_REVIEW", manual_text(task, submission.reason), submission=submission
    )


def on_review_waiting(task_id, submission_id=None, reason: str = ""):
    task = _task(task_id)
    notify(
        _evidence_reviewers(task),
        kind=Notification.Kind.REVIEW_REQUIRED,
        title="Hisobot AI navbatida turibdi",
        body=f"{reason} Kutmasdan o'zingiz tekshirishingiz ham mumkin.",
        task=task,
    )


def on_submit_problem(task_id, reason: str = ""):
    task = _task(task_id)
    notify([task.executor], kind=Notification.Kind.REPORT_REJECTED, title="Hisobot yuborilmadi", body=reason, task=task)
    last = task.telegram_messages.order_by("-sent_at").first()
    if last:
        text = f"⚠️ <b>{_e(task.number)}</b>: hisobot hali yuborilmadi. {_e(reason)}"
        _reply_in_group(task, f"problem:{task.pk}:{last.message_id}", text)


def forward_to_archive(task, key: str, documents=None) -> None:
    """Copy an approved report to the cabinet's archive group. The main archive stays on the platform."""
    group = task.direction.archive_group
    if group is None or group.status != TelegramGroup.Status.ACTIVE or task.is_confidential:
        return
    record = task.archive
    text = "\n".join(
        [
            f"🗄 <b>{_e(task.number)}</b> — {_e(_short(task.title, 200))}",
            *_place(task),
            f"Mas'ul: {_e(task.executor.full_name)}",
            f"Tasdiqladi: {_e(record.approved_by_name)}, {_fmt(record.approved_at)}",
            *([f"Xulosa: {_e(_short(record.summary))}"] if record.summary else []),
        ]
    )
    deliveries.queue(f"archive:{key}", group.telegram_id, {"text": text, "parse_mode": "HTML"}, task=task)
    for document in task.current_documents() if documents is None else documents:
        deliveries.queue(
            f"archive:{key}:{document.pk}",
            group.telegram_id,
            {"caption": f"{task.number}: {document.name}"[:1000]},
            task=task,
            document=document,
        )


HANDLERS = {
    "report_approved": on_report_approved,
    "report_rejected": on_report_rejected,
    "review_required": on_review_required,
    "review_waiting": on_review_waiting,
    "submit_problem": on_submit_problem,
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
