"""Camera and pose observability checks used before exercise analysis."""

from __future__ import annotations

import math
from dataclasses import dataclass
from enum import StrEnum

import numpy as np
import numpy.typing as npt

from fitness_coach.domain import LandmarkName, PoseFrame


class Viewpoint(StrEnum):
    FRONT = "front"
    OBLIQUE = "oblique"
    SIDE = "side"
    UNKNOWN = "unknown"


@dataclass(frozen=True, slots=True, kw_only=True)
class CameraQuality:
    full_body_visibility: float
    viewpoint: Viewpoint
    viewpoint_confidence: float
    camera_roll_degrees: float | None
    subject_distance: float | None
    resolution_sufficient: bool
    lighting_score: float
    blur_score: float
    floor_visibility: float

    @property
    def acceptable(self) -> bool:
        return (
            self.full_body_visibility >= 0.8
            and self.resolution_sufficient
            and self.lighting_score >= 0.25
            and self.blur_score >= 0.15
            and self.floor_visibility >= 0.5
        )


FULL_BODY = (
    LandmarkName.NOSE,
    LandmarkName.LEFT_SHOULDER,
    LandmarkName.RIGHT_SHOULDER,
    LandmarkName.LEFT_WRIST,
    LandmarkName.RIGHT_WRIST,
    LandmarkName.LEFT_HIP,
    LandmarkName.RIGHT_HIP,
    LandmarkName.LEFT_KNEE,
    LandmarkName.RIGHT_KNEE,
    LandmarkName.LEFT_ANKLE,
    LandmarkName.RIGHT_ANKLE,
    LandmarkName.LEFT_HEEL,
    LandmarkName.RIGHT_HEEL,
)


def analyze_camera_quality(
    image: npt.NDArray[np.uint8], frame: PoseFrame
) -> CameraQuality:
    """Combine image statistics and pose geometry into observable quality values."""

    if image.dtype != np.uint8 or image.ndim != 3 or image.shape[2] != 3:
        raise ValueError("image must be RGB uint8 with shape (height, width, 3)")
    confidences = [
        min(frame.landmarks[name].visibility, frame.landmarks[name].presence)
        if name in frame.landmarks
        else 0.0
        for name in FULL_BODY
    ]
    full_body = sum(value >= 0.6 for value in confidences) / len(confidences)
    viewpoint, viewpoint_confidence = _viewpoint(frame)
    roll = _camera_roll(frame)
    distance = _subject_distance(frame)
    height, width = image.shape[:2]
    resolution_sufficient = width >= 640 and height >= 480
    luminance = image.astype(np.float32).mean(axis=2) / 255
    mean_luminance = float(luminance.mean())
    lighting = max(0.0, 1.0 - abs(mean_luminance - 0.5) / 0.5)
    gradient_x = np.abs(np.diff(luminance, axis=1)).mean() if width > 1 else 0.0
    gradient_y = np.abs(np.diff(luminance, axis=0)).mean() if height > 1 else 0.0
    blur = min(1.0, float((gradient_x + gradient_y) * 8))
    ankles = (
        frame.landmarks.get(LandmarkName.LEFT_ANKLE),
        frame.landmarks.get(LandmarkName.RIGHT_ANKLE),
    )
    floor_visibility = (
        sum(
            ankle is not None
            and ankle.y <= 0.97
            and min(ankle.visibility, ankle.presence) >= 0.6
            for ankle in ankles
        )
        / 2
    )
    return CameraQuality(
        full_body_visibility=full_body,
        viewpoint=viewpoint,
        viewpoint_confidence=viewpoint_confidence,
        camera_roll_degrees=roll,
        subject_distance=distance,
        resolution_sufficient=resolution_sufficient,
        lighting_score=lighting,
        blur_score=blur,
        floor_visibility=floor_visibility,
    )


def _viewpoint(frame: PoseFrame) -> tuple[Viewpoint, float]:
    required = (
        LandmarkName.LEFT_SHOULDER,
        LandmarkName.RIGHT_SHOULDER,
        LandmarkName.LEFT_HIP,
        LandmarkName.RIGHT_HIP,
    )
    if any(name not in frame.landmarks for name in required):
        return Viewpoint.UNKNOWN, 0.0
    left_shoulder, right_shoulder, left_hip, right_hip = frame.require(required)
    shoulder_width = math.dist(
        (left_shoulder.x, left_shoulder.y),
        (right_shoulder.x, right_shoulder.y),
    )
    hip_y = (left_hip.y + right_hip.y) / 2
    shoulder_y = (left_shoulder.y + right_shoulder.y) / 2
    torso = abs(hip_y - shoulder_y)
    ratio = shoulder_width / max(torso, 1e-6)
    if ratio < 0.35:
        return Viewpoint.SIDE, min(1.0, (0.35 - ratio) / 0.35 + 0.5)
    if ratio > 0.75:
        return Viewpoint.FRONT, min(1.0, ratio / 1.2)
    return Viewpoint.OBLIQUE, 1.0 - abs(ratio - 0.55) / 0.4


def _camera_roll(frame: PoseFrame) -> float | None:
    if (
        not {
            LandmarkName.LEFT_SHOULDER,
            LandmarkName.RIGHT_SHOULDER,
        }
        <= frame.landmarks.keys()
    ):
        return None
    left, right = frame.require(
        (LandmarkName.LEFT_SHOULDER, LandmarkName.RIGHT_SHOULDER)
    )
    return math.degrees(math.atan2(right.y - left.y, right.x - left.x))


def _subject_distance(frame: PoseFrame) -> float | None:
    visible = [
        frame.landmarks[name]
        for name in FULL_BODY
        if name in frame.landmarks
        and min(
            frame.landmarks[name].visibility,
            frame.landmarks[name].presence,
        )
        >= 0.6
    ]
    if len(visible) < 2:
        return None
    body_height = max(item.y for item in visible) - min(item.y for item in visible)
    return 1.0 / max(body_height, 1e-6)
