"""Torso-relative landmark normalization utilities."""

import math
from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType

from fitness_coach.domain import Landmark, LandmarkName, PoseFrame


class DegenerateBodyScaleError(ValueError):
    """Raised when reference landmarks cannot define a usable body scale."""


@dataclass(frozen=True, slots=True, kw_only=True)
class NormalizedPoint:
    """Landmark coordinates relative to the hip midpoint and torso length."""

    x: float
    y: float
    z: float
    visibility: float
    presence: float


@dataclass(frozen=True, slots=True, kw_only=True)
class NormalizedPose:
    """Immutable normalized coordinates plus the source scale metadata."""

    timestamp_ms: int
    track_id: str
    points: Mapping[LandmarkName, NormalizedPoint]
    origin_x: float
    origin_y: float
    origin_z: float
    torso_length: float

    def __post_init__(self) -> None:
        object.__setattr__(self, "points", MappingProxyType(dict(self.points)))


def _midpoint(first: Landmark, second: Landmark) -> tuple[float, float, float]:
    return (
        (first.x + second.x) / 2.0,
        (first.y + second.y) / 2.0,
        (first.z + second.z) / 2.0,
    )


def normalize_pose(frame: PoseFrame, *, minimum_scale: float = 1e-6) -> NormalizedPose:
    """Normalize a pose around hip midpoint using 3D torso length as scale."""

    if not math.isfinite(minimum_scale) or minimum_scale <= 0:
        raise ValueError("minimum_scale must be finite and greater than zero")
    left_shoulder, right_shoulder, left_hip, right_hip = frame.require(
        (
            LandmarkName.LEFT_SHOULDER,
            LandmarkName.RIGHT_SHOULDER,
            LandmarkName.LEFT_HIP,
            LandmarkName.RIGHT_HIP,
        )
    )
    shoulder_midpoint = _midpoint(left_shoulder, right_shoulder)
    hip_midpoint = _midpoint(left_hip, right_hip)
    torso_length = math.dist(shoulder_midpoint, hip_midpoint)
    if not math.isfinite(torso_length) or torso_length < minimum_scale:
        raise DegenerateBodyScaleError("torso length is too small for normalization")

    origin_x, origin_y, origin_z = hip_midpoint
    points = {
        name: NormalizedPoint(
            x=(landmark.x - origin_x) / torso_length,
            y=(landmark.y - origin_y) / torso_length,
            z=(landmark.z - origin_z) / torso_length,
            visibility=landmark.visibility,
            presence=landmark.presence,
        )
        for name, landmark in frame.landmarks.items()
    }
    return NormalizedPose(
        timestamp_ms=frame.timestamp_ms,
        track_id=frame.track_id,
        points=points,
        origin_x=origin_x,
        origin_y=origin_y,
        origin_z=origin_z,
        torso_length=torso_length,
    )

