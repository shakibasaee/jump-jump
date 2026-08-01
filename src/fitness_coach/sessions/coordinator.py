"""Lifecycle, set detection, and aggregation for one exercise session."""

import statistics
from dataclasses import dataclass
from enum import StrEnum

from fitness_coach.domain import (
    AnalysisResult,
    ExerciseAnalyzer,
    FeedbackEvent,
    MetricUnit,
    MetricValue,
    PoseFrame,
    RepEvent,
    SessionMetrics,
    SessionRecord,
    SetSummary,
)
from fitness_coach.sessions.store import SessionStore


class SessionError(RuntimeError):
    """Raised when session lifecycle or analyzer output is invalid."""


class SessionStatus(StrEnum):
    """Observable lifecycle state for a reusable session coordinator."""

    IDLE = "idle"
    ACTIVE = "active"
    COMPLETED = "completed"


@dataclass(frozen=True, slots=True, kw_only=True)
class SessionPolicy:
    """Exercise-independent rules for grouping repetitions into sets."""

    rest_after_ms: int = 30_000

    def __post_init__(self) -> None:
        if self.rest_after_ms < 1:
            raise ValueError("rest_after_ms must be at least 1")


class SessionCoordinator:
    """Coordinate an analyzer and produce compact, persistable session history."""

    def __init__(
        self,
        analyzer: ExerciseAnalyzer,
        *,
        policy: SessionPolicy | None = None,
        store: SessionStore | None = None,
    ) -> None:
        self._analyzer = analyzer
        self._policy = policy or SessionPolicy()
        self._store = store
        self._status = SessionStatus.IDLE
        self._session_id: str | None = None
        self._started_at_ms: int | None = None
        self._last_frame_at_ms: int | None = None
        self._reps: list[RepEvent] = []
        self._current_set: list[RepEvent] = []
        self._completed_sets: list[SetSummary] = []
        self._feedback_count = 0

    @property
    def status(self) -> SessionStatus:
        return self._status

    @property
    def snapshot(self) -> SessionMetrics:
        """Return the current immutable session counters and aggregates."""

        self._require_active()
        return SessionMetrics(
            session_id=self._require_session_id(),
            exercise_id=self._analyzer.definition.exercise_id,
            started_at_ms=self._require_started_at(),
            repetitions=len(self._reps),
            sets=len(self._completed_sets) + int(bool(self._current_set)),
            values=self._aggregate_values(self._last_frame_at_ms),
        )

    def start(self, *, session_id: str, started_at_ms: int) -> SessionMetrics:
        """Start a fresh session and reset analyzer temporal state."""

        if self.status is SessionStatus.ACTIVE:
            raise SessionError("cannot start while a session is active")
        if not session_id.strip():
            raise ValueError("session_id must not be empty")
        if started_at_ms < 0:
            raise ValueError("started_at_ms must be non-negative")
        self._analyzer.reset()
        self._session_id = session_id
        self._started_at_ms = started_at_ms
        self._last_frame_at_ms = None
        self._reps.clear()
        self._current_set.clear()
        self._completed_sets.clear()
        self._feedback_count = 0
        self._status = SessionStatus.ACTIVE
        return self.snapshot

    def process(self, frame: PoseFrame) -> AnalysisResult:
        """Analyze one frame and update repetition, set, and feedback counters."""

        self._require_active()
        if frame.timestamp_ms < self._require_started_at():
            raise SessionError("pose frame cannot precede session start")
        result = self._analyzer.process(frame)
        self._last_frame_at_ms = result.frame_timestamp_ms
        for event in result.events:
            if isinstance(event, RepEvent):
                self._record_rep(event)
            elif isinstance(event, FeedbackEvent):
                self._feedback_count += 1
        return result

    def finish(self, *, ended_at_ms: int) -> SessionRecord:
        """Complete, optionally persist, and return the immutable session record."""

        self._require_active()
        minimum_end = self._last_frame_at_ms or self._require_started_at()
        if ended_at_ms < minimum_end:
            raise SessionError("session end cannot precede processed activity")
        self._finalize_current_set()
        summary = SessionMetrics(
            session_id=self._require_session_id(),
            exercise_id=self._analyzer.definition.exercise_id,
            started_at_ms=self._require_started_at(),
            ended_at_ms=ended_at_ms,
            repetitions=len(self._reps),
            sets=len(self._completed_sets),
            values=self._aggregate_values(ended_at_ms),
        )
        record = SessionRecord(
            summary=summary, set_summaries=tuple(self._completed_sets)
        )
        if self._store is not None:
            self._store.save(record)
        self._status = SessionStatus.COMPLETED
        return record

    def abort(self) -> None:
        """Discard an active session without writing history."""

        self._require_active()
        self._analyzer.reset()
        self._status = SessionStatus.IDLE
        self._session_id = None
        self._started_at_ms = None
        self._last_frame_at_ms = None
        self._reps.clear()
        self._current_set.clear()
        self._completed_sets.clear()
        self._feedback_count = 0

    def _record_rep(self, event: RepEvent) -> None:
        if event.exercise_id != self._analyzer.definition.exercise_id:
            raise SessionError("repetition exercise does not match active session")
        expected_index = len(self._reps) + 1
        if event.repetition_index != expected_index:
            raise SessionError("repetition indices must be contiguous")
        if (
            self._current_set
            and event.timestamp_ms - self._current_set[-1].timestamp_ms
            >= self._policy.rest_after_ms
        ):
            self._finalize_current_set()
        self._reps.append(event)
        self._current_set.append(event)

    def _finalize_current_set(self) -> None:
        if not self._current_set:
            return
        first = self._current_set[0]
        last = self._current_set[-1]
        self._completed_sets.append(
            SetSummary(
                session_id=self._require_session_id(),
                exercise_id=self._analyzer.definition.exercise_id,
                set_index=len(self._completed_sets) + 1,
                started_at_ms=first.timestamp_ms - first.duration_ms,
                ended_at_ms=last.timestamp_ms,
                repetitions=len(self._current_set),
                values=self._set_values(self._current_set),
            )
        )
        self._current_set.clear()

    def _aggregate_values(self, at_ms: int | None) -> tuple[MetricValue, ...]:
        timestamp_ms = self._require_started_at() if at_ms is None else at_ms
        elapsed_ms = timestamp_ms - self._require_started_at()
        cadence = 0.0 if elapsed_ms == 0 else len(self._reps) * 60_000 / elapsed_ms
        values = [
            MetricValue(
                name="session_cadence",
                value=cadence,
                unit=MetricUnit.REPETITIONS_PER_MINUTE,
            ),
            MetricValue(
                name="feedback_count",
                value=float(self._feedback_count),
                unit=MetricUnit.COUNT,
            ),
        ]
        if self._reps:
            values.append(
                MetricValue(
                    name="average_rep_duration",
                    value=statistics.fmean(rep.duration_ms for rep in self._reps),
                    unit=MetricUnit.MILLISECONDS,
                )
            )
        scores = [
            rep.heuristic_form_score
            for rep in self._reps
            if rep.heuristic_form_score is not None
        ]
        if scores:
            values.extend(
                (
                    MetricValue(
                        name="average_heuristic_form_score",
                        value=statistics.fmean(scores),
                        unit=MetricUnit.SCORE,
                    ),
                    MetricValue(
                        name="best_heuristic_form_score",
                        value=max(scores),
                        unit=MetricUnit.SCORE,
                    ),
                )
            )
        return tuple(values)

    @staticmethod
    def _set_values(reps: list[RepEvent]) -> tuple[MetricValue, ...]:
        values = [
            MetricValue(
                name="average_rep_duration",
                value=statistics.fmean(rep.duration_ms for rep in reps),
                unit=MetricUnit.MILLISECONDS,
            )
        ]
        scores = [
            rep.heuristic_form_score
            for rep in reps
            if rep.heuristic_form_score is not None
        ]
        if scores:
            values.append(
                MetricValue(
                    name="average_heuristic_form_score",
                    value=statistics.fmean(scores),
                    unit=MetricUnit.SCORE,
                )
            )
        return tuple(values)

    def _require_active(self) -> None:
        if self.status is not SessionStatus.ACTIVE:
            raise SessionError("session is not active")

    def _require_session_id(self) -> str:
        if self._session_id is None:
            raise SessionError("session identifier is unavailable")
        return self._session_id

    def _require_started_at(self) -> int:
        if self._started_at_ms is None:
            raise SessionError("session start is unavailable")
        return self._started_at_ms
