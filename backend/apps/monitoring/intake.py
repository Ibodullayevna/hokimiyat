"""Group photos and documents → the right task of the right mahalla, without the sender doing anything.

    from_user.id → mahalla → repeated files out → AI picks the task and filters → attach or ask

The sender is asked with buttons whenever the AI is unsure, disagrees with the message that was
answered, or may not be used. No transaction is open during a paid call, and its answer is stored
before it is applied, so a restart never pays twice.
"""

from __future__ import annotations

import logging
from datetime import timedelta
from decimal import Decimal
from pathlib import Path

from django.db import transaction
from django.db.models import F
from django.db.models.functions import Coalesce
from django.utils import timezone

from apps.ai import service
from apps.ai.extract import Unreadable, extract
from apps.ai.models import AICall, AISettings
from apps.ai.pipeline import _clean
from apps.ai.providers.base import BadOutput, ProviderNotReady, ProviderUnavailable, TextPart
from apps.bot import messages
from apps.bot.events import _e
from apps.core.exceptions import WorkflowError
from apps.organization.models import TelegramGroup
from apps.tasks import services as task_services
from apps.tasks.models import Task

from . import prompts, protocols, replies
from .candidates import active_tasks, mahalla_of, open_tasks
from .fingerprints import Search
from .models import Intake, IntakeFile, ProtocolFile

logger = logging.getLogger(__name__)

ALBUM_WAIT = timedelta(seconds=6)  # the files of one album arrive as separate messages
Status, Verdict = Intake.Status, IntakeFile.Verdict


# ---------------------------------------------------------------------------
# Receiving (called by the bot service)
# ---------------------------------------------------------------------------
def receive(group: TelegramGroup, sender, file, data: dict, hint: Task | None) -> Intake:
    """Store one file and put its album into the queue. Repeating the same message changes nothing."""
    if known := _received(data):
        return known

    with transaction.atomic():
        intake = _album(group, sender, data)
        # The same message may have been stored by a parallel request while this one waited for the row.
        if known := _received(data):
            if known != intake and not intake.files.exists():
                intake.delete()
            return known
        if (file.content_type or "").startswith("image/"):
            # Phones give every photo the same name, and a task keeps only the latest file of a name.
            name = Path(file.name)
            file.name = f"{name.stem}_{data['message_id']}{name.suffix}"
        document = task_services.receive_inbox_document(
            file,
            sender_name=sender.full_name,
            sender_telegram_id=data["sender_telegram_id"],
            direction=group.direction,
            group=group,
            chat_id=data["chat_id"],
            message_id=data["message_id"],
            media_group_id=data["media_group_id"],
            caption=data["caption"],
        )
        messages.log_message(
            chat_id=data["chat_id"],
            message_id=data["message_id"],
            sender_id=data["sender_telegram_id"],
            sender_name=data["sender_name"],
            media_group_id=data["media_group_id"],
            text=data["caption"],
            sent_at=data.get("sent_at"),
            inbox_document=document,
        )
        IntakeFile.objects.create(intake=intake, document=document)
        intake.run_after = timezone.now() + (ALBUM_WAIT if data["media_group_id"] else timedelta())
        intake.message_id = min(intake.message_id, data["message_id"])
        intake.caption = intake.caption or data["caption"]
        intake.hint_task = intake.hint_task or hint
        intake.save()
    return intake


def _received(data: dict) -> Intake | None:
    known = messages.seen(data["chat_id"], data["message_id"])
    if known and known.inbox_document and hasattr(known.inbox_document, "intake_file"):
        return known.inbox_document.intake_file.intake
    return None


def _album(group: TelegramGroup, sender, data: dict) -> Intake:
    """The locked queue row of this album. A file that comes after its album was taken gets a new row."""
    defaults = {
        "group": group,
        "message_id": data["message_id"],
        "sender": sender,
        "sender_telegram_id": data["sender_telegram_id"],
        "mahalla": mahalla_of(sender),
        # Not taken before the file itself is stored.
        "run_after": timezone.now() + ALBUM_WAIT,
    }
    single = f"{data['chat_id']}:m{data['message_id']}"
    key = f"{data['chat_id']}:a{data['media_group_id']}" if data["media_group_id"] else single
    for candidate in dict.fromkeys([key, single]):
        Intake.objects.get_or_create(key=candidate, defaults=defaults)
        intake = Intake.objects.select_for_update().get(key=candidate)
        if intake.status == Status.QUEUED and not intake.attempts:
            return intake
    return intake


# ---------------------------------------------------------------------------
# Processing (called by the worker)
# ---------------------------------------------------------------------------
def process(intake: Intake) -> None:
    try:
        _process(intake)
    except (ProviderUnavailable, BadOutput) as exc:
        if not intake.retry(str(exc)):
            ask(intake, "AI javob bermadi.")
    except Exception as exc:  # noqa: BLE001 — a file must never disappear silently
        logger.exception("Guruh materialida xato: %s", intake.pk)
        if not intake.retry(f"Ichki xato: {exc!r}"):
            _tell(intake, "failed", "⚠️ Faylni qayta ishlab bo'lmadi. U tizimda saqlandi, xodim ko'rib chiqadi.")


def _tell(intake: Intake, what: str, text: str, **kwargs) -> None:
    replies.say(intake.group, f"intake:{intake.pk}:{what}", text, reply_to=intake.message_id, **kwargs)


def _process(intake: Intake) -> None:
    tasks = open_tasks(intake.sender, intake.group)
    if intake.hint_task and intake.hint_task not in tasks:
        intake.hint_task = None
    _drop_repeats(intake)
    files = _unsorted(intake)
    if not files:
        reasons = " ".join(dict.fromkeys(item.reason for item in _files(intake, Verdict.DUPLICATE)))
        intake.finish(Status.REJECTED, reasons)
        _tell(intake, "duplicate", f"♻️ Qabul qilinmadi. {_e(reasons)} Yangi rasm yuboring.")
        return
    if not intake.result and _take_protocols(intake, files):
        files = _unsorted(intake)
        if not files:
            return
    if not tasks:
        intake.finish(Status.REJECTED, "Ochiq topshiriq yo'q")
        _tell(
            intake,
            "none",
            "ℹ️ Hozir mahallangizda fayl kutayotgan ochiq topshiriq yo'q. "
            "Yangi topshiriq bo'lsa, avval uni ilovada qabul qiling.",
        )
        return

    if not intake.result:
        if _not_allowed(tasks):
            _without_ai(intake, files)
            return
        _ask_ai(intake, files, tasks)
    _apply(intake, files, tasks)


def _files(intake: Intake, *verdicts) -> list[IntakeFile]:
    return list(intake.files.filter(verdict__in=verdicts).select_related("document"))


def _unsorted(intake: Intake) -> list[IntakeFile]:
    """Files still to be attached. After a restart the stored AI answer is applied to the same files again."""
    if intake.result:
        asked = {row["file_id"] for row in intake.result["files"]}
        return [item for item in intake.files.select_related("document") if f"F{item.pk}" in asked]
    return _files(intake, Verdict.PENDING, Verdict.ACCEPTED)


def _drop_repeats(intake: Intake) -> None:
    search = Search(intake)
    for item in _files(intake, Verdict.PENDING):
        if item.document.attached_task_id:
            continue
        earlier = search.find(item.document)
        if earlier and earlier.same_place and _is_known_protocol(item.document):
            continue  # one meeting may prove several tasks, so its protocol may be sent again
        if earlier:
            item.verdict, item.reason = Verdict.DUPLICATE, earlier.text
            item.save(update_fields=["verdict", "reason"])


def _is_known_protocol(document) -> bool:
    return ProtocolFile.objects.filter(checksum=document.checksum, protocol__recognized=True).exists()


def _take_protocols(intake: Intake, files: list[IntakeFile]) -> bool:
    """PDF and Word files that read like a protocol go to the protocol queue at once."""
    wanted = active_tasks(intake.sender, intake.group).filter(requires_protocol=True, has_protocol=False).exists()
    found = [item for item in files if protocols.looks_like_protocol(item.document, scans=wanted)]
    if not found:
        return False
    protocols.from_intake(intake, found)
    if len(found) == len(files):
        intake.finish(Status.DONE, "Bayonnoma sifatida o'qilmoqda")
    return True


def _not_allowed(tasks: list[Task]) -> str:
    """Why the AI may not look at these files; empty when it may."""
    config = AISettings.load()
    if not config.enabled:
        return "AI o'chirilgan."
    # Any of the files could belong to the confidential one.
    if any(task.is_confidential for task in tasks):
        return "Mahallada maxfiy topshiriq bor."
    return service.not_ready_reason(config)


def _without_ai(intake: Intake, files: list[IntakeFile]) -> None:
    _accept(files)
    if intake.hint_task:
        attach(intake, intake.hint_task)
    else:
        ask(intake)


def _accept(files: list[IntakeFile]) -> None:
    for item in files:
        item.verdict = Verdict.ACCEPTED
        item.save(update_fields=["verdict"])


def _ask_ai(intake: Intake, files: list[IntakeFile], tasks: list[Task]) -> None:
    parts = [TextPart(prompts.tasks_text(intake.mahalla, tasks, intake.hint_task)), TextPart("<files>")]
    if caption := prompts.caption_text(intake.caption):
        parts.append(TextPart(caption))
    readable = 0
    for item in files:
        name = _clean(item.document.name).replace('"', " ")
        parts.append(TextPart(f'<file id="F{item.pk}" name="{name}">'))
        try:
            extracted = extract(item.document)
            parts += [TextPart(_clean(p.text)) if isinstance(p, TextPart) else p for p in extracted.parts]
            readable += 1
        except (Unreadable, FileNotFoundError):
            parts.append(TextPart("(Fayl ochilmadi)"))
        parts.append(TextPart("</file>"))
    parts.append(TextPart("</files>"))
    if not readable:
        raise BadOutput("Fayllar ochilmadi.")
    try:
        done = service.ask(
            AICall.Purpose.INTAKE,
            system=prompts.INTAKE_SYSTEM,
            parts=parts,
            schema=prompts.INTAKE_SCHEMA,
            schema_name="group_files",
            use_fallback=intake.attempts > 0,
        )
    except ProviderNotReady as exc:
        raise ProviderUnavailable(str(exc)) from exc
    _check(done.response.data, files)
    intake.result, intake.model = done.response.data, done.engine.model
    intake.save(update_fields=["result", "model", "updated_at"])


def _check(data: dict, files: list[IntakeFile]) -> None:
    """The answer must cover exactly what was asked."""
    try:
        answered = {row["file_id"] for row in data["files"]}
        int(data["confidence"])
        Decimal(str(data["estimated_qty"]))
        complete = {"task_id", "qty_visible", "reason"} <= data.keys() and all(
            isinstance(row["is_valid_evidence"], bool) and row["kind"] and "reason" in row for row in data["files"]
        )
    except (KeyError, TypeError, ValueError, ArithmeticError) as exc:
        raise BadOutput("AI javobi to'liq emas.") from exc
    if not complete:
        raise BadOutput("AI javobi to'liq emas.")
    if answered != {f"F{item.pk}" for item in files}:
        raise BadOutput("AI barcha fayllar bo'yicha javob bermadi.")


def _apply(intake: Intake, files: list[IntakeFile], tasks: list[Task]) -> None:
    data = intake.result
    minimum = AISettings.load().min_confidence
    confidence = max(0, min(100, int(data["confidence"])))
    chosen = next((task for task in tasks if task.number == str(data["task_id"]).strip().upper()), None)
    rows = {row["file_id"]: row for row in data["files"]}
    for item in files:
        row = rows.get(f"F{item.pk}")
        if row is None:
            item.verdict = Verdict.ACCEPTED
        elif row["kind"] == "protocol":
            item.verdict = Verdict.PROTOCOL
        elif row["is_valid_evidence"] and row["kind"] in {"work", "document"}:
            item.verdict = Verdict.ACCEPTED
        else:
            item.verdict, item.reason = Verdict.INVALID, str(row["reason"])[:500]

    qty = Decimal(str(data["estimated_qty"])).quantize(Decimal("0.01")) if data["qty_visible"] else None
    intake.confidence, intake.reason = confidence, str(data["reason"])[:2000]
    intake.is_valid_evidence = any(item.verdict == Verdict.ACCEPTED for item in files)
    intake.estimated_qty = qty if qty is not None and 0 < qty < 10**9 else None
    intake.task = chosen

    pages = [item for item in files if item.verdict == Verdict.PROTOCOL]
    with transaction.atomic():
        for item in files:
            item.save(update_fields=["verdict", "reason"])
        intake.save()
        if pages:
            protocols.from_intake(intake, pages)

    if not intake.is_valid_evidence:
        if pages:
            intake.finish(Status.DONE, "Bayonnoma sifatida o'qilmoqda")
        else:
            _refuse(intake, files)
        return
    hint = intake.hint_task
    if hint and (chosen is None or chosen == hint or confidence < minimum):
        attach(intake, hint)
    elif chosen and confidence >= minimum and hint is None:
        attach(intake, chosen)
    else:
        ask(intake)


def _refuse(intake: Intake, files: list[IntakeFile]) -> None:
    reason = intake.reason or next((item.reason for item in files if item.reason), "")
    intake.finish(Status.REJECTED, reason)
    _tell(
        intake,
        "invalid",
        f"🚫 Dalil sifatida qabul qilinmadi. {_e(reason)}\nIsh jarayoni yoki natijasi ko'ringan rasm yuboring.",
    )


# ---------------------------------------------------------------------------
# Result
# ---------------------------------------------------------------------------
def ask(intake: Intake, reason: str = "") -> None:
    """Let the sender pick the task: likely ones first."""
    tasks = open_tasks(intake.sender, intake.group)
    if not tasks:
        intake.finish(Status.REJECTED, "Ochiq topshiriq yo'q")
        return
    likely = [task for task in (intake.task, intake.hint_task) if task in tasks]
    ordered = list(dict.fromkeys([*likely, *tasks]))
    _accept(_files(intake, Verdict.PENDING))
    intake.finish(Status.CONFIRM, reason or "Yuboruvchi topshiriqni tanlaydi")
    _tell(
        intake,
        "ask",
        "❓ Bu qaysi topshiriq bo'yicha? Bittasini bosing.",
        buttons=replies.choice_buttons("i", intake.pk, ordered),
    )


def confirm(intake: Intake, telegram_id: str, sequence: int) -> tuple[str, Task | None]:
    """The sender pressed a button. Returns the text that replaces the question and the task."""
    with transaction.atomic():
        intake = Intake.objects.select_for_update().get(pk=intake.pk)
        if intake.sender_telegram_id != str(telegram_id):
            raise WorkflowError("Topshiriqni faylni yuborgan rais tanlaydi.", 403)
        if intake.status != Status.CONFIRM:
            raise WorkflowError("Bu savolga allaqachon javob berilgan.", 409)
        if not sequence:
            intake.finish(Status.REJECTED, "Yuboruvchi: hech biri")
            return "✖️ Fayl hech qaysi topshiriqqa biriktirilmadi. Xodim uni «Saralanmagan» bo'limida ko'radi.", None
        task = next((t for t in open_tasks(intake.sender, intake.group) if t.sequence == sequence), None)
        if task is None:
            raise WorkflowError("Bu topshiriq hozir fayl qabul qilmaydi.")
        if intake.task_id != task.pk:
            intake.estimated_qty = None  # the estimate was made for another task
        text = attach(intake, task, answer=False)
    return text, Task.objects.get(pk=task.pk)


def attach(intake: Intake, task: Task, *, answer: bool = True) -> str:
    files = _files(intake, Verdict.ACCEPTED)
    try:
        with transaction.atomic():
            count = 0
            for item in files:
                if item.document.attached_task_id is None:
                    task_services.attach_from_group(item.document, task, sender_telegram_id=intake.sender_telegram_id)
                    count += 1
            if intake.estimated_qty:
                Task.objects.filter(pk=task.pk).update(
                    estimated_qty=Coalesce(F("estimated_qty"), Decimal(0)) + intake.estimated_qty
                )
            intake.task = task
            intake.finish(Status.DONE, "Biriktirildi")
    except WorkflowError as exc:
        intake.finish(Status.REJECTED, exc.message)
        text = f"⚠️ {_e(task.number)}: {_e(exc.message)}"
        if answer:
            _tell(intake, "result", text)
        return text

    task = Task.objects.select_related("mahalla").get(pk=task.pk)
    refused = _files(intake, Verdict.INVALID, Verdict.DUPLICATE)
    lines = [f"✅ {replies.title(task)}", f"{len(files)} ta fayl qabul qilindi."]
    if refused:
        lines.append(f"{len(refused)} tasi olinmadi: {_e(refused[0].reason)}")
    lines += replies.state_lines(task)
    text = "\n".join(lines)
    if answer:
        _tell(intake, "result", text, task=task, buttons=replies.submit_buttons(task))
    return text
