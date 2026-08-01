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
from fitness_coach.landmarks.smoothing import AdaptiveLandmarkSmoother, LandmarkSmoother
from fitness_coach.landmarks.tracking import (
    TrackingLossMonitor,
    TrackingLossPolicy,
    TrackingState,
)
from fitness_coach.landmarks.validation import (
    JointConfidenceMask,
    LandmarkPlausibilityChecker,
    PlausibilityIssue,
    confidence_mask,
    interpolate_short_gaps,
)

__all__ = [
    "AdaptiveLandmarkSmoother",
    "DegenerateBodyScaleError",
    "JointConfidenceMask",
    "LandmarkGate",
    "LandmarkGatePolicy",
    "LandmarkGateResult",
    "LandmarkPlausibilityChecker",
    "LandmarkSmoother",
    "NormalizedPoint",
    "NormalizedPose",
    "PlausibilityIssue",
    "TrackingLossMonitor",
    "TrackingLossPolicy",
    "TrackingState",
    "confidence_mask",
    "interpolate_short_gaps",
    "normalize_pose",
]
