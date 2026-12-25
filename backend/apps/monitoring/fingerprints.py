"""Repeated photos: exact copies by SHA-256, resized or recompressed ones by two perceptual hashes."""

from __future__ import annotations

import io
import math
from dataclasses import dataclass
from datetime import timedelta

from django.db.models import Q
from django.utils import timezone
from PIL import Image, ImageOps

from apps.ai.extract import Unreadable, _open_image, perceptual_hash
from apps.tasks.models import InboxDocument, TaskDocument

from .models import ImageFingerprint, Intake, IntakeFile, ProtocolFile

SIZE = 32
KEEP = 8
# Both must be close (of 64 bits): one hash alone also matches different photos of a similar scene.
DHASH_DISTANCE = 4
PHASH_DISTANCE = 6
WINDOW = timedelta(days=365)

_COS = [[math.cos((2 * x + 1) * u * math.pi / (2 * SIZE)) for x in range(SIZE)] for u in range(KEEP)]


def dct_hash(image: Image.Image) -> str:
    """64-bit pHash (DCT); empty for an image without detail."""
    small = ImageOps.exif_transpose(image).convert("L").resize((SIZE, SIZE), Image.Resampling.LANCZOS)
    pixels = small.tobytes()
    if max(pixels) - min(pixels) < 16:
        return ""
    rows = [[sum(pixels[y * SIZE + x] * cos[x] for x in range(SIZE)) for cos in _COS] for y in range(SIZE)]
    values = [sum(rows[y][u] * _COS[v][y] for y in range(SIZE)) for v in range(KEEP) for u in range(KEEP)]
    ordered = sorted(values[1:])  # the first value is only the average brightness
    median = ordered[len(ordered) // 2]
    bits = 0
    for value in values:
        bits = (bits << 1) | (value > median)
    return f"{bits:016x}"


def remember(document: InboxDocument | TaskDocument) -> ImageFingerprint | None:
    """Fingerprint of an image document, computed once per file content."""
    if not document.mime_type.startswith("image/"):
        return None
    known = ImageFingerprint.objects.filter(pk=document.checksum).first()
    if known:
        return known
    dhash = phash = ""
    try:
        with document.file.open("rb") as source:
            image = _open_image(io.BytesIO(source.read()))
        dhash, phash = perceptual_hash(image), dct_hash(image)
    except (Unreadable, FileNotFoundError):
        pass  # stored empty, so that a broken file is not opened again
    return ImageFingerprint.objects.get_or_create(
        checksum=document.checksum, defaults={"dhash": dhash, "phash": phash}
    )[0]


def remember_missing(limit: int = 50) -> int:
    """Fingerprints of files that came another way (web, Mini App) or before this module existed."""
    documents = (
        TaskDocument.objects.filter(mime_type__startswith="image/", uploaded_at__gte=timezone.now() - WINDOW)
        .exclude(checksum__in=ImageFingerprint.objects.values("checksum"))
        .order_by("-uploaded_at")[:limit]
    )
    return sum(1 for document in documents if remember(document))


def _close(left: ImageFingerprint, dhash: str, phash: str) -> bool:
    return (int(left.dhash, 16) ^ int(dhash, 16)).bit_count() <= DHASH_DISTANCE and (
        int(left.phash, 16) ^ int(phash, 16)
    ).bit_count() <= PHASH_DISTANCE


@dataclass(frozen=True)
class Earlier:
    """Where the same picture was seen before."""

    same_place: bool
    exact: bool

    @property
    def text(self) -> str:
        what = "Bu fayl" if self.exact else "Shu rasmning nusxasi"
        return f"{what} avval yuborilgan." if self.same_place else f"{what} avval boshqa mahalladan yuborilgan."


class Search:
    """Earlier files to compare with. Files that were themselves refused do not count."""

    def __init__(self, intake: Intake):
        self.intake = intake
        since = timezone.now() - WINDOW
        waiting = IntakeFile.objects.filter(
            Q(intake__created_at__lt=intake.created_at) | Q(intake__created_at=intake.created_at, intake__lt=intake.pk),
            verdict__in=[IntakeFile.Verdict.PENDING, IntakeFile.Verdict.ACCEPTED],
            intake__status__in=[Intake.Status.QUEUED, Intake.Status.RUNNING, Intake.Status.CONFIRM],
        )
        self.places: dict[str, set] = {}
        sources = (
            TaskDocument.objects.filter(uploaded_at__gte=since).values_list("checksum", "task__mahalla_id"),
            waiting.values_list("document__checksum", "intake__mahalla_id"),
            ProtocolFile.objects.filter(protocol__items__confirmed=True).values_list(
                "checksum", "protocol__mahalla_id"
            ),
        )
        for rows in sources:
            for checksum, mahalla_id in rows:
                self.places.setdefault(checksum, set()).add(mahalla_id)
        self.prints = [
            row
            for row in ImageFingerprint.objects.exclude(dhash="")
            .exclude(phash="")
            .values_list("checksum", "dhash", "phash")
            if row[0] in self.places
        ]

    def find(self, document: InboxDocument) -> Earlier | None:
        """Files of the same album are compared too: call it file by file."""
        own = remember(document)
        found = self._match(document.checksum, own)
        # Later files of this album are compared with this one.
        if found is None:
            self.places.setdefault(document.checksum, set()).add(self.intake.mahalla_id)
            if own and own.dhash and own.phash:
                self.prints.append((own.checksum, own.dhash, own.phash))
        return found

    def _match(self, checksum: str, own: ImageFingerprint | None) -> Earlier | None:
        if checksum in self.places:
            return Earlier(self.intake.mahalla_id in self.places[checksum], True)
        if own is None or not own.dhash or not own.phash:
            return None
        for other, dhash, phash in self.prints:
            if _close(own, dhash, phash):
                return Earlier(self.intake.mahalla_id in self.places[other], False)
        return None
