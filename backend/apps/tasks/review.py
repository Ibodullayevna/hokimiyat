"""Report review: submission → AI check or human reviewer → approved / rejected.

The AI never touches a task directly. The worker hands its conclusion to
:func:`apply_ai_result`, which applies it only while the report is still waiting.
"""

from __future__ import annotations

from datetime import timedelta

from django.db import transaction
from django.db.models import Q, QuerySet

from apps.accounts.models import User
from apps.audit.models import AuditCategory
from apps.bot.events import emit
from apps.core.exceptions import WorkflowError, WorkflowForbidden
from apps.core.permissions import Perm, has_permission
from apps.core.utils import next_working_day

from .archive import archive_task
from .models import (
    CLOSED_STATUSES,
    EXECUTION_STATUSES,
    OPEN_SUBMISSIONS,
    DocumentChannel,
    DocumentRequirement,
    ReviewDecision,
    ReviewMode,
    Submission,
    Task,
    TaskCriterion,
    TaskStatus,
)
from .services import (
    Actor,
    _is_executor,
    _now,
    _require_protocol,
    _transition,
    current_delay,
    has_valid_report,
    is_group_member,
    principal_visibility,
    principals_for,
    record_event,
    resolve_actor,
    start_from_telegram,
)

VIDEO_PREFIX = "video/"
VISUAL_PREFIXES = ("image/", VIDEO_PREFIX)


# ---------------------------------------------------------------------------
# Submitting
# ---------------------------------------------------------------------------
def is_visual(document) -> bool:
    return document.mime_type.startswith(VISUAL_PREFIXES)


def matches_evidence(document, evidence: str) -> bool:
    if evidence == TaskCriterion.Evidence.PHOTO:
        return is_visual(document)
    if evidence == TaskCriterion.Evidence.DOCUMENT:
        return not is_visual(document)
    return True


def _reportable_documents(task: Task) -> list:
    """Files for the next report: new ones plus earlier ones that were not found unsuitable."""
    rejected_ids: set[str] = set()
    for submission in task.submissions.all():
        analysis = submission.analyses.filter(status="SUCCESS").order_by("-created_at").first()
        if analysis:
            rejected_ids |= {
                item["document"]
                for item in analysis.files
                if item.get("suspicious") or item.get("relevance") == "irrelevant"
            }
    return [document for document in task.current_documents() if str(document.pk) not in rejected_ids]


def _check_minimum(task: Task, documents: list) -> None:
    """Cheap checks first: an obviously incomplete report never reaches a paid AI call."""
    for criterion in task.criteria.all():
        distinct = {d.checksum for d in documents if matches_evidence(d, criterion.evidence)}
        if criterion.min_files > 1 and len(distinct) < criterion.min_files:
            kind = "fayl" if criterion.evidence == TaskCriterion.Evidence.ANY else criterion.get_evidence_display()
            raise WorkflowError(
                f"«{criterion.text}» uchun kamida {criterion.min_files} ta turli {kind.lower()} kerak, "
                f"hozir {len(distinct)} ta."
            )


def submit(
    user: User | None, task: Task, text: str = "", *, channel: str = DocumentChannel.WEB, sender_name=""
) -> Task:
    """Send the collected files for review. ``user`` is None for a group member without an employee profile."""
    actor: Actor | None = None
    if user is not None:
        try:
            actor = resolve_actor(
                user, task, lambda p: _is_executor(p, task, Perm.SUBMIT_REPORT), "Hisobotni topshirish mumkin emas."
            )
        except WorkflowForbidden:
            if channel != DocumentChannel.TELEGRAM or not is_group_member(user, task):
                raise
            actor = Actor(user=user, principal=user)

    def mutate(t: Task):
        if t.review_mode != ReviewMode.AI:
            raise WorkflowError("Bu topshiriq imzo tartibida tekshiriladi.")
        if t.status not in EXECUTION_STATUSES:
            raise WorkflowError("Hisobotni topshirish mumkin emas.")
        cleaned = (text or "").strip() or t.report_text
        if not has_valid_report(t, cleaned):
            raise WorkflowError("Talabga mos hisobot biriktiring.")
        documents = _reportable_documents(t)
        if not documents and t.requirement != DocumentRequirement.TEXT_ONLY:
            raise WorkflowError("Avvalgi fayllar topshiriqqa mos emas deb topilgan. Yangi fayl yuboring.")
        previous = t.submissions.first()
        if previous is not None:
            seen = set(previous.documents.values_list("pk", flat=True))
            if cleaned == previous.text and not {d.pk for d in documents} - seen:
                raise WorkflowError("Avval kamchilikni to'g'irlab, yangi fayl yoki izoh qo'shing.")
        _check_minimum(t, documents)
        _require_protocol(t)

        name = actor.display_name if actor else (sender_name or "Telegram")
        submission = Submission.objects.create(
            task=t,
            number=(previous.number if previous else 0) + 1,
            text=cleaned,
            submitted_by=actor.user if actor else None,
            submitted_by_name=name,
            channel=channel,
        )
        submission.documents.set(documents)
        before = t.status
        t.report_text = cleaned
        t.status = TaskStatus.SUBMITTED
        t.stage_due_at = next_working_day()
        t.auto_submit_at = None
        record_event(
            t,
            actor,
            "Hisobot tekshirishga yuborildi",
            from_status=before,
            to_status=t.status,
            reason=f"{submission.number}-hisobot, {len(documents)} ta fayl" + ("" if actor else f" ({name})"),
            channel=channel,
        )
        from apps.ai.models import AIJob

        AIJob.objects.create(submission=submission)

    return _transition(task, mutate)


def auto_submit_due() -> int:
    """Submit Telegram reports whose waiting time has passed (called by the worker)."""
    sent = 0
    for task in Task.objects.filter(auto_submit_at__lte=_now(), review_mode=ReviewMode.AI)[:100]:
        # Several workers may run: the one that moves the time forward takes the task.
        lease = _now() + timedelta(minutes=5)
        if not Task.objects.filter(pk=task.pk, auto_submit_at=task.auto_submit_at).update(auto_submit_at=lease):
            continue
        last = task.telegram_messages.select_related("user").order_by("-sent_at").first()
        try:
            if last and last.user and last.user.is_active:
                submit(last.user, task, channel=DocumentChannel.TELEGRAM)
            else:
                submit(
                    None,
                    task,
                    channel=DocumentChannel.TELEGRAM,
                    sender_name=last.sender_name if last else "Telegram",
                )
            sent += 1
        except WorkflowError as exc:
            Task.objects.filter(pk=task.pk).update(auto_submit_at=None)
            emit("submit_problem", task.pk, reason=exc.message)
    return sent


# ---------------------------------------------------------------------------
# Results
# ---------------------------------------------------------------------------
def _record(submission: Submission, *, source, decision, comment, actor: Actor | None, name: str) -> ReviewDecision:
    return ReviewDecision.objects.create(
        submission=submission,
        source=source,
        decision=decision,
        reviewer=actor.user if actor else None,
        reviewer_name=name,
        comment=comment,
    )


def _apply(
    task: Task,
    submission: Submission,
    decision: str,
    *,
    source: str,
    comment: str,
    actor: Actor | None = None,
    summary: str = "",
) -> None:
    """Move a locked task and its locked submission to ``decision``."""
    from apps.monitoring import portfolio

    who = actor.display_name if actor else ("AI" if source == ReviewDecision.Source.AI else "Tizim")
    _record(submission, source=source, decision=decision, comment=comment, actor=actor, name=who)
    before = task.status
    submission.status = decision
    submission.reason = comment
    if decision != ReviewDecision.Decision.MANUAL_REVIEW:
        submission.decided_at = _now()
    submission.save(update_fields=["status", "reason", "decided_at"])

    def event(action, from_status, to_status, reason=""):
        event_ = record_event(
            task,
            actor,
            action,
            from_status=from_status,
            to_status=to_status,
            reason=reason,
            category=AuditCategory.REVIEW,
        )
        if actor is None:
            event_.actor_name = who
            event_.save(update_fields=["actor_name"])

    if decision == ReviewDecision.Decision.APPROVED:
        event("Hisobot tasdiqlandi", before, TaskStatus.APPROVED, comment)
        event("Topshiriq bajarildi", TaskStatus.APPROVED, TaskStatus.COMPLETED)
        task.status = TaskStatus.COMPLETED
        task.completed_at = task.stage_due_at = _now()
        archive_task(
            task,
            approver=actor.user if actor else None,
            approver_name=who,
            source=source,
            summary=summary or comment,
            submission=submission,
        )
        portfolio.enqueue(task)
        emit("report_approved", task.pk, submission_id=submission.pk)
    elif decision == ReviewDecision.Decision.REJECTED:
        task.status = TaskStatus.REJECTED
        task.stage_due_at = task.due_at
        task.return_reason = comment
        event("Hisobot rad etildi", before, task.status, comment)
        emit("report_rejected", task.pk, submission_id=submission.pk)
    else:
        task.status = TaskStatus.MANUAL_REVIEW
        task.stage_due_at = next_working_day()
        event("Qo'lda tekshirishga yuborildi", before, task.status, comment)
        emit("review_required", task.pk, submission_id=submission.pk)


def mark_processing(submission: Submission) -> bool:
    """The worker starts checking. False when the report no longer waits for the AI."""
    with transaction.atomic():
        task = Task.objects.select_for_update().get(pk=submission.task_id)
        changed = Submission.objects.filter(
            pk=submission.pk, status__in=[Submission.Status.QUEUED, Submission.Status.PROCESSING]
        ).update(status=Submission.Status.PROCESSING)
        if not changed:
            return False
        if task.status == TaskStatus.SUBMITTED:
            task.status = TaskStatus.AI_PROCESSING
            task.save(update_fields=["status", "updated_at"])
            # Retries would repeat this line in the history.
            if not task.timeline.filter(
                to_status=TaskStatus.AI_PROCESSING, reason__startswith=f"{submission.number}-hisobot"
            ).exists():
                record_event(
                    task,
                    None,
                    "Avtomatik tekshiruv boshlandi",
                    from_status=TaskStatus.SUBMITTED,
                    to_status=TaskStatus.AI_PROCESSING,
                    reason=f"{submission.number}-hisobot",
                    category=AuditCategory.REVIEW,
                )
    return True


def mark_waiting(submission: Submission) -> None:
    """The AI is unavailable: the report goes back to the queue (a reviewer may still decide)."""
    with transaction.atomic():
        task = Task.objects.select_for_update().get(pk=submission.task_id)
        changed = Submission.objects.filter(pk=submission.pk, status=Submission.Status.PROCESSING).update(
            status=Submission.Status.QUEUED
        )
        if changed and task.status == TaskStatus.AI_PROCESSING:
            task.status = TaskStatus.SUBMITTED
            task.save(update_fields=["status", "updated_at"])


def apply_ai_result(submission: Submission, decision: str, comment: str, *, summary: str = "", source=None) -> bool:
    """Apply the automatic conclusion. False when a person has already decided."""
    with transaction.atomic():
        task = Task.objects.select_for_update().get(pk=submission.task_id)
        locked = Submission.objects.select_for_update().get(pk=submission.pk)
        if locked.status != Submission.Status.PROCESSING or task.status in CLOSED_STATUSES:
            return False
        if decision == ReviewDecision.Decision.APPROVED:
            from apps.monitoring.progress import automatic_approval_problem

            if problem := automatic_approval_problem(task):
                decision, comment = ReviewDecision.Decision.MANUAL_REVIEW, f"{comment} {problem}".strip()
        delay = current_delay(task)
        _apply(task, locked, decision, source=source or ReviewDecision.Source.AI, comment=comment, summary=summary)
        task.save()
        if delay:
            delay.save()
    return True


def can_review(user: User, task: Task) -> bool:
    try:
        _review_actor(user, task)
    except WorkflowForbidden:
        return False
    return True


def _review_actor(user: User, task: Task) -> Actor:
    # Nobody checks their own work, not even through a delegated authority.
    if user.pk == task.executor_id:
        raise WorkflowForbidden("O'z hisobotingizni tekshira olmaysiz.")
    return resolve_actor(
        user,
        task,
        lambda p: has_permission(p, Perm.REVIEW_EVIDENCE) and p.pk != task.executor_id,
        "Hisobotni tekshirishga ruxsat yo'q.",
    )


def decide(user: User, submission: Submission, decision: str, comment: str) -> Submission:
    """A reviewer approves or rejects a waiting report."""
    comment = (comment or "").strip()
    actor = _review_actor(user, submission.task)
    if submission.submitted_by_id == user.pk:
        raise WorkflowForbidden("O'z hisobotingizni tekshira olmaysiz.")
    if decision == ReviewDecision.Decision.REJECTED and not comment:
        raise WorkflowError("Rad etish sababini yozing.")
    with transaction.atomic():
        task = Task.objects.select_for_update().get(pk=submission.task_id)
        locked = Submission.objects.select_for_update().get(pk=submission.pk)
        if locked.status not in OPEN_SUBMISSIONS or task.status in CLOSED_STATUSES:
            raise WorkflowError("Bu hisobot bo'yicha qaror allaqachon qabul qilingan.", 409)
        if decision == ReviewDecision.Decision.APPROVED:
            _require_protocol(task)
        delay = current_delay(task)
        _apply(task, locked, decision, source=ReviewDecision.Source.HUMAN, comment=comment, actor=actor)
        task.save()
        if delay:
            delay.save()
    return locked


def visible_submissions(user: User) -> QuerySet[Submission]:
    from .services import visible_tasks

    return Submission.objects.filter(task__in=visible_tasks(user))


def review_queue(user: User) -> QuerySet[Submission]:
    """Reports ``user`` may decide on now."""
    query = Q(pk__in=[])
    for principal in principals_for(user):
        if has_permission(principal, Perm.REVIEW_EVIDENCE):
            tasks = Task.objects.filter(principal_visibility(principal) or Q()).exclude(executor=principal)
            query |= Q(task__in=tasks)
    return (
        Submission.objects.filter(query, status__in=OPEN_SUBMISSIONS)
        .exclude(task__executor=user)
        .exclude(submitted_by=user)
    )


def reopen_waiting(minutes: int = 0) -> None:
    """Try waiting jobs again soon, e.g. after the AI settings were changed."""
    from apps.ai.models import AIJob

    AIJob.objects.filter(status=AIJob.Status.WAITING).update(run_after=_now() + timedelta(minutes=minutes))


__all__ = [
    "apply_ai_result",
    "auto_submit_due",
    "can_review",
    "decide",
    "mark_processing",
    "mark_waiting",
    "review_queue",
    "start_from_telegram",
    "submit",
    "visible_submissions",
]
