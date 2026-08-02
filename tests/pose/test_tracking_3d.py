"""Stable multi-person tracking and exploratory 3D result tests."""

import pytest

from fitness_coach.domain import Landmark, LandmarkName, PoseFrame
from fitness_coach.pose import Joint3D, Monocular3DResult, StableMultiPersonTracker


def detection(timestamp: int, x: float) -> PoseFrame:
    return PoseFrame(
        timestamp_ms=timestamp,
        landmarks={
            LandmarkName.NOSE: Landmark(name=LandmarkName.NOSE, x=x, y=0.2),
            LandmarkName.LEFT_HIP: Landmark(
                name=LandmarkName.LEFT_HIP, x=x, y=0.6
            ),
        },
        track_id="detector-unstable",
    )


def test_tracker_keeps_identity_when_detection_order_changes() -> None:
    tracker = StableMultiPersonTracker(maximum_distance=0.2, maximum_missing=1)
    first = tracker.update((detection(0, 0.2), detection(0, 0.8)))
    second = tracker.update((detection(10, 0.79), detection(10, 0.21)))
    assert second[0].track_id == first[1].track_id
    assert second[1].track_id == first[0].track_id
    tracker.update(())
    recovered = tracker.update((detection(20, 0.22),))
    assert recovered[0].track_id == first[0].track_id
    tracker.reset()
    assert tracker.update((detection(30, 0.2),))[0].track_id == "person-0001"


def test_tracker_and_3d_outputs_fail_closed_on_invalid_data() -> None:
    tracker = StableMultiPersonTracker()
    with pytest.raises(ValueError, match="reliable"):
        tracker.update((PoseFrame(timestamp_ms=0, landmarks={}),))
    with pytest.raises(ValueError):
        Joint3D(name=LandmarkName.NOSE, x=0, y=0, z=0, confidence=2)
    with pytest.raises(ValueError, match="abstention"):
        Monocular3DResult(
            timestamp_ms=0,
            joints=(),
            model_name="motionbert",
            model_version="research",
            coordinate_system="root-relative",
            confidence=0,
        )
    abstained = Monocular3DResult(
        timestamp_ms=0,
        joints=(),
        model_name="motionbert",
        model_version="research",
        coordinate_system="root-relative",
        confidence=0,
        abstention_reason="viewpoint unsupported",
    )
    assert abstained.scale_ambiguous
