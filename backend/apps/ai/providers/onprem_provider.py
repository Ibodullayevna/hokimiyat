"""A model on the organization's own server (vLLM, Ollama or anything with an OpenAI-compatible API).

Files never leave the network. Scanned PDFs are sent as page images, because such servers read
images but not PDF files.
"""

import base64
import json

import openai
from django.conf import settings

from ..ocr import pdf_pages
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


class OnPremProvider:
    def __init__(self, base_url: str):
        self.client = openai.OpenAI(
            base_url=base_url,
            api_key=settings.ONPREM_AI_KEY or "none",
            timeout=settings.AI_TIMEOUT_SECONDS,
            max_retries=0,
        )

    @staticmethod
    def _image(data: bytes, mime_type: str = "image/jpeg") -> dict:
        encoded = base64.b64encode(data).decode()
        return {"type": "image_url", "image_url": {"url": f"data:{mime_type};base64,{encoded}"}}

    def _content(self, parts: list) -> list[dict]:
        content: list[dict] = []
        for part in parts:
            if isinstance(part, ImagePart):
                content.append(self._image(part.data, part.mime_type))
            elif isinstance(part, PdfPart):
                content += [self._image(page) for page in pdf_pages(part.data)]
            else:
                content.append({"type": "text", "text": part.text})
        return content

    def generate(self, request: AIRequest) -> AIResponse:
        try:
            response = self.client.chat.completions.create(
                model=request.model,
                messages=[
                    {"role": "system", "content": request.system},
                    {"role": "user", "content": self._content(request.parts)},
                ],
                response_format={
                    "type": "json_schema",
                    "json_schema": {"name": request.schema_name, "schema": request.schema, "strict": True},
                },
                temperature=0,
                max_tokens=request.max_output_tokens,
            )
        except openai.APIConnectionError as exc:  # includes timeouts
            raise ProviderUnavailable(f"Ichki AI serveri bilan aloqa yo'q: {exc}") from exc
        except openai.APIStatusError as exc:
            if exc.status_code in {408, 409, 429} or exc.status_code >= 500:
                raise ProviderUnavailable(f"Ichki AI serveri javob bermadi ({exc.status_code}).") from exc
            if exc.status_code in {401, 403, 404}:
                raise ProviderNotReady(f"Ichki AI serveri kaliti yoki modeli noto'g'ri ({exc.status_code}).") from exc
            raise BadOutput(f"Ichki AI serveri so'rovni qabul qilmadi ({exc.status_code}).") from exc

        usage = Usage()
        if response.usage:
            usage = Usage(response.usage.prompt_tokens, 0, response.usage.completion_tokens)
        choice = response.choices[0] if response.choices else None
        if choice is None or choice.finish_reason != "stop" or not choice.message.content:
            raise BadOutput("Ichki AI serveri to'liq javob bermadi.", usage)
        try:
            data = json.loads(choice.message.content)
        except ValueError as exc:
            raise BadOutput("Ichki AI serveri javobi JSON emas.", usage) from exc
        return AIResponse(data, usage.input_tokens, usage.cached_tokens, usage.output_tokens)
