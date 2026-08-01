"""Extensible movement and session metric contracts."""

import math
from collections.abc import Mapping
from dataclasses import dataclass, field
from enum import StrEnum
from types import MappingProxyType

from fitness_coach.domain._validation import (
    require_non_empty,
    require_non_negative,
    require_probability,
)


class BodySide(StrEnum):
    """Anatomical side associated with a measurement."""

    LEFT = "left"
    RIGHT = "right"
    BILATERAL = "bilateral"
    CENTER = "center"


class MetricUnit(StrEnum):
    """Stable units supported by generic metric values."""

    COUNT = "count"
    DEGREES = "degrees"
    MILLISECONDS = "milliseconds"
    NORMALIZED = "normalized"
    NORMALIZED_PER_SECOND = "normalized_per_second"
    PERCENT = "percent"
    RATIO = "ratio"
    REPETITIONS_PER_MINUTE = "repetitions_per_minute"
    SCORE = "score"
    SECONDS = "seconds"
    UNITLESS = "unitless"


@dataclass(frozen=True, slots=True, kw_only=True)
class MetricValue:
    """A named scalar metric that permits future metrics without schema edits."""

    name: str
    value: float
    unit: MetricUnit = MetricUnit.UNITLESS
    timestamp_ms: int | None = None
    side: BodySide | None = None
    confidence: float = 1.0
    tags: Mapping[str, str] = field(default_factory=dict)

    def __post_init__(self) -> None:
        require_non_empty(self.name, "name")
        if not math.isfinite(self.value):
            raise ValueError("value must be finite")
        if self.timestamp_ms is not None:
            require_non_negative(self.timestamp_ms, "timestamp_ms")
        require_probability(self.confidence, "confidence")
        copied_tags = dict(self.tags)
        for key, value in copied_tags.items():
            require_non_empty(key, "tag key")
            require_non_empty(value, "tag value")
        object.__setattr__(self, "tags", MappingProxyType(copied_tags))


@dataclass(frozen=True, slots=True, kw_only=True)
class JointAngle:
    """A biomechanical joint-angle observation in degrees."""

    joint: str
    degrees: float
    side: BodySide
    timestamp_ms: int
    confidence: float = 1.0

    def __post_init__(self) -> None:
        require_non_empty(self.joint, "joint")
        if not math.isfinite(self.degrees) or not 0.0 <= self.degrees <= 360.0:
            raise ValueError("degrees must be between 0 and 360")
        require_non_negative(self.timestamp_ms, "timestamp_ms")
        require_probability(self.confidence, "confidence")

    def as_metric(self) -> MetricValue:
        """Represent the angle using the generic metric contract."""

        return MetricValue(
            name=f"{self.joint}_angle",
            value=self.degrees,
            unit=MetricUnit.DEGREES,
            timestamp_ms=self.timestamp_ms,
            side=self.side,
            tags={"confidence": str(self.confidence)},
        )


@dataclass(frozen=True, slots=True, kw_only=True)
class SessionMetrics:
    """Immutable summary and extensible measurements for one exercise session."""

    session_id: str
    exercise_id: str
    started_at_ms: int
    ended_at_ms: int | None = None
    repetitions: int = 0
    sets: int = 0
    values: tuple[MetricValue, ...] = ()

    def __post_init__(self) -> None:
        require_non_empty(self.session_id, "session_id")
        require_non_empty(self.exercise_id, "exercise_id")
        require_non_negative(self.started_at_ms, "started_at_ms")
        require_non_negative(self.repetitions, "repetitions")
        require_non_negative(self.sets, "sets")
        if self.ended_at_ms is not None:
            require_non_negative(self.ended_at_ms, "ended_at_ms")
            if self.ended_at_ms < self.started_at_ms:
                raise ValueError("ended_at_ms must not precede started_at_ms")
        object.__setattr__(self, "values", tuple(self.values))

    @property
    def duration_ms(self) -> int | None:
        """Return completed session duration, if the session has ended."""

        if self.ended_at_ms is None:
            return None
        return self.ended_at_ms - self.started_at_ms
