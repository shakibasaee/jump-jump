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

__all__ = [
    "EstimatorCapabilities",
    "EstimatorClosedError",
    "FakePoseEstimator",
    "ImageFrame",
    "MediaPipePoseConfig",
    "MediaPipePoseEstimator",
    "NonMonotonicTimestampError",
    "PoseEstimationError",
    "PoseEstimator",
]

