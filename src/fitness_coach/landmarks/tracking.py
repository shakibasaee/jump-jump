"""Elapsed-time tracking-loss state per subject."""

from dataclasses import dataclass
from enum import StrEnum

from fitness_coach.domain._validation import require_non_empty


class TrackingState(StrEnum):
    """State emitted by a tracking-loss monitor."""

    TRACKING = "tracking"
    DEGRADED = "degraded"
    LOST = "lost"
    RECOVERED = "recovered"


@dataclass(frozen=True, slots=True, kw_only=True)
class TrackingLossPolicy:
    """Time-based policy independent of camera frame rate."""

    lost_after_ms: int = 500

    def __post_init__(self) -> None:
        if self.lost_after_ms < 1:
            raise ValueError("lost_after_ms must be at least 1")


@dataclass(slots=True)
class _TrackStatus:
    last_timestamp_ms: int
    invalid_since_ms: int | None = None
    lost: bool = False


class TrackingLossMonitor:
    """Track confidence loss independently for each subject identity."""

    def __init__(self, policy: TrackingLossPolicy) -> None:
        self._policy = policy
        self._tracks: dict[str, _TrackStatus] = {}

    @property
    def policy(self) -> TrackingLossPolicy:
        """Return the active immutable loss policy."""

        return self._policy

    def update(
        self, *, track_id: str, timestamp_ms: int, pose_accepted: bool
    ) -> TrackingState:
        """Update and return tracking state for one chronological observation."""

        require_non_empty(track_id, "track_id")
        if timestamp_ms < 0:
            raise ValueError("timestamp_ms must be non-negative")
        status = self._tracks.get(track_id)
        if status is not None and timestamp_ms <= status.last_timestamp_ms:
            raise ValueError("tracking timestamps must increase within each track")
        if status is None:
            status = _TrackStatus(last_timestamp_ms=timestamp_ms)
            self._tracks[track_id] = status
        else:
            status.last_timestamp_ms = timestamp_ms

        if pose_accepted:
            recovered = status.lost
            status.invalid_since_ms = None
            status.lost = False
            return TrackingState.RECOVERED if recovered else TrackingState.TRACKING

        if status.invalid_since_ms is None:
            status.invalid_since_ms = timestamp_ms
        elapsed = timestamp_ms - status.invalid_since_ms
        if elapsed >= self.policy.lost_after_ms:
            status.lost = True
            return TrackingState.LOST
        return TrackingState.DEGRADED

    def reset(self, track_id: str | None = None) -> None:
        """Forget one track or all tracks."""

        if track_id is None:
            self._tracks.clear()
        else:
            self._tracks.pop(track_id, None)

