"""Provider-neutral request/response types. Adding a provider means adding one module here."""

from dataclasses import dataclass, field
from typing import Protocol


@dataclass(frozen=True)
class TextPart:
    text: str


@dataclass(frozen=True)
class ImagePart:
    data: bytes
    mime_type: str = "image/jpeg"


@dataclass(frozen=True)
class PdfPart:
    data: bytes
    name: str = "hujjat.pdf"


Part = TextPart | ImagePart | PdfPart


@dataclass(frozen=True)
class AIRequest:
    model: str
    system: str
    parts: list[Part]
    schema: dict
    schema_name: str
    max_output_tokens: int = 16_000


@dataclass
class AIResponse:
    data: dict
    input_tokens: int = 0
    cached_tokens: int = 0
    output_tokens: int = 0


@dataclass
class Usage:
    input_tokens: int = 0
    cached_tokens: int = 0
    output_tokens: int = 0


class ProviderError(Exception):
    """Base class; ``usage`` is filled when the failed call was still billed."""

    def __init__(self, message: str, usage: Usage | None = None):
        super().__init__(message)
        self.usage = usage or Usage()


class ProviderUnavailable(ProviderError):
    """Temporary: network, rate limit, server error. Try again later."""


class ProviderNotReady(ProviderError):
    """Needs a person: no or wrong API key, unknown model, no money on the account."""


class BadOutput(ProviderError):
    """The model answered, but the answer cannot be used (refusal, cut off, invalid JSON)."""


@dataclass
class ProviderInfo:
    code: str
    label: str
    key_env: str
    default_model: str
    models: list[str] = field(default_factory=list)


class Provider(Protocol):
    def generate(self, request: AIRequest) -> AIResponse: ...
