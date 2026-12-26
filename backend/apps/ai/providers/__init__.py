"""Registry of AI providers. The rest of the code only uses :func:`get_provider`."""

import os

from django.conf import settings

from .base import Provider, ProviderInfo, ProviderNotReady

PROVIDERS: dict[str, ProviderInfo] = {
    "openai": ProviderInfo("openai", "OpenAI", "OPENAI_API_KEY", "gpt-6-luna", ["gpt-6-luna", "gpt-6.1-terra"]),
    "gemini": ProviderInfo(
        "gemini",
        "Google Gemini",
        "GEMINI_API_KEY",
        "gemini-3.5-flash-lite",
        ["gemini-3.5-flash-lite", "gemini-3.8-flash"],
    ),
    "anthropic": ProviderInfo(
        "anthropic",
        "Claude (Anthropic)",
        "ANTHROPIC_API_KEY",
        "claude-haiku-5-5",
        ["claude-haiku-5-5", "claude-sonnet-5-6", "claude-opus-5-6"],
    ),
    # The "key" of an own server is its address; the model is always ONPREM_AI_MODEL.
    "onprem": ProviderInfo("onprem", "Ichki server (on-premise)", "ONPREM_AI_BASE_URL", ""),
}


def is_external(code: str) -> bool:
    """Do files sent to this provider leave the organization's network?"""
    return code != "onprem"


def api_key(code: str) -> str:
    info = PROVIDERS.get(code)
    return os.environ.get(info.key_env, "").strip() if info else ""


def provider_of(model: str) -> str | None:
    """Provider that serves ``model`` (for the second-opinion model)."""
    if model and model == settings.ONPREM_AI_MODEL:
        return "onprem"
    prefixes = {"gpt-": "openai", "claude-": "anthropic", "gemini-": "gemini"}
    return next((code for prefix, code in prefixes.items() if model.startswith(prefix)), None)


def get_provider(code: str) -> Provider:
    info = PROVIDERS.get(code)
    if info is None:
        raise ProviderNotReady(f"Noma'lum AI provayder: {code or 'tanlanmagan'}.")
    key = api_key(code)
    if not key:
        raise ProviderNotReady(f"{info.key_env} sozlanmagan.")
    if code == "openai":
        from .openai_provider import OpenAIProvider

        return OpenAIProvider(key)
    if code == "gemini":
        from .gemini_provider import GeminiProvider

        return GeminiProvider(key)
    if code == "onprem":
        from .onprem_provider import OnPremProvider

        return OnPremProvider(key)
    from .anthropic_provider import AnthropicProvider

    return AnthropicProvider(key)
