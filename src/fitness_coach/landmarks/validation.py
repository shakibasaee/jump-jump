"""Temporal landmark masks, plausibility checks, and short-gap interpolation."""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from itertools import pairwise
from types import MappingProxyType

from fitness_coach.domain import Landmark, LandmarkName, PoseFrame
from fitness_coach.domain._validation import require_probability

BONES = (
    (LandmarkName.LEFT_SHOULDER, LandmarkName.LEFT_ELBOW),
    (LandmarkName.LEFT_ELBOW, LandmarkName.LEFT_WRIST),
    (LandmarkName.RIGHT_SHOULDER, LandmarkName.RIGHT_ELBOW),
    (LandmarkName.RIGHT_ELBOW, LandmarkName.RIGHT_WRIST),
    (LandmarkName.LEFT_HIP, LandmarkName.LEFT_KNEE),
    (LandmarkName.LEFT_KNEE, LandmarkName.LEFT_ANKLE),
    (LandmarkName.RIGHT_HIP, LandmarkName.RIGHT_KNEE),
    (LandmarkName.RIGHT_KNEE, LandmarkName.RIGHT_ANKLE),
)


@dataclass(frozen=True, slots=True, kw_only=True)
class JointConfidenceMask:
    """Per-joint acceptance mask with the underlying confidence values."""

    accepted: Mapping[LandmarkName, bool]
    confidence: Mapping[LandmarkName, float]

    def __post_init__(self) -> None:
        object.__setattr__(self, "accepted", MappingProxyType(dict(self.accepted)))
        object.__setattr__(self, "confidence", MappingProxyType(dict(self.confidence)))


def confidence_mask(
    frame: PoseFrame, *, minimum_confidence: float = 0.6
) -> JointConfidenceMask:
    """Build a joint-level mask using the weaker visibility/presence value."""

    require_probability(minimum_confidence, "minimum_confidence")
    values = {
        name: min(landmark.visibility, landmark.presence)
        for name, landmark in frame.landmarks.items()
    }
    return JointConfidenceMask(
        accepted={name: value >= minimum_confidence for name, value in values.items()},
        confidence=values,
    )


@dataclass(frozen=True, slots=True, kw_only=True)
class PlausibilityIssue:
    code: str
    landmarks: tuple[LandmarkName, ...]
    observed: float
    threshold: float


class LandmarkPlausibilityChecker:
    """Reject abrupt bone-length, velocity, and acceleration discontinuities."""

    def __init__(
        self,
        *,
        bone_length_change_ratio: float = 0.35,
        maximum_velocity: float = 8.0,
        maximum_acceleration: float = 80.0,
    ) -> None:
        if bone_length_change_ratio <= 0:
            raise ValueError("bone_length_change_ratio must be positive")
        if maximum_velocity <= 0 or maximum_acceleration <= 0:
            raise ValueError("motion thresholds must be positive")
        self.bone_length_change_ratio = bone_length_change_ratio
        self.maximum_velocity = maximum_velocity
        self.maximum_acceleration = maximum_acceleration
        self._previous: dict[str, PoseFrame] = {}
        self._velocity: dict[tuple[str, LandmarkName], tuple[float, float, float]] = {}

    def update(self, frame: PoseFrame) -> tuple[PlausibilityIssue, ...]:
        previous = self._previous.get(frame.track_id)
        if previous is None:
            self._previous[frame.track_id] = frame
            return ()
        elapsed = (frame.timestamp_ms - previous.timestamp_ms) / 1000
        if elapsed <= 0:
            raise ValueError("pose timestamps must increase within each track")
        issues: list[PlausibilityIssue] = []
        for first, second in BONES:
            if first not in frame.landmarks or second not in frame.landmarks:
                continue
            if first not in previous.landmarks or second not in previous.landmarks:
                continue
            old = _distance(previous.landmarks[first], previous.landmarks[second])
            new = _distance(frame.landmarks[first], frame.landmarks[second])
            change = abs(new - old) / max(old, 1e-6)
            if change > self.bone_length_change_ratio:
                issues.append(
                    PlausibilityIssue(
                        code="bone_length",
                        landmarks=(first, second),
                        observed=change,
                        threshold=self.bone_length_change_ratio,
                    )
                )
        for name, current in frame.landmarks.items():
            prior = previous.landmarks.get(name)
            if prior is None:
                continue
            velocity = (
                (current.x - prior.x) / elapsed,
                (current.y - prior.y) / elapsed,
                (current.z - prior.z) / elapsed,
            )
            speed = math.sqrt(sum(value * value for value in velocity))
            if speed > self.maximum_velocity:
                issues.append(
                    PlausibilityIssue(
                        code="velocity",
                        landmarks=(name,),
                        observed=speed,
                        threshold=self.maximum_velocity,
                    )
                )
            old_velocity = self._velocity.get((frame.track_id, name))
            if old_velocity is not None:
                acceleration = math.sqrt(
                    sum(
                        ((current_value - old_value) / elapsed) ** 2
                        for current_value, old_value in zip(
                            velocity, old_velocity, strict=True
                        )
                    )
                )
                if acceleration > self.maximum_acceleration:
                    issues.append(
                        PlausibilityIssue(
                            code="acceleration",
                            landmarks=(name,),
                            observed=acceleration,
                            threshold=self.maximum_acceleration,
                        )
                    )
            self._velocity[(frame.track_id, name)] = velocity
        self._previous[frame.track_id] = frame
        return tuple(issues)

    def reset(self) -> None:
        self._previous.clear()
        self._velocity.clear()


def interpolate_short_gaps(
    frames: Sequence[PoseFrame], *, max_gap_ms: int = 150, confidence_decay: float = 0.8
) -> tuple[PoseFrame, ...]:
    """Linearly interpolate bounded joint gaps without extrapolating endpoints."""

    if max_gap_ms < 1:
        raise ValueError("max_gap_ms must be positive")
    require_probability(confidence_decay, "confidence_decay")
    if not frames:
        return ()
    output = [dict(frame.landmarks) for frame in frames]
    all_names = set().union(*(frame.landmarks.keys() for frame in frames))
    for name in all_names:
        known = [index for index, frame in enumerate(frames) if name in frame.landmarks]
        for start_index, end_index in pairwise(known):
            if end_index == start_index + 1:
                continue
            start = frames[start_index]
            end = frames[end_index]
            duration = end.timestamp_ms - start.timestamp_ms
            if duration > max_gap_ms:
                continue
            first = start.landmarks[name]
            last = end.landmarks[name]
            for index in range(start_index + 1, end_index):
                ratio = (frames[index].timestamp_ms - start.timestamp_ms) / duration
                confidence = (
                    min(
                        first.visibility,
                        first.presence,
                        last.visibility,
                        last.presence,
                    )
                    * confidence_decay
                )
                output[index][name] = Landmark(
                    name=name,
                    x=first.x + (last.x - first.x) * ratio,
                    y=first.y + (last.y - first.y) * ratio,
                    z=first.z + (last.z - first.z) * ratio,
                    visibility=confidence,
                    presence=confidence,
                )
    return tuple(
        PoseFrame(
            timestamp_ms=frame.timestamp_ms,
            landmarks=landmarks,
            coordinate_space=frame.coordinate_space,
            track_id=frame.track_id,
            estimator=frame.estimator,
        )
        for frame, landmarks in zip(frames, output, strict=True)
    )


def _distance(first: Landmark, second: Landmark) -> float:
    return math.dist((first.x, first.y, first.z), (second.x, second.y, second.z))
