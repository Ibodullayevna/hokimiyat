"""Bayonnomalar: read the text, match its items with active tasks, update ``Task.has_protocol``.

Reading order: text layer of PDF/DOCX → AI vision → Tesseract on our own server. A link counts only
when it is confirmed: by the task number in the text, by a confident AI match, by the sender for a
document recognized as a protocol, or by a reviewer.
"""

from __future__ import annotations

import logging
import re
from decimal import Decimal
from pathlib import Path

from django.conf import settings
from django.db import transaction
from django.db.models import Q, Sum
from django.utils import timezone

from apps.ai import ocr, service
from apps.ai.extract import Unreadable, extract
from apps.ai.models import AICall, AISettings
from apps.ai.pipeline import _clean
from apps.ai.providers.base import BadOutput, ImagePart, PdfPart, ProviderNotReady, ProviderUnavailable, TextPart
from apps.audit.models import AuditCategory
from apps.bot.events import _e
from apps.core.exceptions import WorkflowError
from apps.tasks import services as task_services
from apps.tasks.models import CLOSED_STATUSES, EXECUTION_STATUSES, Task, TaskDocument, TaskStatus

from . import prompts, replies
from .candidates import active_tasks
from .models import Intake, IntakeFile, Protocol, ProtocolFile, ProtocolItem

logger = logging.getLogger(__name__)

Status, LinkedBy = Protocol.Status, ProtocolItem.LinkedBy
WORDS_RE = re.compile(r"bayon\s*nom|баён\s*нома|баённома|протокол|\bprotokol", re.IGNORECASE)
# OCR reads the Latin T as the Cyrillic letter that looks the same
NUMBER_RE = re.compile(r"\b[TТ]\s?[-–—]\s?(\d{5,})\b", re.IGNORECASE)
DIGITS_RE = re.compile(r"\d+(?:[.,]\d+)?")
READABLE = {".pdf", ".docx"}
IMAGES = {".jpg", ".jpeg", ".png", ".heic"}


# ---------------------------------------------------------------------------
# Arrival
# ---------------------------------------------------------------------------
def looks_like_protocol(document, *, scans: bool) -> bool:
    """Decided on our server without any AI. ``scans``: a protocol is awaited, so textless PDFs count too."""
    if Path(document.name).suffix.lower() not in READABLE:
        return False
    if WORDS_RE.search(document.name):
        return True
    try:
        parts = extract(document).parts
    except (Unreadable, FileNotFoundError):
        return False
    text = "\n".join(part.text for part in parts if isinstance(part, TextPart))
    return bool(WORDS_RE.search(text[:3000])) if text else scans


def from_intake(intake: Intake, files: list[IntakeFile]) -> Protocol:
    with transaction.atomic():
        protocol, created = Protocol.objects.get_or_create(
            intake=intake,
            defaults={
                "group": intake.group,
                "mahalla": intake.mahalla,
                "uploaded_by": intake.sender,
                "hint_task": intake.hint_task,
            },
        )
        known = set(protocol.files.values_list("checksum", flat=True))
        for item in files:
            item.verdict = IntakeFile.Verdict.PROTOCOL
            item.save(update_fields=["verdict"])
            if item.document.checksum not in known:
                ProtocolFile.objects.create(
                    protocol=protocol, inbox_document=item.document, checksum=item.document.checksum
                )
                if not created:
                    protocol.status = Status.QUEUED
                    protocol.save(update_fields=["status", "updated_at"])
    return protocol


def from_document(document: TaskDocument, user=None) -> Protocol | None:
    """A PDF or Word file uploaded to a task that needs a protocol is read as one."""
    task = document.task
    if not task.requires_protocol or Path(document.name).suffix.lower() not in READABLE:
        return None
    if ProtocolFile.objects.filter(task_document__task=task, checksum=document.checksum).exists():
        return None
    return _create_for(document, user, status=Status.QUEUED)


def _create_for(document: TaskDocument, user, **fields) -> Protocol:
    protocol = Protocol.objects.create(
        mahalla=document.task.mahalla, group=None, uploaded_by=user, hint_task=document.task, **fields
    )
    ProtocolFile.objects.create(protocol=protocol, task_document=document, checksum=document.checksum)
    return protocol


# ---------------------------------------------------------------------------
# Reading (worker)
# ---------------------------------------------------------------------------
def process(protocol: Protocol) -> None:
    try:
        _process(protocol)
    except (ProviderUnavailable, BadOutput) as exc:
        if not protocol.retry(str(exc)):
            _by_words(protocol, _candidates(protocol))
    except Exception as exc:  # noqa: BLE001
        logger.exception("Bayonnomada xato: %s", protocol.pk)
        if not protocol.retry(f"Ichki xato: {exc!r}"):
            _tell(protocol, "failed", "⚠️ Bayonnomani o'qib bo'lmadi. U tizimda saqlandi, xodim ko'rib chiqadi.")


def _tell(protocol: Protocol, what: str, text: str, **kwargs) -> None:
    if protocol.intake and protocol.group:
        replies.say(
            protocol.group,
            f"protocol:{protocol.pk}:{what}",
            text,
            reply_to=protocol.intake.message_id,
            **kwargs,
        )


def _candidates(protocol: Protocol) -> list[Task]:
    """Active tasks of the same mahalla."""
    if protocol.intake:
        tasks = active_tasks(protocol.intake.sender, protocol.intake.group)
    elif protocol.mahalla_id and protocol.hint_task:
        tasks = Task.objects.filter(
            mahalla_id=protocol.mahalla_id, direction_id=protocol.hint_task.direction_id
        ).exclude(status__in=CLOSED_STATUSES)
    else:
        tasks = Task.objects.filter(pk=protocol.hint_task_id)
    return list(tasks.select_related("mahalla", "group").order_by("due_at")[:40])


def _repeat(protocol: Protocol) -> bool:
    """The same protocol file already proves tasks of another mahalla."""
    return (
        ProtocolItem.objects.filter(confirmed=True, protocol__files__checksum__in=protocol.files.values("checksum"))
        .exclude(protocol=protocol)
        .exclude(protocol__mahalla=protocol.mahalla)
        .exists()
    )


def _ai_problem(candidates: list[Task]) -> str:
    config = AISettings.load()
    if not config.enabled:
        return "AI o'chirilgan."
    if any(task.is_confidential for task in candidates):
        return "Mahallada maxfiy topshiriq bor."
    return service.not_ready_reason(config)


def _process(protocol: Protocol) -> None:
    if _repeat(protocol):
        protocol.recognized = False
        protocol.finish(Status.REJECTED, "Bu bayonnomani boshqa mahalla yuborgan.")
        _tell(protocol, "duplicate", "♻️ Bu bayonnomani avval boshqa mahalla yuborgan, qabul qilinmadi.")
        return
    candidates = _candidates(protocol)
    if not candidates:
        protocol.finish(Status.REJECTED, "Faol topshiriq yo'q")
        _tell(protocol, "none", "ℹ️ Mahallangizda bayonnoma kerak bo'lgan faol topshiriq yo'q.")
        return
    use_ai = not _ai_problem(candidates)
    parts = _read(protocol, local=not use_ai or settings.OCR_ENGINE == "local")
    protocol.save()
    if use_ai and parts:
        _with_ai(protocol, parts, candidates)
    else:
        _by_words(protocol, candidates)


def _read(protocol: Protocol, *, local: bool) -> list:
    """Parts for the model; everything that is text is also kept in ``protocol.text``."""
    parts, texts, method = [], [], Protocol.Method.TEXT
    for item in protocol.files.select_related("inbox_document", "task_document"):
        try:
            extracted = extract(item.source)
        except (Unreadable, FileNotFoundError) as exc:
            logger.info("Bayonnoma fayli o'qilmadi (%s): %s", item.pk, exc)
            continue
        for part in extracted.parts:
            if isinstance(part, (ImagePart, PdfPart)):
                if not local:
                    parts.append(part)
                    method = Protocol.Method.AI
                    continue
                pages = ocr.pdf_pages(part.data) if isinstance(part, PdfPart) else [part.data]
                method = Protocol.Method.OCR
                part = TextPart("\n".join(filter(None, (ocr.image_text(page) for page in pages))))
            if part.text.strip():
                texts.append(part.text.strip())
                parts.append(TextPart(_clean(part.text)))
    protocol.text, protocol.method = "\n\n".join(texts)[:100_000], method
    return parts


def _by_words(protocol: Protocol, candidates: list[Task]) -> None:
    """Without AI: task numbers and the task that was answered are the only links made automatically."""
    if protocol.text:
        protocol.recognized = bool(WORDS_RE.search(protocol.text[:3000]))
    items = []
    if protocol.recognized:
        by_number = {task.number: task for task in candidates}
        for line in filter(str.strip, protocol.text.splitlines()):
            for number in dict.fromkeys(f"T-{digits}" for digits in NUMBER_RE.findall(line)):
                if number in by_number:
                    items.append((line.strip(), by_number[number], LinkedBy.NUMBER, None, 100))
        if not items and protocol.hint_task and protocol.hint_task in candidates:
            items.append(("Bayonnoma shu topshiriqqa yuborilgan.", protocol.hint_task, LinkedBy.SENDER, None, None))
    _store(protocol, items)


def _with_ai(protocol: Protocol, parts: list, candidates: list[Task]) -> None:
    try:
        done = service.ask(
            AICall.Purpose.PROTOCOL,
            system=prompts.PROTOCOL_SYSTEM,
            parts=[
                TextPart(prompts.tasks_text(protocol.mahalla, candidates, protocol.hint_task)),
                TextPart("<protocol>"),
                *parts,
                TextPart("</protocol>"),
            ],
            schema=prompts.PROTOCOL_SCHEMA,
            schema_name="protocol",
            use_fallback=protocol.attempts > 0,
        )
    except ProviderNotReady as exc:
        raise ProviderUnavailable(str(exc)) from exc
    data = done.response.data
    try:
        rows = [
            (
                str(row["text"]).strip()[:2000],
                str(row["task_id"]).strip().upper(),
                max(0, min(100, int(row["confidence"]))),
                Decimal(str(row["quantity"])) if row["quantity_stated"] else None,
            )
            for row in data["items"]
        ]
        protocol.recognized = bool(data["is_protocol"])
        protocol.number, protocol.date = str(data["number"])[:64], str(data["date"])[:64]
        protocol.unit_name, protocol.summary = str(data["unit_name"])[:255], str(data["summary"])[:4000]
        other_unit = data["unit_matches"] == "no"
    except (KeyError, TypeError, ValueError, ArithmeticError) as exc:
        raise BadOutput("AI javobi to'liq emas.") from exc
    protocol.model = done.engine.model
    if not protocol.text:
        protocol.text = "\n".join(row[0] for row in rows)

    minimum = AISettings.load().min_confidence
    by_number = {task.number: task for task in candidates}
    items = []
    for text, number, confidence, amount in rows:
        task = by_number.get(number)
        # A number that is not in the band's own text was made up.
        if amount is not None and not (0 < amount < 10**9 and _stated(amount, text)):
            amount = None
        sure = task and protocol.recognized and not other_unit and confidence >= minimum
        items.append((text, task, LinkedBy.AI if sure else "", amount, confidence))
    if other_unit:
        protocol.note = f"Bayonnomada boshqa mahalla yozilgan: {protocol.unit_name}"
    _store(protocol, items)


def _stated(amount: Decimal, text: str) -> bool:
    compact = re.sub(r"(?<=\d)[ \u00a0](?=\d{3}\b)", "", text)
    return amount in {Decimal(found.replace(",", ".")) for found in DIGITS_RE.findall(compact)}


# ---------------------------------------------------------------------------
# Linking
# ---------------------------------------------------------------------------
def _store(protocol: Protocol, items: list[tuple]) -> None:
    """Replace the items and apply the confirmed links. ``linked_by`` empty means only a suggestion."""
    with transaction.atomic():
        protocol.items.all().delete()
        ProtocolItem.objects.bulk_create(
            ProtocolItem(
                protocol=protocol,
                position=position,
                text=text,
                task=task,
                linked_by=linked_by,
                quantity=amount,
                unit=task.unit if task else "",
                confidence=confidence,
                confirmed=bool(linked_by),
            )
            for position, (text, task, linked_by, amount, confidence) in enumerate(items, start=1)
        )
        tasks = list(dict.fromkeys(task for _, task, linked_by, _, _ in items if task and linked_by))
        if tasks:
            _link(protocol, tasks)
            protocol.finish(Status.DONE, "Biriktirildi")
    if tasks:
        _announce(protocol, tasks)
        return

    if protocol.recognized is False:
        protocol.finish(Status.REJECTED, "Bayonnoma ekani aniqlanmadi")
        question = "❓ Bu hujjat bayonnomaga o'xshamadi. Oddiy dalil bo'lsa, topshirig'ini tanlang."
    else:
        protocol.finish(Status.CONFIRM, protocol.note or "Topshiriq aniq emas")
        question = "❓ Bayonnoma qaysi topshiriq bo'yicha? Bittasini bosing."
    suggested = [task for _, task, _, _, _ in items if task]
    choices = list(dict.fromkeys([*suggested, *_candidates(protocol)]))
    _tell(protocol, "ask", question, buttons=replies.choice_buttons("p", protocol.intake_id, choices))


def _link(protocol: Protocol, tasks: list[Task]) -> None:
    """Attach the files to the first task that can take them and refresh every linked task."""
    for index, task in enumerate(tasks):
        if index == 0:
            _attach_files(protocol, task)
        refresh(task)
        task_services.record_event(
            task,
            None,
            "Bayonnoma biriktirildi",
            reason=f"{protocol.number or 'raqamsiz'} {protocol.date}".strip(),
            category=AuditCategory.DOCUMENT,
        )


def _attach_files(protocol: Protocol, task: Task) -> None:
    for item in protocol.files.select_related("inbox_document"):
        document = item.inbox_document
        if document is None or document.attached_task_id:
            continue
        try:
            with transaction.atomic():
                stored = task_services.attach_from_group(document, task, sender_telegram_id=document.sender_telegram_id)
            item.task_document = stored
            item.save(update_fields=["task_document"])
        except WorkflowError as exc:
            # E.g. the report is already under review: the protocol itself still proves the task.
            logger.info("Bayonnoma fayli topshiriqqa qo'shilmadi (%s): %s", task.number, exc.message)
            document.attached_task, document.attached_at = task, timezone.now()
            document.save(update_fields=["attached_task", "attached_at", "updated_at"])


def refresh(task: Task) -> None:
    """Recount ``has_protocol`` and the quantity stated by protocols."""
    with transaction.atomic():
        locked = Task.objects.select_for_update().get(pk=task.pk)
        proven = locked.protocol_items.filter(confirmed=True)
        # Two protocols may describe the same work, so the largest one counts, not their sum.
        amounts = proven.exclude(quantity=None).order_by().values("protocol").annotate(total=Sum("quantity"))
        locked.has_protocol = proven.exists()
        locked.protocol_qty = max((row["total"] for row in amounts), default=None)
        if locked.has_protocol and locked.status in EXECUTION_STATUSES:
            task_services.schedule_auto_submit(locked)
        locked.save()
    for field in ("has_protocol", "protocol_qty"):
        setattr(task, field, getattr(locked, field))


def _announce(protocol: Protocol, tasks: list[Task]) -> None:
    name = " ".join(filter(None, [f"№{protocol.number}" if protocol.number else "", protocol.date]))
    lines = [f"📄 Bayonnoma {_e(name)} qabul qilindi.".replace("  ", " ")]
    fresh = Task.objects.select_related("mahalla").filter(pk__in=[task.pk for task in tasks]).order_by("sequence")
    for task in fresh:
        lines += ["", replies.title(task), *replies.state_lines(task)]
    only = fresh[0] if len(fresh) == 1 else None
    _tell(protocol, "result", "\n".join(lines), task=only, buttons=replies.submit_buttons(only) if only else None)


def confirm_by_sender(intake: Intake, telegram_id: str, sequence: int) -> tuple[str, Task | None]:
    """The sender pressed a button under a protocol question."""
    with transaction.atomic():
        protocol = Protocol.objects.select_for_update().get(intake=intake)
        if intake.sender_telegram_id != str(telegram_id):
            raise WorkflowError("Topshiriqni hujjatni yuborgan rais tanlaydi.", 403)
        if protocol.status not in {Status.CONFIRM, Status.REJECTED} or protocol.items.filter(confirmed=True).exists():
            raise WorkflowError("Bu savolga allaqachon javob berilgan.", 409)
        if protocol.files.filter(inbox_document__attached_task__isnull=False).exists():
            raise WorkflowError("Bu savolga allaqachon javob berilgan.", 409)
        if not sequence:
            protocol.finish(Status.REJECTED, "Yuboruvchi: hech biri")
            text = "✖️ Hujjat hech qaysi topshiriqqa biriktirilmadi. Xodim uni «Saralanmagan» bo'limida ko'radi."
            return text, None
        task = next((t for t in _candidates(protocol) if t.sequence == sequence), None)
        if task is None:
            raise WorkflowError("Bu topshiriq hozir fayl qabul qilmaydi.")
        # The sender says which task it is, but only a recognized protocol counts as one: otherwise
        # any file could be passed off as a protocol.
        recognized = protocol.recognized is True and not protocol.note.startswith("Bayonnomada boshqa mahalla")
        _prove(protocol, task, LinkedBy.SENDER, "Bayonnoma shu topshiriqqa yuborilgan.", confirmed=recognized)
        if recognized:
            _link(protocol, [task])
            protocol.finish(Status.DONE, "Yuboruvchi tanladi")
        else:
            _attach_files(protocol, task)
            if protocol.status == Status.CONFIRM:
                protocol.finish(Status.CONFIRM, protocol.note or "Tekshiruvchi tasdig'i kutilmoqda")
    task = Task.objects.select_related("mahalla").get(pk=task.pk)
    lines = [f"📄 {replies.title(task)}: hujjat biriktirildi.", *replies.state_lines(task)]
    if not recognized:
        lines.append("Bayonnoma ekanini tekshiruvchi xodim tasdiqlaydi.")
    return "\n".join(lines), task


def _prove(protocol: Protocol, task: Task, linked_by: str, text: str, *, confirmed: bool) -> None:
    """Link by a person: the band the AI had suggested for the task, or a new line."""
    if protocol.items.filter(task=task).update(confirmed=confirmed, linked_by=linked_by):
        return
    ProtocolItem.objects.create(
        protocol=protocol,
        position=protocol.items.count() + 1,
        text=protocol.summary or text,
        task=task,
        linked_by=linked_by,
        confirmed=confirmed,
    )


def mark_document(document: TaskDocument, reviewer) -> Protocol:
    """A reviewer says that this file of the task is its protocol."""
    with transaction.atomic():
        known = ProtocolFile.objects.filter(task_document=document).select_related("protocol").first()
        protocol = known.protocol if known else _create_for(document, reviewer, status=Status.CONFIRM)
        confirm(protocol, document.task)
    return protocol


def confirm(protocol: Protocol, task: Task) -> None:
    """A reviewer confirms that the protocol proves the task."""
    with transaction.atomic():
        _prove(protocol, task, LinkedBy.REVIEWER, "Tekshiruvchi tasdiqlagan bayonnoma.", confirmed=True)
        protocol.recognized = True
        protocol.finish(Status.DONE, "Tekshiruvchi tasdiqladi")
        refresh(task)


def reject(protocol: Protocol, task: Task) -> None:
    """A reviewer says that it does not prove the task."""
    if task.status == TaskStatus.COMPLETED:
        raise WorkflowError("Yakunlangan topshiriqning bayonnomasini olib tashlab bo'lmaydi.")
    with transaction.atomic():
        protocol.items.filter(task=task).update(confirmed=False, task=None, linked_by="")
        if not protocol.items.filter(confirmed=True).exists():
            if protocol.hint_task_id == task.pk:
                protocol.hint_task = None
            protocol.finish(Status.REJECTED, "Tekshiruvchi rad etdi")
        refresh(task)


def for_task(task: Task):
    """Protocols shown on the task page: linked, suggested or uploaded to it."""
    return (
        Protocol.objects.filter(Q(items__task=task) | Q(hint_task=task))
        .distinct()
        .prefetch_related("items", "files__inbox_document", "files__task_document")
        .order_by("created_at")
    )
