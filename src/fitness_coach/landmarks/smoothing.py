"""Per-track exponential landmark smoothing."""

import math

from fitness_coach.domain import Landmark, LandmarkName, PoseFrame
from fitness_coach.domain._validation import require_probability


class LandmarkSmoother:
    """Smooth coordinates without carrying missing landmarks across frames."""

    def __init__(self, *, alpha: float = 0.5) -> None:
        require_probability(alpha, "alpha")
        if alpha == 0:
            raise ValueError("alpha must be greater than zero")
        self._alpha = alpha
        self._previous: dict[str, dict[LandmarkName, Landmark]] = {}
        self._last_timestamp: dict[str, int] = {}

    @property
    def alpha(self) -> float:
        """Return the current-sample EMA weight."""

        return self._alpha

    def update(self, frame: PoseFrame) -> PoseFrame:
        """Return smoothed coordinates for one chronological pose frame."""

        last_timestamp = self._last_timestamp.get(frame.track_id)
        if last_timestamp is not None and frame.timestamp_ms <= last_timestamp:
            raise ValueError("pose timestamps must increase within each track")

        previous = self._previous.get(frame.track_id, {})
        smoothed: dict[LandmarkName, Landmark] = {}
        for name, current in frame.landmarks.items():
            prior = previous.get(name)
            if prior is None:
                smoothed[name] = current
            else:
                smoothed[name] = Landmark(
                    name=name,
                    x=self._blend(prior.x, current.x),
                    y=self._blend(prior.y, current.y),
                    z=self._blend(prior.z, current.z),
                    visibility=current.visibility,
                    presence=current.presence,
                )

        self._previous[frame.track_id] = smoothed
        self._last_timestamp[frame.track_id] = frame.timestamp_ms
        return PoseFrame(
            timestamp_ms=frame.timestamp_ms,
            landmarks=smoothed,
            coordinate_space=frame.coordinate_space,
            track_id=frame.track_id,
            estimator=frame.estimator,
        )

    def reset(self, track_id: str | None = None) -> None:
        """Reset one track, or all tracks when no identity is supplied."""

        if track_id is None:
            self._previous.clear()
            self._last_timestamp.clear()
            return
        self._previous.pop(track_id, None)
        self._last_timestamp.pop(track_id, None)

    def _blend(self, previous: float, current: float) -> float:
        return self.alpha * current + (1.0 - self.alpha) * previous


class AdaptiveLandmarkSmoother(LandmarkSmoother):
    """Confidence-aware EMA that reacts faster to deliberate large motion."""

    def __init__(
        self, *, minimum_alpha: float = 0.2, maximum_alpha: float = 0.8
    ) -> None:
        if not 0 < minimum_alpha <= maximum_alpha <= 1:
            raise ValueError("adaptive alpha must satisfy 0 < minimum <= maximum <= 1")
        super().__init__(alpha=minimum_alpha)
        self._minimum_alpha = minimum_alpha
        self._maximum_alpha = maximum_alpha

    def _blend_landmark(self, prior: Landmark, current: Landmark) -> Landmark:
        confidence = min(current.visibility, current.presence)
        motion = min(1.0, math.dist((prior.x, prior.y), (current.x, current.y)) * 10)
        alpha = (
            self._minimum_alpha
            + (self._maximum_alpha - self._minimum_alpha) * confidence * motion
        )
        return Landmark(
            name=current.name,
            x=alpha * current.x + (1 - alpha) * prior.x,
            y=alpha * current.y + (1 - alpha) * prior.y,
            z=alpha * current.z + (1 - alpha) * prior.z,
            visibility=current.visibility,
            presence=current.presence,
        )

    def update(self, frame: PoseFrame) -> PoseFrame:
        last_timestamp = self._last_timestamp.get(frame.track_id)
        if last_timestamp is not None and frame.timestamp_ms <= last_timestamp:
            raise ValueError("pose timestamps must increase within each track")
        previous = self._previous.get(frame.track_id, {})
        smoothed = {
            name: current
            if (prior := previous.get(name)) is None
            else self._blend_landmark(prior, current)
            for name, current in frame.landmarks.items()
        }
        self._previous[frame.track_id] = smoothed
        self._last_timestamp[frame.track_id] = frame.timestamp_ms
        return PoseFrame(
            timestamp_ms=frame.timestamp_ms,
            landmarks=smoothed,
            coordinate_space=frame.coordinate_space,
            track_id=frame.track_id,
            estimator=frame.estimator,
        )
