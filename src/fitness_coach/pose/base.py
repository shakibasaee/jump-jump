"""Backend-neutral pose-estimation interface and image input contract."""

from dataclasses import dataclass
from typing import Protocol, runtime_checkable

import numpy as np
import numpy.typing as npt

from fitness_coach.domain import CoordinateSpace, PoseFrame
from fitness_coach.domain._validation import require_non_empty, require_non_negative


class PoseEstimationError(RuntimeError):
    """Base failure raised by pose-estimation adapters."""


class EstimatorClosedError(PoseEstimationError):
    """Raised when inference is requested after an estimator is closed."""


class NonMonotonicTimestampError(PoseEstimationError):
    """Raised when video frames are not supplied in chronological order."""


@dataclass(frozen=True, slots=True, kw_only=True)
class ImageFrame:
    """One RGB uint8 image and its monotonic source timestamp.

    The array is borrowed for performance and must not be mutated by estimators.
    Callers must not mutate it until ``estimate`` returns.
    """

    timestamp_ms: int
    data: npt.NDArray[np.uint8]
    source_id: str = "default"

    def __post_init__(self) -> None:
        require_non_negative(self.timestamp_ms, "timestamp_ms")
        require_non_empty(self.source_id, "source_id")
        if self.data.dtype != np.uint8:
            raise ValueError("data must have uint8 dtype")
        if self.data.ndim != 3 or self.data.shape[2] != 3:
            raise ValueError("data must have shape (height, width, 3)")
        if self.data.shape[0] == 0 or self.data.shape[1] == 0:
            raise ValueError("data dimensions must not be empty")


@dataclass(frozen=True, slots=True, kw_only=True)
class EstimatorCapabilities:
    """Discoverable behavior of a pose-estimation implementation."""

    backend: str
    max_poses: int
    coordinate_spaces: frozenset[CoordinateSpace]
    requires_monotonic_timestamps: bool

    def __post_init__(self) -> None:
        require_non_empty(self.backend, "backend")
        if self.max_poses < 1:
            raise ValueError("max_poses must be at least 1")
        if not self.coordinate_spaces:
            raise ValueError("coordinate_spaces must not be empty")
        object.__setattr__(self, "coordinate_spaces", frozenset(self.coordinate_spaces))


@runtime_checkable
class PoseEstimator(Protocol):
    """Strategy that maps image frames to zero or more canonical poses."""

    @property
    def capabilities(self) -> EstimatorCapabilities:
        """Return immutable backend capabilities."""

        ...

    def estimate(self, frame: ImageFrame) -> tuple[PoseFrame, ...]:
        """Estimate poses in one image frame."""

        ...

    def close(self) -> None:
        """Release native model resources; repeated calls must be safe."""

        ...

