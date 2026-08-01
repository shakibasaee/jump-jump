"""Events emitted by exercise analyzers and coaching rules."""

from collections.abc import Mapping
from dataclasses import dataclass, field
from enum import StrEnum
from types import MappingProxyType

from fitness_coach.domain._validation import (
    require_non_empty,
    require_non_negative,
    require_probability,
)


class FeedbackSeverity(StrEnum):
    """User-facing priority of coaching feedback."""

    INFO = "info"
    WARNING = "warning"
    CRITICAL = "critical"


@dataclass(frozen=True, slots=True, kw_only=True)
class RepEvent:
    """Notification that an exercise repetition was completed."""

    exercise_id: str
    repetition_index: int
    timestamp_ms: int
    duration_ms: int
    heuristic_form_score: float | None = None
    confidence: float = 1.0

    def __post_init__(self) -> None:
        require_non_empty(self.exercise_id, "exercise_id")
        if self.repetition_index < 1:
            raise ValueError("repetition_index must be at least 1")
        require_non_negative(self.timestamp_ms, "timestamp_ms")
        require_non_negative(self.duration_ms, "duration_ms")
        if (
            self.heuristic_form_score is not None
            and not 0.0 <= self.heuristic_form_score <= 100.0
        ):
            raise ValueError("heuristic_form_score must be between 0 and 100")
        require_probability(self.confidence, "confidence")

    @property
    def score(self) -> float | None:
        """Compatibility alias; new transports emit ``heuristic_form_score``."""

        return self.heuristic_form_score


@dataclass(frozen=True, slots=True, kw_only=True)
class FeedbackEvent:
    """Actionable coaching feedback produced by a named rule."""

    exercise_id: str
    rule_id: str
    message: str
    severity: FeedbackSeverity
    timestamp_ms: int
    context: Mapping[str, float] = field(default_factory=dict)
    confidence: float = 1.0

    def __post_init__(self) -> None:
        require_non_empty(self.exercise_id, "exercise_id")
        require_non_empty(self.rule_id, "rule_id")
        require_non_empty(self.message, "message")
        require_non_negative(self.timestamp_ms, "timestamp_ms")
        require_probability(self.confidence, "confidence")
        object.__setattr__(self, "context", MappingProxyType(dict(self.context)))


DomainEvent = RepEvent | FeedbackEvent
