"""Shared validation primitives for domain value objects."""

import math


def require_non_empty(value: str, field_name: str) -> None:
    """Require a string containing at least one non-whitespace character."""

    if not value.strip():
        raise ValueError(f"{field_name} must not be empty")


def require_non_negative(value: int | float, field_name: str) -> None:
    """Require a finite value greater than or equal to zero."""

    if not math.isfinite(value) or value < 0:
        raise ValueError(f"{field_name} must be finite and non-negative")


def require_probability(value: float, field_name: str) -> None:
    """Require a finite value in the inclusive probability range."""

    if not math.isfinite(value) or not 0.0 <= value <= 1.0:
        raise ValueError(f"{field_name} must be between 0 and 1")
