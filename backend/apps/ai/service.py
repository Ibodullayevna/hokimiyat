"""Calling the configured model: gates (consent, key, price, budget) and fallback."""

from __future__ import annotations

import time
from dataclasses import dataclass
from decimal import Decimal

from django.conf import settings as django_settings

from . import providers
from .models import AISettings, month_cost
from .pricing import cost_usd, price_for
from .providers.base import AIRequest, AIResponse, ProviderError, ProviderNotReady, ProviderUnavailable


@dataclass(frozen=True)
class Engine:
    provider: str
    model: str


@dataclass
class Call:
    engine: Engine
    response: AIResponse
    cost: Decimal
    latency_ms: int


def main_engine(config: AISettings) -> Engine:
    provider = config.provider or django_settings.AI_PROVIDER
    if config.model:
        model = config.model
    elif provider == django_settings.AI_PROVIDER and django_settings.AI_MODEL:
        model = django_settings.AI_MODEL
    else:
        info = providers.PROVIDERS.get(provider)
        model = info.default_model if info else ""
    return Engine(provider, model)


def review_engine(config: AISettings) -> Engine | None:
    """Second opinion for doubtful reports; skipped when it is not set up."""
    model = config.review_model or django_settings.AI_REVIEW_MODEL
    provider = providers.provider_of(model) if model else None
    if not provider or not providers.api_key(provider) or price_for(model) is None:
        return None
    return Engine(provider, model)


def fallback_engine() -> Engine | None:
    model = django_settings.AI_FALLBACK_MODEL
    provider = providers.provider_of(model) if model else None
    if not provider or not providers.api_key(provider) or price_for(model) is None:
        return None
    return Engine(provider, model)


def not_ready_reason(config: AISettings) -> str:
    """Why no paid call may be made now; empty when everything is in place."""
    if not config.external_processing_allowed:
        return "Hujjatlarni tashqi AI xizmatiga yuborishga ruxsat berilmagan."
    engine = main_engine(config)
    info = providers.PROVIDERS.get(engine.provider)
    if info is None:
        return "AI provayder tanlanmagan."
    if not providers.api_key(engine.provider):
        return f"{info.label} API kaliti kiritilmagan ({info.key_env})."
    if price_for(engine.model) is None:
        return f"{engine.model} modelining narxi ko'rsatilmagan (AI_PRICES)."
    if month_cost() >= config.monthly_budget_usd:
        return "Oylik AI byudjeti tugagan."
    return ""


def call(engine: Engine, *, system: str, parts: list, schema: dict, schema_name: str) -> Call:
    started = time.monotonic()
    request = AIRequest(engine.model, system, parts, schema, schema_name)
    response = providers.get_provider(engine.provider).generate(request)
    return Call(
        engine,
        response,
        cost_usd(
            engine.model,
            input_tokens=response.input_tokens,
            cached_tokens=response.cached_tokens,
            output_tokens=response.output_tokens,
        ),
        int((time.monotonic() - started) * 1000),
    )


def call_with_fallback(engine: Engine, *, use_fallback: bool, **kwargs) -> Call:
    try:
        return call(engine, **kwargs)
    except ProviderUnavailable:
        reserve = fallback_engine()
        if not use_fallback or reserve is None or reserve == engine:
            raise
        return call(reserve, **kwargs)


def failed_cost(engine: Engine, error: ProviderError) -> Decimal:
    usage = error.usage
    return cost_usd(
        engine.model,
        input_tokens=usage.input_tokens,
        cached_tokens=usage.cached_tokens,
        output_tokens=usage.output_tokens,
    )


__all__ = [
    "Call",
    "Engine",
    "ProviderNotReady",
    "call",
    "call_with_fallback",
    "failed_cost",
    "main_engine",
    "not_ready_reason",
    "review_engine",
]
