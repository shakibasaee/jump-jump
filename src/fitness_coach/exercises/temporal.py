"""Reusable phase-state and repetition segmentation primitives."""

from dataclasses import dataclass

from fitness_coach.domain import ExercisePhase, RepEvent


@dataclass(slots=True)
class TemporalPhaseEstimator:
    """Own phase chronology while exercise components decide transitions."""

    exercise_id: str
    initial_phase: str
    phase_id: str = ""
    entered_at_ms: int | None = None
    sequence_index: int = 0

    def __post_init__(self) -> None:
        self.phase_id = self.initial_phase

    def start(self, timestamp_ms: int) -> None:
        if self.entered_at_ms is None:
            self.entered_at_ms = timestamp_ms

    def transition(self, phase_id: str, timestamp_ms: int) -> None:
        self.phase_id = phase_id
        self.entered_at_ms = timestamp_ms
        self.sequence_index += 1

    def snapshot(self, *, confidence: float) -> ExercisePhase:
        if self.entered_at_ms is None:
            raise RuntimeError("phase estimator has not started")
        return ExercisePhase(
            exercise_id=self.exercise_id,
            phase_id=self.phase_id,
            entered_at_ms=self.entered_at_ms,
            sequence_index=self.sequence_index,
            confidence=confidence,
        )

    def reset(self) -> None:
        self.phase_id = self.initial_phase
        self.entered_at_ms = None
        self.sequence_index = 0


@dataclass(slots=True)
class RepetitionSegmenter:
    """Own repetition indexes and confidence-bearing completion events."""

    exercise_id: str
    count: int = 0

    def complete(
        self,
        *,
        timestamp_ms: int,
        duration_ms: int,
        heuristic_form_score: float | None,
        confidence: float,
    ) -> RepEvent:
        self.count += 1
        return RepEvent(
            exercise_id=self.exercise_id,
            repetition_index=self.count,
            timestamp_ms=timestamp_ms,
            duration_ms=duration_ms,
            heuristic_form_score=heuristic_form_score,
            confidence=confidence,
        )

    def reset(self) -> None:
        self.count = 0
