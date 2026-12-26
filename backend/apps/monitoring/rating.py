"""Rating of mahallas by execution percent: for one common order and over all current orders."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta

from django.db import transaction
from django.db.models import Count, Q, QuerySet
from django.utils import timezone

from apps.bot import deliveries
from apps.bot.events import _e, _fmt, _short
from apps.bot.models import TelegramDelivery
from apps.core.models import PlatformSettings
from apps.organization.models import TelegramGroup
from apps.tasks.models import CLOSED_STATUSES, Task, TaskBatch, TaskStatus

from . import progress

LIMIT = 3900  # Telegram allows 4096 characters
MAX_ORDERS = 5
MAX_NAMES = 60
KEEP_FINISHED = timedelta(days=3)
KEEP_OVERDUE = timedelta(days=30)
SEND_WINDOW = timedelta(hours=3)
MEDALS = {1: "🥇", 2: "🥈", 3: "🥉"}


@dataclass
class Row:
    place: int
    unit_id: str
    name: str
    percent: int
    tasks: int
    completed_at: datetime | None = None
    number: str = ""
    task_id: str = ""


@dataclass
class Rating:
    rows: list[Row]
    first: Row | None  # the first unit that reached 100%
    not_started: int
    average: int


def countable(tasks: QuerySet[Task]) -> QuerySet[Task]:
    return (
        tasks.exclude(status=TaskStatus.CANCELLED)
        .filter(Q(mahalla__isnull=False) | Q(organization__isnull=False))
        .select_related("mahalla", "organization")
        .annotate(documents_count=Count("documents", distinct=True))
    )


def current(tasks: QuerySet[Task]) -> QuerySet[Task]:
    """Tasks of orders that still matter: not long overdue, not finished long ago."""
    now = timezone.now()
    return tasks.filter(due_at__gte=now - KEEP_OVERDUE).filter(
        ~Q(status__in=CLOSED_STATUSES) | Q(due_at__gte=now - KEEP_FINISHED) | Q(completed_at__gte=now - KEEP_FINISHED)
    )


def rank(tasks: QuerySet[Task]) -> Rating:
    """Average percent per mahalla (or organization). Equal percents: the one who finished earlier is higher."""
    units: dict = {}
    for task in countable(tasks):
        unit = task.mahalla or task.organization
        units.setdefault(unit.pk, (unit.name, []))[1].append((task, progress.percent(task)))
    rows = []
    for pk, (name, items) in units.items():
        percent = int(sum(value for _, value in items) / len(items))
        finished = [task.completed_at for task, _ in items if task.completed_at]
        only = items[0][0] if len(items) == 1 else None
        rows.append(
            Row(
                place=0,
                unit_id=str(pk),
                name=name,
                percent=percent,
                tasks=len(items),
                completed_at=max(finished) if percent == 100 and finished else None,
                number=only.number if only else "",
                task_id=str(only.pk) if only else "",
            )
        )
    last = timezone.now() + timedelta(days=36500)
    rows.sort(key=lambda row: (-row.percent, row.completed_at or last, row.name))
    for place, row in enumerate(rows, start=1):
        row.place = place
    return Rating(
        rows=rows,
        first=next((row for row in rows if row.completed_at), None),
        not_started=sum(1 for row in rows if row.percent == 0),
        average=round(sum(row.percent for row in rows) / len(rows)) if rows else 0,
    )


# ---------------------------------------------------------------------------
# Telegram
# ---------------------------------------------------------------------------
def group_tasks(group: TelegramGroup) -> QuerySet[Task]:
    return current(Task.objects.filter(group=group, is_confidential=False))


def _section(title: str, rating: Rating) -> list[str]:
    lines = [f"<b>{_e(title)}</b>"]
    for row in rating.rows:
        if row.percent:
            mark = MEDALS.get(row.place, f"{row.place}.")
            lines.append(f"{mark} {_e(row.name)}: <b>{row.percent}%</b>")
    if rating.first:
        lines.append(f"🏁 Birinchi bo'lib 100%: {_e(rating.first.name)}, {_fmt(rating.first.completed_at)}")
    lines.append(f"O'rtacha: {rating.average}%. Boshlamagan: {rating.not_started} ta")
    if rating.not_started:
        # One line for all of them: 45 mahallas would otherwise fill several screens.
        names = [_e(row.name) for row in rating.rows if not row.percent]
        lines.append("▫️ " + ", ".join(names[:MAX_NAMES]) + (" va boshqalar" if len(names) > MAX_NAMES else ""))
    return lines


def group_messages(group: TelegramGroup) -> list[str]:
    """Messages of the group's rating, each short enough for Telegram; empty without comparable mahallas."""
    tasks = group_tasks(group)
    batches = list(
        TaskBatch.objects.filter(pk__in=tasks.exclude(batch=None).values("batch")).order_by("due_at")[:MAX_ORDERS]
    )
    sections = []
    for batch in batches:
        # Everyone who got the order, also those whose part is finished long ago.
        rating = rank(Task.objects.filter(batch=batch, group=group, is_confidential=False))
        if len(rating.rows) > 1:
            title = f"{batch.number} {_short(batch.title, 120)} (muddat {_fmt(batch.due_at)})"
            sections.append(_section(title, rating))
    overall = rank(tasks)
    if len(overall.rows) > 1 and (len(sections) != 1 or tasks.filter(batch=None).exists()):
        sections.append(_section("Umumiy: hamma joriy topshiriqlar", overall))
    if not sections:
        return []
    messages = [f"📊 <b>Ijro reytingi</b>, {_fmt(timezone.now())}"]
    for section in sections:
        messages[-1] += "\n"
        for line in section:
            if len(messages[-1]) + len(line) + 1 > LIMIT:
                messages.append("")
            messages[-1] += ("\n" if messages[-1] else "") + line
    return messages


def send_scheduled() -> int:
    """Once a day after ``rating_time``; called by the worker every few minutes."""
    config = PlatformSettings.load()
    if not config.group_rating:
        return 0
    now = timezone.localtime()
    planned = now.replace(hour=config.rating_time.hour, minute=config.rating_time.minute, second=0, microsecond=0)
    if not planned <= now < planned + SEND_WINDOW:
        return 0  # a server that was off all evening does not send at night
    sent = 0
    for group in TelegramGroup.objects.filter(status=TelegramGroup.Status.ACTIVE, monitoring=True):
        key = f"rating:{group.pk}:{now:%Y-%m-%d}"
        if TelegramDelivery.objects.filter(key=f"{key}:1").exists():
            continue
        with transaction.atomic():
            for number, text in enumerate(group_messages(group), start=1):
                payload = {"text": text, "parse_mode": "HTML", "disable_web_page_preview": True}
                deliveries.queue(f"{key}:{number}", group.telegram_id, payload)
                sent += 1
    return sent
