"""API client and pose payload fixtures."""

from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from fitness_coach.api import create_app
from fitness_coach.application import build_application
from fitness_coach.config import Settings
from fitness_coach.domain import PoseFrame
from tests.exercises.squat.conftest import squat_pose


@pytest.fixture
def client() -> TestClient:
    root = Path(__file__).parents[2]
    container = build_application(
        Settings(session_rest_after_ms=1000, _env_file=None),
        config_directory=root / "configs" / "exercises",
        load_plugins=False,
    )
    return TestClient(create_app(container))


def frame_payload(frame: PoseFrame) -> dict[str, Any]:
    return {
        "timestamp_ms": frame.timestamp_ms,
        "track_id": frame.track_id,
        "coordinate_space": frame.coordinate_space.value,
        "landmarks": [
            {
                "name": name.value,
                "x": landmark.x,
                "y": landmark.y,
                "z": landmark.z,
                "visibility": landmark.visibility,
                "presence": landmark.presence,
            }
            for name, landmark in frame.landmarks.items()
        ],
    }


def squat_payload(timestamp_ms: int, knee_angle: float) -> dict[str, Any]:
    return frame_payload(squat_pose(timestamp_ms, knee_angle=knee_angle))
