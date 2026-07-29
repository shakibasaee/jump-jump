"""Immutable completed-set and exercise-session records."""

from dataclasses import dataclass

from fitness_coach.domain._validation import require_non_empty, require_non_negative
from fitness_coach.domain.metrics import MetricValue, SessionMetrics


@dataclass(frozen=True, slots=True, kw_only=True)
class SetSummary:
    """Compact durable summary of one completed exercise set."""

    session_id: str
    exercise_id: str
    set_index: int
    started_at_ms: int
    ended_at_ms: int
    repetitions: int
    values: tuple[MetricValue, ...] = ()

    def __post_init__(self) -> None:
        require_non_empty(self.session_id, "session_id")
        require_non_empty(self.exercise_id, "exercise_id")
        if self.set_index < 1:
            raise ValueError("set_index must be at least 1")
        require_non_negative(self.started_at_ms, "started_at_ms")
        require_non_negative(self.ended_at_ms, "ended_at_ms")
        if self.ended_at_ms < self.started_at_ms:
            raise ValueError("ended_at_ms must not precede started_at_ms")
        if self.repetitions < 1:
            raise ValueError("repetitions must be at least 1")
        object.__setattr__(self, "values", tuple(self.values))

    @property
    def duration_ms(self) -> int:
        return self.ended_at_ms - self.started_at_ms


@dataclass(frozen=True, slots=True, kw_only=True)
class SessionRecord:
    """Persistable completed session with internally consistent set details."""

    summary: SessionMetrics
    set_summaries: tuple[SetSummary, ...] = ()

    def __post_init__(self) -> None:
        sets = tuple(self.set_summaries)
        if self.summary.ended_at_ms is None:
            raise ValueError("session record summary must be completed")
        if self.summary.sets != len(sets):
            raise ValueError("session set count must match set summaries")
        if self.summary.repetitions != sum(item.repetitions for item in sets):
            raise ValueError("session repetitions must match set summaries")
        for index, item in enumerate(sets, start=1):
            if item.session_id != self.summary.session_id:
                raise ValueError("set session_id must match session summary")
            if item.exercise_id != self.summary.exercise_id:
                raise ValueError("set exercise_id must match session summary")
            if item.set_index != index:
                raise ValueError("set indices must be contiguous and ordered")
            if item.started_at_ms < self.summary.started_at_ms:
                raise ValueError("set cannot begin before its session")
            if item.ended_at_ms > self.summary.ended_at_ms:
                raise ValueError("set cannot end after its session")
        object.__setattr__(self, "set_summaries", sets)
