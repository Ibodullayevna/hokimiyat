"""Turn an uploaded file into something a model can read, plus local fingerprints.

Everything here runs on our own server. Files come from strangers in chats, so sizes are
capped before anything is unpacked or decoded.
"""

from __future__ import annotations

import io
import logging
import zipfile
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from django.utils import timezone
from PIL import ExifTags, Image, ImageOps

from .providers.base import ImagePart, Part, PdfPart, TextPart

logger = logging.getLogger(__name__)

MAX_SIDE = 1568
MAX_TEXT = 30_000
MAX_PDF_PAGES = 20
MAX_PDF_BYTES = 15 * 1024 * 1024
MAX_UNZIPPED = 200 * 1024 * 1024
MAX_ROWS = 300
VIDEO_FRAMES = 4
EMBEDDED_IMAGES = 5
Image.MAX_IMAGE_PIXELS = 80_000_000

try:
    from pillow_heif import register_heif_opener

    register_heif_opener()
except ImportError:  # pragma: no cover
    logger.warning("pillow-heif o'rnatilmagan: HEIC rasmlar o'qilmaydi.")


class Unreadable(Exception):
    """The file is damaged, protected or too large to analyse."""


@dataclass
class Extracted:
    parts: list[Part]
    notes: list[str] = field(default_factory=list)


# ---------------------------------------------------------------------------
# Images
# ---------------------------------------------------------------------------
def _jpeg(image: Image.Image) -> ImagePart:
    image = ImageOps.exif_transpose(image).convert("RGB")
    image.thumbnail((MAX_SIDE, MAX_SIDE))
    buffer = io.BytesIO()
    image.save(buffer, "JPEG", quality=85)
    return ImagePart(buffer.getvalue())


def _open_image(source) -> Image.Image:
    try:
        image = Image.open(source)
        image.load()
        return image
    except (OSError, ValueError, SyntaxError, Image.DecompressionBombError) as exc:
        raise Unreadable("Rasm fayli o'qilmadi.") from exc


def perceptual_hash(image: Image.Image) -> str:
    """64-bit difference hash; empty for images without detail, which would all look alike."""
    small = ImageOps.exif_transpose(image).convert("L").resize((9, 8), Image.Resampling.LANCZOS)
    pixels = list(small.tobytes())
    bits = 0
    for row in range(8):
        for column in range(8):
            left, right = pixels[row * 9 + column], pixels[row * 9 + column + 1]
            bits = (bits << 1) | (left > right)
    if not 6 <= bits.bit_count() <= 58:
        return ""
    return f"{bits:016x}"


def _degrees(values, ref) -> float | None:
    try:
        degrees, minutes, seconds = (float(value) for value in values)
    except (TypeError, ValueError, ZeroDivisionError):
        return None
    result = degrees + minutes / 60 + seconds / 3600
    return round(-result if ref in {"S", "W"} else result, 6)


def image_metadata(image: Image.Image) -> dict:
    """EXIF capture time, coordinates and device, when the file still has them (Telegram photos do not)."""
    try:
        exif = image.getexif()
        details = exif.get_ifd(ExifTags.IFD.Exif)
        gps = exif.get_ifd(ExifTags.IFD.GPSInfo)
    except Exception:  # noqa: BLE001 — broken EXIF must not stop the check
        return {}
    result: dict = {}
    taken = details.get(ExifTags.Base.DateTimeOriginal) or exif.get(ExifTags.Base.DateTime)
    if taken:
        try:
            moment = datetime.strptime(str(taken).strip("\x00 "), "%Y:%m:%d %H:%M:%S")
            result["taken_at"] = timezone.make_aware(moment).isoformat()
        except ValueError:
            pass
    device = " ".join(str(exif.get(tag) or "").strip("\x00 ") for tag in (ExifTags.Base.Make, ExifTags.Base.Model))
    if device.strip():
        result["device"] = device.strip()[:100]
    latitude = _degrees(gps.get(ExifTags.GPS.GPSLatitude), gps.get(ExifTags.GPS.GPSLatitudeRef))
    longitude = _degrees(gps.get(ExifTags.GPS.GPSLongitude), gps.get(ExifTags.GPS.GPSLongitudeRef))
    if latitude is not None and longitude is not None:
        result["location"] = [latitude, longitude]
    return result


def fingerprint(document) -> None:
    """Store the perceptual hash and EXIF data of an image document (once)."""
    if document.phash or document.metadata or not document.mime_type.startswith("image/"):
        return
    try:
        with document.file.open("rb") as source:
            image = _open_image(source)
            document.phash = perceptual_hash(image)
            document.metadata = {"checked": True, **image_metadata(image)}
    except Unreadable:
        document.metadata = {"checked": True, "unreadable": True}
    except FileNotFoundError:
        return  # reported as an unread file by the pipeline
    document.save(update_fields=["phash", "metadata"])


# ---------------------------------------------------------------------------
# Documents
# ---------------------------------------------------------------------------
def _clip(text: str, notes: list[str]) -> str:
    text = text.strip()
    if len(text) > MAX_TEXT:
        notes.append(f"Hujjat uzun: faqat dastlabki {MAX_TEXT} belgi tahlil qilindi.")
        return text[:MAX_TEXT]
    return text


def _pdf(data: bytes, name: str) -> Extracted:
    from pypdf import PdfReader, PdfWriter

    try:
        reader = PdfReader(io.BytesIO(data))
        if reader.is_encrypted and not reader.decrypt(""):
            raise Unreadable("PDF parol bilan himoyalangan.")
        pages = len(reader.pages)
        texts = [(page.extract_text() or "").strip() for page in reader.pages[:MAX_PDF_PAGES]]
    except Unreadable:
        raise
    except Exception as exc:  # noqa: BLE001 — pypdf raises many types for damaged files
        raise Unreadable("PDF fayl o'qilmadi.") from exc
    notes: list[str] = []
    if pages > MAX_PDF_PAGES:
        notes.append(f"PDF {pages} sahifali: dastlabki {MAX_PDF_PAGES} sahifa tahlil qilindi.")
    if texts and all(len(text) > 80 for text in texts):
        return Extracted([TextPart(_clip("\n\n".join(texts), notes))], notes)
    # Scanned pages: the model reads the pages themselves (OCR).
    if pages > MAX_PDF_PAGES:
        writer = PdfWriter()
        for page in reader.pages[:MAX_PDF_PAGES]:
            writer.add_page(page)
        buffer = io.BytesIO()
        writer.write(buffer)
        data = buffer.getvalue()
    if len(data) > MAX_PDF_BYTES:
        raise Unreadable("Skaner qilingan PDF juda katta (15 MB dan oshmasin).")
    return Extracted([PdfPart(data, "hujjat.pdf")], notes)


def _check_zip(data: bytes) -> None:
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            if sum(item.file_size for item in archive.infolist()) > MAX_UNZIPPED:
                raise Unreadable("Hujjat ichidagi ma'lumot hajmi juda katta.")
    except zipfile.BadZipFile as exc:
        raise Unreadable("Hujjat fayli buzilgan.") from exc


def _docx(data: bytes) -> Extracted:
    from docx import Document
    from docx.table import Table

    _check_zip(data)
    try:
        document = Document(io.BytesIO(data))
        lines: list[str] = []
        for block in document.iter_inner_content():
            if isinstance(block, Table):
                lines += [" | ".join(cell.text.strip() for cell in row.cells) for row in block.rows]
            elif block.text.strip():
                lines.append(block.text)
        images = [
            relation.target_part.blob
            for relation in document.part.rels.values()
            if not relation.is_external and "image" in relation.reltype
        ]
    except Exception as exc:  # noqa: BLE001
        raise Unreadable("Word hujjati o'qilmadi.") from exc
    notes: list[str] = []
    parts: list[Part] = []
    text = _clip("\n".join(lines), notes)
    if text:
        parts.append(TextPart(text))
    for blob in images[:EMBEDDED_IMAGES]:
        try:
            parts.append(_jpeg(_open_image(io.BytesIO(blob))))
        except Unreadable:
            continue
    if len(images) > EMBEDDED_IMAGES:
        notes.append(f"Hujjatda {len(images)} ta rasm bor, {EMBEDDED_IMAGES} tasi tahlil qilindi.")
    if not parts:
        raise Unreadable("Word hujjati bo'sh.")
    return Extracted(parts, notes)


def _xlsx(data: bytes) -> Extracted:
    from openpyxl import load_workbook

    _check_zip(data)
    notes: list[str] = []
    lines: list[str] = []
    try:
        workbook = load_workbook(io.BytesIO(data), read_only=True, data_only=True)
        for sheet in workbook.worksheets:
            lines.append(f"## Varaq: {sheet.title}")
            for index, row in enumerate(sheet.iter_rows(values_only=True)):
                if index >= MAX_ROWS:
                    notes.append(f"«{sheet.title}» varag'ining dastlabki {MAX_ROWS} qatori tahlil qilindi.")
                    break
                cells = ["" if value is None else str(value) for value in row]
                if any(cells):
                    lines.append(" | ".join(cells).rstrip(" |"))
        workbook.close()
    except Exception as exc:  # noqa: BLE001
        raise Unreadable("Excel fayl o'qilmadi.") from exc
    return Extracted([TextPart(_clip("\n".join(lines), notes))], notes)


def _video(path_or_file) -> Extracted:
    import av

    images: list[Part] = []
    try:
        with av.open(path_or_file) as container:
            stream = container.streams.video[0]
            duration = float(container.duration or 0) / 1_000_000
            for index in range(VIDEO_FRAMES):
                container.seek(int(duration * (index + 0.5) / VIDEO_FRAMES * 1_000_000))
                frame = next(container.decode(stream), None)
                if frame is not None:
                    images.append(_jpeg(frame.to_image()))
    except (av.FFmpegError, IndexError, ValueError, OSError) as exc:
        raise Unreadable("Video fayl o'qilmadi.") from exc
    if not images:
        raise Unreadable("Videodan kadr olinmadi.")
    return Extracted(images, [f"Videodan {len(images)} ta kadr tahlil qilindi, ovozi tinglanmadi."])


def extract(document) -> Extracted:
    """Readable parts of a :class:`TaskDocument`."""
    extension = Path(document.name).suffix.lower()
    with document.file.open("rb") as source:
        if extension in {".mp4", ".mov"}:
            return _video(source)
        if extension in {".jpg", ".jpeg", ".png", ".heic"}:
            return Extracted([_jpeg(_open_image(source))])
        data = source.read()
    if extension == ".pdf":
        return _pdf(data, document.name)
    if extension == ".docx":
        return _docx(data)
    if extension == ".xlsx":
        return _xlsx(data)
    raise Unreadable("Bu fayl turi tahlil qilinmaydi.")
