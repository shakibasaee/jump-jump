"""Abstention gates and explicit heuristic fallback routing."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Generic, TypeVar

import numpy as np
import numpy.typing as npt

from fitness_coach.ml.schema import PredictionProvenance

T = TypeVar("T")


@dataclass(frozen=True, slots=True)
class AbstentionPolicy:
    minimum_confidence: float = 0.7
    minimum_margin: float = 0.15
    minimum_input_coverage: float = 0.75

    def __post_init__(self) -> None:
        values = (
            self.minimum_confidence,
            self.minimum_margin,
            self.minimum_input_coverage,
        )
        if any(value < 0 or value > 1 for value in values):
            raise ValueError("abstention thresholds must be between zero and one")


@dataclass(frozen=True, slots=True)
class SelectivePrediction:
    probabilities: tuple[float, ...]
    predicted_index: int | None
    confidence: float
    abstention_reason: str | None
    provenance: PredictionProvenance

    @property
    def abstained(self) -> bool:
        return self.abstention_reason is not None


def select_prediction(
    probabilities: npt.NDArray[np.float64],
    *,
    input_coverage: float,
    policy: AbstentionPolicy,
    provenance: PredictionProvenance,
) -> SelectivePrediction:
    if probabilities.ndim != 1 or probabilities.size < 2:
        raise ValueError("probabilities must contain at least two classes")
    if np.any(probabilities < 0) or not np.isclose(np.sum(probabilities), 1):
        raise ValueError("probabilities must be non-negative and sum to one")
    if input_coverage < 0 or input_coverage > 1:
        raise ValueError("input_coverage must be between zero and one")
    ordered = np.sort(probabilities)
    confidence = float(ordered[-1])
    margin = float(ordered[-1] - ordered[-2])
    reason = None
    if input_coverage < policy.minimum_input_coverage:
        reason = "insufficient_landmark_coverage"
    elif confidence < policy.minimum_confidence:
        reason = "low_model_confidence"
    elif margin < policy.minimum_margin:
        reason = "ambiguous_model_prediction"
    return SelectivePrediction(
        probabilities=tuple(float(value) for value in probabilities),
        predicted_index=None if reason else int(np.argmax(probabilities)),
        confidence=confidence,
        abstention_reason=reason,
        provenance=provenance,
    )


@dataclass(frozen=True, slots=True)
class RoutedResult(Generic[T]):
    value: T | None
    source: str
    learned_confidence: float | None = None
    abstention_reason: str | None = None
    provenance: PredictionProvenance | None = None


def route_with_heuristic_fallback(
    learned: SelectivePrediction,
    learned_values: tuple[T, ...],
    heuristic: Callable[[], T | None],
    *,
    heuristic_provenance: PredictionProvenance,
    mandatory_abstention_reason: str | None = None,
) -> RoutedResult[T]:
    """Use learned output only when accepted; preserve camera/setup abstention."""

    if mandatory_abstention_reason is not None:
        return RoutedResult(
            None,
            "abstained",
            learned.confidence,
            mandatory_abstention_reason,
            learned.provenance,
        )
    if learned.predicted_index is not None:
        return RoutedResult(
            learned_values[learned.predicted_index],
            "learned",
            learned.confidence,
            provenance=learned.provenance,
        )
    fallback = heuristic()
    if fallback is None:
        return RoutedResult(
            None,
            "abstained",
            learned.confidence,
            learned.abstention_reason,
            learned.provenance,
        )
    return RoutedResult(
        fallback,
        "heuristic_fallback",
        learned.confidence,
        learned.abstention_reason,
        heuristic_provenance,
    )
