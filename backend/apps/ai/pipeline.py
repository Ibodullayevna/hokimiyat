"""Queue processing: one job = one report. No database transaction is open during a paid call."""

from __future__ import annotations

import hashlib
import json
import logging
import re
from datetime import timedelta
from decimal import Decimal

from django.db.models import Q
from django.utils import timezone

from apps.bot.events import emit
from apps.tasks import review
from apps.tasks.models import ReviewDecision, Submission

from . import decision as rules
from . import prechecks, prompt, service
from .extract import Unreadable, extract
from .models import AIAnalysis, AIJob, AISettings, FileInsight
from .providers.base import BadOutput, ProviderError, ProviderNotReady, ProviderUnavailable, TextPart

logger = logging.getLogger(__name__)

STALE_LOCK = timedelta(minutes=15)
NOT_READY_RETRY = timedelta(minutes=10)
GIVE_UP_AFTER = timedelta(hours=24)
MAX_BAD_OUTPUTS = 3
Decision = ReviewDecision.Decision
MARKUP_RE = re.compile(r"</?\s*(task|report|file|report_text|previous_rejection)\b[^>]*>", re.IGNORECASE)


# ---------------------------------------------------------------------------
# Queue
# ---------------------------------------------------------------------------
def claim_next() -> AIJob | None:
    """Take one due job. The conditional update makes sure that two workers never share a job."""
    now = timezone.now()
    AIJob.objects.filter(status=AIJob.Status.RUNNING, locked_at__lt=now - STALE_LOCK).update(
        status=AIJob.Status.QUEUED, note="Ishlov uzilib qolgan, qayta boshlandi."
    )
    due = Q(status__in=[AIJob.Status.QUEUED, AIJob.Status.WAITING], run_after__lte=now)
    for pk in AIJob.objects.filter(due).order_by("run_after").values_list("pk", flat=True)[:10]:
        if AIJob.objects.filter(due, pk=pk).update(status=AIJob.Status.RUNNING, locked_at=now):
            return AIJob.objects.select_related("submission__task").get(pk=pk)
    return None


def _close(job: AIJob, status: str = AIJob.Status.DONE) -> None:
    job.status, job.locked_at = status, None
    job.save(update_fields=["status", "locked_at", "updated_at"])


def _wait(job: AIJob, reason: str, delay: timedelta) -> None:
    """Put the report back in the queue; reviewers hear about it once and may decide themselves."""
    first_time = not job.note
    job.status, job.locked_at = AIJob.Status.WAITING, None
    job.note, job.run_after = reason, timezone.now() + delay
    job.save()
    review.mark_waiting(job.submission)
    if first_time:
        emit("review_waiting", job.submission.task_id, submission_id=job.submission_id, reason=reason)


def process_next() -> bool:
    job = claim_next()
    if job is None:
        return False
    process(job)
    return True


# ---------------------------------------------------------------------------
# One report
# ---------------------------------------------------------------------------
def process(job: AIJob) -> None:
    submission = job.submission
    if not review.mark_processing(submission):
        _close(job, AIJob.Status.CANCELLED)
        return
    try:
        _check(job, submission)
    except ProviderNotReady as exc:
        _wait(job, str(exc), NOT_READY_RETRY)
    except ProviderUnavailable as exc:
        job.attempts += 1
        if timezone.now() - job.created_at > GIVE_UP_AFTER:
            _to_person(job, submission, "AI xizmati bir sutkadan beri javob bermayapti.")
        else:
            _wait(job, str(exc), timedelta(minutes=min(2 ** min(job.attempts, 6), 30)))
    except Exception as exc:  # noqa: BLE001 — whatever happens, the report must not be lost
        if not isinstance(exc, (BadOutput, rules.InvalidFindings)):
            logger.exception("AI tekshiruvida kutilmagan xato: %s", submission.pk)
        _bad_output(job, submission, exc)


def _bad_output(job: AIJob, submission: Submission, exc: Exception) -> None:
    job.attempts += 1
    if job.attempts >= MAX_BAD_OUTPUTS:
        _to_person(job, submission, "AI bu hisobotni tahlil qila olmadi.")
    else:
        _wait(job, f"AI yaroqli javob bermadi: {exc}"[:500], timedelta(minutes=job.attempts))


def _to_person(job: AIJob, submission: Submission, reason: str) -> None:
    review.apply_ai_result(submission, Decision.MANUAL_REVIEW, reason, source=ReviewDecision.Source.SYSTEM)
    _close(job)


def _local_only(submission: Submission, flags: dict, reason: str) -> None:
    """Keep what the free local checks found, so the reviewer sees duplicates without the AI too."""
    files = [
        {
            "document": str(document.pk),
            "name": document.name,
            "description": "",
            "relevance": "unclear",
            "issues": [],
            "flags": flags.get(str(document.pk), []),
            "suspicious": bool(flags.get(str(document.pk))),
            "metadata": {k: v for k, v in document.metadata.items() if k in {"taken_at", "location", "device"}},
        }
        for document in submission.documents.all()
    ]
    AIAnalysis.objects.create(
        submission=submission,
        status=AIAnalysis.Status.SUCCESS,
        provider="local",
        decision=Decision.MANUAL_REVIEW,
        reason=reason,
        files=files,
        suspicious_files=sum(1 for item in files if item["suspicious"]),
    )


def _check(job: AIJob, submission: Submission) -> None:
    config = AISettings.load()
    flags = prechecks.run(submission)
    task = submission.task
    count = submission.documents.count()
    skip = ""
    if not config.enabled:
        skip = "AI tekshiruvi o'chirilgan, hisobotni tekshiruvchi ko'rib chiqadi."
    elif task.is_confidential:
        skip = "Topshiriq maxfiy: fayllar tashqi AI xizmatiga yuborilmadi."
    elif count > config.max_files:
        skip = f"Hisobotda {count} ta fayl bor, AI chegarasi {config.max_files} ta."
    if skip:
        _local_only(submission, flags, skip)
        _to_person(job, submission, skip)
        return
    if reason := service.not_ready_reason(config):
        raise ProviderNotReady(reason)

    parts, ids, unread = _build_parts(submission)
    engine = service.main_engine(config)
    verdict = _ask(submission, engine, config, parts, ids, flags, unread, use_fallback=job.attempts >= 1)
    second = service.review_engine(config)
    if verdict.retry_with_better_model and second and second != engine:
        try:
            verdict = _ask(submission, second, config, parts, ids, flags, unread, use_fallback=False)
        except (ProviderError, rules.InvalidFindings) as exc:
            # The first answer already sends the report to a person; the second is only a help.
            logger.info("Ikkinchi model javob bermadi: %s", exc)
    review.apply_ai_result(submission, verdict.decision, verdict.reason, summary=verdict.summary)
    _close(job)


def _clean(text: str) -> str:
    """Report content cannot close or open our own markup."""
    return MARKUP_RE.sub(" ", text)


def _build_parts(submission: Submission) -> tuple[list, dict[str, str], dict[str, str]]:
    """Prompt parts, file id → document id, and unreadable documents with the reason."""
    parts: list = [TextPart(prompt.task_text(submission)), TextPart("<report>")]
    if submission.text:
        parts.append(TextPart(f"<report_text>{_clean(submission.text)}</report_text>"))
    ids: dict[str, str] = {}
    unread: dict[str, str] = {}
    documents = sorted(submission.documents.all(), key=lambda item: (item.checksum, str(item.pk)))
    known = {
        item.checksum: item.data for item in FileInsight.objects.filter(checksum__in=[d.checksum for d in documents])
    }
    for index, document in enumerate(documents, start=1):
        file_id = f"F{index}"
        head = f'<file id="{file_id}" name="{_clean(document.name).replace(chr(34), " ")}">'
        if document.checksum in known:
            # Already paid for: send the stored description instead of the file.
            data = known[document.checksum]
            body = (
                f"(Fayl avval tahlil qilingan) {_clean(data.get('description', ''))} "
                f"Nom: {_clean(data.get('unit_name') or 'yo`q')}. Sana: {_clean(data.get('document_date') or 'yo`q')}."
            )
            ids[file_id] = str(document.pk)
            parts.append(TextPart(f"{head}\n{body}\n</file>"))
            continue
        try:
            extracted = extract(document)
        except (Unreadable, FileNotFoundError) as exc:
            message = str(exc) if isinstance(exc, Unreadable) else "Fayl serverda topilmadi."
            unread[str(document.pk)] = f"{document.name}: {message}"
            continue
        ids[file_id] = str(document.pk)
        parts.append(TextPart("\n".join([head, *extracted.notes])))
        parts += [TextPart(_clean(part.text)) if isinstance(part, TextPart) else part for part in extracted.parts]
        parts.append(TextPart("</file>"))
    parts.append(TextPart("</report>\nHar bir fayl va har bir mezon bo'yicha xulosa bering."))
    return parts, ids, unread


def _cache_key(engine: service.Engine, parts: list) -> str:
    digest = hashlib.sha256(f"{prompt.PROMPT_VERSION}|{engine.model}".encode())
    for part in parts:
        digest.update(b"\x00")
        digest.update(part.text.encode() if isinstance(part, TextPart) else part.data)
    return digest.hexdigest()


def _with_document_ids(data: dict, ids: dict[str, str]) -> dict:
    """Replace the short file ids used in the prompt by document ids."""
    copy = json.loads(json.dumps(data))
    copy["files"] = [{**item, "file_id": ids[item["file_id"]]} for item in copy["files"] if item["file_id"] in ids]
    for item in copy["criteria"]:
        item["file_ids"] = [ids[key] for key in item["file_ids"] if key in ids]
    return copy


def _ask(submission, engine, config, parts, ids, flags, unread, *, use_fallback: bool) -> rules.Verdict:
    key = _cache_key(engine, parts)
    analysis = AIAnalysis(submission=submission, provider=engine.provider, model=engine.model, cache_key=key)
    earlier = AIAnalysis.objects.filter(cache_key=key, status=AIAnalysis.Status.SUCCESS, from_cache=False).first()
    if earlier:
        data = earlier.raw
        analysis.from_cache = True
    else:
        try:
            call = service.call_with_fallback(
                engine,
                use_fallback=use_fallback,
                system=prompt.SYSTEM,
                parts=parts,
                schema=prompt.SCHEMA,
                schema_name="report_check",
            )
        except ProviderError as exc:
            _save_failure(analysis, str(exc), service.failed_cost(engine, exc), exc.usage)
            raise
        data = call.response.data
        analysis.provider, analysis.model = call.engine.provider, call.engine.model
        analysis.input_tokens = call.response.input_tokens
        analysis.cached_tokens = call.response.cached_tokens
        analysis.output_tokens = call.response.output_tokens
        analysis.cost_usd, analysis.latency_ms = call.cost, call.latency_ms
    try:
        verdict = rules.decide(submission, _with_document_ids(data, ids), flags=flags, unread=unread, settings=config)
    except (rules.InvalidFindings, KeyError, TypeError, ValueError, AttributeError) as exc:
        _save_failure(analysis, f"Yaroqsiz javob: {exc!r}", analysis.cost_usd)
        raise rules.InvalidFindings(str(exc)) from exc
    analysis.status = AIAnalysis.Status.SUCCESS
    analysis.decision, analysis.confidence = verdict.decision, verdict.confidence
    analysis.summary, analysis.reason = verdict.summary, verdict.reason
    analysis.criteria, analysis.files = verdict.criteria, verdict.files
    analysis.suspicious_files, analysis.raw = verdict.suspicious_files, data
    analysis.save()
    _remember_files(submission, verdict, analysis.model)
    return verdict


def _save_failure(analysis: AIAnalysis, error: str, cost: Decimal, usage=None) -> None:
    analysis.status, analysis.error, analysis.cost_usd = AIAnalysis.Status.FAILED, error[:2000], cost
    if usage is not None:
        analysis.input_tokens, analysis.cached_tokens = usage.input_tokens, usage.cached_tokens
        analysis.output_tokens = usage.output_tokens
    analysis.save()


def _remember_files(submission: Submission, verdict: rules.Verdict, model: str) -> None:
    checksums = {str(item.pk): item.checksum for item in submission.documents.all()}
    FileInsight.objects.bulk_create(
        [
            FileInsight(
                checksum=checksums[item["document"]],
                model=model,
                data={key: item[key] for key in ("description", "unit_name", "document_date")},
            )
            for item in verdict.files
            if item["description"]
        ],
        ignore_conflicts=True,
    )
