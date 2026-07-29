"""Tests for vertical-jump analyzer configuration."""

import pytest

from fitness_coach.exercises import ExerciseSpec
from fitness_coach.exercises.vertical_jump import (
    VerticalJumpAnalyzer,
    VerticalJumpConfig,
)


@pytest.mark.parametrize(
    ("changes", "message"),
    [
        ({"calibration_samples": 1}, "calibration_samples"),
        ({"stability_tolerance": 0}, "stability_tolerance"),
        ({"minimum_visibility": 2}, "minimum_visibility"),
        ({"minimum_presence": -1}, "minimum_presence"),
        ({"lost_after_ms": 0}, "lost_after_ms"),
        ({"minimum_air_time_ms": -1}, "minimum_air_time_ms"),
        ({"landing_ratio": 0.08}, "landing_ratio"),
        ({"score_low_max": 0.32}, "score_low_max"),
    ],
)
def test_config_rejects_invalid_thresholds(
    changes: dict[str, object], message: str
) -> None:
    with pytest.raises((TypeError, ValueError), match=message):
        VerticalJumpConfig(**changes)  # type: ignore[arg-type]


def test_config_is_derived_from_exercise_spec(vertical_jump_spec: ExerciseSpec) -> None:
    config = VerticalJumpConfig.from_spec(vertical_jump_spec)

    assert config.calibration_samples == 30
    assert config.takeoff_ratio == 0.08
    assert config.landing_ratio == 0.04
    assert config.minimum_air_time_ms == 100
    assert config.score_medium_max == 0.32


def test_analyzer_requires_matching_exercise_and_phases(
    vertical_jump_spec: ExerciseSpec,
) -> None:
    wrong_id = vertical_jump_spec.model_copy(update={"exercise_id": "squat"})
    with pytest.raises(ValueError, match="exercise_id"):
        VerticalJumpAnalyzer(wrong_id)

    missing_phase = vertical_jump_spec.model_copy(
        update={"phases": vertical_jump_spec.phases[:2]}
    )
    with pytest.raises(ValueError, match="required phases"):
        VerticalJumpAnalyzer(missing_phase)


def test_spec_parameter_must_be_numeric(vertical_jump_spec: ExerciseSpec) -> None:
    invalid = vertical_jump_spec.model_copy(
        update={"parameters": {"calibration_samples": "many"}}
    )

    with pytest.raises(ValueError, match="must be numeric"):
        VerticalJumpConfig.from_spec(invalid)


def test_spec_requires_expected_transition_shape(
    vertical_jump_spec: ExerciseSpec,
) -> None:
    invalid = vertical_jump_spec.model_copy(update={"transitions": ()})

    with pytest.raises(ValueError, match="ready->jumping"):
        VerticalJumpConfig.from_spec(invalid)
