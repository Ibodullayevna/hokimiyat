import base64
import json

import openai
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


class OpenAIProvider:
    """OpenAI Responses API. ``store=False``: OpenAI does not keep the response for later retrieval."""

    def __init__(self, api_key: str):
        # The queue does the retrying, so that waiting never blocks the worker.
        self.client = openai.OpenAI(api_key=api_key, timeout=settings.AI_TIMEOUT_SECONDS, max_retries=0)

    @staticmethod
    def _content(part) -> dict:
        if isinstance(part, ImagePart):
            encoded = base64.b64encode(part.data).decode()
            return {
                "type": "input_image",
                "image_url": f"data:{part.mime_type};base64,{encoded}",
                "detail": "high",
            }
        if isinstance(part, PdfPart):
            encoded = base64.b64encode(part.data).decode()
            return {
                "type": "input_file",
                "filename": part.name,
                "file_data": f"data:application/pdf;base64,{encoded}",
            }
        return {"type": "input_text", "text": part.text}

    def generate(self, request: AIRequest) -> AIResponse:
        try:
            response = self.client.responses.create(
                model=request.model,
                instructions=request.system,
                input=[{"role": "user", "content": [self._content(part) for part in request.parts]}],
                text={
                    "format": {
                        "type": "json_schema",
                        "name": request.schema_name,
                        "schema": request.schema,
                        "strict": True,
                    }
                },
                reasoning={"effort": settings.AI_REASONING_EFFORT},
                max_output_tokens=request.max_output_tokens,
                store=False,
            )
        except openai.APIConnectionError as exc:  # includes timeouts
            raise ProviderUnavailable(f"OpenAI bilan aloqa yo'q: {exc}") from exc
        except openai.APIStatusError as exc:
            if exc.status_code == 429 and getattr(exc, "code", None) == "insufficient_quota":
                raise ProviderNotReady("OpenAI hisobida mablag' yetarli emas.") from exc
            if exc.status_code in {408, 409, 429} or exc.status_code >= 500:
                raise ProviderUnavailable(f"OpenAI vaqtincha javob bermadi ({exc.status_code}).") from exc
            if exc.status_code in {401, 403, 404}:
                raise ProviderNotReady(f"OpenAI kaliti yoki modeli noto'g'ri ({exc.status_code}).") from exc
            raise BadOutput(f"OpenAI so'rovni qabul qilmadi ({exc.status_code}).") from exc

        usage = Usage()
        if response.usage:
            usage = Usage(
                response.usage.input_tokens,
                response.usage.input_tokens_details.cached_tokens,
                response.usage.output_tokens,
            )
        if response.status != "completed" or not response.output_text:
            raise BadOutput(f"OpenAI to'liq javob bermadi ({response.status}).", usage)
        try:
            data = json.loads(response.output_text)
        except ValueError as exc:
            raise BadOutput("OpenAI javobi JSON emas.", usage) from exc
        return AIResponse(data, usage.input_tokens, usage.cached_tokens, usage.output_tokens)
