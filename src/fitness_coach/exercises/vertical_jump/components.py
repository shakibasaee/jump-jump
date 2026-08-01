"""Reusable feature and quality stages for countermovement vertical jumps."""

from dataclasses import dataclass

from fitness_coach.domain import LandmarkName, PoseFrame


@dataclass(frozen=True, slots=True)
class VerticalJumpFeatures:
    hip_midpoint_y: float
    torso_length: float


class VerticalJumpFeatureExtractor:
    def __init__(self, *, minimum_torso_length: float) -> None:
        self.minimum_torso_length = minimum_torso_length

    def extract(self, frame: PoseFrame) -> VerticalJumpFeatures:
        left_shoulder, right_shoulder, left_hip, right_hip = frame.require(
            (
                LandmarkName.LEFT_SHOULDER,
                LandmarkName.RIGHT_SHOULDER,
                LandmarkName.LEFT_HIP,
                LandmarkName.RIGHT_HIP,
            )
        )
        shoulder_y = (left_shoulder.y + right_shoulder.y) / 2
        hip_y = (left_hip.y + right_hip.y) / 2
        torso_length = abs(hip_y - shoulder_y)
        if torso_length < self.minimum_torso_length:
            raise ValueError("torso length is too small for vertical jump analysis")
        return VerticalJumpFeatures(
            hip_midpoint_y=hip_y,
            torso_length=torso_length,
        )


@dataclass(frozen=True, slots=True, kw_only=True)
class VerticalJumpQualityEvaluator:
    low_max: float
    medium_max: float

    def score(self, normalized_displacement: float) -> int:
        if normalized_displacement < self.low_max:
            return 1
        if normalized_displacement < self.medium_max:
            return 2
        return 3
