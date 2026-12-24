"""Mock AI provider for tests. Never registered in ``providers.PROVIDERS``: real reports cannot reach it."""

import io
import random
import re

from PIL import Image

from .providers.base import AIRequest, AIResponse, ImagePart, PdfPart, TextPart


def picture(seed: int, size=(640, 480), quality=90) -> bytes:
    """A JPEG with enough detail for the perceptual hash; the same seed gives the same picture."""
    rnd = random.Random(seed)
    image = Image.new("L", (9, 8))
    image.putdata([rnd.randrange(256) for _ in range(72)])
    buffer = io.BytesIO()
    image.resize(size, Image.Resampling.BICUBIC).convert("RGB").save(buffer, "JPEG", quality=quality)
    return buffer.getvalue()


def file_finding(file_id: str, **changes) -> dict:
    return {
        "file_id": file_id,
        "description": f"{file_id} tavsifi",
        "relevance": "relevant",
        "proves_completion": True,
        "other_topic": False,
        "unit_name": "",
        "unit_matches": "not_shown",
        "document_date": "",
        "issues": [],
        **changes,
    }


class FakeProvider:
    """Answers with ``verdict`` for every file and criterion found in the request."""

    def __init__(self, verdict="ok", **file_changes):
        self.verdict, self.file_changes = verdict, file_changes
        self.requests: list[AIRequest] = []
        self.error: Exception | None = None

    def text(self, index=-1) -> str:
        return "\n".join(part.text for part in self.requests[index].parts if isinstance(part, TextPart))

    def media(self, index=-1) -> list:
        return [part for part in self.requests[index].parts if isinstance(part, (ImagePart, PdfPart))]

    def generate(self, request: AIRequest) -> AIResponse:
        self.requests.append(request)
        if self.error:
            raise self.error
        text = self.text()
        ids = re.findall(r'<file id="(F\d+)"', text)
        numbers = [int(n) for n in re.findall(r"^(\d+)\. ", text, re.MULTILINE)]
        ok, wrong = self.verdict == "ok", self.verdict == "wrong"
        relevance = "relevant" if ok else "irrelevant" if wrong else "unclear"
        data = {
            "files": [file_finding(i, **{"relevance": relevance, **self.file_changes}) for i in ids],
            "criteria": [
                {
                    "number": n,
                    "status": "met" if ok else "not_met" if wrong else "unclear",
                    "explanation": "izoh",
                    "file_ids": ids,
                }
                for n in numbers
            ],
            "missing": ["Obodonlashtirish ishlari rasmi"] if wrong else [],
            "manipulation_attempt": False,
            "overall": "satisfied" if ok else "not_satisfied" if wrong else "uncertain",
            "confidence": 95 if ok or wrong else 40,
            "summary": "Qisqa xulosa",
            "reason": "Mos" if ok else "Rasmlar topshiriqqa tegishli emas." if wrong else "",
        }
        return AIResponse(data, input_tokens=1000, output_tokens=200)
