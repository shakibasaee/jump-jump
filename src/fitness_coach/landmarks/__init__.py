"""Landmark validation, normalization, smoothing, and tracking state."""

from fitness_coach.landmarks.gating import (
    LandmarkGate,
    LandmarkGatePolicy,
    LandmarkGateResult,
)
from fitness_coach.landmarks.normalization import (
    DegenerateBodyScaleError,
    NormalizedPoint,
    NormalizedPose,
    normalize_pose,
)
from fitness_coach.landmarks.smoothing import LandmarkSmoother
from fitness_coach.landmarks.tracking import (
    TrackingLossMonitor,
    TrackingLossPolicy,
    TrackingState,
)

__all__ = [
    "DegenerateBodyScaleError",
    "LandmarkGate",
    "LandmarkGatePolicy",
    "LandmarkGateResult",
    "LandmarkSmoother",
    "NormalizedPoint",
    "NormalizedPose",
    "TrackingLossMonitor",
    "TrackingLossPolicy",
    "TrackingState",
    "normalize_pose",
]

