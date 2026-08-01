"""Canonical pose-landmark value objects independent of inference backends."""

import math
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from enum import StrEnum
from types import MappingProxyType

from fitness_coach.domain._validation import (
    require_non_empty,
    require_non_negative,
    require_probability,
)


class LandmarkName(StrEnum):
    """Canonical anatomical landmarks supported by the domain model."""

    NOSE = "nose"
    LEFT_EYE_INNER = "left_eye_inner"
    LEFT_EYE = "left_eye"
    LEFT_EYE_OUTER = "left_eye_outer"
    RIGHT_EYE_INNER = "right_eye_inner"
    RIGHT_EYE = "right_eye"
    RIGHT_EYE_OUTER = "right_eye_outer"
    LEFT_EAR = "left_ear"
    RIGHT_EAR = "right_ear"
    MOUTH_LEFT = "mouth_left"
    MOUTH_RIGHT = "mouth_right"
    LEFT_SHOULDER = "left_shoulder"
    RIGHT_SHOULDER = "right_shoulder"
    LEFT_ELBOW = "left_elbow"
    RIGHT_ELBOW = "right_elbow"
    LEFT_WRIST = "left_wrist"
    RIGHT_WRIST = "right_wrist"
    LEFT_PINKY = "left_pinky"
    RIGHT_PINKY = "right_pinky"
    LEFT_INDEX = "left_index"
    RIGHT_INDEX = "right_index"
    LEFT_THUMB = "left_thumb"
    RIGHT_THUMB = "right_thumb"
    LEFT_HIP = "left_hip"
    RIGHT_HIP = "right_hip"
    LEFT_KNEE = "left_knee"
    RIGHT_KNEE = "right_knee"
    LEFT_ANKLE = "left_ankle"
    RIGHT_ANKLE = "right_ankle"
    LEFT_HEEL = "left_heel"
    RIGHT_HEEL = "right_heel"
    LEFT_FOOT_INDEX = "left_foot_index"
    RIGHT_FOOT_INDEX = "right_foot_index"


class CoordinateSpace(StrEnum):
    """Coordinate system used by a pose frame."""

    NORMALIZED_IMAGE = "normalized_image"
    WORLD = "world"


class InferenceDevice(StrEnum):
    """Execution device used by the pose estimator."""

    CPU = "cpu"
    GPU = "gpu"
    WEBGL = "webgl"
    UNKNOWN = "unknown"


@dataclass(frozen=True, slots=True, kw_only=True)
class EstimatorMetadata:
    """Traceable estimator and image context attached to a pose frame."""

    model_name: str
    model_version: str
    coordinate_space: CoordinateSpace
    image_width: int
    image_height: int
    mirrored: bool
    inference_device: InferenceDevice = InferenceDevice.UNKNOWN
    landmark_schema_version: str = "mediapipe-pose-33-v1"
    model_checksum: str | None = None

    def __post_init__(self) -> None:
        require_non_empty(self.model_name, "model_name")
        require_non_empty(self.model_version, "model_version")
        require_non_empty(self.landmark_schema_version, "landmark_schema_version")
        if self.model_checksum is not None:
            require_non_empty(self.model_checksum, "model_checksum")
        if self.image_width < 1 or self.image_height < 1:
            raise ValueError("image dimensions must be positive")


@dataclass(frozen=True, slots=True, kw_only=True)
class Landmark:
    """One named 3D landmark with estimator confidence values."""

    name: LandmarkName
    x: float
    y: float
    z: float = 0.0
    visibility: float = 1.0
    presence: float = 1.0

    def __post_init__(self) -> None:
        for field_name, value in (("x", self.x), ("y", self.y), ("z", self.z)):
            if not math.isfinite(value):
                raise ValueError(f"{field_name} must be finite")
        require_probability(self.visibility, "visibility")
        require_probability(self.presence, "presence")

    def is_reliable(self, minimum_confidence: float) -> bool:
        """Return whether visibility and presence meet a confidence threshold."""

        require_probability(minimum_confidence, "minimum_confidence")
        return (
            self.visibility >= minimum_confidence
            and self.presence >= minimum_confidence
        )


class MissingLandmarksError(ValueError):
    """Raised when a pose frame lacks required landmarks."""

    def __init__(self, missing: Iterable[LandmarkName]) -> None:
        self.missing = frozenset(missing)
        names = ", ".join(sorted(item.value for item in self.missing))
        super().__init__(f"missing required landmarks: {names}")


@dataclass(frozen=True, slots=True, kw_only=True)
class PoseFrame:
    """Immutable estimator-neutral pose observations for one point in time."""

    timestamp_ms: int
    landmarks: Mapping[LandmarkName, Landmark]
    coordinate_space: CoordinateSpace = CoordinateSpace.NORMALIZED_IMAGE
    track_id: str = "primary"
    estimator: EstimatorMetadata | None = None

    def __post_init__(self) -> None:
        require_non_negative(self.timestamp_ms, "timestamp_ms")
        require_non_empty(self.track_id, "track_id")
        if (
            self.estimator is not None
            and self.estimator.coordinate_space is not self.coordinate_space
        ):
            raise ValueError("estimator coordinate space must match pose frame")
        copied = dict(self.landmarks)
        for name, landmark in copied.items():
            if name is not landmark.name:
                raise ValueError("landmark mapping key must match landmark name")
        object.__setattr__(self, "landmarks", MappingProxyType(copied))

    def require(self, names: Iterable[LandmarkName]) -> tuple[Landmark, ...]:
        """Return required landmarks in request order or raise a domain error."""

        requested = tuple(names)
        missing = (name for name in requested if name not in self.landmarks)
        missing_set = frozenset(missing)
        if missing_set:
            raise MissingLandmarksError(missing_set)
        return tuple(self.landmarks[name] for name in requested)

    def reliable_landmarks(
        self, minimum_confidence: float
    ) -> Mapping[LandmarkName, Landmark]:
        """Return an immutable view containing landmarks above the threshold."""

        require_probability(minimum_confidence, "minimum_confidence")
        reliable = {
            name: landmark
            for name, landmark in self.landmarks.items()
            if landmark.is_reliable(minimum_confidence)
        }
        return MappingProxyType(reliable)
