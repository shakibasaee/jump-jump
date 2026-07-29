"""Tests for declarative coaching-rule evaluation."""

from collections.abc import Mapping

import pytest

from fitness_coach.coaching import FeedbackRuleEngine
from fitness_coach.domain import (
    AnalysisResult,
    ExercisePhase,
    FeedbackSeverity,
    MetricValue,
)
from fitness_coach.exercises import ExerciseSpec


def spec(*rules: Mapping[str, object]) -> ExerciseSpec:
    return ExerciseSpec.model_validate(
        {
            "exercise_id": "test_move",
            "display_name": "Test Move",
            "version": 1,
            "required_landmarks": ["left_hip"],
            "initial_phase": "active",
            "phases": [{"phase_id": "active"}, {"phase_id": "rest"}],
            "coaching_rules": rules,
        }
    )


def rule(
    rule_id: str,
    *,
    operator: str = "gt",
    threshold: float = 10,
    severity: str = "warning",
    priority: int = 0,
    minimum_duration_ms: int = 0,
    cooldown_ms: int = 1000,
) -> dict[str, object]:
    return {
        "rule_id": rule_id,
        "message": f"Correct {rule_id}",
        "severity": severity,
        "priority": priority,
        "phases": ["active"],
        "minimum_duration_ms": minimum_duration_ms,
        "cooldown_ms": cooldown_ms,
        "conditions": [
            {"metric": "angle", "operator": operator, "threshold": threshold}
        ],
    }


def result(timestamp_ms: int, value: float, phase: str = "active") -> AnalysisResult:
    return AnalysisResult(
        frame_timestamp_ms=timestamp_ms,
        phase=ExercisePhase(
            exercise_id="test_move",
            phase_id=phase,
            entered_at_ms=0,
            sequence_index=0,
        ),
        metrics=(MetricValue(name="angle", value=value),),
    )


def test_engine_debounces_and_rate_limits_persistent_feedback() -> None:
    engine = FeedbackRuleEngine(
        spec(rule("posture", minimum_duration_ms=200, cooldown_ms=500))
    )

    assert not engine.evaluate(result(0, 20))
    event = engine.evaluate(result(200, 20))[0]
    assert event.rule_id == "posture"
    assert event.context == {"angle": 20}
    assert not engine.evaluate(result(400, 20))
    assert engine.evaluate(result(700, 20))[0].timestamp_ms == 700


def test_false_condition_or_wrong_phase_restarts_debounce() -> None:
    engine = FeedbackRuleEngine(spec(rule("depth", minimum_duration_ms=100)))

    assert not engine.evaluate(result(0, 20))
    assert not engine.evaluate(result(50, 5))
    assert not engine.evaluate(result(100, 20, phase="rest"))
    assert not engine.evaluate(result(150, 20))
    assert engine.evaluate(result(250, 20))


def test_engine_selects_severity_then_priority_deterministically() -> None:
    engine = FeedbackRuleEngine(
        spec(
            rule("info", severity="info", priority=100),
            rule("warning_low", priority=1),
            rule("warning_high", priority=20),
        ),
        maximum_events_per_frame=2,
    )

    events = engine.evaluate(result(0, 20))

    assert [event.rule_id for event in events] == ["warning_high", "warning_low"]
    assert all(event.severity is FeedbackSeverity.WARNING for event in events)


@pytest.mark.parametrize(
    ("operator", "value", "expected"),
    [
        ("gt", 10, False),
        ("gte", 10, True),
        ("lt", 10, False),
        ("lte", 10, True),
    ],
)
def test_engine_supports_every_comparison(
    operator: str, value: float, expected: bool
) -> None:
    engine = FeedbackRuleEngine(spec(rule("compare", operator=operator)))

    assert bool(engine.evaluate(result(0, value))) is expected


def test_engine_rejects_invalid_configuration_and_results() -> None:
    with pytest.raises(ValueError, match="at least 1"):
        FeedbackRuleEngine(spec(), maximum_events_per_frame=0)

    engine = FeedbackRuleEngine(spec(rule("posture")))
    engine.evaluate(result(10, 20))
    with pytest.raises(ValueError, match="timestamps"):
        engine.evaluate(result(10, 20))

    mismatched = AnalysisResult(
        frame_timestamp_ms=20,
        phase=ExercisePhase(
            exercise_id="other",
            phase_id="active",
            entered_at_ms=0,
            sequence_index=0,
        ),
    )
    with pytest.raises(ValueError, match="does not match"):
        engine.evaluate(mismatched)


def test_reset_clears_chronology_and_rule_state() -> None:
    engine = FeedbackRuleEngine(spec(rule("posture", minimum_duration_ms=100)))
    engine.evaluate(result(10, 20))
    engine.reset()

    assert not engine.evaluate(result(0, 20))
