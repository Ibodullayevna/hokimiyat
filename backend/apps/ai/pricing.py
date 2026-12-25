"""USD prices per 1M tokens (checked 2026-12-24). Override with the AI_PRICES environment variable.

A model without a price is not used: every check must have a known cost.
"""

from dataclasses import dataclass
from decimal import Decimal

from django.conf import settings


@dataclass(frozen=True)
class Price:
    input: Decimal
    cached: Decimal
    output: Decimal
    long_from: int | None = None  # prompts above this many tokens cost more
    long_input: Decimal = Decimal("0")
    long_output: Decimal = Decimal("0")


def _d(value) -> Decimal:
    return Decimal(str(value))


PRICES = {
    # The whole request is billed at 2x input / 1.5x output above 272K tokens.
    "gpt-6-luna": Price(_d("0.10"), _d("0.01"), _d("0.50"), 272_000, _d("0.20"), _d("0.75")),
    "gpt-6.1-terra": Price(_d("1"), _d("0.05"), _d("5"), 272_000, _d("2"), _d("7.5")),
    # No separate cache price is recorded for these, so cached tokens count at the full rate.
    "claude-haiku-5-5": Price(_d("0.10"), _d("0.10"), _d("0.50"), 100_000, _d("0.50"), _d("2.50")),
    "claude-sonnet-5-6": Price(_d("2"), _d("0.10"), _d("10")),
    "claude-opus-5-6": Price(_d("4"), _d("0.20"), _d("20")),
    "gemini-3.5-flash-lite": Price(_d("0.30"), _d("0.30"), _d("2.50")),
    # Price from 2027-01-01; until then Google charges half of it.
    "gemini-3.8-flash": Price(_d("1.50"), _d("1.50"), _d("7.50")),
}


def price_for(model: str) -> Price | None:
    override = settings.AI_PRICES.get(model)
    if override:
        return Price(_d(override["input"]), _d(override.get("cached", override["input"])), _d(override["output"]))
    if model in PRICES:
        return PRICES[model]
    if model and model == settings.ONPREM_AI_MODEL:
        return Price(_d(0), _d(0), _d(0))  # own server
    return None


def cost_usd(model: str, *, input_tokens: int, cached_tokens: int, output_tokens: int) -> Decimal:
    """``input_tokens`` includes the cached ones."""
    price = price_for(model)
    if price is None:
        return Decimal("0")
    rate_in, rate_out = price.input, price.output
    if price.long_from and input_tokens > price.long_from:
        rate_in, rate_out = price.long_input, price.long_output
        cached_tokens = 0
    fresh = max(0, input_tokens - cached_tokens)
    total = fresh * rate_in + cached_tokens * price.cached + output_tokens * rate_out
    return (total / Decimal(1_000_000)).quantize(Decimal("0.000001"))
