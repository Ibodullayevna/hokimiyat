"""One PDF per finished task: cover, protocol summary with its pages, dated photos.

Built by the worker after the task was approved, signed or cancelled, stored next to the other files
and sent to the monitored group and to the cabinet's archive group.
"""

from __future__ import annotations

import io
import logging
from html import escape
from pathlib import Path

from django.conf import settings
from django.core.files.base import ContentFile
from django.utils import timezone

from apps.ai.extract import Unreadable, _jpeg, _open_image, extract
from apps.ai.providers.base import TextPart
from apps.bot import deliveries
from apps.bot.events import _e, _place, _short
from apps.organization.models import TelegramGroup
from apps.tasks.models import Submission, Task, TaskDocument, TaskStatus

from . import progress
from .models import Portfolio, Protocol

logger = logging.getLogger(__name__)

MAX_PHOTOS = 200
MAX_PROTOCOL_TEXT = 20_000
TELEGRAM_LIMIT = 49 * 1024 * 1024  # a bot may send files up to 50 MB
FONT, BOLD = "PortfolioSans", "PortfolioSans-Bold"
_warned = False


# ---------------------------------------------------------------------------
# Queue
# ---------------------------------------------------------------------------
def enqueue(task: Task) -> None:
    """Build the PDF, or build it again. Called inside the transaction that finishes the task."""
    row, created = Portfolio.objects.select_for_update().get_or_create(task=task)
    if not created:
        row.version += 1
        row.status, row.attempts, row.locked_at = Portfolio.Status.QUEUED, 0, None
        row.run_after = timezone.now()
        row.save()


def process(row: Portfolio) -> None:
    try:
        task = Task.objects.select_related(
            "mahalla", "organization", "direction__archive_group", "executor", "creator", "batch", "group"
        ).get(pk=row.task_id)
        content, pages = build(task)
    except Exception as exc:  # noqa: BLE001 — shown in the admin and on the task page
        logger.exception("PDF jamlanma tayyorlanmadi: %s", row.task_id)
        if Portfolio.objects.filter(pk=row.pk, version=row.version).exists():
            row.retry(f"PDF tayyorlanmadi: {exc!r}")
        return
    old = row.file.name
    row.file.save(f"{task.number}.pdf", ContentFile(content), save=False)
    changed = Portfolio.objects.filter(pk=row.pk, version=row.version, status=Portfolio.Status.RUNNING).update(
        file=row.file.name,
        size=len(content),
        pages=pages,
        built_at=timezone.now(),
        status=Portfolio.Status.DONE,
        note="",
        locked_at=None,
        updated_at=timezone.now(),
    )
    if not changed:  # asked for again meanwhile: the newer version wins
        row.file.storage.delete(row.file.name)
        return
    if old:
        row.file.storage.delete(old)
    row.size = len(content)
    _send(row, task)


def _send(row: Portfolio, task: Task) -> None:
    if task.status != TaskStatus.COMPLETED or task.is_confidential:
        return
    group, archive = task.group, task.direction.archive_group
    targets = {}
    if group and group.monitoring:
        targets[group.pk] = group
    if archive:
        targets[archive.pk] = archive
    text = "\n".join(
        [f"📕 <b>{_e(task.number)}</b> bo'yicha yakuniy hisobot", *_place(task), _e(_short(task.title, 200))]
    )
    for target in targets.values():
        if target.status != TelegramGroup.Status.ACTIVE:
            continue
        key = f"portfolio:{row.pk}:{row.version}:{target.pk}"
        if row.size > TELEGRAM_LIMIT:
            note = f"{text}\nFayl Telegram uchun katta, uni platformadan yuklab oling."
            deliveries.queue(key, target.telegram_id, {"text": note, "parse_mode": "HTML"}, task=task)
        else:
            payload = {"caption": text[:1000], "parse_mode": "HTML"}
            deliveries.queue(key, target.telegram_id, payload, task=task, portfolio=row)


# ---------------------------------------------------------------------------
# Contents
# ---------------------------------------------------------------------------
def _documents(task: Task) -> list[TaskDocument]:
    """Files of the approved report, otherwise the current files."""
    approved = task.submissions.filter(status=Submission.Status.APPROVED).order_by("-number").first()
    documents = list(approved.documents.all()) if approved else task.current_documents()
    return sorted(documents, key=lambda document: document.uploaded_at)


def _protocols(task: Task) -> list[Protocol]:
    return list(
        Protocol.objects.filter(items__task=task, items__confirmed=True)
        .distinct()
        .prefetch_related("items", "files__inbox_document", "files__task_document")
        .order_by("created_at")
    )


def _photo_date(document: TaskDocument) -> str:
    """Capture time when it is known, otherwise the time of sending, and which of them it is."""
    if document.captured_at:
        return f"Olingan: {_when(document.captured_at)}"
    if taken := document.metadata.get("taken_at"):
        return f"Olingan: {_when(timezone.datetime.fromisoformat(taken))}"
    return f"Yuborilgan: {_when(document.uploaded_at)}"


def _when(value) -> str:
    return timezone.localtime(value).strftime("%d.%m.%Y %H:%M") if value else ""


def _fonts() -> tuple[str, str]:
    """Fonts with Uzbek letters (Latin and Cyrillic) from the server; nothing is downloaded."""
    global _warned
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFError, TTFont

    if FONT in pdfmetrics.getRegisteredFontNames():
        return FONT, BOLD
    folder = Path(settings.PDF_FONT_DIR)
    try:
        pdfmetrics.registerFont(TTFont(FONT, str(folder / "DejaVuSans.ttf")))
        pdfmetrics.registerFont(TTFont(BOLD, str(folder / "DejaVuSans-Bold.ttf")))
        pdfmetrics.registerFontFamily(FONT, normal=FONT, bold=BOLD, italic=FONT, boldItalic=BOLD)
    except (TTFError, OSError):
        if not _warned:
            logger.warning("%s papkasida DejaVu shrifti yo'q: PDF da kirill harflari chiqmaydi.", folder)
            _warned = True
        return "Helvetica", "Helvetica-Bold"
    return FONT, BOLD


def build(task: Task) -> tuple[bytes, int]:
    """The PDF and its number of pages."""
    from pypdf import PdfReader, PdfWriter

    documents = _documents(task)
    protocols = _protocols(task)
    pages_of_protocol = {item.checksum for protocol in protocols for item in protocol.files.all()}
    photos = [d for d in documents if d.mime_type.startswith("image/") and d.checksum not in pages_of_protocol]

    writer = PdfWriter()
    writer.append(io.BytesIO(_render(_cover(task, documents, protocols, len(photos)), task)))
    for protocol in protocols:
        _append_protocol(writer, protocol, task)
    if photos:
        writer.append(io.BytesIO(_render(_photo_pages(photos), task)))
    writer.compress_identical_objects()
    writer.add_metadata({"/Title": f"{task.number} {task.title}"[:200]})
    buffer = io.BytesIO()
    writer.write(buffer)
    content = buffer.getvalue()
    return content, len(PdfReader(io.BytesIO(content)).pages)


def _styles() -> dict:
    from reportlab.lib import colors
    from reportlab.lib.styles import ParagraphStyle

    font, bold = _fonts()
    body = ParagraphStyle("body", fontName=font, fontSize=10, leading=14)
    return {
        "body": body,
        "small": ParagraphStyle("small", parent=body, fontSize=8.5, leading=12, textColor=colors.HexColor("#475569")),
        "title": ParagraphStyle("title", parent=body, fontName=bold, fontSize=18, leading=24, spaceAfter=6),
        "heading": ParagraphStyle(
            "heading", parent=body, fontName=bold, fontSize=12, leading=16, spaceBefore=12, spaceAfter=6
        ),
    }


def _render(story: list, task: Task) -> bytes:
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.units import mm
    from reportlab.platypus import SimpleDocTemplate

    font, _ = _fonts()

    def footer(canvas, _document):
        canvas.setFont(font, 8)
        canvas.setFillGray(0.45)
        canvas.drawString(18 * mm, 10 * mm, f"{task.number} · {_when(timezone.now())}")

    buffer = io.BytesIO()
    document = SimpleDocTemplate(
        buffer, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=16 * mm, bottomMargin=18 * mm
    )
    document.build(story, onFirstPage=footer, onLaterPages=footer)
    return buffer.getvalue()


def _text(value, style, limit: int = 0):
    """Escaped paragraph with line breaks."""
    from reportlab.platypus import Paragraph

    value = str(value or "").strip()
    if limit and len(value) > limit:
        value = value[:limit].rstrip() + "…"
    return Paragraph(escape(value).replace("\n", "<br/>"), style)


def _cover(task: Task, documents: list[TaskDocument], protocols: list[Protocol], photo_count: int) -> list:
    from reportlab.lib import colors
    from reportlab.lib.units import mm
    from reportlab.platypus import Table, TableStyle

    style = _styles()
    rows = [
        ("Mahalla", task.mahalla.name if task.mahalla else ""),
        ("Tashkilot", task.organization.name if task.organization else ""),
        ("Yo'nalish", task.direction.name),
        ("Mas'ul ijrochi", task.executor.full_name),
        ("Umumiy topshiriq", task.batch.number if task.batch else ""),
        ("Berilgan", _when(task.created_at)),
        ("Muddat", _when(task.due_at)),
        ("Bajarilgan", _when(task.completed_at)),
        ("Holat", task.get_status_display()),
        ("Ijro", f"{progress.percent(task)}%"),
        ("Hajm", progress.quantity_text(task)),
        ("Bayonnoma", ("bor" if task.has_protocol else "yo'q") if task.requires_protocol or protocols else ""),
        ("Bekor qilish sababi", task.cancellation_reason),
        ("Fayllar", f"{photo_count} ta rasm, jami {len(documents)} ta fayl"),
    ]
    table = Table(
        [[_text(name, style["small"]), _text(value, style["body"], 1500)] for name, value in rows if value],
        colWidths=[45 * mm, 124 * mm],
        hAlign="LEFT",
    )
    table.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LINEBELOW", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    story = [
        _text(f"{task.number} topshiriq bo'yicha yakuniy hisobot", style["small"]),
        _text(task.title, style["title"]),
        table,
        _text("Topshiriq matni", style["heading"]),
        _text(task.description, style["body"], 3000),
    ]
    if task.report_text:
        story += [_text("Ijrochi hisoboti", style["heading"]), _text(task.report_text, style["body"], 3000)]
    for protocol in protocols:
        name = " ".join(filter(None, [f"№{protocol.number}" if protocol.number else "", protocol.date]))
        story.append(_text(f"Bayonnoma {name}".strip(), style["heading"]))
        if protocol.summary:
            story.append(_text(protocol.summary, style["body"], 2000))
        for item in protocol.items.all():
            if item.task_id == task.pk and item.confirmed and item.text != protocol.summary:
                quantity = f" ({progress.show(item.quantity)} {item.unit})" if item.quantity is not None else ""
                story.append(_text(f"• {item.text[:1000]}{quantity}", style["body"]))
    others = [d.name for d in documents if not d.mime_type.startswith("image/")]
    if others:
        story += [_text("Boshqa fayllar", style["heading"]), _text("\n".join(others[:40]), style["small"])]
    return story


def _append_protocol(writer, protocol: Protocol, task: Task) -> None:
    """Pages of the protocol itself: a PDF as it is, a photo as a page, Word as text."""
    from pypdf import PdfReader

    style = _styles()
    for item in protocol.files.all():
        source = item.source
        if source is None:
            continue
        extension = Path(source.name).suffix.lower()
        try:
            if extension == ".pdf":
                with source.file.open("rb") as file:
                    reader = PdfReader(io.BytesIO(file.read()))
                if reader.is_encrypted:
                    reader.decrypt("")
                # Only the pages: links and scripts of a foreign file stay out.
                for page in reader.pages:
                    for key in ("/Annots", "/AA"):
                        page.pop(key, None)
                    writer.add_page(page)
            elif source.mime_type.startswith("image/"):
                caption = f"Bayonnoma sahifasi: {source.name}"
                writer.append(io.BytesIO(_render([_picture(source, 235), _text(caption, style["small"])], task)))
            else:
                texts = [part.text for part in extract(source).parts if isinstance(part, TextPart)]
                lines = "\n".join(texts)[:MAX_PROTOCOL_TEXT].splitlines()
                story = [_text(f"Bayonnoma matni: {source.name}", style["heading"])]
                story += [_text(line, style["body"]) for line in lines if line.strip()]
                writer.append(io.BytesIO(_render(story, task)))
        except Exception as exc:  # noqa: BLE001 — a damaged file must not cost the whole report
            logger.warning("Bayonnoma sahifasi PDF ga qo'shilmadi (%s): %s", source.name, exc)
            note = f"«{source.name}» faylini PDF ga qo'shib bo'lmadi. Uni platformadan oching."
            writer.append(io.BytesIO(_render([_text(note, style["body"])], task)))


def _picture(document, height: int):
    """An image flowable that fits the page width and ``height`` millimetres."""
    from reportlab.lib.units import mm
    from reportlab.platypus import Image

    with document.file.open("rb") as source:
        data = _jpeg(_open_image(io.BytesIO(source.read()))).data
    image = Image(io.BytesIO(data), hAlign="LEFT")
    scale = min(169 * mm / image.imageWidth, height * mm / image.imageHeight)
    image.drawWidth, image.drawHeight = image.imageWidth * scale, image.imageHeight * scale
    return image


def _photo_pages(photos: list[TaskDocument]) -> list:
    """Two photos on a page, each with its date."""
    from reportlab.lib.units import mm
    from reportlab.platypus import KeepTogether, Spacer

    style = _styles()
    story: list = []
    for number, document in enumerate(photos[:MAX_PHOTOS], start=1):
        caption = f"{number}. {_photo_date(document)}. {document.uploaded_by_name}"
        try:
            picture = _picture(document, 108)
        except (Unreadable, FileNotFoundError):
            picture = _text("(Rasm ochilmadi)", style["body"])
        story.append(KeepTogether([picture, Spacer(1, 2 * mm), _text(caption, style["small"]), Spacer(1, 5 * mm)]))
    if len(photos) > MAX_PHOTOS:
        story.append(_text(f"Yana {len(photos) - MAX_PHOTOS} ta rasm platformada saqlangan.", style["body"]))
    return story
