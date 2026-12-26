"""Reading scans on our own server: PDF pages to images, Tesseract OCR. Nothing is sent outside."""

import io
import logging
import shutil
import subprocess

from django.conf import settings

logger = logging.getLogger(__name__)

MAX_PAGES = 20
PAGE_SIDE = 1800
OCR_TIMEOUT = 120


def pdf_pages(data: bytes, limit: int = MAX_PAGES) -> list[bytes]:
    """The first pages of a PDF as JPEG images."""
    import pypdfium2

    result = []
    document = pypdfium2.PdfDocument(data)
    try:
        for index in range(min(len(document), limit)):
            page = document[index]
            image = page.render(scale=PAGE_SIDE / max(page.get_size())).to_pil().convert("RGB")
            buffer = io.BytesIO()
            image.save(buffer, "JPEG", quality=85)
            result.append(buffer.getvalue())
    finally:
        document.close()
    return result


def available() -> bool:
    return shutil.which(settings.TESSERACT_CMD) is not None


def image_text(data: bytes) -> str:
    """Text of one page image; empty when Tesseract is missing or fails."""
    try:
        done = subprocess.run(  # noqa: S603 (fixed command, the image goes through stdin)
            [settings.TESSERACT_CMD, "stdin", "stdout", "-l", settings.OCR_LANGUAGES],
            input=data,
            capture_output=True,
            timeout=OCR_TIMEOUT,
            check=True,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        logger.warning("OCR bajarilmadi: %s", exc)
        return ""
    return done.stdout.decode(errors="replace").strip()
