"""Required-landmark and confidence policies for pose frames."""

from dataclasses import dataclass

from fitness_coach.domain import LandmarkName, PoseFrame
from fitness_coach.domain._validation import require_probability


@dataclass(frozen=True, slots=True, kw_only=True)
class LandmarkGatePolicy:
    """Requirements a pose must satisfy before movement analysis runs."""

    required_landmarks: frozenset[LandmarkName]
    minimum_visibility: float = 0.6
    minimum_presence: float = 0.6

    def __post_init__(self) -> None:
        if not self.required_landmarks:
            raise ValueError("required_landmarks must not be empty")
        object.__setattr__(
            self, "required_landmarks", frozenset(self.required_landmarks)
        )
        require_probability(self.minimum_visibility, "minimum_visibility")
        require_probability(self.minimum_presence, "minimum_presence")


@dataclass(frozen=True, slots=True, kw_only=True)
class LandmarkGateResult:
    """Detailed outcome of applying a landmark gate to one pose frame."""

    accepted: bool
    missing: frozenset[LandmarkName] = frozenset()
    low_visibility: frozenset[LandmarkName] = frozenset()
    low_presence: frozenset[LandmarkName] = frozenset()
    confidence: float = 1.0

    def __post_init__(self) -> None:
        object.__setattr__(self, "missing", frozenset(self.missing))
        object.__setattr__(self, "low_visibility", frozenset(self.low_visibility))
        object.__setattr__(self, "low_presence", frozenset(self.low_presence))
        has_rejections = bool(self.missing or self.low_visibility or self.low_presence)
        if self.accepted == has_rejections:
            raise ValueError("accepted must be the inverse of all rejection reasons")
        require_probability(self.confidence, "confidence")


class LandmarkGate:
    """Apply one immutable confidence policy to pose frames."""

    def __init__(self, policy: LandmarkGatePolicy) -> None:
        self._policy = policy

    @property
    def policy(self) -> LandmarkGatePolicy:
        """Return the active immutable gate policy."""

        return self._policy

    def evaluate(self, frame: PoseFrame) -> LandmarkGateResult:
        """Return all missing and low-confidence reasons for one frame."""

        present_names = frozenset(frame.landmarks)
        missing = self.policy.required_landmarks - present_names
        candidates = self.policy.required_landmarks & present_names
        low_visibility = frozenset(
            name
            for name in candidates
            if frame.landmarks[name].visibility < self.policy.minimum_visibility
        )
        low_presence = frozenset(
            name
            for name in candidates
            if frame.landmarks[name].presence < self.policy.minimum_presence
        )
        accepted = not (missing or low_visibility or low_presence)
        confidence = (
            0.0
            if missing
            else min(
                min(
                    frame.landmarks[name].visibility,
                    frame.landmarks[name].presence,
                )
                for name in self.policy.required_landmarks
            )
        )
        return LandmarkGateResult(
            accepted=accepted,
            missing=missing,
            low_visibility=low_visibility,
            low_presence=low_presence,
            confidence=confidence,
        )
