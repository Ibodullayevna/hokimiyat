"""Rules that turn the model's findings into a verdict.

The model only reports what it sees. Whether a report is accepted is decided here, and any
doubt goes to a person: the confidence number alone never approves anything.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from apps.tasks.models import ReviewDecision, Submission
from apps.tasks.review import matches_evidence

from .models import AISettings

Decision = ReviewDecision.Decision


@dataclass
class Verdict:
    decision: str
    reason: str
    confidence: int
    summary: str
    criteria: list[dict] = field(default_factory=list)
    files: list[dict] = field(default_factory=list)
    suspicious_files: int = 0
    # True when only the model's own uncertainty stood in the way: a second model may help.
    retry_with_better_model: bool = False


class InvalidFindings(Exception):
    """The answer does not cover the report it was asked about."""


def _merge_files(submission: Submission, data: dict, flags: dict, unread: dict[str, str]) -> list[dict]:
    answered = {item["file_id"]: item for item in data["files"]}
    result = []
    for document in submission.documents.all():
        key = str(document.pk)
        item = answered.get(key)
        if item is None and key not in unread:
            raise InvalidFindings("AI barcha fayllar bo'yicha javob bermadi.")
        found = flags.get(key, [])
        item = item or {}
        result.append(
            {
                "document": key,
                "name": document.name,
                "description": item.get("description", ""),
                "relevance": item.get("relevance", "unclear"),
                "proves_completion": bool(item.get("proves_completion")),
                "other_topic": bool(item.get("other_topic")),
                "unit_name": item.get("unit_name", ""),
                "unit_matches": item.get("unit_matches", "not_shown"),
                "document_date": item.get("document_date", ""),
                "issues": [*item.get("issues", []), *([unread[key]] if key in unread else [])],
                "flags": found,
                "suspicious": bool(found),
                "metadata": {k: v for k, v in document.metadata.items() if k in {"taken_at", "location", "device"}},
            }
        )
    return result


def _merge_criteria(submission: Submission, data: dict, files: list[dict]) -> list[dict]:
    answered = {item["number"]: item for item in data["criteria"]}
    documents = {str(document.pk): document for document in submission.documents.all()}
    usable = {item["document"] for item in files if item["relevance"] == "relevant"}
    result = []
    for criterion in submission.task.criteria.all():
        item = answered.get(criterion.position)
        if item is None:
            raise InvalidFindings("AI barcha mezonlar bo'yicha javob bermadi.")
        status, explanation = item["status"], item["explanation"]
        evidence = [key for key in dict.fromkeys(item["file_ids"]) if key in documents]
        if status == "met" and documents:
            proof = {
                documents[key].checksum
                for key in evidence
                if key in usable and matches_evidence(documents[key], criterion.evidence)
            }
            if not proof:
                status = "unclear"
                explanation = f"{explanation} (dalil fayl ko'rsatilmagan)".strip()
            elif len(proof) < criterion.min_files:
                status = "not_met"
                explanation = f"Kamida {criterion.min_files} ta mos fayl kerak, {len(proof)} tasi mos keldi."
        result.append(
            {
                "number": criterion.position,
                "text": criterion.text,
                "status": status,
                "explanation": explanation,
                "documents": evidence,
            }
        )
    return result


def decide(submission: Submission, data: dict, *, flags: dict, unread: dict[str, str], settings: AISettings) -> Verdict:
    files = _merge_files(submission, data, flags, unread)
    criteria = _merge_criteria(submission, data, files)
    confidence = max(0, min(100, int(data["confidence"])))
    verdict = Verdict(
        decision=Decision.MANUAL_REVIEW,
        reason=data["reason"].strip(),
        confidence=confidence,
        summary=data["summary"].strip(),
        criteria=criteria,
        files=files,
        suspicious_files=sum(1 for item in files if item["suspicious"]),
    )

    # 1. Suspicion and unread material always need a person.
    blockers: list[str] = []
    if data["manipulation_attempt"]:
        blockers.append("Hisobot ichida tekshiruvga ta'sir qilishga urinish belgisi bor.")
    blockers += [f"{item['name']}: {flag['text']}" for item in files for flag in item["flags"]]
    blockers += unread.values()
    if blockers:
        verdict.reason = " ".join(dict.fromkeys(blockers))
        return verdict

    confident = confidence >= settings.min_confidence
    statuses = {item["status"] for item in criteria}
    wrong_unit = [item for item in files if item["unit_matches"] == "no"]

    # 2. Everything is proven.
    if statuses == {"met"} and data["overall"] == "satisfied" and not wrong_unit and confident:
        if settings.auto_approve:
            verdict.decision = Decision.APPROVED
        else:
            verdict.reason = f"AI xulosasi: mos. Yakuniy qarorni tekshiruvchi beradi. {verdict.reason}".strip()
        return verdict

    # 3. Clearly not what was asked for.
    all_irrelevant = bool(files) and all(item["relevance"] == "irrelevant" for item in files)
    clearly_missing = "not_met" in statuses and "unclear" not in statuses
    unsuitable = all_irrelevant or (clearly_missing and not wrong_unit)
    if data["overall"] == "not_satisfied" and confident and unsuitable:
        missing = "; ".join(data["missing"])
        if missing:
            verdict.reason = f"{verdict.reason} Yetishmaydi: {missing}".strip()
        if settings.auto_reject:
            verdict.decision = Decision.REJECTED
        else:
            verdict.reason = f"AI xulosasi: mos emas. Yakuniy qarorni tekshiruvchi beradi. {verdict.reason}".strip()
        return verdict

    # 4. Doubt.
    if wrong_unit:
        names = ", ".join(item["unit_name"] or item["name"] for item in wrong_unit)
        verdict.reason = f"Hujjatdagi nom topshiriqqa mos emas: {names}. {verdict.reason}".strip()
    else:
        verdict.retry_with_better_model = True
        if not verdict.reason:
            verdict.reason = "Dalillar ishonchli qaror uchun yetarli emas."
    return verdict
