"""Archive of approved tasks: a frozen record that later edits cannot change."""

from django.db.models import Q, QuerySet
from django.utils import timezone

from apps.core.permissions import Perm, has_permission

from .models import ArchiveRecord, Submission, Task


def _iso(value) -> str | None:
    return value.isoformat() if value else None


def _analysis_snapshot(submission: Submission | None) -> dict | None:
    if submission is None:
        return None
    analysis = submission.analyses.filter(status="SUCCESS").order_by("-created_at").first()
    if analysis is None:
        return None
    return {
        "provider": analysis.provider,
        "model": analysis.model,
        "confidence": analysis.confidence,
        "decision": analysis.decision,
        "summary": analysis.summary,
        "criteria": analysis.criteria,
        "files": analysis.files,
    }


def build_snapshot(task: Task, submission: Submission | None = None) -> dict:
    documents = list(submission.documents.all()) if submission else task.current_documents()
    messages = {m.document_id: m for m in task.telegram_messages.exclude(document=None)}
    submissions = task.submissions.prefetch_related("decisions").order_by("number")
    return {
        "number": task.number,
        "batch": task.batch.number if task.batch else None,
        "title": task.title,
        "description": task.description,
        "direction": task.direction.name,
        "mahalla": task.mahalla.name if task.mahalla else None,
        "organization": task.organization.name if task.organization else None,
        "executor": task.executor.full_name,
        "creator": task.creator.full_name,
        "created_at": _iso(task.created_at),
        "due_at": _iso(task.due_at),
        "report_text": submission.text if submission else task.report_text,
        "submitted_by": submission.submitted_by_name if submission else None,
        "submitted_at": _iso(submission.created_at) if submission else None,
        "files": [
            {
                "id": str(document.pk),
                "name": document.name,
                "mime_type": document.mime_type,
                "size": document.size,
                "checksum": document.checksum,
                "uploaded_by": document.uploaded_by_name,
                "uploaded_at": _iso(document.uploaded_at),
                "telegram": (
                    {
                        "chat_id": messages[document.pk].chat_id,
                        "message_id": messages[document.pk].message_id,
                        "user_id": messages[document.pk].telegram_user_id,
                    }
                    if document.pk in messages
                    else None
                ),
            }
            for document in documents
        ],
        "ai": _analysis_snapshot(submission),
        "history": [
            {
                "report": item.number,
                "submitted_by": item.submitted_by_name,
                "submitted_at": _iso(item.created_at),
                "decisions": [
                    {
                        "source": decision.source,
                        "decision": decision.decision,
                        "reviewer": decision.reviewer_name,
                        "comment": decision.comment,
                        "at": _iso(decision.created_at),
                    }
                    for decision in item.decisions.all()
                ],
            }
            for item in submissions
        ],
        "signatures": [
            {"signer": item.signer_name, "stage": item.stage, "at": _iso(item.signed_at)}
            for item in task.signatures.all()
            if item.round == task.approval_round
        ],
    }


def archive_task(
    task: Task, *, approver, approver_name: str, source: str, summary: str, submission: Submission | None = None
) -> ArchiveRecord:
    """Create the record, or refresh it when a signed task was reopened and completed again."""
    record, _ = ArchiveRecord.objects.update_or_create(
        task=task,
        defaults={
            "direction": task.direction,
            "approved_by": approver,
            "approved_by_name": approver_name,
            "source": source,
            "approved_at": task.completed_at or timezone.now(),
            "summary": summary,
            "snapshot": build_snapshot(task, submission),
        },
    )
    return record


def visible_archive(user) -> QuerySet[ArchiveRecord]:
    from .services import visible_tasks

    # Re-signing after a new file reopens a task; until then its record is not final.
    return ArchiveRecord.objects.filter(Q(task__in=visible_tasks(user)), task__status="COMPLETED")


def can_open_archive(user) -> bool:
    return any(
        has_permission(user, perm)
        for perm in (Perm.VIEW_ALL_TASKS, Perm.VIEW_DIRECTION_TASKS, Perm.VIEW_UNIT_TASKS, Perm.ACCEPT_TASK)
    )
