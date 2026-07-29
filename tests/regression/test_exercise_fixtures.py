"""Lock documented movement behavior to reviewable JSON fixtures."""

import json
from pathlib import Path
from typing import TypedDict

import pytest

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


class FixtureFrame(TypedDict):
    timestamp_ms: int
    phase: str
    knee_angle: float
    hip_y: float


def fixture(name: str) -> dict[str, object]:
    path = Path(__file__).parent / "fixtures" / name
    return json.loads(path.read_text(encoding="utf-8"))  # type: ignore[no-any-return]


def metric(metrics: tuple[MetricValue, ...], name: str) -> float:
    return next(item.value for item in metrics if item.name == name)


def test_squat_behavior_matches_reviewable_fixture(squat_spec: ExerciseSpec) -> None:
    data = fixture("squat_complete.json")
    analyzer = SquatAnalyzer(squat_spec)
    result = None
    for raw in data["frames"]:  # type: ignore[union-attr]
        frame = raw  # type: ignore[assignment]
        result = analyzer.process(
            squat_pose(frame["timestamp_ms"], knee_angle=frame["knee_angle"])
        )
        assert result.phase is not None
        assert result.phase.phase_id == frame["phase"]

    assert result is not None
    event = result.events[0]
    assert isinstance(event, RepEvent)
    assert event.repetition_index == data["expected_repetitions"]
    assert event.duration_ms == data["expected_duration_ms"]
    assert metric(result.metrics, "knee_rom") == data["expected_knee_rom"]


def test_vertical_jump_behavior_matches_reviewable_fixture(
    vertical_jump_spec: ExerciseSpec,
) -> None:
    data = fixture("vertical_jump_complete.json")
    analyzer = VerticalJumpAnalyzer(
        vertical_jump_spec,
        VerticalJumpConfig(calibration_samples=int(data["calibration_samples"])),
    )
    result = None
    for raw in data["frames"]:  # type: ignore[union-attr]
        frame = raw  # type: ignore[assignment]
        result = analyzer.process(
            jump_pose(frame["timestamp_ms"], hip_y=frame["hip_y"])
        )
        assert result.phase is not None
        assert result.phase.phase_id == frame["phase"]

    assert result is not None
    event = result.events[0]
    assert isinstance(event, RepEvent)
    assert analyzer.repetition_count == data["expected_repetitions"]
    assert event.duration_ms == data["expected_duration_ms"]
    assert event.score == data["expected_score"]
