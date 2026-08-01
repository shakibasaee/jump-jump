"""Stateful evaluation of declarative coaching rules."""

import math
from dataclasses import dataclass

from fitness_coach.domain import AnalysisResult, FeedbackEvent, FeedbackSeverity
from fitness_coach.exercises.config import (
    ConditionOperator,
    ConditionSpec,
    ExerciseSpec,
    FeedbackRuleSpec,
)

_SEVERITY_RANK = {
    FeedbackSeverity.INFO: 0,
    FeedbackSeverity.WARNING: 1,
    FeedbackSeverity.CRITICAL: 2,
}


@dataclass(slots=True)
class _RuleState:
    active_since_ms: int | None = None
    last_emitted_ms: int | None = None


class FeedbackRuleEngine:
    """Turn analyzer metrics into rate-limited actionable feedback events."""

    def __init__(
        self, spec: ExerciseSpec, *, maximum_events_per_frame: int = 1
    ) -> None:
        if maximum_events_per_frame < 1:
            raise ValueError("maximum_events_per_frame must be at least 1")
        self._exercise_id = spec.exercise_id
        self._rules = spec.coaching_rules
        self._maximum_events_per_frame = maximum_events_per_frame
        self._states = {rule.rule_id: _RuleState() for rule in self._rules}
        self._last_timestamp_ms: int | None = None

    @property
    def exercise_id(self) -> str:
        return self._exercise_id

    def evaluate(self, result: AnalysisResult) -> tuple[FeedbackEvent, ...]:
        """Evaluate one chronological analyzer result against every rule."""

        timestamp_ms = result.frame_timestamp_ms
        if (
            self._last_timestamp_ms is not None
            and timestamp_ms <= self._last_timestamp_ms
        ):
            raise ValueError("analysis result timestamps must increase")
        self._last_timestamp_ms = timestamp_ms
        if result.phase is not None and result.phase.exercise_id != self.exercise_id:
            raise ValueError("analysis result exercise does not match rule engine")

        phase_id = None if result.phase is None else result.phase.phase_id
        metrics = {metric.name: metric.value for metric in result.metrics}
        metric_confidence = {
            metric.name: metric.confidence for metric in result.metrics
        }
        candidates: list[tuple[FeedbackRuleSpec, FeedbackEvent]] = []
        for rule in self._rules:
            state = self._states[rule.rule_id]
            if not self._matches(rule, phase_id, metrics):
                state.active_since_ms = None
                continue
            if state.active_since_ms is None:
                state.active_since_ms = timestamp_ms
            if timestamp_ms - state.active_since_ms < rule.minimum_duration_ms:
                continue
            if (
                state.last_emitted_ms is not None
                and timestamp_ms - state.last_emitted_ms < rule.cooldown_ms
            ):
                continue
            context = {
                condition.metric: metrics[condition.metric]
                for condition in rule.conditions
            }
            candidates.append(
                (
                    rule,
                    FeedbackEvent(
                        exercise_id=self.exercise_id,
                        rule_id=rule.rule_id,
                        message=rule.message,
                        severity=rule.severity,
                        timestamp_ms=timestamp_ms,
                        context=context,
                        confidence=min(
                            (
                                metric_confidence[condition.metric]
                                for condition in rule.conditions
                            ),
                            default=(
                                1.0 if result.phase is None else result.phase.confidence
                            ),
                        ),
                    ),
                )
            )

        candidates.sort(
            key=lambda item: (
                -_SEVERITY_RANK[item[0].severity],
                -item[0].priority,
                item[0].rule_id,
            )
        )
        selected = candidates[: self._maximum_events_per_frame]
        for rule, _ in selected:
            self._states[rule.rule_id].last_emitted_ms = timestamp_ms
        return tuple(event for _, event in selected)

    def reset(self) -> None:
        """Clear debounce, cooldown, and chronology state."""

        for state in self._states.values():
            state.active_since_ms = None
            state.last_emitted_ms = None
        self._last_timestamp_ms = None

    @staticmethod
    def _matches(
        rule: FeedbackRuleSpec,
        phase_id: str | None,
        metrics: dict[str, float],
    ) -> bool:
        if rule.phases and phase_id not in rule.phases:
            return False
        return all(
            condition.metric in metrics
            and _compare(metrics[condition.metric], condition)
            for condition in rule.conditions
        )


def _compare(value: float, condition: ConditionSpec) -> bool:
    if not math.isfinite(value):
        return False
    if condition.operator is ConditionOperator.GREATER_THAN:
        return value > condition.threshold
    if condition.operator is ConditionOperator.GREATER_THAN_OR_EQUAL:
        return value >= condition.threshold
    if condition.operator is ConditionOperator.LESS_THAN:
        return value < condition.threshold
    return value <= condition.threshold
