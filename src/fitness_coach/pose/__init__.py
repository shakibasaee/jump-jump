"""Pose-estimation boundary and backend adapters."""

from fitness_coach.pose.base import (
    EstimatorCapabilities,
    EstimatorClosedError,
    ImageFrame,
    NonMonotonicTimestampError,
    PoseEstimationError,
    PoseEstimator,
)
from fitness_coach.pose.fake import FakePoseEstimator
from fitness_coach.pose.mediapipe import (
    MediaPipePoseConfig,
    MediaPipePoseEstimator,
)
from fitness_coach.pose.monocular_3d import (
    Joint3D,
    Monocular3DEstimator,
    Monocular3DResult,
)
from fitness_coach.pose.tracking import StableMultiPersonTracker

__all__ = [
    "EstimatorCapabilities",
    "EstimatorClosedError",
    "FakePoseEstimator",
    "ImageFrame",
    "Joint3D",
    "MediaPipePoseConfig",
    "MediaPipePoseEstimator",
    "Monocular3DEstimator",
    "Monocular3DResult",
    "NonMonotonicTimestampError",
    "PoseEstimationError",
    "PoseEstimator",
    "StableMultiPersonTracker",
]
