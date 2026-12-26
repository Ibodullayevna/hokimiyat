"""Who sent it and which tasks it can belong to."""

from __future__ import annotations

from django.db.models import Q, QuerySet

from apps.accounts.models import User
from apps.organization.models import Mahalla, TelegramGroup
from apps.tasks.models import (
    CLOSED_STATUSES,
    EXECUTION_STATUSES,
    DocumentRequirement,
    ReviewMode,
    Task,
    TaskBatch,
    TaskStatus,
)


def sender_of(telegram_id) -> User | None:
    """The employee behind ``from_user.id`` (linked at the first login or by phone in the bot)."""
    return User.objects.filter(telegram_id=str(telegram_id), is_active=True).first() if telegram_id else None


def mahalla_of(user: User) -> Mahalla | None:
    """The mahalla a user speaks for: the one they manage, otherwise the one they work in."""
    return user.managed_mahallas.filter(active=True).first() or user.mahalla


def own_tasks(user: User, tasks: QuerySet[Task]) -> QuerySet[Task]:
    query = Q(executor=user)
    if mahalla := mahalla_of(user):
        query |= Q(mahalla=mahalla)
    return tasks.filter(query)


def active_tasks(user: User, group: TelegramGroup) -> QuerySet[Task]:
    """All of the sender's unfinished tasks in this group."""
    return own_tasks(user, Task.objects.filter(group=group).exclude(status__in=CLOSED_STATUSES)).order_by("due_at")


def open_tasks(user: User, group: TelegramGroup) -> list[Task]:
    """Those that can take a file right now."""
    return list(
        active_tasks(user, group)
        .filter(Q(status__in=EXECUTION_STATUSES) | Q(status=TaskStatus.NEW, review_mode=ReviewMode.AI))
        .exclude(requirement__in=[DocumentRequirement.LIVE_PHOTO, DocumentRequirement.TEXT_ONLY])
        .select_related("mahalla", "group")
    )


def task_in_batch(batch: TaskBatch, user: User, chat_id: str) -> Task | None:
    """The sender's own task of an order that was posted to a shared group once."""
    return own_tasks(user, Task.objects.filter(batch=batch, group__telegram_id=chat_id)).select_related("group").first()


def belongs_to_other(task: Task, user: User) -> bool:
    """A mahalla head answered another mahalla's task in a shared group."""
    mahalla = mahalla_of(user)
    return bool(
        mahalla
        and task.mahalla_id
        and task.mahalla_id != mahalla.pk
        and task.executor_id != user.pk
        and task.group
        and task.group.mahalla_id is None
    )
