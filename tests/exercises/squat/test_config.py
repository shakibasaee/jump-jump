"""Tests for squat analyzer configuration."""

import pytest

from fitness_coach.exercises import ExerciseSpec
from fitness_coach.exercises.squat import SquatAnalyzer, SquatConfig


@pytest.mark.parametrize(
    ("changes", "message"),
    [
        ({"minimum_visibility": 2}, "minimum_visibility"),
        ({"minimum_presence": -1}, "minimum_presence"),
        ({"lost_after_ms": 0}, "lost_after_ms"),
        ({"minimum_rep_duration_ms": -1}, "minimum_rep_duration_ms"),
        ({"standing_knee_angle": 0}, "standing_knee_angle"),
        ({"bottom_knee_angle": 160}, "knee thresholds"),
        ({"ascent_delta": 100}, "ascent_delta"),
        ({"score_mid_rom": 60}, "ROM thresholds"),
        ({"score_mid_symmetry": 95}, "symmetry thresholds"),
        ({"score_good_torso_lean": 45}, "torso thresholds"),
    ],
)
def test_config_rejects_invalid_values(
    changes: dict[str, object], message: str
) -> None:
    with pytest.raises((TypeError, ValueError), match=message):
        SquatConfig(**changes)  # type: ignore[arg-type]


def test_config_is_derived_from_spec(squat_spec: ExerciseSpec) -> None:
    config = SquatConfig.from_spec(squat_spec)

    assert config.standing_knee_angle == 160
    assert config.eccentric_knee_angle == 155
    assert config.bottom_knee_angle == 100
    assert config.minimum_rep_duration_ms == 500
    assert config.score_good_rom == 50
    assert config.score_good_symmetry == 90


def test_analyzer_requires_matching_id_and_phases(squat_spec: ExerciseSpec) -> None:
    with pytest.raises(ValueError, match="exercise_id"):
        SquatAnalyzer(squat_spec.model_copy(update={"exercise_id": "lunge"}))
    with pytest.raises(ValueError, match="required phases"):
        SquatAnalyzer(squat_spec.model_copy(update={"phases": squat_spec.phases[:2]}))


def test_spec_parameter_must_be_numeric(squat_spec: ExerciseSpec) -> None:
    invalid = squat_spec.model_copy(
        update={"parameters": {"standing_knee_angle": "straight"}}
    )
    with pytest.raises(ValueError, match="must be numeric"):
        SquatConfig.from_spec(invalid)
