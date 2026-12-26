"""Task workflow — the server-side port of src/features/tasks/task.store.ts.

Every state transition goes through this module so that the rules (who may act,
in which status, what gets recorded) live in one place.
"""

from __future__ import annotations

import hashlib
import mimetypes
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path

from django.db import IntegrityError, transaction
from django.db.models import Max, Q, QuerySet
from django.utils import timezone

from apps.accounts.models import Delegation, User
from apps.audit.models import AuditCategory
from apps.audit.services import log_action
from apps.bot.events import emit
from apps.core.exceptions import WorkflowError, WorkflowForbidden
from apps.core.models import PlatformSettings
from apps.core.permissions import Perm, Role, has_permission
from apps.core.utils import next_working_day
from apps.organization.models import Direction, Mahalla, Organization, TelegramGroup

from .models import (
    CLOSED_STATUSES,
    EXECUTION_STATUSES,
    OPEN_SUBMISSIONS,
    REVIEW_STATUSES,
    DocumentChannel,
    DocumentRequirement,
    ExtensionRequest,
    ExtensionStatus,
    InboxDocument,
    ReviewDecision,
    ReviewMode,
    ScanStatus,
    Signature,
    Submission,
    Task,
    TaskBatch,
    TaskComment,
    TaskCriterion,
    TaskDelay,
    TaskDocument,
    TaskStatus,
    TimelineEvent,
)

ALLOWED_EXTENSIONS = {"pdf", "docx", "xlsx", "jpg", "jpeg", "png", "heic", "mp4", "mov"}
MAX_BATCH_TARGETS = 200


# ---------------------------------------------------------------------------
# Actors, delegation and visibility
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class Actor:
    """The user performing an action and the principal whose authority is used."""

    user: User
    principal: User

    @property
    def on_behalf_of(self) -> User | None:
        return None if self.principal.pk == self.user.pk else self.principal

    @property
    def role(self) -> str:
        return self.principal.role

    @property
    def display_name(self) -> str:
        if self.on_behalf_of:
            return f"{self.user.full_name} ({self.principal.full_name} nomidan)"
        return self.user.full_name


def principals_for(user: User) -> list[User]:
    """The user plus every owner who delegated their authority to the user."""
    owners = [
        delegation.owner
        for delegation in Delegation.active().filter(substitute=user, owner__is_active=True).select_related("owner")
    ]
    return [user, *owners]


def principal_visibility(principal: User) -> Q | None:
    """Q filter of tasks visible to ``principal``; ``None`` means all tasks."""
    if has_permission(principal, Perm.VIEW_ALL_TASKS):
        return None
    query = Q(executor_id=principal.pk) | Q(creator_id=principal.pk)
    if principal.direction_id and has_permission(principal, Perm.VIEW_DIRECTION_TASKS):
        query |= Q(direction_id=principal.direction_id)
    if (principal.mahalla_id or principal.organization_id) and has_permission(principal, Perm.VIEW_UNIT_TASKS):
        if principal.mahalla_id:
            query |= Q(mahalla_id=principal.mahalla_id)
        if principal.organization_id:
            query |= Q(organization_id=principal.organization_id)
    return query


def _group_member_clause(user: User) -> Q | None:
    """Tasks posted to active Telegram groups the user is a member of."""
    if not user.telegram_id:
        return None
    from apps.bot.models import TelegramGroupMember
    from apps.organization.models import TelegramGroup

    group_ids = TelegramGroupMember.objects.filter(
        telegram_id=user.telegram_id, is_active=True, group__status=TelegramGroup.Status.ACTIVE
    ).values("group_id")
    return Q(group_id__in=group_ids)


def visible_tasks(user: User, *, include_groups: bool = False) -> QuerySet[Task]:
    """Tasks the user may read. ``include_groups`` adds tasks of the user's Telegram groups."""
    query = Q(pk__in=[])
    for principal in principals_for(user):
        clause = principal_visibility(principal)
        if clause is None:
            return Task.objects.all()
        query |= clause
    if include_groups:
        group_clause = _group_member_clause(user)
        if group_clause is not None:
            query |= group_clause
    return Task.objects.filter(query)


def supervised_tasks(user: User) -> QuerySet[Task]:
    """Visible tasks of whole cabinets, plus the user's own orders: without tasks seen only as an executor."""
    query = Q(creator=user)
    for principal in principals_for(user):
        if has_permission(principal, Perm.VIEW_ALL_TASKS):
            return Task.objects.all()
        if principal.direction_id and has_permission(principal, Perm.VIEW_DIRECTION_TASKS):
            query |= Q(direction_id=principal.direction_id)
    return Task.objects.filter(query)


def is_group_member(user: User, task: Task) -> bool:
    clause = _group_member_clause(user)
    return bool(task.group_id) and clause is not None and Task.objects.filter(clause, pk=task.pk).exists()


def can_view(task: Task, principal: User) -> bool:
    if has_permission(principal, Perm.VIEW_ALL_TASKS) or principal.pk in {task.executor_id, task.creator_id}:
        return True
    if principal.direction_id is not None and task.direction_id == principal.direction_id:
        if has_permission(principal, Perm.VIEW_DIRECTION_TASKS):
            return True
    own_unit = (principal.mahalla_id is not None and task.mahalla_id == principal.mahalla_id) or (
        principal.organization_id is not None and task.organization_id == principal.organization_id
    )
    return own_unit and has_permission(principal, Perm.VIEW_UNIT_TASKS)


def _is_executor(principal: User, task: Task, permission: str) -> bool:
    return task.executor_id == principal.pk and has_permission(principal, permission)


def _may_review(principal: User, task: Task) -> bool:
    """May ``principal`` sign the task at its current stage?"""
    if task.status == TaskStatus.DEPUTY_REVIEW:
        return has_permission(principal, Perm.FIRST_SIGN)
    return task.status == TaskStatus.FINAL_REVIEW and has_permission(principal, Perm.FINAL_SIGN)


def resolve_actor(user: User, task: Task | None, allowed: Callable[[User], bool], message: str) -> Actor:
    for principal in principals_for(user):
        if allowed(principal) and (task is None or can_view(task, principal)):
            return Actor(user=user, principal=principal)
    raise WorkflowForbidden(message)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def _now() -> datetime:
    return timezone.now()


def _lock(task: Task) -> Task:
    return Task.objects.select_for_update().get(pk=task.pk)


def record_event(
    task: Task,
    actor: Actor | None,
    action: str,
    *,
    from_status: str = "",
    to_status: str = "",
    reason: str = "",
    category: str = AuditCategory.TASK,
    channel: str = "WEB",
) -> TimelineEvent:
    event = TimelineEvent.objects.create(
        task=task,
        actor=actor.user if actor else None,
        actor_name=actor.display_name if actor else "Tizim",
        action=action,
        from_status=from_status,
        to_status=to_status,
        reason=reason or "",
    )
    log_action(
        actor.user if actor else None,
        action,
        category,
        description=reason or "",
        reference=task.number,
        channel=channel,
        task=task,
        from_status=from_status,
        to_status=to_status,
    )
    return event


def current_delay(task: Task) -> TaskDelay | None:
    """Unsaved delay for the current stage if its deadline has passed."""
    if task.status in CLOSED_STATUSES:
        return None
    minutes = int((_now() - task.stage_due_at).total_seconds() // 60)
    if minutes <= 0:
        return None

    if task.status == TaskStatus.DEPUTY_REVIEW:
        deputy = task.direction.deputy
        return TaskDelay(
            task=task,
            stage=TaskDelay.Stage.DEPUTY,
            responsible=deputy,
            responsible_name=deputy.full_name if deputy else f"{task.direction.name} rahbari",
            minutes=minutes,
        )
    if task.status == TaskStatus.FINAL_REVIEW:
        return TaskDelay(task=task, stage=TaskDelay.Stage.FINAL, responsible_name="Yakuniy imzochi", minutes=minutes)
    if task.status in REVIEW_STATUSES:
        return TaskDelay(task=task, stage=TaskDelay.Stage.REVIEW, responsible_name="Tekshiruvchi", minutes=minutes)
    return TaskDelay(
        task=task,
        stage=TaskDelay.Stage.ACCEPTANCE if task.status == TaskStatus.NEW else TaskDelay.Stage.EXECUTION,
        responsible=task.executor,
        responsible_name=task.executor.full_name,
        minutes=minutes,
    )


def _save_with_delay(task: Task, before_status: str, before_stage_due: datetime, delay: TaskDelay | None):
    task.save()
    if delay and (task.status != before_status or task.stage_due_at != before_stage_due):
        delay.save()


@transaction.atomic
def _transition(task: Task, mutate: Callable[[Task], None]) -> Task:
    """Lock the task, apply ``mutate`` and persist any stage delay."""
    task = _lock(task)
    before_status, before_stage_due = task.status, task.stage_due_at
    delay = current_delay(task)
    mutate(task)
    _save_with_delay(task, before_status, before_stage_due, delay)
    return task


def has_valid_report(task: Task, report_text: str | None = None) -> bool:
    text = task.report_text if report_text is None else report_text
    if task.requirement == DocumentRequirement.TEXT_ONLY:
        return bool((text or "").strip())

    documents = [d for d in task.current_documents() if d.scan_status == ScanStatus.SAFE]
    if task.requirement == DocumentRequirement.EXCEL:
        return any(d.name.lower().endswith(".xlsx") for d in documents)
    if task.requirement == DocumentRequirement.SIGNED_PDF:
        return any(d.name.lower().endswith(".pdf") for d in documents)
    if task.requirement in {DocumentRequirement.PHOTO, DocumentRequirement.LIVE_PHOTO}:
        return any(d.mime_type.startswith("image/") for d in documents)
    return bool(documents)


def _sha256(file) -> str:
    digest = hashlib.sha256()
    file.seek(0)
    for chunk in iter(lambda: file.read(1024 * 1024), b""):
        digest.update(chunk)
    file.seek(0)
    return digest.hexdigest()


def _validate_upload(file) -> tuple[str, str]:
    name = Path(file.name).name
    extension = name.rsplit(".", 1)[-1].lower() if "." in name else ""
    if extension not in ALLOWED_EXTENSIONS:
        raise WorkflowError("Ushbu fayl formati ruxsat etilmagan.")
    limit = PlatformSettings.load().file_limit_mb
    if file.size > limit * 1024 * 1024:
        raise WorkflowError(f"Fayl hajmi {limit} MB dan oshmasligi kerak.")
    mime = getattr(file, "content_type", None) or mimetypes.guess_type(name)[0] or "application/octet-stream"
    return name, mime


# ---------------------------------------------------------------------------
# Task lifecycle
# ---------------------------------------------------------------------------
def creatable_directions(user: User) -> QuerySet[Direction]:
    """Directions in which ``user`` may create tasks, including through delegated authority."""
    query = Q(pk__in=[])
    for principal in principals_for(user):
        if not has_permission(principal, Perm.CREATE_TASK):
            continue
        if has_permission(principal, Perm.VIEW_ALL_TASKS):
            return Direction.objects.all()
        query |= Q(pk=principal.direction_id)
    return Direction.objects.filter(query)


def default_review_mode() -> str:
    from apps.ai.models import AISettings

    return ReviewMode.AI if AISettings.load().enabled else ReviewMode.SIGNATURE


def _creator(user: User, direction: Direction) -> Actor:
    resolve_actor(user, None, lambda p: has_permission(p, Perm.CREATE_TASK), "Topshiriq yaratishga ruxsat yo'q.")
    actor = resolve_actor(
        user,
        None,
        lambda p: (
            has_permission(p, Perm.CREATE_TASK)
            and (has_permission(p, Perm.VIEW_ALL_TASKS) or p.direction_id == direction.pk)
        ),
        "Faqat o'z yo'nalishingizga topshiriq bering.",
    )
    return actor


def serves_direction(executor: User, direction: Direction) -> bool:
    """May ``executor`` receive tasks of this cabinet: own staff, or head of an attached mahalla/organization."""
    return (
        executor.direction_id == direction.pk
        or Mahalla.objects.filter(manager=executor, directions=direction).exists()
        or Organization.objects.filter(head=executor, directions=direction).exists()
    )


def _check_target(actor: Actor, direction: Direction, executor: User, *, mahalla, organization, group) -> None:
    if not executor.is_active or not has_permission(executor, Perm.ACCEPT_TASK):
        raise WorkflowError("Ijrochi sifatida faol ijrochini tanlang.")
    if group is not None and group.direction_id and group.direction_id != direction.pk:
        raise WorkflowError("Guruh tanlangan yo'nalishga tegishli emas.")
    if has_permission(actor.principal, Perm.VIEW_ALL_TASKS):
        return
    # A cabinet works only with its own staff, mahallas, organizations and groups.
    if not serves_direction(executor, direction):
        raise WorkflowForbidden("Ijrochi sizning kabinetingizga biriktirilmagan.")
    if mahalla and mahalla.pk != executor.mahalla_id and not mahalla.directions.filter(pk=direction.pk).exists():
        raise WorkflowForbidden("Mahalla sizning kabinetingizga biriktirilmagan.")
    if (
        organization
        and organization.pk != executor.organization_id
        and not organization.directions.filter(pk=direction.pk).exists()
    ):
        raise WorkflowForbidden("Tashkilot sizning kabinetingizga biriktirilmagan.")
    if group is not None and group.direction_id != direction.pk:
        raise WorkflowForbidden("Guruh sizning kabinetingizga biriktirilmagan.")


def _new_task(actor: Actor, data: dict, sequence: int, *, executor, mahalla, organization, group, batch, channel):
    """Insert one task with its criteria (the caller owns the transaction and has checked the target)."""
    review_mode = data.get("review_mode") or default_review_mode()
    task = Task.objects.create(
        sequence=sequence,
        number=f"T-{sequence:05d}",
        title=data["title"].strip(),
        description=data["description"].strip(),
        creator=actor.user,
        executor=executor,
        direction=data["direction"],
        mahalla=mahalla,
        organization=organization,
        batch=batch,
        group=group,
        requirement=data["requirement"],
        review_mode=review_mode,
        is_confidential=bool(data.get("is_confidential")),
        due_at=data["due_at"],
        original_due_at=data["due_at"],
        stage_due_at=_now() + timedelta(days=1),
        is_mayor_task=actor.role == Role.MAYOR,
        requires_protocol=bool(data.get("requires_protocol")),
        target_qty=data.get("target_qty"),
        unit=(data.get("unit") or "").strip(),
    )
    criteria = data.get("criteria") or []
    if not criteria and review_mode == ReviewMode.AI:
        criteria = [{"text": "Topshiriq matnidagi ish to'liq bajarilgani hisobotdagi dalillardan aniq ko'rinadi."}]
    TaskCriterion.objects.bulk_create(
        TaskCriterion(
            task=task,
            position=position,
            text=item["text"].strip(),
            evidence=item.get("evidence") or TaskCriterion.Evidence.ANY,
            min_files=item.get("min_files") or 1,
        )
        for position, item in enumerate(criteria, start=1)
    )
    record_event(task, actor, "Topshiriq yaratildi", to_status=TaskStatus.NEW, channel=channel)
    emit("created", task.pk)
    return task


def _next_sequence(model) -> int:
    return (model.objects.aggregate(m=Max("sequence"))["m"] or 0) + 1


def create_task(user: User, data: dict, *, channel: str = "WEB") -> Task:
    direction = data["direction"]
    actor = _creator(user, direction)
    if data["due_at"] <= _now():
        raise WorkflowError("Kelajakdagi ijro muddatini tanlang.")
    executor: User = data["executor"]
    organization = data.get("organization") or (None if data.get("mahalla") else executor.organization)
    mahalla = data.get("mahalla") or (None if data.get("organization") else executor.mahalla)
    group = data.get("group")
    _check_target(actor, direction, executor, mahalla=mahalla, organization=organization, group=group)

    for _attempt in range(5):
        try:
            with transaction.atomic():
                return _new_task(
                    actor,
                    data,
                    _next_sequence(Task),
                    executor=executor,
                    mahalla=mahalla,
                    organization=organization,
                    group=group,
                    batch=None,
                    channel=channel,
                )
        except IntegrityError:
            continue
    raise WorkflowError("Topshiriq raqamini yaratib bo'lmadi, qayta urinib ko'ring.")


def _unit_group(direction: Direction, *, mahalla=None, organization=None) -> TelegramGroup | None:
    """The active Telegram group of this mahalla/organization within the cabinet."""
    groups = TelegramGroup.objects.filter(status=TelegramGroup.Status.ACTIVE, direction=direction)
    if mahalla:
        return groups.filter(mahalla=mahalla).first()
    return groups.filter(organization=organization).first()


def create_batch(user: User, data: dict) -> TaskBatch:
    """Send one order to many mahallas and organizations: each gets a separate task."""
    direction = data["direction"]
    actor = _creator(user, direction)
    if data["due_at"] <= _now():
        raise WorkflowError("Kelajakdagi ijro muddatini tanlang.")
    data = {**data, "review_mode": data.get("review_mode") or default_review_mode()}
    mahallas = list(dict.fromkeys(data.get("mahallas") or []))
    organizations = list(dict.fromkeys(data.get("organizations") or []))
    if not mahallas and not organizations:
        raise WorkflowError("Kamida bitta mahalla yoki tashkilotni tanlang.")
    if len(mahallas) + len(organizations) > MAX_BATCH_TARGETS:
        raise WorkflowError(f"Bitta topshiriq {MAX_BATCH_TARGETS} tadan ko'p joyga yuborilmaydi.")

    targets = [(m, None, m.manager) for m in mahallas] + [(None, o, o.head) for o in organizations]
    # Never drop a target silently: the creator must first appoint someone responsible.
    missing = [
        str(mahalla or organization)
        for mahalla, organization, head in targets
        if head is None or not head.is_active or not has_permission(head, Perm.ACCEPT_TASK)
    ]
    if missing:
        raise WorkflowError(f"Faol mas'uli yo'q: {', '.join(missing)}. Avval rais yoki rahbarni biriktiring.")
    plan = []
    for mahalla, organization, head in targets:
        group = _unit_group(direction, mahalla=mahalla, organization=organization) or data.get("group")
        _check_target(actor, direction, head, mahalla=mahalla, organization=organization, group=group)
        plan.append({"executor": head, "mahalla": mahalla, "organization": organization, "group": group})

    for _attempt in range(5):
        try:
            with transaction.atomic():
                number = _next_sequence(TaskBatch)
                batch = TaskBatch.objects.create(
                    sequence=number,
                    number=f"U-{number:05d}",
                    title=data["title"].strip(),
                    description=data["description"].strip(),
                    creator=user,
                    direction=direction,
                    due_at=data["due_at"],
                )
                sequence = _next_sequence(Task)
                for offset, target in enumerate(plan):
                    _new_task(actor, data, sequence + offset, batch=batch, channel="WEB", **target)
                return batch
        except IntegrityError:
            continue
    raise WorkflowError("Topshiriq raqamini yaratib bo'lmadi, qayta urinib ko'ring.")


def accept_task(user: User, task: Task) -> Task:
    actor = resolve_actor(
        user, task, lambda p: _is_executor(p, task, Perm.ACCEPT_TASK), "Topshiriqni qabul qilish mumkin emas."
    )

    def mutate(t: Task):
        if t.status != TaskStatus.NEW:
            raise WorkflowError("Topshiriqni qabul qilish mumkin emas.")
        t.status = TaskStatus.IN_PROGRESS
        t.stage_due_at = t.due_at
        record_event(t, actor, "Topshiriq qabul qilindi", from_status=TaskStatus.NEW, to_status=t.status)
        emit("accepted", t.pk, actor_id=user.pk)

    return _transition(task, mutate)


def submit_report(user: User, task: Task, report_text: str, *, channel: str = DocumentChannel.WEB) -> Task:
    if task.review_mode == ReviewMode.AI:
        from . import review

        return review.submit(user, task, report_text, channel=channel)
    actor = resolve_actor(
        user, task, lambda p: _is_executor(p, task, Perm.SUBMIT_REPORT), "Hisobotni topshirish mumkin emas."
    )

    def mutate(t: Task):
        if t.status not in EXECUTION_STATUSES:
            raise WorkflowError("Hisobotni topshirish mumkin emas.")
        text = (report_text or "").strip()
        if not has_valid_report(t, text):
            raise WorkflowError("Talabga mos hisobot biriktiring.")
        previous = t.status
        t.report_text = text
        t.status = TaskStatus.DEPUTY_REVIEW
        t.stage_due_at = next_working_day()
        record_event(t, actor, "Hisobot topshirildi", from_status=previous, to_status=t.status)
        emit("submitted", t.pk, actor_id=user.pk)

    return _transition(task, mutate)


def _add_document(
    task: Task,
    actor: Actor | None,
    *,
    file,
    name: str,
    mime_type: str,
    size: int,
    checksum: str,
    channel: str,
    live_photo: bool = False,
    captured_at=None,
    capture_location: str = "",
    original_file=None,
    uploaded_by_name: str | None = None,
    uploaded_at=None,
) -> TaskDocument:
    """Attach a document (the caller holds the task lock) and reset signatures if needed."""
    if task.status in {TaskStatus.NEW, TaskStatus.CANCELLED}:
        raise WorkflowError("Bu holatda hujjat yuklab bo'lmaydi.")
    if task.review_mode == ReviewMode.AI:
        # The reviewed set of files must not change under the reviewer or after approval.
        if task.status in REVIEW_STATUSES:
            raise WorkflowError("Hisobot tekshirilmoqda. Natija chiqqach, yangi fayl yuborishingiz mumkin.")
        if task.status == TaskStatus.COMPLETED:
            raise WorkflowError("Topshiriq tasdiqlangan, yangi fayl qabul qilinmaydi.")

    version = (task.documents.filter(name=name).aggregate(m=Max("version"))["m"] or 0) + 1
    document = TaskDocument(
        task=task,
        name=name,
        mime_type=mime_type,
        size=size,
        version=version,
        uploaded_by=actor.user if actor else None,
        uploaded_by_name=uploaded_by_name or (actor.user.full_name if actor else "Telegram"),
        uploaded_at=uploaded_at or _now(),
        channel=channel,
        checksum=checksum,
        scan_status=ScanStatus.SAFE,
        live_photo=live_photo,
        captured_at=captured_at,
        capture_location=capture_location or "",
    )
    document.file.save(name, file, save=False)
    if original_file is not None:
        document.original_file.save(Path(original_file.name).name, original_file, save=False)
    document.save()

    requires_resign = bool(task.current_signatures())
    previous = task.status
    if requires_resign:
        task.approval_round += 1
        task.completed_at = None
        task.stage_due_at = next_working_day()
        task.status = TaskStatus.DEPUTY_REVIEW
        action = "Yangi hujjat yuklandi. Qayta imzolash talab qilinadi."
    else:
        action = "Hujjat yuklandi"
    record_event(
        task,
        actor,
        action,
        from_status=previous,
        to_status=task.status,
        reason=name if actor else f"{name} — {uploaded_by_name or 'Telegram'}",
        category=AuditCategory.DOCUMENT,
        channel=channel,
    )
    return document


def _read_as_protocol(document: TaskDocument, user: User | None) -> None:
    """PDF and Word files of a task that needs a bayonnoma go to the protocol reader."""
    from apps.monitoring.protocols import from_document

    from_document(document, user)


def upload_document(
    user: User,
    task: Task,
    file,
    *,
    channel: str = DocumentChannel.WEB,
    live_photo: bool = False,
    captured_at=None,
    capture_location: str = "",
    original_file=None,
) -> TaskDocument:
    contributor = False
    try:
        actor = resolve_actor(
            user, task, lambda p: has_permission(p, Perm.SUBMIT_REPORT), "Hujjat yuklashga ruxsat yo'q."
        )
    except WorkflowForbidden:
        # Members of the task's Telegram group may add photos and documents too.
        if not is_group_member(user, task):
            raise
        actor = Actor(user=user, principal=user)
        contributor = True
    name, mime_type = _validate_upload(file)
    if original_file is not None:
        _validate_upload(original_file)
    checksum = _sha256(file)

    if task.requirement == DocumentRequirement.LIVE_PHOTO and not (live_photo and mime_type.startswith("image/")):
        raise WorkflowError("Ushbu topshiriqqa faqat jonli kamera fotosi qabul qilinadi.")

    with transaction.atomic():
        locked = _lock(task)
        before_status, before_stage_due = locked.status, locked.stage_due_at
        delay = current_delay(locked)
        document = _add_document(
            locked,
            actor,
            file=file,
            name=name,
            mime_type=mime_type,
            size=file.size,
            checksum=checksum,
            channel=channel,
            live_photo=live_photo,
            captured_at=captured_at,
            capture_location=capture_location,
            original_file=original_file,
        )
        _save_with_delay(locked, before_status, before_stage_due, delay)
        if contributor:
            emit("document_added", locked.pk, actor_id=user.pk, uploader_name=user.full_name, name=name)
        _read_as_protocol(document, user)
    return document


def start_from_telegram(task: Task, actor: Actor | None) -> None:
    """In the AI flow the first material sent to the group also accepts the task."""
    if task.review_mode == ReviewMode.AI and task.status == TaskStatus.NEW:
        task.status = TaskStatus.IN_PROGRESS
        task.stage_due_at = task.due_at
        record_event(
            task,
            actor,
            "Topshiriq ijroga olindi (Telegram)",
            from_status=TaskStatus.NEW,
            to_status=task.status,
            channel=DocumentChannel.TELEGRAM,
        )


def schedule_auto_submit(task: Task) -> None:
    """Send the report by itself a few minutes after the last Telegram file."""
    from apps.ai.models import AISettings

    if task.review_mode != ReviewMode.AI:
        return
    minutes = AISettings.load().auto_submit_minutes
    task.auto_submit_at = _now() + timedelta(minutes=minutes) if minutes and has_valid_report(task) else None


def _telegram_actor(sender_telegram_id: str) -> Actor | None:
    sender = User.objects.filter(telegram_id=sender_telegram_id, is_active=True).first() if sender_telegram_id else None
    return Actor(user=sender, principal=sender) if sender else None


def _check_group(task: Task, chat_id: str) -> None:
    if not task.group_id or str(task.group.telegram_id) != str(chat_id):
        raise WorkflowError("Bu guruh topshiriqqa biriktirilmagan.")


def add_group_text(task: Task, text: str, *, chat_id: str, sender_telegram_id: str) -> Task:
    """A text reply to the task message becomes part of the report text."""
    _check_group(task, chat_id)
    if task.review_mode != ReviewMode.AI:
        raise WorkflowError("Bu topshiriqning matnli hisobotini ilova orqali topshiring.")
    actor = _telegram_actor(sender_telegram_id)

    def mutate(t: Task):
        if t.status not in {TaskStatus.NEW, *EXECUTION_STATUSES}:
            raise WorkflowError("Topshiriq hozir hisobot qabul qilmaydi.")
        start_from_telegram(t, actor)
        # No automatic sending here: a short reply is often just talk, so the button decides.
        t.report_text = f"{t.report_text}\n{text.strip()}".strip()

    return _transition(task, mutate)


def attach_from_group(item: InboxDocument, task: Task, *, sender_telegram_id: str) -> TaskDocument:
    """The sender chose the task for a file that arrived without one."""
    if task.requirement in {DocumentRequirement.LIVE_PHOTO, DocumentRequirement.TEXT_ONLY}:
        raise WorkflowError("Bu topshiriq uchun oddiy fayl qabul qilinmaydi. Ilova orqali yuboring.")
    if task.status in CLOSED_STATUSES or item.group_id != task.group_id:
        raise WorkflowError("Topshiriqqa biriktirish imkoni mavjud emas.")
    actor = _telegram_actor(sender_telegram_id)
    return _attach_inbox(item, task, actor=actor, attached_by=actor.user if actor else None)


def upload_group_document(
    task: Task,
    file,
    *,
    sender_telegram_id: str,
    sender_name: str,
    chat_id: str,
) -> TaskDocument:
    """A photo/document sent in the task's Telegram group (reply to the task message)."""
    from apps.bot.models import TelegramGroupMember

    if not task.group_id or str(task.group.telegram_id) != str(chat_id):
        raise WorkflowError("Bu guruh topshiriqqa biriktirilmagan.")
    if task.status in CLOSED_STATUSES:
        raise WorkflowError("Topshiriq yakunlangan yoki bekor qilingan.")
    if task.requirement == DocumentRequirement.LIVE_PHOTO:
        raise WorkflowError("Bu topshiriq jonli foto talab qiladi. Tugma orqali ilovani ochib, kameradan yuboring.")
    if task.requirement == DocumentRequirement.TEXT_ONLY:
        raise WorkflowError("Bu topshiriq faqat matnli hisobot talab qiladi.")
    name, mime_type = _validate_upload(file)
    checksum = _sha256(file)

    sender = User.objects.filter(telegram_id=sender_telegram_id, is_active=True).first() if sender_telegram_id else None
    actor = Actor(user=sender, principal=sender) if sender else None
    display_name = sender.full_name if sender else (sender_name or "Telegram")
    TelegramGroupMember.objects.update_or_create(
        group=task.group,
        telegram_id=str(sender_telegram_id),
        defaults={"full_name": sender_name or display_name, "is_active": True, "last_seen_at": _now()},
    )

    with transaction.atomic():
        locked = _lock(task)
        before_status, before_stage_due = locked.status, locked.stage_due_at
        delay = current_delay(locked)
        start_from_telegram(locked, actor)
        document = _add_document(
            locked,
            actor,
            file=file,
            name=name,
            mime_type=mime_type,
            size=file.size,
            checksum=checksum,
            channel=DocumentChannel.TELEGRAM,
            uploaded_by_name=display_name,
        )
        schedule_auto_submit(locked)
        _save_with_delay(locked, before_status, before_stage_due, delay)
        if not sender or sender.pk != locked.executor_id:
            emit(
                "document_added",
                locked.pk,
                actor_id=sender.pk if sender else None,
                uploader_name=display_name,
                name=name,
            )
        _read_as_protocol(document, sender)
    return document


def mark_document_viewed(user: User, task: Task, document: TaskDocument) -> TaskDocument:
    if not any(can_view(task, p) for p in principals_for(user)):
        raise WorkflowForbidden("Topshiriqqa kirish huquqi mavjud emas.")
    if not document.viewed_by.filter(pk=user.pk).exists():
        document.viewed_by.add(user)
        TimelineEvent.objects.create(
            task=task, actor=user, actor_name=user.full_name, action="Hujjat ochib ko'rildi", reason=document.name
        )
    return document


def _signature(task: Task, actor: Actor, stage: str, signed_at: datetime | None = None) -> Signature:
    return Signature.objects.create(
        task=task,
        signer=actor.user,
        signer_name=actor.display_name,
        on_behalf_of=actor.on_behalf_of,
        stage=stage,
        round=task.approval_round,
        document_hashes=[d.checksum for d in task.current_documents()],
        signed_at=signed_at or _now(),
    )


def _require_protocol(task: Task) -> None:
    from apps.monitoring.progress import protocol_problem

    if problem := protocol_problem(task):
        raise WorkflowError(f"{task.number}. {problem}")


def sign_task(user: User, task: Task) -> Task:
    actor = resolve_actor(user, task, lambda p: _may_review(p, task), "Ushbu bosqichda imzolashga ruxsat yo'q.")

    def mutate(t: Task):
        # The locked row may have moved to another stage since the actor was resolved.
        if t.status != task.status:
            raise WorkflowError("Ushbu bosqichda imzolashga ruxsat yo'q.")
        first = t.status == TaskStatus.DEPUTY_REVIEW
        final = not first
        if not has_valid_report(t):
            raise WorkflowError("Hisobot talabga mos emas.")
        if final and not any(s.stage == Signature.Stage.DEPUTY for s in t.current_signatures()):
            raise WorkflowError("Zamning birinchi imzosi mavjud emas.")
        if final:
            _require_protocol(t)

        _signature(t, actor, Signature.Stage.DEPUTY if first else Signature.Stage.FINAL)
        previous = t.status
        if first:
            t.status = TaskStatus.FINAL_REVIEW
            t.stage_due_at = next_working_day()
            t.completed_at = None
        else:
            t.status = TaskStatus.COMPLETED
            t.stage_due_at = _now()
            t.completed_at = _now()
            _archive(t, actor)
        record_event(
            t,
            actor,
            "Birinchi imzo qo'yildi" if first else "Yakuniy imzo qo'yildi",
            from_status=previous,
            to_status=t.status,
            category=AuditCategory.SIGNATURE,
        )
        emit("signed", t.pk, actor_id=user.pk)

    return _transition(task, mutate)


def _archive(task: Task, actor: Actor) -> None:
    from apps.monitoring import portfolio

    from .archive import archive_task

    archive_task(
        task, approver=actor.user, approver_name=actor.display_name, source=ReviewDecision.Source.HUMAN, summary=""
    )
    portfolio.enqueue(task)


def bulk_sign(user: User, task_ids: Iterable) -> list[Task]:
    actor = resolve_actor(
        user, None, lambda p: has_permission(p, Perm.FINAL_SIGN), "Ommaviy imzolashga ruxsat mavjud emas."
    )
    unique_ids = list(dict.fromkeys(str(i) for i in task_ids))
    if not unique_ids:
        raise WorkflowError("Topshiriqlarni tanlang.")

    with transaction.atomic():
        tasks = list(
            Task.objects.select_for_update()
            .filter(pk__in=unique_ids)
            .prefetch_related("documents__viewed_by", "signatures")
        )
        if len(tasks) != len(unique_ids):
            raise WorkflowError("Tanlangan topshiriqlardan biri topilmadi.")
        for task in tasks:
            if task.status != TaskStatus.FINAL_REVIEW or not can_view(task, actor.principal):
                raise WorkflowError("Tanlangan topshiriqlardan biri imzolashga tayyor emas.")
            if not has_valid_report(task):
                raise WorkflowError(f"{task.number}: hisobot talabga mos emas.")
            if not any(s.stage == Signature.Stage.DEPUTY for s in task.current_signatures()):
                raise WorkflowError(f"{task.number}: birinchi imzo mavjud emas.")
            if not all(any(v.pk == user.pk for v in d.viewed_by.all()) for d in task.current_documents()):
                raise WorkflowError(f"{task.number}: barcha hujjatlar ko'rilmagan.")
            _require_protocol(task)

        signed_at = _now()
        for task in tasks:
            delay = current_delay(task)
            _signature(task, actor, Signature.Stage.FINAL, signed_at)
            task.status = TaskStatus.COMPLETED
            task.completed_at = signed_at
            task.stage_due_at = signed_at
            task.save()
            if delay:
                delay.save()
            _archive(task, actor)
            record_event(
                task,
                actor,
                "Ommaviy yakuniy imzolash",
                from_status=TaskStatus.FINAL_REVIEW,
                to_status=TaskStatus.COMPLETED,
                category=AuditCategory.SIGNATURE,
            )
            emit("signed", task.pk, actor_id=user.pk)
    return tasks


def return_task(user: User, task: Task, reason: str) -> Task:
    reason = (reason or "").strip()

    def allowed(p: User) -> bool:
        return has_permission(p, Perm.RETURN_TASK) and _may_review(p, task)

    actor = resolve_actor(user, task, allowed, "Ushbu bosqichda qaytarishga ruxsat yo'q.")
    if not reason:
        raise WorkflowError("Qaytarish sababini kiriting.")

    def mutate(t: Task):
        if t.status != task.status:
            raise WorkflowError("Ushbu bosqichda qaytarishga ruxsat yo'q.")
        previous = t.status
        due_at = max(t.original_due_at, t.due_at, next_working_day())
        t.status = TaskStatus.RETURNED
        t.due_at = due_at
        t.stage_due_at = due_at
        t.return_reason = reason
        t.approval_round += 1
        record_event(t, actor, "Tuzatish uchun qaytarildi", from_status=previous, to_status=t.status, reason=reason)
        emit("returned", t.pk, actor_id=user.pk)

    return _transition(task, mutate)


def cancel_task(user: User, task: Task, reason: str) -> Task:
    reason = (reason or "").strip()
    actor = resolve_actor(
        user, task, lambda p: has_permission(p, Perm.CANCEL_TASK), "Bekor qilishga ruxsat mavjud emas."
    )
    if not reason:
        raise WorkflowError("Bekor qilish sababini kiriting.")

    def mutate(t: Task):
        if t.status in CLOSED_STATUSES:
            raise WorkflowError("Yakunlangan yoki bekor qilingan topshiriqni bekor qilib bo'lmaydi.")
        previous = t.status
        t.status = TaskStatus.CANCELLED
        t.cancellation_reason = reason
        t.auto_submit_at = None
        t.submissions.filter(status__in=OPEN_SUBMISSIONS).update(status=Submission.Status.CANCELLED, decided_at=_now())
        record_event(t, actor, "Topshiriq bekor qilindi", from_status=previous, to_status=t.status, reason=reason)
        if t.documents.exists():
            from apps.monitoring import portfolio

            portfolio.enqueue(t)
        emit("cancelled", t.pk, actor_id=user.pk)

    return _transition(task, mutate)


def add_comment(user: User, task: Task, text: str) -> TaskComment:
    actor = resolve_actor(user, task, lambda p: has_permission(p, Perm.COMMENT), "Izoh yozishga ruxsat yo'q.")
    text = (text or "").strip()
    if not text:
        raise WorkflowError("Izoh matnini kiriting.")
    with transaction.atomic():
        comment = TaskComment.objects.create(task=task, author=user, author_name=actor.display_name, text=text)
        TimelineEvent.objects.create(task=task, actor=user, actor_name=actor.display_name, action="Izoh yozildi")
    return comment


def change_deadline(user: User, task: Task, due_at: datetime, reason: str) -> Task:
    reason = (reason or "").strip()
    actor = resolve_actor(
        user, task, lambda p: has_permission(p, Perm.CHANGE_DEADLINE), "Muddatni o'zgartirishga ruxsat yo'q."
    )
    if actor.role != Role.MAYOR and not reason:
        raise WorkflowError("Muddatni o'zgartirish sababini kiriting.")
    if due_at <= _now():
        raise WorkflowError("Kelajakdagi muddatni tanlang.")

    def mutate(t: Task):
        if t.status in CLOSED_STATUSES:
            raise WorkflowError("Yakunlangan topshiriq muddatini o'zgartirib bo'lmaydi.")
        old = t.due_at
        t.due_at = due_at
        if t.status in EXECUTION_STATUSES:
            t.stage_due_at = due_at
        t.is_extended = due_at > t.original_due_at
        record_event(
            t,
            actor,
            "Ijro muddati o'zgartirildi",
            reason=f"{old.isoformat()} → {due_at.isoformat()}. {reason}".strip(),
        )
        emit("deadline_changed", t.pk, actor_id=user.pk)

    return _transition(task, mutate)


# ---------------------------------------------------------------------------
# Deadline extension requests
# ---------------------------------------------------------------------------
def create_extension(user: User, task: Task, requested_due_at: datetime, reason: str) -> ExtensionRequest:
    reason = (reason or "").strip()

    def allowed(p: User) -> bool:
        return has_permission(p, Perm.REQUEST_EXTENSION) and (
            p.pk == task.executor_id or has_permission(p, Perm.REVIEW_EXTENSION)
        )

    actor = resolve_actor(user, task, allowed, "So'rov yuborish huquqi mavjud emas.")
    if task.status not in EXECUTION_STATUSES:
        raise WorkflowError("Faqat ijrodagi topshiriq uchun so'rov yuboriladi.")
    if not reason:
        raise WorkflowError("Sababni kiriting.")
    if requested_due_at <= max(task.due_at, _now()):
        raise WorkflowError("Yangi muddat amaldagi muddatdan keyin bo'lishi kerak.")

    with transaction.atomic():
        _lock(task)
        if task.extension_requests.filter(
            status__in=[ExtensionStatus.DEPUTY_REVIEW, ExtensionStatus.FINAL_REVIEW]
        ).exists():
            raise WorkflowError("Ushbu topshiriq bo'yicha faol so'rov mavjud.")
        # A reviewer asking for the executor has already given their opinion.
        by_deputy = actor.principal.pk != task.executor_id
        request = ExtensionRequest.objects.create(
            task=task,
            requested_by=user,
            requested_by_name=actor.display_name,
            original_due_at=task.due_at,
            requested_due_at=requested_due_at,
            reason=reason,
            status=ExtensionStatus.FINAL_REVIEW if by_deputy else ExtensionStatus.DEPUTY_REVIEW,
            deputy=user if by_deputy else None,
            deputy_name=actor.display_name if by_deputy else "",
            deputy_opinion=reason if by_deputy else "",
            deputy_at=_now() if by_deputy else None,
        )
        record_event(task, actor, "Muddatni uzaytirish so'rovi yuborildi", reason=reason)
        emit("extension_requested", task.pk, actor_id=user.pk, extension_id=request.pk)
    return request


def add_extension_opinion(user: User, request: ExtensionRequest, opinion: str) -> ExtensionRequest:
    opinion = (opinion or "").strip()
    task = request.task
    actor = resolve_actor(
        user, task, lambda p: has_permission(p, Perm.REVIEW_EXTENSION), "Ushbu amal uchun ruxsat mavjud emas."
    )
    if request.status != ExtensionStatus.DEPUTY_REVIEW:
        raise WorkflowError("So'rov o'rinbosar bosqichida emas.")
    if not opinion:
        raise WorkflowError("Fikringizni kiriting.")
    with transaction.atomic():
        request.status = ExtensionStatus.FINAL_REVIEW
        request.deputy = user
        request.deputy_name = actor.display_name
        request.deputy_opinion = opinion
        request.deputy_at = _now()
        request.save()
        record_event(task, actor, "Muddat so'rovi bo'yicha fikr bildirildi", reason=opinion)
        emit("extension_requested", task.pk, actor_id=user.pk, extension_id=request.pk)
    return request


def decide_extension(user: User, request: ExtensionRequest, approved: bool, reason: str) -> ExtensionRequest:
    reason = (reason or "").strip()
    task = request.task
    actor = resolve_actor(
        user, task, lambda p: has_permission(p, Perm.APPROVE_EXTENSION), "Qaror qabul qilish huquqi mavjud emas."
    )
    if request.status != ExtensionStatus.FINAL_REVIEW:
        raise WorkflowError("So'rov yakuniy qaror bosqichida emas.")
    if not reason:
        raise WorkflowError("Qaror sababini kiriting.")

    with transaction.atomic():
        if approved:

            def mutate(t: Task):
                if t.status not in EXECUTION_STATUSES:
                    raise WorkflowError("Topshiriq holati o'zgargan.")
                if t.due_at != request.original_due_at:
                    raise WorkflowError("Amaldagi muddat o'zgargan. So'rovni qayta ko'rib chiqing.")
                if request.requested_due_at <= _now():
                    raise WorkflowError("So'ralgan muddat o'tib ketgan.")
                t.due_at = request.requested_due_at
                t.stage_due_at = request.requested_due_at
                t.is_extended = True

            _transition(task, mutate)

        request.status = ExtensionStatus.APPROVED if approved else ExtensionStatus.REJECTED
        request.decision_by = user
        request.decision_by_name = actor.display_name
        request.decision_at = _now()
        request.decision_reason = reason
        request.save()
        record_event(
            task,
            actor,
            "Ijro muddati uzaytirildi" if approved else "Muddat so'rovi rad etildi",
            reason=(
                f"{request.original_due_at.isoformat()} → {request.requested_due_at.isoformat()}. {reason}"
                if approved
                else reason
            ),
        )
        emit("extension_decided", task.pk, actor_id=user.pk, extension_id=request.pk)
    return request


# ---------------------------------------------------------------------------
# Unclassified (Telegram) inbox
# ---------------------------------------------------------------------------
def _reads_inbox(principal: User, direction_id) -> bool:
    if not has_permission(principal, Perm.CLASSIFY_DOCUMENTS):
        return False
    return has_permission(principal, Perm.VIEW_ALL_TASKS) or (
        direction_id is not None and principal.direction_id == direction_id
    )


def inbox_for(user: User) -> QuerySet[InboxDocument]:
    qs = InboxDocument.objects.select_related("group", "direction")
    query = Q(pk__in=[])
    for principal in principals_for(user):
        if _reads_inbox(principal, None):
            return qs
        if _reads_inbox(principal, principal.direction_id):
            query |= Q(direction_id=principal.direction_id)
    return qs.filter(query)


def receive_inbox_document(
    file,
    *,
    sender_name: str,
    sender_telegram_id: str,
    direction,
    group=None,
    chat_id: str = "",
    message_id: int | None = None,
    media_group_id: str = "",
    caption: str = "",
):
    name, mime_type = _validate_upload(file)
    document = InboxDocument(
        name=name,
        mime_type=mime_type,
        size=file.size,
        checksum=_sha256(file),
        sender_name=sender_name,
        sender_telegram_id=sender_telegram_id or "",
        direction=direction,
        group=group,
        telegram_chat_id=chat_id,
        telegram_message_id=message_id,
        media_group_id=media_group_id,
        caption=caption,
    )
    document.file.save(name, file, save=False)
    document.save()
    return document


def attach_inbox_document(user: User, item: InboxDocument, task: Task) -> TaskDocument:
    actor = resolve_actor(
        user, task, lambda p: _reads_inbox(p, item.direction_id), "Topshiriqqa biriktirish imkoni mavjud emas."
    )
    if (
        task.direction_id != item.direction_id
        or task.status in CLOSED_STATUSES
        or task.requirement == DocumentRequirement.LIVE_PHOTO
    ):
        raise WorkflowError("Topshiriqqa biriktirish imkoni mavjud emas.")

    document = _attach_inbox(item, task, actor=actor, attached_by=user)
    _read_as_protocol(document, user)
    return document


def _attach_inbox(item: InboxDocument, task: Task, *, actor: Actor | None, attached_by: User | None) -> TaskDocument:
    with transaction.atomic():
        item = InboxDocument.objects.select_for_update().get(pk=item.pk)
        if item.attached_task_id:
            raise WorkflowError("Hujjat allaqachon biriktirilgan.")
        locked = _lock(task)
        before_status, before_stage_due = locked.status, locked.stage_due_at
        delay = current_delay(locked)
        if item.telegram_message_id:
            start_from_telegram(locked, actor)
        with item.file.open("rb") as source:
            document = _add_document(
                locked,
                actor,
                file=source,
                name=item.name,
                mime_type=item.mime_type,
                size=item.size,
                checksum=item.checksum,
                channel=DocumentChannel.TELEGRAM,
                uploaded_by_name=item.sender_name,
                uploaded_at=item.received_at,
            )
        if item.telegram_message_id:
            schedule_auto_submit(locked)
        _save_with_delay(locked, before_status, before_stage_due, delay)
        item.telegram_messages.update(task=locked, document=document)
        item.attached_task = locked
        item.attached_by = attached_by
        item.attached_at = _now()
        item.save()
    return document
