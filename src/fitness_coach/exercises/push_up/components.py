"""Feature extraction for side/oblique push-up observations."""

from dataclasses import dataclass

from fitness_coach.biomechanics import angle_degrees
from fitness_coach.domain import LandmarkName, PoseFrame


@dataclass(frozen=True, slots=True)
class PushUpFeatures:
    left_elbow_angle: float
    right_elbow_angle: float
    mean_elbow_angle: float
    trunk_deviation: float
    elbow_asymmetry: float


class PushUpFeatureExtractor:
    def extract(self, frame: PoseFrame) -> PushUpFeatures:
        point = frame.landmarks
        left = angle_degrees(
            point[LandmarkName.LEFT_SHOULDER],
            point[LandmarkName.LEFT_ELBOW],
            point[LandmarkName.LEFT_WRIST],
        )
        right = angle_degrees(
            point[LandmarkName.RIGHT_SHOULDER],
            point[LandmarkName.RIGHT_ELBOW],
            point[LandmarkName.RIGHT_WRIST],
        )
        # A straight shoulder-hip-ankle line has 180 degrees at the hip.
        left_trunk = angle_degrees(
            point[LandmarkName.LEFT_SHOULDER],
            point[LandmarkName.LEFT_HIP],
            point[LandmarkName.LEFT_ANKLE],
        )
        right_trunk = angle_degrees(
            point[LandmarkName.RIGHT_SHOULDER],
            point[LandmarkName.RIGHT_HIP],
            point[LandmarkName.RIGHT_ANKLE],
        )
        return PushUpFeatures(
            left,
            right,
            (left + right) / 2,
            180 - (left_trunk + right_trunk) / 2,
            abs(left - right),
        )
