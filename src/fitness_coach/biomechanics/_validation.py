"""Validation helpers local to biomechanics calculations."""

import math
from collections.abc import Iterable


def finite_values(values: Iterable[float], *, name: str) -> tuple[float, ...]:
    """Materialize and validate a non-empty sequence of finite scalars."""

    materialized = tuple(values)
    if not materialized:
        raise ValueError(f"{name} must not be empty")
    if not all(math.isfinite(value) for value in materialized):
        raise ValueError(f"{name} must contain only finite values")
    return materialized
