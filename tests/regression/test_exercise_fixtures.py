"""Lock documented movement behavior to reviewable JSON fixtures."""

from pathlib import Path

from pydantic import BaseModel, ConfigDict

from fitness_coach.domain import MetricValue, RepEvent
from fitness_coach.exercises import ExerciseSpec
from fitness_coach.exercises.squat import SquatAnalyzer
from fitness_coach.exercises.vertical_jump import (
    VerticalJumpAnalyzer,
    VerticalJumpConfig,
)
from tests.exercises.squat.conftest import squat_pose, squat_spec
from tests.exercises.vertical_jump.conftest import jump_pose, vertical_jump_spec

__all__ = ["squat_spec", "vertical_jump_spec"]


class FixtureModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class SquatFrame(FixtureModel):
    timestamp_ms: int
    phase: str
    knee_angle: float


class SquatFixture(FixtureModel):
    frames: tuple[SquatFrame, ...]
    expected_repetitions: int
    expected_duration_ms: int
    expected_knee_rom: float


class JumpFrame(FixtureModel):
    timestamp_ms: int
    phase: str
    hip_y: float


class JumpFixture(FixtureModel):
    calibration_samples: int
    frames: tuple[JumpFrame, ...]
    expected_repetitions: int
    expected_duration_ms: int
    expected_score: float


def fixture_text(name: str) -> str:
    path = Path(__file__).parent / "fixtures" / name
    return path.read_text(encoding="utf-8")


def metric(metrics: tuple[MetricValue, ...], name: str) -> float:
    return next(item.value for item in metrics if item.name == name)


def test_squat_behavior_matches_reviewable_fixture(squat_spec: ExerciseSpec) -> None:
    data = SquatFixture.model_validate_json(fixture_text("squat_complete.json"))
    analyzer = SquatAnalyzer(squat_spec)
    result = None
    for frame in data.frames:
        result = analyzer.process(
            squat_pose(frame.timestamp_ms, knee_angle=frame.knee_angle)
        )
        assert result.phase is not None
        assert result.phase.phase_id == frame.phase

    assert result is not None
    event = result.events[0]
    assert isinstance(event, RepEvent)
    assert event.repetition_index == data.expected_repetitions
    assert event.duration_ms == data.expected_duration_ms
    assert metric(result.metrics, "knee_rom") == data.expected_knee_rom


def test_vertical_jump_behavior_matches_reviewable_fixture(
    vertical_jump_spec: ExerciseSpec,
) -> None:
    data = JumpFixture.model_validate_json(fixture_text("vertical_jump_complete.json"))
    analyzer = VerticalJumpAnalyzer(
        vertical_jump_spec,
        VerticalJumpConfig(calibration_samples=data.calibration_samples),
    )
    result = None
    for frame in data.frames:
        result = analyzer.process(jump_pose(frame.timestamp_ms, hip_y=frame.hip_y))
        assert result.phase is not None
        assert result.phase.phase_id == frame.phase

    assert result is not None
    event = result.events[0]
    assert isinstance(event, RepEvent)
    assert analyzer.repetition_count == data.expected_repetitions
    assert event.duration_ms == data.expected_duration_ms
    assert event.score == data.expected_score
