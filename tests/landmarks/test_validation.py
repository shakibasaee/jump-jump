"""Landmark confidence, plausibility, and interpolation tests."""

import pytest

from fitness_coach.domain import Landmark, LandmarkName, PoseFrame
from fitness_coach.landmarks import (
    LandmarkPlausibilityChecker,
    confidence_mask,
    interpolate_short_gaps,
)


def frame(timestamp: int, *, x: float = 0.0, include_elbow: bool = True) -> PoseFrame:
    landmarks = {
        LandmarkName.LEFT_SHOULDER: Landmark(
            name=LandmarkName.LEFT_SHOULDER, x=x, y=0, visibility=0.9
        ),
        LandmarkName.LEFT_WRIST: Landmark(name=LandmarkName.LEFT_WRIST, x=x + 0.2, y=0),
    }
    if include_elbow:
        landmarks[LandmarkName.LEFT_ELBOW] = Landmark(
            name=LandmarkName.LEFT_ELBOW, x=x + 0.1, y=0
        )
    return PoseFrame(timestamp_ms=timestamp, landmarks=landmarks)


def test_confidence_mask_is_per_joint() -> None:
    result = confidence_mask(frame(0), minimum_confidence=0.95)
    assert not result.accepted[LandmarkName.LEFT_SHOULDER]
    assert result.confidence[LandmarkName.LEFT_SHOULDER] == 0.9


def test_short_gap_interpolation_decays_confidence() -> None:
    frames = (frame(0), frame(50, include_elbow=False), frame(100, x=0.2))
    result = interpolate_short_gaps(frames, max_gap_ms=100, confidence_decay=0.5)
    elbow = result[1].landmarks[LandmarkName.LEFT_ELBOW]
    assert elbow.x == pytest.approx(0.2)
    assert elbow.visibility == 0.5

    untouched = interpolate_short_gaps(frames, max_gap_ms=50)
    assert LandmarkName.LEFT_ELBOW not in untouched[1].landmarks
    with pytest.raises(ValueError, match="max_gap_ms"):
        interpolate_short_gaps(frames, max_gap_ms=0)


def test_plausibility_checker_flags_motion_discontinuities() -> None:
    checker = LandmarkPlausibilityChecker(
        bone_length_change_ratio=0.2,
        maximum_velocity=1,
        maximum_acceleration=1,
    )
    assert not checker.update(frame(0))
    issues = checker.update(frame(100, x=1))
    assert {issue.code for issue in issues} >= {"velocity"}
    issues = checker.update(frame(200, x=1.01))
    assert "acceleration" in {issue.code for issue in issues}
    checker.reset()
    assert not checker.update(frame(300))
    with pytest.raises(ValueError, match="timestamps"):
        checker.update(frame(300))
