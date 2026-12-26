import base64
import json

import anthropic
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


class AnthropicProvider:
    """Claude Messages API with structured output."""

    def __init__(self, api_key: str):
        self.client = anthropic.Anthropic(api_key=api_key, timeout=settings.AI_TIMEOUT_SECONDS, max_retries=0)

    @staticmethod
    def _content(part) -> dict:
        if isinstance(part, ImagePart):
            return {
                "type": "image",
                "source": {
                    "type": "base64",
                    "media_type": part.mime_type,
                    "data": base64.standard_b64encode(part.data).decode(),
                },
            }
        if isinstance(part, PdfPart):
            return {
                "type": "document",
                "source": {
                    "type": "base64",
                    "media_type": "application/pdf",
                    "data": base64.standard_b64encode(part.data).decode(),
                },
            }
        return {"type": "text", "text": part.text}

    def generate(self, request: AIRequest) -> AIResponse:
        try:
            response = self.client.messages.create(
                model=request.model,
                max_tokens=request.max_output_tokens,
                system=request.system,
                messages=[{"role": "user", "content": [self._content(part) for part in request.parts]}],
                output_config={
                    "format": {"type": "json_schema", "schema": request.schema},
                    "effort": settings.AI_REASONING_EFFORT,
                },
            )
        except anthropic.APIStatusError as exc:
            if exc.status_code in {408, 409, 429} or exc.status_code >= 500:
                raise ProviderUnavailable(f"Claude vaqtincha javob bermadi ({exc.status_code}).") from exc
            if exc.status_code in {401, 402, 403, 404}:
                raise ProviderNotReady(f"Claude kaliti, hisobi yoki modeli noto'g'ri ({exc.status_code}).") from exc
            raise BadOutput(f"Claude so'rovni qabul qilmadi ({exc.status_code}).") from exc
        except anthropic.APIConnectionError as exc:
            raise ProviderUnavailable(f"Claude bilan aloqa yo'q: {exc}") from exc

        raw = response.usage
        cached = raw.cache_read_input_tokens or 0
        usage = Usage(
            raw.input_tokens + cached + (raw.cache_creation_input_tokens or 0),
            cached,
            raw.output_tokens,
        )
        if response.stop_reason != "end_turn":  # refusal, max_tokens, schema_enforcement_failed
            raise BadOutput(f"Claude to'liq javob bermadi ({response.stop_reason}).", usage)
        text = next((block.text for block in reversed(response.content) if block.type == "text"), "")
        try:
            data = json.loads(text)
        except ValueError as exc:
            raise BadOutput("Claude javobi JSON emas.", usage) from exc
        return AIResponse(data, usage.input_tokens, usage.cached_tokens, usage.output_tokens)
