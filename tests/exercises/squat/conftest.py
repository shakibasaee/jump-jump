"""Deterministic squat pose fixtures."""

import math

import pytest

from fitness_coach.config import DEFAULT_EXERCISE_CONFIG_DIRECTORY
from fitness_coach.domain import Landmark, LandmarkName, PoseFrame
from fitness_coach.exercises import ExerciseSpec, load_exercise_spec


@pytest.fixture
def squat_spec() -> ExerciseSpec:
    return load_exercise_spec(DEFAULT_EXERCISE_CONFIG_DIRECTORY / "squat.toml")


def _side_points(
    *, base_x: float, knee_angle: float, hip_angle: float, torso_lean: float
) -> dict[str, tuple[float, float]]:
    hip = (base_x, 0.4)
    torso_radians = math.radians(-90 + torso_lean)
    shoulder = (
        hip[0] + 0.2 * math.cos(torso_radians),
        hip[1] + 0.2 * math.sin(torso_radians),
    )
    thigh_direction = math.radians(-90 + hip_angle)
    knee = (
        hip[0] + 0.2 * math.cos(thigh_direction),
        hip[1] + 0.2 * math.sin(thigh_direction),
    )
    knee_to_hip_direction = thigh_direction + math.pi
    shin_direction = knee_to_hip_direction - math.radians(knee_angle)
    ankle = (
        knee[0] + 0.2 * math.cos(shin_direction),
        knee[1] + 0.2 * math.sin(shin_direction),
    )
    return {"shoulder": shoulder, "hip": hip, "knee": knee, "ankle": ankle}


def squat_pose(
    timestamp_ms: int,
    *,
    knee_angle: float,
    hip_angle: float | None = None,
    right_knee_angle: float | None = None,
    torso_lean: float = 0,
    confidence: float = 1.0,
    track_id: str = "primary",
) -> PoseFrame:
    hip_angle = knee_angle if hip_angle is None else hip_angle
    right_knee_angle = knee_angle if right_knee_angle is None else right_knee_angle
    left = _side_points(
        base_x=0.45,
        knee_angle=knee_angle,
        hip_angle=hip_angle,
        torso_lean=torso_lean,
    )
    right = _side_points(
        base_x=0.55,
        knee_angle=right_knee_angle,
        hip_angle=hip_angle,
        torso_lean=torso_lean,
    )
    positions = {
        LandmarkName.LEFT_SHOULDER: left["shoulder"],
        LandmarkName.RIGHT_SHOULDER: right["shoulder"],
        LandmarkName.LEFT_HIP: left["hip"],
        LandmarkName.RIGHT_HIP: right["hip"],
        LandmarkName.LEFT_KNEE: left["knee"],
        LandmarkName.RIGHT_KNEE: right["knee"],
        LandmarkName.LEFT_ANKLE: left["ankle"],
        LandmarkName.RIGHT_ANKLE: right["ankle"],
    }
    landmarks = {
        name: Landmark(
            name=name,
            x=x,
            y=y,
            visibility=confidence,
            presence=confidence,
        )
        for name, (x, y) in positions.items()
    }
    return PoseFrame(
        timestamp_ms=timestamp_ms,
        landmarks=landmarks,
        track_id=track_id,
    )
