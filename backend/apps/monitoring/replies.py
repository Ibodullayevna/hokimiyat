"""Messages the monitoring writes to a group. Every one has a unique key, so a retry never repeats it."""

from __future__ import annotations

from apps.bot import deliveries
from apps.bot import telegram_api as tg
from apps.bot.events import _e, _short
from apps.organization.models import TelegramGroup
from apps.tasks.models import EXECUTION_STATUSES, ReviewMode, Task

from . import progress

MAX_CHOICES = 8


def say(group: TelegramGroup, key: str, text: str, *, reply_to=None, buttons=None, task=None) -> None:
    if group.status != TelegramGroup.Status.ACTIVE:
        return
    payload: dict = {"text": text, "parse_mode": "HTML", "disable_web_page_preview": True}
    if reply_to:
        payload["reply_parameters"] = {"message_id": reply_to, "allow_sending_without_reply": True}
    if buttons:
        payload["reply_markup"] = {"inline_keyboard": [[button] for button in buttons]}
    deliveries.queue(key, group.telegram_id, payload, task=task)


def choice_buttons(kind: str, pk, tasks: list[Task]) -> list[dict]:
    """``kind`` is i (intake) or p (protocol). Telegram allows 64 bytes, so the task goes by its number."""
    rows = [
        {"text": f"{task.number} · {task.title[:45]}", "callback_data": f"mon:{kind}:{pk}:{task.sequence}"}
        for task in tasks[:MAX_CHOICES]
    ]
    return [*rows, {"text": "✖️ Hech biri", "callback_data": f"mon:{kind}:{pk}:0"}]


def state_lines(task: Task) -> list[str]:
    lines = [f"📊 Ijro: <b>{progress.percent(task)}%</b>"]
    if amount := progress.quantity_text(task):
        lines.append(f"📐 Hajm: {_e(amount)}")
    if task.requires_protocol:
        lines.append("📄 Bayonnoma: " + ("bor ✅" if task.has_protocol else "hali yo'q, uni ham yuboring"))
    return lines


def submit_buttons(task: Task) -> list[dict] | None:
    ready = task.review_mode == ReviewMode.AI and task.status in EXECUTION_STATUSES
    return [tg.submit_button(task.pk)] if ready and not progress.protocol_problem(task) else None


def title(task: Task) -> str:
    place = f"{_e(task.mahalla.name)}: " if task.mahalla else ""
    return f"{place}<b>{_e(task.number)}</b> {_e(_short(task.title, 80))}"
