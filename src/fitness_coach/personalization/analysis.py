"""Robust personal baselines, longitudinal changes, and set deterioration."""

from __future__ import annotations

import statistics
from collections import defaultdict
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from itertools import pairwise

from fitness_coach.personalization.models import (
    METRIC_UNITS,
    ChangeDirection,
    CoachingObservation,
    CoachingPacket,
    CoachingRecommendation,
    DeteriorationKind,
    LongitudinalChange,
    MetricBaseline,
    MetricEvidence,
    PersonalMetric,
    ReplayErrorMarker,
    ReplayFrame,
    RepProfile,
    RepReplay,
    UserBaseline,
)


def build_user_baseline(
    reps: Sequence[RepProfile],
    *,
    minimum_repetitions: int = 5,
    minimum_confidence: float = 0.6,
) -> UserBaseline | None:
    """Build a robust median/MAD baseline for one user and exercise."""

    if minimum_repetitions < 2:
        raise ValueError("minimum_repetitions must be at least two")
    if not 0 <= minimum_confidence <= 1:
        raise ValueError("minimum_confidence must be between zero and one")
    if not reps:
        return None
    user_exercises = {(item.user_id, item.exercise_id) for item in reps}
    if len(user_exercises) != 1:
        raise ValueError("baseline repetitions must share one user and exercise")
    metrics: dict[PersonalMetric, MetricBaseline] = {}
    for metric in PersonalMetric:
        accepted = [
            (item.values[metric], item.confidence[metric])
            for item in reps
            if metric in item.values and item.confidence[metric] >= minimum_confidence
        ]
        if len(accepted) < minimum_repetitions:
            continue
        values = [value for value, _ in accepted]
        median = statistics.median(values)
        deviation = statistics.median(abs(value - median) for value in values)
        metrics[metric] = MetricBaseline(
            metric=metric,
            median=median,
            median_absolute_deviation=deviation,
            sample_size=len(values),
            confidence=statistics.fmean(confidence for _, confidence in accepted),
            unit=METRIC_UNITS[metric],
        )
    if not metrics:
        return None
    user_id, exercise_id = next(iter(user_exercises))
    return UserBaseline(
        user_id=user_id,
        exercise_id=exercise_id,
        built_through_ms=max(item.ended_at_ms for item in reps),
        metrics=metrics,
        contributing_repetitions=len(reps),
    )


def longitudinal_changes(
    reps: Sequence[RepProfile], *, stable_relative_threshold: float = 0.03
) -> tuple[LongitudinalChange, ...]:
    """Compare adjacent session medians without pooling participants."""

    if stable_relative_threshold < 0:
        raise ValueError("stable_relative_threshold cannot be negative")
    grouped: dict[str, list[RepProfile]] = defaultdict(list)
    for rep in reps:
        grouped[rep.session_id].append(rep)
    sessions = sorted(
        grouped.values(), key=lambda items: min(x.started_at_ms for x in items)
    )
    changes: list[LongitudinalChange] = []
    for previous, current in pairwise(sessions):
        _require_same_identity((*previous, *current))
        for metric in PersonalMetric:
            previous_values = [
                item.values[metric] for item in previous if metric in item.values
            ]
            current_values = [
                item.values[metric] for item in current if metric in item.values
            ]
            if not previous_values or not current_values:
                continue
            previous_value = statistics.median(previous_values)
            current_value = statistics.median(current_values)
            absolute = current_value - previous_value
            relative = None if previous_value == 0 else absolute / previous_value
            direction = ChangeDirection.STABLE
            if relative is None:
                if absolute > 0:
                    direction = ChangeDirection.INCREASED
                elif absolute < 0:
                    direction = ChangeDirection.DECREASED
            elif abs(relative) > stable_relative_threshold:
                direction = (
                    ChangeDirection.INCREASED
                    if relative > 0
                    else ChangeDirection.DECREASED
                )
            confidences = [
                item.confidence[metric]
                for item in (*previous, *current)
                if metric in item.confidence
            ]
            changes.append(
                LongitudinalChange(
                    metric=metric,
                    previous_value=previous_value,
                    current_value=current_value,
                    absolute_change=absolute,
                    relative_change=relative,
                    direction=direction,
                    confidence=statistics.fmean(confidences),
                    previous_session_id=previous[0].session_id,
                    current_session_id=current[0].session_id,
                )
            )
    return tuple(changes)


@dataclass(frozen=True, slots=True, kw_only=True)
class DeteriorationPolicy:
    reference_repetitions: int = 3
    rom_loss_fraction: float = 0.10
    concentric_slowdown_fraction: float = 0.15
    symmetry_loss: float = 0.10
    consistency_loss: float = 0.15
    minimum_confidence: float = 0.65

    def __post_init__(self) -> None:
        if self.reference_repetitions < 2:
            raise ValueError("reference_repetitions must be at least two")
        values = (
            self.rom_loss_fraction,
            self.concentric_slowdown_fraction,
            self.symmetry_loss,
            self.consistency_loss,
            self.minimum_confidence,
        )
        if any(value < 0 or value > 1 for value in values):
            raise ValueError("deterioration thresholds must be between zero and one")


_DEFINITIONS = {
    DeteriorationKind.ROM_LOSS: (
        "Range of motion decreased compared with the first repetitions in this set.",
        "On the next rep, match the controlled range from your first repetitions.",
    ),
    DeteriorationKind.SLOWER_CONCENTRIC: (
        "The concentric phase took longer than in the first repetitions of this set.",
        "Use a steady upward drive while keeping the same movement path.",
    ),
    DeteriorationKind.INCREASING_ASYMMETRY: (
        "Left-right symmetry decreased compared with the start of this set.",
        "Set both sides evenly before starting the next repetition.",
    ),
    DeteriorationKind.TECHNIQUE_INCONSISTENCY: (
        "Movement consistency decreased compared with the start of this set.",
        "Repeat the same setup and tempo you used on your first repetitions.",
    ),
}


def detect_within_set_deterioration(
    reps: Sequence[RepProfile], *, policy: DeteriorationPolicy | None = None
) -> CoachingPacket:
    """Describe late-set changes and attach exactly one cue to each observation."""

    selected = policy or DeteriorationPolicy()
    if len(reps) <= selected.reference_repetitions:
        return CoachingPacket()
    ordered = sorted(reps, key=lambda item: item.repetition_index)
    _require_same_set(ordered)
    reference = ordered[: selected.reference_repetitions]
    observations: list[CoachingObservation] = []
    recommendations: list[CoachingRecommendation] = []
    checks: tuple[
        tuple[DeteriorationKind, PersonalMetric, Callable[[float, float], bool]], ...
    ] = (
        (
            DeteriorationKind.ROM_LOSS,
            PersonalMetric.RANGE_OF_MOTION,
            lambda observed, baseline: (
                observed < baseline * (1 - selected.rom_loss_fraction)
            ),
        ),
        (
            DeteriorationKind.SLOWER_CONCENTRIC,
            PersonalMetric.CONCENTRIC_TEMPO,
            lambda observed, baseline: (
                observed > baseline * (1 + selected.concentric_slowdown_fraction)
            ),
        ),
        (
            DeteriorationKind.INCREASING_ASYMMETRY,
            PersonalMetric.SYMMETRY,
            lambda observed, baseline: observed < baseline - selected.symmetry_loss,
        ),
        (
            DeteriorationKind.TECHNIQUE_INCONSISTENCY,
            PersonalMetric.CONSISTENCY,
            lambda observed, baseline: observed < baseline - selected.consistency_loss,
        ),
    )
    for rep in ordered[selected.reference_repetitions :]:
        for kind, metric, deteriorated in checks:
            if (
                metric not in rep.values
                or rep.confidence.get(metric, 0) < selected.minimum_confidence
            ):
                continue
            reference_values = [
                item.values[metric] for item in reference if metric in item.values
            ]
            reference_confidence = [
                item.confidence[metric]
                for item in reference
                if metric in item.confidence
            ]
            if len(reference_values) != len(reference):
                continue
            baseline = statistics.median(reference_values)
            observed = rep.values[metric]
            if not deteriorated(observed, baseline):
                continue
            confidence = min(
                rep.confidence[metric], statistics.fmean(reference_confidence)
            )
            relative = None if baseline == 0 else (observed - baseline) / baseline
            observation_id = (
                f"set{rep.set_index}-rep{rep.repetition_index}-{kind.value}"
            )
            what_happened, cue = _DEFINITIONS[kind]
            observation = CoachingObservation(
                observation_id=observation_id,
                kind=kind,
                what_happened=what_happened,
                set_index=rep.set_index,
                repetition_index=rep.repetition_index,
                started_at_ms=rep.started_at_ms,
                ended_at_ms=rep.ended_at_ms,
                confidence=confidence,
                supporting_metric=MetricEvidence(
                    metric=metric,
                    reference_value=baseline,
                    observed_value=observed,
                    absolute_change=observed - baseline,
                    relative_change=relative,
                    unit=METRIC_UNITS[metric],
                ),
            )
            observations.append(observation)
            recommendations.append(
                CoachingRecommendation(
                    observation_id=observation_id,
                    actionable_cue=cue,
                    confidence=confidence,
                )
            )
    return CoachingPacket(
        observations=tuple(observations),
        coaching_recommendations=tuple(recommendations),
    )


def build_rep_replay(
    rep: RepProfile,
    frames: Sequence[ReplayFrame],
    observations: Sequence[CoachingObservation],
) -> RepReplay:
    """Create a pose-only replay and place observations at their end timestamps."""

    selected_frames = tuple(
        frame
        for frame in frames
        if rep.started_at_ms <= frame.timestamp_ms <= rep.ended_at_ms
    )
    markers = tuple(
        ReplayErrorMarker(
            timestamp_ms=min(item.ended_at_ms, rep.ended_at_ms),
            observation_id=item.observation_id,
            label=item.what_happened,
            confidence=item.confidence,
            supporting_metric=item.supporting_metric,
        )
        for item in observations
        if item.set_index == rep.set_index
        and item.repetition_index == rep.repetition_index
    )
    return RepReplay(
        session_id=rep.session_id,
        repetition_index=rep.repetition_index,
        started_at_ms=rep.started_at_ms,
        ended_at_ms=rep.ended_at_ms,
        frames=selected_frames,
        error_markers=markers,
    )


def _require_same_identity(reps: Sequence[RepProfile]) -> None:
    if len({(item.user_id, item.exercise_id) for item in reps}) != 1:
        raise ValueError("longitudinal repetitions must share one user and exercise")


def _require_same_set(reps: Sequence[RepProfile]) -> None:
    _require_same_identity(reps)
    keys = {(item.session_id, item.set_index) for item in reps}
    if len(keys) != 1:
        raise ValueError("deterioration detection accepts one set at a time")
    indexes = [item.repetition_index for item in reps]
    if indexes != list(range(indexes[0], indexes[0] + len(indexes))):
        raise ValueError("set repetition indexes must be contiguous")
