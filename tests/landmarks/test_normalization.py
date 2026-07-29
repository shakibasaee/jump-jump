"""Tests for scale-invariant landmark normalization."""

import pytest

from fitness_coach.domain import (
    Landmark,
    LandmarkName,
    MissingLandmarksError,
    PoseFrame,
)
from fitness_coach.landmarks import DegenerateBodyScaleError, normalize_pose


def point(name: LandmarkName, x: float, y: float, z: float = 0) -> Landmark:
    return Landmark(name=name, x=x, y=y, z=z)


def reference_pose(*, scale: float = 1.0, offset: float = 0.0) -> PoseFrame:
    points = (
        point(LandmarkName.LEFT_SHOULDER, offset - 0.5 * scale, offset),
        point(LandmarkName.RIGHT_SHOULDER, offset + 0.5 * scale, offset),
        point(LandmarkName.LEFT_HIP, offset - 0.5 * scale, offset + scale),
        point(LandmarkName.RIGHT_HIP, offset + 0.5 * scale, offset + scale),
        point(LandmarkName.LEFT_KNEE, offset - 0.5 * scale, offset + 2 * scale),
    )
    return PoseFrame(timestamp_ms=10, landmarks={item.name: item for item in points})


def test_normalization_is_translation_and_scale_invariant() -> None:
    first = normalize_pose(reference_pose(scale=1, offset=0))
    second = normalize_pose(reference_pose(scale=3, offset=10))

    assert first.points[LandmarkName.LEFT_KNEE].x == pytest.approx(
        second.points[LandmarkName.LEFT_KNEE].x
    )
    assert first.points[LandmarkName.LEFT_KNEE].y == pytest.approx(1.0)
    assert second.points[LandmarkName.LEFT_KNEE].y == pytest.approx(1.0)
    assert first.torso_length == pytest.approx(1.0)


def test_normalized_points_mapping_is_read_only() -> None:
    normalized = normalize_pose(reference_pose())

    with pytest.raises(TypeError):
        normalized.points[LandmarkName.NOSE] = normalized.points[  # type: ignore[index]
            LandmarkName.LEFT_HIP
        ]


def test_normalization_requires_reference_landmarks() -> None:
    with pytest.raises(MissingLandmarksError):
        normalize_pose(PoseFrame(timestamp_ms=0, landmarks={}))


def test_normalization_rejects_degenerate_scale() -> None:
    landmarks = {
        name: point(name, 0, 0)
        for name in (
            LandmarkName.LEFT_SHOULDER,
            LandmarkName.RIGHT_SHOULDER,
            LandmarkName.LEFT_HIP,
            LandmarkName.RIGHT_HIP,
        )
    }
    with pytest.raises(DegenerateBodyScaleError):
        normalize_pose(PoseFrame(timestamp_ms=0, landmarks=landmarks))
    with pytest.raises(ValueError, match="minimum_scale"):
        normalize_pose(reference_pose(), minimum_scale=0)
