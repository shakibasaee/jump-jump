"""Tests for elapsed-time tracking-loss state."""

import pytest

from fitness_coach.landmarks import (
    TrackingLossMonitor,
    TrackingLossPolicy,
    TrackingState,
)


def test_tracking_transitions_through_loss_and_recovery() -> None:
    monitor = TrackingLossMonitor(TrackingLossPolicy(lost_after_ms=100))

    assert (
        monitor.update(track_id="a", timestamp_ms=0, pose_accepted=True)
        is TrackingState.TRACKING
    )
    assert (
        monitor.update(track_id="a", timestamp_ms=10, pose_accepted=False)
        is TrackingState.DEGRADED
    )
    assert (
        monitor.update(track_id="a", timestamp_ms=109, pose_accepted=False)
        is TrackingState.DEGRADED
    )
    assert (
        monitor.update(track_id="a", timestamp_ms=110, pose_accepted=False)
        is TrackingState.LOST
    )
    assert (
        monitor.update(track_id="a", timestamp_ms=120, pose_accepted=True)
        is TrackingState.RECOVERED
    )
    assert (
        monitor.update(track_id="a", timestamp_ms=130, pose_accepted=True)
        is TrackingState.TRACKING
    )


def test_tracking_state_is_isolated_and_resettable() -> None:
    monitor = TrackingLossMonitor(TrackingLossPolicy(lost_after_ms=1))
    monitor.update(track_id="a", timestamp_ms=0, pose_accepted=False)

    assert (
        monitor.update(track_id="b", timestamp_ms=0, pose_accepted=True)
        is TrackingState.TRACKING
    )
    monitor.reset("a")
    assert (
        monitor.update(track_id="a", timestamp_ms=0, pose_accepted=True)
        is TrackingState.TRACKING
    )
    monitor.reset()
    assert (
        monitor.update(track_id="b", timestamp_ms=0, pose_accepted=True)
        is TrackingState.TRACKING
    )


def test_tracking_policy_and_observations_are_validated() -> None:
    with pytest.raises(ValueError, match="lost_after_ms"):
        TrackingLossPolicy(lost_after_ms=0)

    monitor = TrackingLossMonitor(TrackingLossPolicy())
    with pytest.raises(ValueError, match="track_id"):
        monitor.update(track_id="", timestamp_ms=0, pose_accepted=True)
    with pytest.raises(ValueError, match="timestamp_ms"):
        monitor.update(track_id="a", timestamp_ms=-1, pose_accepted=True)
    monitor.update(track_id="a", timestamp_ms=1, pose_accepted=True)
    with pytest.raises(ValueError, match="timestamps"):
        monitor.update(track_id="a", timestamp_ms=1, pose_accepted=True)
