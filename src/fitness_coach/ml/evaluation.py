"""Comparable learned/heuristic classification and calibration summaries."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from fitness_coach.ml.schema import PredictionRecord


@dataclass(frozen=True, slots=True)
class SelectiveMetrics:
    examples: int
    coverage: float
    accuracy_on_accepted: float | None
    macro_f1_on_accepted: float | None
    mean_confidence: float

    def as_dict(self) -> dict[str, int | float | None]:
        return {
            "examples": self.examples,
            "coverage": self.coverage,
            "accuracy_on_accepted": self.accuracy_on_accepted,
            "macro_f1_on_accepted": self.macro_f1_on_accepted,
            "mean_confidence": self.mean_confidence,
        }


def selective_metrics(records: tuple[PredictionRecord, ...]) -> SelectiveMetrics:
    if not records:
        raise ValueError("at least one prediction record is required")
    accepted = [item for item in records if not item.abstained]
    accuracy = None
    macro_f1 = None
    if accepted:
        accuracy = sum(
            item.predicted_label == item.true_label for item in accepted
        ) / len(accepted)
        labels = sorted({item.true_label for item in accepted})
        per_label: list[float] = []
        for label in labels:
            true_positive = sum(
                item.true_label == label and item.predicted_label == label
                for item in accepted
            )
            false_positive = sum(
                item.true_label != label and item.predicted_label == label
                for item in accepted
            )
            false_negative = sum(
                item.true_label == label and item.predicted_label != label
                for item in accepted
            )
            denominator = 2 * true_positive + false_positive + false_negative
            per_label.append(
                0.0 if denominator == 0 else 2 * true_positive / denominator
            )
        macro_f1 = float(np.mean(per_label))
    return SelectiveMetrics(
        examples=len(records),
        coverage=len(accepted) / len(records),
        accuracy_on_accepted=accuracy,
        macro_f1_on_accepted=macro_f1,
        mean_confidence=float(np.mean([item.confidence for item in records])),
    )


@dataclass(frozen=True, slots=True)
class BoundaryMetrics:
    precision: float
    recall: float
    f1: float
    timing_mae_ms: float | None


def boundary_metrics(
    predicted_ms: tuple[int, ...],
    reference_ms: tuple[int, ...],
    *,
    tolerance_ms: int = 100,
) -> BoundaryMetrics:
    """One-to-one event matching, nearest first, within an inclusive tolerance."""

    if tolerance_ms < 0:
        raise ValueError("tolerance_ms cannot be negative")
    candidates = sorted(
        (
            (abs(predicted - reference), predicted_index, reference_index)
            for predicted_index, predicted in enumerate(predicted_ms)
            for reference_index, reference in enumerate(reference_ms)
            if abs(predicted - reference) <= tolerance_ms
        ),
        key=lambda item: item[0],
    )
    matched_predicted: set[int] = set()
    matched_reference: set[int] = set()
    errors: list[int] = []
    for error, predicted_index, reference_index in candidates:
        if predicted_index in matched_predicted or reference_index in matched_reference:
            continue
        matched_predicted.add(predicted_index)
        matched_reference.add(reference_index)
        errors.append(error)
    matches = len(errors)
    precision = matches / len(predicted_ms) if predicted_ms else float(not reference_ms)
    recall = matches / len(reference_ms) if reference_ms else float(not predicted_ms)
    f1 = (
        0.0
        if precision + recall == 0
        else 2 * precision * recall / (precision + recall)
    )
    return BoundaryMetrics(
        precision=precision,
        recall=recall,
        f1=f1,
        timing_mae_ms=float(np.mean(errors)) if errors else None,
    )


def compare_sources(
    records: tuple[PredictionRecord, ...],
) -> dict[str, dict[str, int | float | None]]:
    """Compare sources only when they cover the same `(trial, task)` keys."""

    grouped: dict[str, list[PredictionRecord]] = {}
    for record in records:
        grouped.setdefault(record.source, []).append(record)
    key_sets = {
        source: {(item.trial_id, item.task) for item in items}
        for source, items in grouped.items()
    }
    if len({frozenset(keys) for keys in key_sets.values()}) > 1:
        raise ValueError(
            "learned and heuristic predictions must use identical examples"
        )
    return {
        source: selective_metrics(tuple(items)).as_dict()
        for source, items in sorted(grouped.items())
    }
