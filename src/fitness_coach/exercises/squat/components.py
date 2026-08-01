"""Reusable feature and quality stages for bodyweight squats."""

from dataclasses import dataclass

from fitness_coach.biomechanics import angle_degrees, distance, symmetry_score
from fitness_coach.domain import Landmark, LandmarkName, PoseFrame


@dataclass(frozen=True, slots=True)
class Point:
    x: float
    y: float
    z: float = 0.0


@dataclass(frozen=True, slots=True)
class SquatFeatures:
    left_knee_angle: float
    right_knee_angle: float
    mean_knee_angle: float
    left_hip_angle: float
    right_hip_angle: float
    mean_hip_angle: float
    squat_depth: float
    torso_lean: float
    knee_symmetry_score: float


class SquatFeatureExtractor:
    def __init__(self, *, minimum_torso_length: float) -> None:
        self.minimum_torso_length = minimum_torso_length

    def extract(self, frame: PoseFrame) -> SquatFeatures:
        landmarks = frame.landmarks
        left_knee = angle_degrees(
            landmarks[LandmarkName.LEFT_HIP],
            landmarks[LandmarkName.LEFT_KNEE],
            landmarks[LandmarkName.LEFT_ANKLE],
        )
        right_knee = angle_degrees(
            landmarks[LandmarkName.RIGHT_HIP],
            landmarks[LandmarkName.RIGHT_KNEE],
            landmarks[LandmarkName.RIGHT_ANKLE],
        )
        left_hip = angle_degrees(
            landmarks[LandmarkName.LEFT_SHOULDER],
            landmarks[LandmarkName.LEFT_HIP],
            landmarks[LandmarkName.LEFT_KNEE],
        )
        right_hip = angle_degrees(
            landmarks[LandmarkName.RIGHT_SHOULDER],
            landmarks[LandmarkName.RIGHT_HIP],
            landmarks[LandmarkName.RIGHT_KNEE],
        )
        shoulder_midpoint = _midpoint(
            landmarks[LandmarkName.LEFT_SHOULDER],
            landmarks[LandmarkName.RIGHT_SHOULDER],
        )
        hip_midpoint = _midpoint(
            landmarks[LandmarkName.LEFT_HIP], landmarks[LandmarkName.RIGHT_HIP]
        )
        knee_midpoint = _midpoint(
            landmarks[LandmarkName.LEFT_KNEE], landmarks[LandmarkName.RIGHT_KNEE]
        )
        torso_length = distance(shoulder_midpoint, hip_midpoint)
        if torso_length < self.minimum_torso_length:
            raise ValueError("torso length is too small for squat analysis")
        vertical_reference = Point(hip_midpoint.x, hip_midpoint.y - 1, hip_midpoint.z)
        torso_lean = angle_degrees(shoulder_midpoint, hip_midpoint, vertical_reference)
        return SquatFeatures(
            left_knee_angle=left_knee,
            right_knee_angle=right_knee,
            mean_knee_angle=(left_knee + right_knee) / 2,
            left_hip_angle=left_hip,
            right_hip_angle=right_hip,
            mean_hip_angle=(left_hip + right_hip) / 2,
            squat_depth=(hip_midpoint.y - knee_midpoint.y) / torso_length,
            torso_lean=torso_lean,
            knee_symmetry_score=symmetry_score(left_knee, right_knee),
        )


@dataclass(frozen=True, slots=True, kw_only=True)
class SquatQualityEvaluator:
    good_rom: float
    mid_rom: float
    good_symmetry: float
    mid_symmetry: float
    good_torso_lean: float
    mid_torso_lean: float

    def score(self, *, knee_rom: float, symmetry: float, torso_lean: float) -> float:
        if (
            knee_rom >= self.good_rom
            and symmetry >= self.good_symmetry
            and torso_lean <= self.good_torso_lean
        ):
            return 3.0
        if (
            knee_rom >= self.mid_rom
            and symmetry >= self.mid_symmetry
            and torso_lean <= self.mid_torso_lean
        ):
            return 2.0
        return 1.0


def _midpoint(first: Landmark, second: Landmark) -> Point:
    return Point(
        x=(first.x + second.x) / 2,
        y=(first.y + second.y) / 2,
        z=(first.z + second.z) / 2,
    )
