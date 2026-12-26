"""Google Gemini over REST.

https://ai.google.dev/gemini-api/docs/generate-content/structured-output
Use a paid project only: Google may train on data sent through the free tier.
"""

import base64
import json
import urllib.error
import urllib.parse
import urllib.request

from django.conf import settings

from .base import (
    AIRequest,
    AIResponse,
    BadOutput,
    ImagePart,
    PdfPart,
    ProviderNotReady,
    ProviderUnavailable,
    Usage,
)

BASE_URL = "https://generativelanguage.googleapis.com/v1beta/models"


class GeminiProvider:
    def __init__(self, api_key: str):
        self.api_key = api_key

    @staticmethod
    def _part(part) -> dict:
        if isinstance(part, (ImagePart, PdfPart)):
            mime = part.mime_type if isinstance(part, ImagePart) else "application/pdf"
            return {"inlineData": {"mimeType": mime, "data": base64.b64encode(part.data).decode()}}
        return {"text": part.text}

    def _post(self, model: str, body: dict) -> dict:
        request = urllib.request.Request(
            f"{BASE_URL}/{urllib.parse.quote(model)}:generateContent",
            data=json.dumps(body).encode(),
            method="POST",
            headers={"Content-Type": "application/json", "x-goog-api-key": self.api_key},
        )
        try:
            with urllib.request.urlopen(request, timeout=settings.AI_TIMEOUT_SECONDS) as response:  # noqa: S310
                return json.loads(response.read())
        except urllib.error.HTTPError as exc:
            detail = exc.read(4000).decode(errors="replace")
            if exc.code in {408, 429} or exc.code >= 500:
                raise ProviderUnavailable(f"Gemini vaqtincha javob bermadi ({exc.code}).") from exc
            if exc.code in {401, 403, 404} or "API_KEY_INVALID" in detail:
                raise ProviderNotReady(f"Gemini kaliti yoki modeli noto'g'ri ({exc.code}).") from exc
            raise BadOutput(f"Gemini so'rovni qabul qilmadi ({exc.code}).") from exc
        except (OSError, ValueError) as exc:
            raise ProviderUnavailable(f"Gemini bilan aloqa yo'q: {exc}") from exc

    def generate(self, request: AIRequest) -> AIResponse:
        body = self._post(
            request.model,
            {
                "systemInstruction": {"parts": [{"text": request.system}]},
                "contents": [{"role": "user", "parts": [self._part(part) for part in request.parts]}],
                "generationConfig": {
                    "maxOutputTokens": request.max_output_tokens,
                    "responseFormat": {"text": {"mimeType": "APPLICATION_JSON", "schema": request.schema}},
                },
            },
        )
        meta = body.get("usageMetadata") or {}
        usage = Usage(
            meta.get("promptTokenCount", 0),
            meta.get("cachedContentTokenCount", 0),
            meta.get("candidatesTokenCount", 0) + meta.get("thoughtsTokenCount", 0),
        )
        candidate = (body.get("candidates") or [{}])[0]
        if candidate.get("finishReason") != "STOP":
            reason = candidate.get("finishReason") or (body.get("promptFeedback") or {}).get("blockReason")
            raise BadOutput(f"Gemini to'liq javob bermadi ({reason}).", usage)
        parts = (candidate.get("content") or {}).get("parts") or []
        text = "".join(part.get("text", "") for part in parts if not part.get("thought"))
        try:
            data = json.loads(text)
        except ValueError as exc:
            raise BadOutput("Gemini javobi JSON emas.", usage) from exc
        return AIResponse(data, usage.input_tokens, usage.cached_tokens, usage.output_tokens)
