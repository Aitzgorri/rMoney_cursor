"""Dashboard envelope widget: usage vs plan thresholds shown as colored dots (not progress bars)."""

from __future__ import annotations

import json
from typing import Any

from pydantic import BaseModel, Field, field_validator, model_validator

ALLOWED_DOT_COLORS: frozenset[str] = frozenset(
    {
        "red",
        "orange",
        "amber",
        "yellow",
        "lime",
        "emerald",
        "teal",
        "cyan",
        "sky",
        "blue",
        "indigo",
        "violet",
        "pink",
        "rose",
        "gray",
    }
)


class EnvelopeUsageDotBand(BaseModel):
    """
    Bands are evaluated in order by ``max_percent`` (ascending; finite first, catch-all last).

    For period usage percentage ``p``, the first band where ``p <= max_percent`` wins.
    The last band must use ``max_percent=None`` (matches any remainder, including p > 100).
    """

    max_percent: float | None = Field(
        default=None,
        description="Inclusive upper bound for this band, or null for catch-all (last row only).",
    )
    color: str

    @field_validator("color")
    @classmethod
    def color_allowed(cls, v: str) -> str:
        s = v.strip().lower()
        if s not in ALLOWED_DOT_COLORS:
            raise ValueError(
                f"color must be one of: {', '.join(sorted(ALLOWED_DOT_COLORS))}"
            )
        return s

    @field_validator("max_percent")
    @classmethod
    def max_percent_finite_ok(cls, v: float | None) -> float | None:
        if v is not None and v <= 0:
            raise ValueError("max_percent must be greater than zero when set")
        return v


class EnvelopeUsageDotRules(BaseModel):
    """Applied to rolled period ``spent`` / ``planned``; negative rolled balance overrides bands."""

    negative_balance_color: str
    bands: list[EnvelopeUsageDotBand]

    @field_validator("negative_balance_color")
    @classmethod
    def neg_color(cls, v: str) -> str:
        s = v.strip().lower()
        if s not in ALLOWED_DOT_COLORS:
            raise ValueError(
                f"negative_balance_color must be one of: {', '.join(sorted(ALLOWED_DOT_COLORS))}"
            )
        return s

    @model_validator(mode="after")
    def validate_bands(self) -> EnvelopeUsageDotRules:
        bands = self.bands
        if not bands:
            raise ValueError("At least one band is required")
        if bands[-1].max_percent is not None:
            raise ValueError("The last band must have max_percent set to null (catch-all)")
        for i, b in enumerate(bands[:-1]):
            if b.max_percent is None:
                raise ValueError("Only the last band may have max_percent null")
        for i in range(len(bands) - 2):
            a, b = bands[i].max_percent, bands[i + 1].max_percent
            if b is not None and a is not None and a >= b:
                raise ValueError(
                    "Band max_percent values must be strictly ascending (before the catch-all)"
                )
        return self


# Default: ≤80% emerald (on track), (80%, 100%] orange, above 100% or spend with no plan → catch-all red; rolled balance below zero → negative color.
DEFAULT_ENVELOPE_USAGE_DOT_RULES: EnvelopeUsageDotRules = EnvelopeUsageDotRules(
    negative_balance_color="red",
    bands=[
        EnvelopeUsageDotBand(max_percent=80.0, color="emerald"),
        EnvelopeUsageDotBand(max_percent=100.0, color="orange"),
        EnvelopeUsageDotBand(max_percent=None, color="red"),
    ],
)

DEFAULT_ENVELOPE_USAGE_DOT_RULES_JSON: str = DEFAULT_ENVELOPE_USAGE_DOT_RULES.model_dump_json()


def parse_envelope_usage_dot_rules(raw: str | None) -> EnvelopeUsageDotRules:
    """Parse DB JSON; invalid or missing data falls back to defaults."""
    if not raw or not str(raw).strip():
        return DEFAULT_ENVELOPE_USAGE_DOT_RULES.model_copy(deep=True)
    try:
        data: Any = json.loads(raw)
        if not isinstance(data, dict):
            return DEFAULT_ENVELOPE_USAGE_DOT_RULES.model_copy(deep=True)
        return EnvelopeUsageDotRules.model_validate(data)
    except (json.JSONDecodeError, ValueError):
        return DEFAULT_ENVELOPE_USAGE_DOT_RULES.model_copy(deep=True)
