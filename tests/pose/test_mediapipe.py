"""Tests for MediaPipe mapping and lifecycle without loading an ML model."""

from dataclasses import dataclass
from pathlib import Path
from typing import cast

import numpy as np
import pytest

from fitness_coach.domain import LandmarkName
from fitness_coach.pose import (
    EstimatorClosedError,
    ImageFrame,
    MediaPipePoseConfig,
    MediaPipePoseEstimator,
    NonMonotonicTimestampError,
    PoseEstimationError,
    PoseEstimator,
)
from fitness_coach.pose.mediapipe import _PoseTask


@dataclass
class RawLandmark:
    x: float = 0.1
    y: float = 0.2
    z: float = -0.3
    visibility: float | None = 0.9
    presence: float | None = 0.8


@dataclass
class Result:
    pose_landmarks: list[list[RawLandmark]]


class Task:
    def __init__(self, result: Result) -> None:
        self.result = result
        self.calls: list[tuple[object, int]] = []
        self.close_calls = 0
        self.error: Exception | None = None

    def detect_for_video(self, image: object, timestamp_ms: int) -> Result:
        if self.error is not None:
            raise self.error
        self.calls.append((image, timestamp_ms))
        return self.result

    def close(self) -> None:
        self.close_calls += 1
        if self.error is not None:
            raise self.error


def frame(timestamp_ms: int = 100) -> ImageFrame:
    return ImageFrame(
        timestamp_ms=timestamp_ms,
        data=np.zeros((2, 3, 3), dtype=np.uint8),
        source_id="video",
    )


def task_with_poses(count: int = 1) -> Task:
    poses = [
        [RawLandmark() for _ in range(len(LandmarkName))] for _ in range(count)
    ]
    return Task(Result(pose_landmarks=poses))


def estimator(task: Task, *, max_poses: int = 1) -> MediaPipePoseEstimator:
    return MediaPipePoseEstimator(
        task=cast(_PoseTask, task),
        image_factory=lambda data: ("media-pipe-image", data.shape),
        max_poses=max_poses,
    )


def test_estimator_maps_all_landmarks_to_domain_pose() -> None:
    task = task_with_poses()
    adapter = estimator(task)

    poses = adapter.estimate(frame())

    assert isinstance(adapter, PoseEstimator)
    assert len(poses) == 1
    assert poses[0].timestamp_ms == 100
    assert poses[0].track_id == "primary"
    assert tuple(poses[0].landmarks) == tuple(LandmarkName)
    assert poses[0].landmarks[LandmarkName.NOSE].visibility == 0.9
    assert task.calls[0][1] == 100


def test_estimator_maps_missing_optional_confidence_to_zero() -> None:
    task = task_with_poses()
    task.result.pose_landmarks[0][0].visibility = None
    task.result.pose_landmarks[0][0].presence = None

    pose = estimator(task).estimate(frame())[0]

    assert pose.landmarks[LandmarkName.NOSE].visibility == 0.0
    assert pose.landmarks[LandmarkName.NOSE].presence == 0.0


def test_estimator_supports_empty_and_multiple_pose_results() -> None:
    assert estimator(task_with_poses(0)).estimate(frame()) == ()

    poses = estimator(task_with_poses(2), max_poses=2).estimate(frame())
    assert [pose.track_id for pose in poses] == ["primary", "pose-1"]


def test_estimator_rejects_non_monotonic_timestamps() -> None:
    adapter = estimator(task_with_poses())
    adapter.estimate(frame(10))

    with pytest.raises(NonMonotonicTimestampError, match="greater"):
        adapter.estimate(frame(10))


def test_failed_inference_does_not_advance_timestamp() -> None:
    task = task_with_poses()
    adapter = estimator(task)
    task.error = RuntimeError("backend failed")

    with pytest.raises(PoseEstimationError, match="inference failed"):
        adapter.estimate(frame(10))
    task.error = None
    assert adapter.estimate(frame(10))[0].timestamp_ms == 10


def test_estimator_validates_backend_result_shape() -> None:
    excessive = estimator(task_with_poses(2), max_poses=1)
    with pytest.raises(PoseEstimationError, match="more poses"):
        excessive.estimate(frame())

    malformed_task = Task(Result(pose_landmarks=[[RawLandmark()]]))
    with pytest.raises(PoseEstimationError, match="landmark count"):
        estimator(malformed_task).estimate(frame())


def test_estimator_wraps_backend_value_errors() -> None:
    task = task_with_poses()
    task.error = ValueError("bad image")

    with pytest.raises(PoseEstimationError, match="inference failed"):
        estimator(task).estimate(frame())


def test_estimator_close_is_idempotent_and_blocks_inference() -> None:
    task = task_with_poses()
    adapter = estimator(task)

    adapter.close()
    adapter.close()

    assert task.close_calls == 1
    with pytest.raises(EstimatorClosedError, match="closed"):
        adapter.estimate(frame())


def test_estimator_wraps_close_failure_and_stays_closed() -> None:
    task = task_with_poses()
    task.error = RuntimeError("close failed")
    adapter = estimator(task)

    with pytest.raises(PoseEstimationError, match="failed to close"):
        adapter.close()
    adapter.close()
    assert task.close_calls == 1


def test_estimator_context_manager_closes_task() -> None:
    task = task_with_poses()

    with estimator(task) as adapter:
        assert adapter.capabilities.requires_monotonic_timestamps

    assert task.close_calls == 1


def test_config_validates_model_and_confidence(tmp_path: Path) -> None:
    config = MediaPipePoseConfig(model_path=tmp_path / "model.task")
    assert config.max_poses == 1

    with pytest.raises(ValueError, match="max_poses"):
        MediaPipePoseConfig(model_path=Path("model.task"), max_poses=0)
    with pytest.raises(ValueError, match="min_detection_confidence"):
        MediaPipePoseConfig(
            model_path=Path("model.task"), min_detection_confidence=1.1
        )
    with pytest.raises(ValueError, match="min_presence_confidence"):
        MediaPipePoseConfig(model_path=Path("model.task"), min_presence_confidence=-1)
    with pytest.raises(ValueError, match="min_tracking_confidence"):
        MediaPipePoseConfig(model_path=Path("model.task"), min_tracking_confidence=2)


def test_create_requires_explicit_local_model(tmp_path: Path) -> None:
    missing = tmp_path / "missing.task"

    with pytest.raises(FileNotFoundError, match="pose model not found"):
        MediaPipePoseEstimator.create(MediaPipePoseConfig(model_path=missing))


def test_constructor_rejects_invalid_pose_limit() -> None:
    with pytest.raises(ValueError, match="max_poses"):
        MediaPipePoseEstimator(
            task=cast(_PoseTask, task_with_poses()),
            image_factory=lambda data: data,
            max_poses=0,
        )
