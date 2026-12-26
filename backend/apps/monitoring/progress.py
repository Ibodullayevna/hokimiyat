"""Execution percent of one task, i.e. of one (order, mahalla) pair.

100 means accepted by a reviewer and, when the order asks for one, backed by a bayonnoma.
Quantities count in this order: confirmed by an employee, written in the protocol, estimated by the
AI. An estimate is only preliminary, so it can never bring a task above ESTIMATE_LIMIT.
"""

from __future__ import annotations

from decimal import Decimal

from apps.tasks.models import REVIEW_STATUSES, Task, TaskStatus

STARTED = 10
WITH_EVIDENCE = 50
IN_REVIEW = 90
ESTIMATE_LIMIT = 90
WITHOUT_PROTOCOL_LIMIT = 90
REJECTED_LIMIT = 50
OPEN_LIMIT = 99

WAITING = REVIEW_STATUSES | {TaskStatus.DEPUTY_REVIEW, TaskStatus.FINAL_REVIEW, TaskStatus.APPROVED}
REFUSED = {TaskStatus.REJECTED, TaskStatus.RETURNED}

SOURCE_LABELS = {
    "confirmed": "xodim tasdiqlagan",
    "protocol": "bayonnoma bo'yicha",
    "estimated": "AI dastlabki bahosi",
}


def quantity(task: Task) -> tuple[Decimal | None, str]:
    """The best known quantity and where it comes from."""
    for source in ("confirmed", "protocol", "estimated"):
        value = getattr(task, f"{source}_qty")
        if value is not None:
            return value, source
    return None, ""


def reliable_quantity(task: Task) -> Decimal | None:
    return task.confirmed_qty if task.confirmed_qty is not None else task.protocol_qty


def _has_evidence(task: Task) -> bool:
    count = getattr(task, "documents_count", None)
    if count is not None:
        return count > 0
    if "documents" in getattr(task, "_prefetched_objects_cache", {}):
        return bool(task.documents.all())
    return task.documents.exists()


def percent(task: Task) -> int:
    missing_protocol = task.requires_protocol and not task.has_protocol
    if task.status == TaskStatus.CANCELLED:
        return 0
    if task.status == TaskStatus.COMPLETED:
        return WITHOUT_PROTOCOL_LIMIT if missing_protocol else 100

    amount, source = quantity(task)
    if task.target_qty and amount is not None:
        value = int(min(amount / task.target_qty, Decimal(1)) * 100)
        if source == "estimated":
            value = min(value, ESTIMATE_LIMIT)
        if task.status != TaskStatus.NEW:
            value = max(value, STARTED)
    elif task.status == TaskStatus.NEW:
        value = 0
    elif task.status in WAITING:
        value = IN_REVIEW
    else:
        value = WITH_EVIDENCE if _has_evidence(task) else STARTED

    if task.status in REFUSED:
        value = min(value, REJECTED_LIMIT)
    if missing_protocol:
        value = min(value, WITHOUT_PROTOCOL_LIMIT)
    return min(value, OPEN_LIMIT)


def protocol_problem(task: Task) -> str:
    """Why the task may not be closed for lack of a protocol; empty when it may."""
    if not task.requires_protocol or task.has_protocol:
        return ""
    from .models import Protocol

    if Protocol.objects.filter(hint_task=task, status__in=[Protocol.Status.QUEUED, Protocol.Status.RUNNING]).exists():
        return "Bayonnoma hozir o'qilmoqda, bir necha daqiqadan keyin qayta urinib ko'ring."
    return "Bu topshiriq bayonnomasiz yopilmaydi. Bayonnomani (PDF, Word yoki rasm) yuboring."


def automatic_approval_problem(task: Task) -> str:
    """Why the AI alone may not approve; a person still may (except for a missing protocol)."""
    if problem := protocol_problem(task):
        return problem
    if task.target_qty:
        amount = reliable_quantity(task)
        if amount is None:
            return "Bajarilgan hajm hali tasdiqlanmagan: AI bahosi dastlabki, hajmni tekshiruvchi tasdiqlaydi."
        if amount < task.target_qty:
            return f"Hajm yetarli emas: {show(amount)} / {show(task.target_qty)} {task.unit}.".replace(" .", ".")
    return ""


def show(value: Decimal | None) -> str:
    """12.50 → 12.5, 40.00 → 40"""
    return "" if value is None else f"{value:.2f}".rstrip("0").rstrip(".")


def quantity_text(task: Task) -> str:
    """«12 / 40 dona (AI dastlabki bahosi)»; empty when nothing is known."""
    amount, source = quantity(task)
    if amount is None:
        return ""
    target = f" / {show(task.target_qty)}" if task.target_qty else ""
    unit = f" {task.unit}" if task.unit else ""
    return f"{show(amount)}{target}{unit} ({SOURCE_LABELS[source]})"
