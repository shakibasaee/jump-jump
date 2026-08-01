"""MediaPipe Tasks Pose Landmarker adapter."""

import hashlib
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from importlib import import_module
from pathlib import Path
from typing import Protocol, cast

import numpy as np
import numpy.typing as npt

from fitness_coach.domain import (
    CoordinateSpace,
    EstimatorMetadata,
    InferenceDevice,
    Landmark,
    LandmarkName,
    PoseFrame,
)
from fitness_coach.domain._validation import require_probability
from fitness_coach.pose.base import (
    EstimatorCapabilities,
    EstimatorClosedError,
    ImageFrame,
    NonMonotonicTimestampError,
    PoseEstimationError,
)


class _RawLandmark(Protocol):
    x: float
    y: float
    z: float
    visibility: float | None
    presence: float | None


class _PoseResult(Protocol):
    pose_landmarks: Sequence[Sequence[_RawLandmark]]


class _PoseTask(Protocol):
    def detect_for_video(self, image: object, timestamp_ms: int) -> _PoseResult: ...

    def close(self) -> None: ...


@dataclass(frozen=True, slots=True, kw_only=True)
class MediaPipePoseConfig:
    """Validated configuration for a MediaPipe pose landmarker."""

    model_path: Path
    max_poses: int = 1
    min_detection_confidence: float = 0.5
    min_presence_confidence: float = 0.5
    min_tracking_confidence: float = 0.5

    def __post_init__(self) -> None:
        object.__setattr__(self, "model_path", Path(self.model_path))
        if self.max_poses < 1:
            raise ValueError("max_poses must be at least 1")
        require_probability(self.min_detection_confidence, "min_detection_confidence")
        require_probability(self.min_presence_confidence, "min_presence_confidence")
        require_probability(self.min_tracking_confidence, "min_tracking_confidence")


class MediaPipePoseEstimator:
    """Synchronous MediaPipe VIDEO-mode adapter producing canonical pose frames."""

    def __init__(
        self,
        *,
        task: _PoseTask,
        image_factory: Callable[[npt.NDArray[np.uint8]], object],
        max_poses: int = 1,
        model_name: str = "MediaPipe Pose Landmarker",
        model_version: str = "unknown",
        model_checksum: str | None = None,
        inference_device: InferenceDevice = InferenceDevice.UNKNOWN,
    ) -> None:
        if max_poses < 1:
            raise ValueError("max_poses must be at least 1")
        self._task = task
        self._image_factory = image_factory
        self._closed = False
        self._last_timestamp_ms: int | None = None
        self._model_name = model_name
        self._model_version = model_version
        self._model_checksum = model_checksum
        self._inference_device = inference_device
        self._capabilities = EstimatorCapabilities(
            backend="mediapipe_pose_landmarker",
            max_poses=max_poses,
            coordinate_spaces=frozenset({CoordinateSpace.NORMALIZED_IMAGE}),
            requires_monotonic_timestamps=True,
        )

    @classmethod
    def create(cls, config: MediaPipePoseConfig) -> "MediaPipePoseEstimator":
        """Create a VIDEO-mode estimator from an existing local model artifact."""

        if not config.model_path.is_file():
            raise FileNotFoundError(f"pose model not found: {config.model_path}")

        try:
            mp = import_module("mediapipe")
        except ModuleNotFoundError as error:
            raise PoseEstimationError(
                "MediaPipe backend is not installed; install the 'mediapipe' extra"
            ) from error

        options = mp.tasks.vision.PoseLandmarkerOptions(
            base_options=mp.tasks.BaseOptions(
                model_asset_path=str(config.model_path.resolve())
            ),
            running_mode=mp.tasks.vision.RunningMode.VIDEO,
            num_poses=config.max_poses,
            min_pose_detection_confidence=config.min_detection_confidence,
            min_pose_presence_confidence=config.min_presence_confidence,
            min_tracking_confidence=config.min_tracking_confidence,
            output_segmentation_masks=False,
        )
        task = cast(
            _PoseTask, mp.tasks.vision.PoseLandmarker.create_from_options(options)
        )

        def image_factory(data: npt.NDArray[np.uint8]) -> object:
            return mp.Image(image_format=mp.ImageFormat.SRGB, data=data)

        return cls(
            task=task,
            image_factory=image_factory,
            max_poses=config.max_poses,
            model_version="0.10.21",
            model_checksum=hashlib.sha256(config.model_path.read_bytes()).hexdigest(),
        )

    @property
    def capabilities(self) -> EstimatorCapabilities:
        """Return MediaPipe adapter capabilities."""

        return self._capabilities

    def estimate(self, frame: ImageFrame) -> tuple[PoseFrame, ...]:
        """Run synchronous VIDEO-mode inference for one RGB frame."""

        if self._closed:
            raise EstimatorClosedError("MediaPipe pose estimator is closed")
        if (
            self._last_timestamp_ms is not None
            and frame.timestamp_ms <= self._last_timestamp_ms
        ):
            raise NonMonotonicTimestampError(
                "frame timestamp must be greater than the previous timestamp"
            )

        try:
            image = self._image_factory(frame.data)
            result = self._task.detect_for_video(image, frame.timestamp_ms)
            poses = self._map_result(result, frame)
        except PoseEstimationError:
            raise
        except (RuntimeError, ValueError) as error:
            raise PoseEstimationError("MediaPipe pose inference failed") from error

        self._last_timestamp_ms = frame.timestamp_ms
        return poses

    def _map_result(
        self, result: _PoseResult, frame: ImageFrame
    ) -> tuple[PoseFrame, ...]:
        if len(result.pose_landmarks) > self.capabilities.max_poses:
            raise PoseEstimationError("backend returned more poses than configured")

        mapped: list[PoseFrame] = []
        landmark_names = tuple(LandmarkName)
        for index, raw_pose in enumerate(result.pose_landmarks):
            if len(raw_pose) != len(landmark_names):
                raise PoseEstimationError(
                    "MediaPipe returned an unexpected landmark count"
                )
            landmarks = {
                name: Landmark(
                    name=name,
                    x=raw.x,
                    y=raw.y,
                    z=raw.z,
                    visibility=raw.visibility if raw.visibility is not None else 0.0,
                    presence=raw.presence if raw.presence is not None else 0.0,
                )
                for name, raw in zip(landmark_names, raw_pose, strict=True)
            }
            track_id = "primary" if index == 0 else f"pose-{index}"
            mapped.append(
                PoseFrame(
                    timestamp_ms=frame.timestamp_ms,
                    landmarks=landmarks,
                    coordinate_space=CoordinateSpace.NORMALIZED_IMAGE,
                    track_id=track_id,
                    estimator=EstimatorMetadata(
                        model_name=self._model_name,
                        model_version=self._model_version,
                        model_checksum=self._model_checksum,
                        coordinate_space=CoordinateSpace.NORMALIZED_IMAGE,
                        image_width=int(frame.data.shape[1]),
                        image_height=int(frame.data.shape[0]),
                        mirrored=False,
                        inference_device=self._inference_device,
                    ),
                )
            )
        return tuple(mapped)

    def close(self) -> None:
        """Release MediaPipe native resources; repeated calls are safe."""

        if not self._closed:
            try:
                self._task.close()
            except RuntimeError as error:
                raise PoseEstimationError(
                    "failed to close MediaPipe pose task"
                ) from error
            finally:
                self._closed = True

    def __enter__(self) -> "MediaPipePoseEstimator":
        """Return this estimator as a managed resource."""

        return self

    def __exit__(self, *_: object) -> None:
        """Close this estimator at context-manager exit."""

        self.close()
