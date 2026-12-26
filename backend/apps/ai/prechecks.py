"""Free local checks done before (and regardless of) any paid AI call."""

from datetime import datetime, timedelta

from django.utils import timezone

from apps.tasks.models import Submission, TaskDocument

from .extract import fingerprint

NEAR_DISTANCE = 4  # of 64 bits
NEAR_WINDOW_DAYS = 365


def _place(task) -> tuple:
    return (task.mahalla_id, task.organization_id)


def _duplicate_flag(document: TaskDocument, other: TaskDocument, exact: bool) -> dict:
    same_place = _place(document.task) == _place(other.task)
    kind = "Xuddi shu fayl" if exact else "Juda o'xshash rasm"
    where = "avval boshqa topshiriqda ishlatilgan" if same_place else "boshqa mahalla yoki tashkilot ham yuborgan"
    return {
        "code": "duplicate" if exact else "near_duplicate",
        "text": f"{kind} {where}.",
        # Shown only to people who may open that task (see serializers).
        "other_task": str(other.task_id),
        "other_number": other.task.number,
    }


def _exact(document: TaskDocument) -> TaskDocument | None:
    return (
        TaskDocument.objects.filter(checksum=document.checksum)
        .exclude(task_id=document.task_id)
        .select_related("task")
        .order_by("uploaded_at")
        .first()
    )


def _near(document: TaskDocument) -> TaskDocument | None:
    if not document.phash:
        return None
    value = int(document.phash, 16)
    since = timezone.now() - timedelta(days=NEAR_WINDOW_DAYS)
    candidates = (
        TaskDocument.objects.filter(uploaded_at__gte=since)
        .exclude(phash="")
        .exclude(task_id=document.task_id)
        .values_list("pk", "phash")
    )
    match = next(
        (pk for pk, other in candidates.iterator() if (value ^ int(other, 16)).bit_count() <= NEAR_DISTANCE), None
    )
    return TaskDocument.objects.select_related("task").get(pk=match) if match else None


def _shared_protocol(document: TaskDocument, other: TaskDocument) -> bool:
    from apps.monitoring.models import ProtocolFile

    return (
        _place(document.task) == _place(other.task)
        and ProtocolFile.objects.filter(
            checksum=document.checksum, protocol__recognized=True, protocol__items__confirmed=True
        ).exists()
    )


def _old_photo(document: TaskDocument) -> dict | None:
    taken = document.metadata.get("taken_at")
    if not taken:
        return None
    moment = datetime.fromisoformat(taken)
    if moment < document.task.created_at - timedelta(days=1):
        return {
            "code": "old_photo",
            "text": f"Rasm topshiriqdan oldin olingan: {timezone.localtime(moment):%d.%m.%Y %H:%M}.",
        }
    return None


def run(submission: Submission) -> dict[str, list[dict]]:
    """Suspicion flags by document id. Any flag sends the report to a person."""
    flags: dict[str, list[dict]] = {}
    seen: dict[str, str] = {}
    for document in submission.documents.select_related("task").order_by("uploaded_at"):
        fingerprint(document)
        found: list[dict] = []
        if document.checksum in seen:
            found.append({"code": "repeated", "text": f"Bu fayl hisobotda ikki marta bor ({seen[document.checksum]})."})
        seen.setdefault(document.checksum, document.name)
        exact = _exact(document)
        if exact and _shared_protocol(document, exact):
            pass  # one meeting of the same mahalla may prove several tasks
        elif exact:
            found.append(_duplicate_flag(document, exact, True))
        elif near := _near(document):
            found.append(_duplicate_flag(document, near, False))
        if old := _old_photo(document):
            found.append(old)
        if document.metadata.get("unreadable"):
            found.append({"code": "unreadable", "text": "Rasm fayli ochilmadi."})
        flags[str(document.pk)] = found
    return flags
