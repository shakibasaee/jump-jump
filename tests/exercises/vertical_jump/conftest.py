"""Deterministic vertical-jump pose fixtures."""

import pytest

from fitness_coach.config import DEFAULT_EXERCISE_CONFIG_DIRECTORY
from fitness_coach.domain import Landmark, LandmarkName, PoseFrame
from fitness_coach.exercises import ExerciseSpec, load_exercise_spec


@pytest.fixture
def vertical_jump_spec() -> ExerciseSpec:
    return load_exercise_spec(
        DEFAULT_EXERCISE_CONFIG_DIRECTORY / "vertical_jump.toml"
    )


def jump_pose(
    timestamp_ms: int,
    *,
    hip_y: float = 0.5,
    shoulder_y: float = 0.2,
    confidence: float = 1.0,
    track_id: str = "primary",
) -> PoseFrame:
    coordinates = {
        LandmarkName.LEFT_SHOULDER: (0.4, shoulder_y),
        LandmarkName.RIGHT_SHOULDER: (0.6, shoulder_y),
        LandmarkName.LEFT_HIP: (0.45, hip_y),
        LandmarkName.RIGHT_HIP: (0.55, hip_y),
        LandmarkName.LEFT_KNEE: (0.45, hip_y + 0.2),
        LandmarkName.RIGHT_KNEE: (0.55, hip_y + 0.2),
        LandmarkName.LEFT_ANKLE: (0.45, hip_y + 0.4),
        LandmarkName.RIGHT_ANKLE: (0.55, hip_y + 0.4),
    }
    landmarks = {
        name: Landmark(
            name=name,
            x=x,
            y=y,
            visibility=confidence,
            presence=confidence,
        )
        for name, (x, y) in coordinates.items()
    }
    return PoseFrame(
        timestamp_ms=timestamp_ms,
        landmarks=landmarks,
        track_id=track_id,
    )
