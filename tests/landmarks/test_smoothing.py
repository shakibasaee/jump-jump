"""Tests for per-track exponential landmark smoothing."""

import pytest

from fitness_coach.domain import Landmark, LandmarkName, PoseFrame
from fitness_coach.landmarks import AdaptiveLandmarkSmoother, LandmarkSmoother


def pose(timestamp: int, x: float, *, track_id: str = "primary") -> PoseFrame:
    landmark = Landmark(name=LandmarkName.LEFT_HIP, x=x, y=0)
    return PoseFrame(
        timestamp_ms=timestamp,
        landmarks={landmark.name: landmark},
        track_id=track_id,
    )


def test_smoother_applies_ema_and_preserves_current_confidence() -> None:
    smoother = LandmarkSmoother(alpha=0.25)
    first = smoother.update(pose(0, 0))
    current_landmark = Landmark(
        name=LandmarkName.LEFT_HIP,
        x=4,
        y=0,
        visibility=0.7,
        presence=0.8,
    )
    second = smoother.update(
        PoseFrame(timestamp_ms=1, landmarks={current_landmark.name: current_landmark})
    )

    assert first.landmarks[LandmarkName.LEFT_HIP].x == 0
    assert second.landmarks[LandmarkName.LEFT_HIP].x == pytest.approx(1.0)
    assert second.landmarks[LandmarkName.LEFT_HIP].visibility == 0.7


def test_smoother_isolates_tracks_and_does_not_restore_missing_points() -> None:
    smoother = LandmarkSmoother(alpha=0.5)
    smoother.update(pose(0, 0, track_id="a"))

    other = smoother.update(pose(0, 10, track_id="b"))
    missing = smoother.update(PoseFrame(timestamp_ms=1, landmarks={}, track_id="a"))

    assert other.landmarks[LandmarkName.LEFT_HIP].x == 10
    assert missing.landmarks == {}


def test_smoother_requires_chronology_and_valid_alpha() -> None:
    with pytest.raises(ValueError, match="alpha"):
        LandmarkSmoother(alpha=0)
    with pytest.raises(ValueError, match="alpha"):
        LandmarkSmoother(alpha=1.1)

    smoother = LandmarkSmoother()
    smoother.update(pose(1, 0))
    with pytest.raises(ValueError, match="timestamps"):
        smoother.update(pose(1, 1))


def test_smoother_reset_one_or_all_tracks() -> None:
    smoother = LandmarkSmoother(alpha=0.5)
    smoother.update(pose(0, 0, track_id="a"))
    smoother.update(pose(0, 0, track_id="b"))
    smoother.reset("a")

    assert (
        smoother.update(pose(1, 10, track_id="a")).landmarks[LandmarkName.LEFT_HIP].x
        == 10
    )
    assert (
        smoother.update(pose(1, 10, track_id="b")).landmarks[LandmarkName.LEFT_HIP].x
        == 5
    )
    smoother.reset()
    assert (
        smoother.update(pose(0, 20, track_id="b")).landmarks[LandmarkName.LEFT_HIP].x
        == 20
    )


def test_adaptive_smoother_uses_confidence_and_motion() -> None:
    smoother = AdaptiveLandmarkSmoother(minimum_alpha=0.2, maximum_alpha=0.8)
    assert smoother.update(pose(0, 0)).landmarks[LandmarkName.LEFT_HIP].x == 0

    updated = smoother.update(pose(100, 0.1))
    assert updated.landmarks[LandmarkName.LEFT_HIP].x == pytest.approx(0.08)
    with pytest.raises(ValueError, match="timestamps"):
        smoother.update(pose(100, 0.2))
    with pytest.raises(ValueError, match="adaptive alpha"):
        AdaptiveLandmarkSmoother(minimum_alpha=0)
