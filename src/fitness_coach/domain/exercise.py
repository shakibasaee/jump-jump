"""Exercise definitions, phase state, analysis results, and analyzer protocol."""

from dataclasses import dataclass
from enum import StrEnum
from typing import Protocol, runtime_checkable

from fitness_coach.domain._validation import (
    require_non_empty,
    require_non_negative,
    require_probability,
)
from fitness_coach.domain.events import DomainEvent
from fitness_coach.domain.landmarks import LandmarkName, PoseFrame
from fitness_coach.domain.metrics import MetricValue


class AbstentionReason(StrEnum):
    """Machine-readable reason analysis was intentionally withheld."""

    OCCLUSION = "occlusion"
    CROPPING = "cropping"
    BAD_LIGHTING = "bad_lighting"
    INCORRECT_CAMERA_ANGLE = "incorrect_camera_angle"
    MULTIPLE_PEOPLE = "multiple_people"
    FAST_MOVEMENT = "fast_movement"
    LOOSE_CLOTHING = "loose_clothing"
    LANDMARK_SWAPS = "landmark_swaps"
    NON_EXERCISE_MOVEMENT = "non_exercise_movement"
    LOW_CONFIDENCE = "low_confidence"
    UNSTABLE_CALIBRATION = "unstable_calibration"


@dataclass(frozen=True, slots=True, kw_only=True)
class ExercisePhase:
    """Current named phase of an exercise state machine."""

    exercise_id: str
    phase_id: str
    entered_at_ms: int
    sequence_index: int
    confidence: float = 1.0

    def __post_init__(self) -> None:
        require_non_empty(self.exercise_id, "exercise_id")
        require_non_empty(self.phase_id, "phase_id")
        require_non_negative(self.entered_at_ms, "entered_at_ms")
        require_non_negative(self.sequence_index, "sequence_index")
        require_probability(self.confidence, "confidence")


@dataclass(frozen=True, slots=True, kw_only=True)
class ExerciseDefinition:
    """Versioned metadata needed to register an exercise analyzer."""

    exercise_id: str
    display_name: str
    version: int
    required_landmarks: frozenset[LandmarkName]
    phase_ids: tuple[str, ...]

    def __post_init__(self) -> None:
        require_non_empty(self.exercise_id, "exercise_id")
        require_non_empty(self.display_name, "display_name")
        if self.version < 1:
            raise ValueError("version must be at least 1")
        if not self.required_landmarks:
            raise ValueError("required_landmarks must not be empty")
        phases = tuple(self.phase_ids)
        if not phases:
            raise ValueError("phase_ids must not be empty")
        for phase_id in phases:
            require_non_empty(phase_id, "phase_id")
        if len(phases) != len(set(phases)):
            raise ValueError("phase_ids must be unique")
        object.__setattr__(
            self, "required_landmarks", frozenset(self.required_landmarks)
        )
        object.__setattr__(self, "phase_ids", phases)


@dataclass(frozen=True, slots=True, kw_only=True)
class AnalysisResult:
    """Output produced by processing one pose frame for one tracked subject."""

    frame_timestamp_ms: int
    phase: ExercisePhase | None = None
    metrics: tuple[MetricValue, ...] = ()
    events: tuple[DomainEvent, ...] = ()
    abstention_reason: AbstentionReason | None = None
    end_to_end_latency_ms: float | None = None

    def __post_init__(self) -> None:
        require_non_negative(self.frame_timestamp_ms, "frame_timestamp_ms")
        object.__setattr__(self, "metrics", tuple(self.metrics))
        object.__setattr__(self, "events", tuple(self.events))
        if self.end_to_end_latency_ms is not None:
            if (
                not isinstance(self.end_to_end_latency_ms, (int, float))
                or self.end_to_end_latency_ms < 0
            ):
                raise ValueError("end_to_end_latency_ms must be non-negative")
        if (
            self.phase is not None
            and self.phase.entered_at_ms > self.frame_timestamp_ms
        ):
            raise ValueError("phase cannot begin after the analyzed frame")


@runtime_checkable
class ExerciseAnalyzer(Protocol):
    """Stateful strategy that analyzes pose frames for one exercise and track."""

    @property
    def definition(self) -> ExerciseDefinition:
        """Return immutable exercise metadata."""

        ...

    def process(self, frame: PoseFrame) -> AnalysisResult:
        """Process the next chronological pose frame."""

        ...

    def reset(self) -> None:
        """Reset temporal state while preserving analyzer configuration."""

        ...


@runtime_checkable
class TemporalAnalyzer(Protocol):
    """Shared stateful contract for any chronological frame analyzer."""

    def process(self, frame: PoseFrame) -> AnalysisResult:
        """Process exactly one frame in increasing timestamp order."""

        ...

    def reset(self) -> None:
        """Discard all temporal state."""

        ...
