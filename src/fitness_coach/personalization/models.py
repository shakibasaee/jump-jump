"""Non-clinical, confidence-bearing contracts for personalized coaching."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from enum import StrEnum
from types import MappingProxyType

from fitness_coach.domain._validation import (
    require_non_empty,
    require_non_negative,
    require_probability,
)


class PersonalMetric(StrEnum):
    RANGE_OF_MOTION = "range_of_motion"
    ECCENTRIC_TEMPO = "eccentric_tempo"
    CONCENTRIC_TEMPO = "concentric_tempo"
    SYMMETRY = "symmetry"
    STABILITY = "stability"
    CONSISTENCY = "consistency"


METRIC_UNITS: dict[PersonalMetric, str] = {
    PersonalMetric.RANGE_OF_MOTION: "normalized_range",
    PersonalMetric.ECCENTRIC_TEMPO: "milliseconds",
    PersonalMetric.CONCENTRIC_TEMPO: "milliseconds",
    PersonalMetric.SYMMETRY: "score_0_to_1",
    PersonalMetric.STABILITY: "score_0_to_1",
    PersonalMetric.CONSISTENCY: "score_0_to_1",
}


@dataclass(frozen=True, slots=True, kw_only=True)
class RepProfile:
    """Comparable observations for one completed, accepted repetition."""

    user_id: str
    exercise_id: str
    session_id: str
    set_index: int
    repetition_index: int
    started_at_ms: int
    ended_at_ms: int
    values: Mapping[PersonalMetric, float]
    confidence: Mapping[PersonalMetric, float]

    def __post_init__(self) -> None:
        for identity_value, name in (
            (self.user_id, "user_id"),
            (self.exercise_id, "exercise_id"),
            (self.session_id, "session_id"),
        ):
            require_non_empty(identity_value, name)
        if self.set_index < 1 or self.repetition_index < 1:
            raise ValueError("set and repetition indexes must be at least one")
        require_non_negative(self.started_at_ms, "started_at_ms")
        require_non_negative(self.ended_at_ms, "ended_at_ms")
        if self.ended_at_ms <= self.started_at_ms:
            raise ValueError("repetition end must follow its start")
        values = dict(self.values)
        confidence = dict(self.confidence)
        if set(values) != set(confidence):
            raise ValueError("every personal metric needs a confidence value")
        if not values:
            raise ValueError("a repetition profile needs at least one metric")
        for metric, value in values.items():
            if value < 0:
                raise ValueError(f"{metric.value} cannot be negative")
            if metric in {
                PersonalMetric.SYMMETRY,
                PersonalMetric.STABILITY,
                PersonalMetric.CONSISTENCY,
            }:
                require_probability(value, metric.value)
            require_probability(confidence[metric], f"{metric.value}_confidence")
        object.__setattr__(self, "values", MappingProxyType(values))
        object.__setattr__(self, "confidence", MappingProxyType(confidence))


@dataclass(frozen=True, slots=True, kw_only=True)
class MetricBaseline:
    metric: PersonalMetric
    median: float
    median_absolute_deviation: float
    sample_size: int
    confidence: float
    unit: str


@dataclass(frozen=True, slots=True, kw_only=True)
class UserBaseline:
    user_id: str
    exercise_id: str
    built_through_ms: int
    metrics: Mapping[PersonalMetric, MetricBaseline]
    contributing_repetitions: int

    def __post_init__(self) -> None:
        object.__setattr__(self, "metrics", MappingProxyType(dict(self.metrics)))


class ChangeDirection(StrEnum):
    INCREASED = "increased"
    DECREASED = "decreased"
    STABLE = "stable"


@dataclass(frozen=True, slots=True, kw_only=True)
class LongitudinalChange:
    metric: PersonalMetric
    previous_value: float
    current_value: float
    absolute_change: float
    relative_change: float | None
    direction: ChangeDirection
    confidence: float
    previous_session_id: str
    current_session_id: str


class DeteriorationKind(StrEnum):
    ROM_LOSS = "rom_loss"
    SLOWER_CONCENTRIC = "slower_concentric"
    INCREASING_ASYMMETRY = "increasing_asymmetry"
    TECHNIQUE_INCONSISTENCY = "technique_inconsistency"


@dataclass(frozen=True, slots=True, kw_only=True)
class MetricEvidence:
    metric: PersonalMetric
    reference_value: float
    observed_value: float
    absolute_change: float
    relative_change: float | None
    unit: str


@dataclass(frozen=True, slots=True, kw_only=True)
class CoachingObservation:
    observation_id: str
    kind: DeteriorationKind
    what_happened: str
    set_index: int
    repetition_index: int
    started_at_ms: int
    ended_at_ms: int
    confidence: float
    supporting_metric: MetricEvidence


@dataclass(frozen=True, slots=True, kw_only=True)
class CoachingRecommendation:
    observation_id: str
    actionable_cue: str
    confidence: float


@dataclass(frozen=True, slots=True, kw_only=True)
class SafetyWarning:
    """Externally authored warning; personalization code never creates one."""

    message: str
    source: str


@dataclass(frozen=True, slots=True, kw_only=True)
class ClinicalInterpretation:
    """Externally supplied clinical content, never inferred by this system."""

    message: str
    source: str


@dataclass(frozen=True, slots=True, kw_only=True)
class CoachingPacket:
    observations: tuple[CoachingObservation, ...] = ()
    coaching_recommendations: tuple[CoachingRecommendation, ...] = ()
    safety_warnings: tuple[SafetyWarning, ...] = ()
    clinical_interpretations: tuple[ClinicalInterpretation, ...] = ()

    def __post_init__(self) -> None:
        observation_ids = {item.observation_id for item in self.observations}
        if any(
            item.observation_id not in observation_ids
            for item in self.coaching_recommendations
        ):
            raise ValueError("coaching recommendations must reference an observation")


@dataclass(frozen=True, slots=True, kw_only=True)
class ReplayLandmark:
    x: float
    y: float
    confidence: float

    def __post_init__(self) -> None:
        require_probability(self.confidence, "confidence")


@dataclass(frozen=True, slots=True, kw_only=True)
class ReplayFrame:
    timestamp_ms: int
    landmarks: Mapping[str, ReplayLandmark]

    def __post_init__(self) -> None:
        require_non_negative(self.timestamp_ms, "timestamp_ms")
        object.__setattr__(self, "landmarks", MappingProxyType(dict(self.landmarks)))


@dataclass(frozen=True, slots=True, kw_only=True)
class ReplayErrorMarker:
    timestamp_ms: int
    observation_id: str
    label: str
    confidence: float
    supporting_metric: MetricEvidence


@dataclass(frozen=True, slots=True, kw_only=True)
class RepReplay:
    """Pose-only replay: no camera pixels or audio are retained."""

    session_id: str
    repetition_index: int
    started_at_ms: int
    ended_at_ms: int
    frames: tuple[ReplayFrame, ...] = ()
    error_markers: tuple[ReplayErrorMarker, ...] = ()
    storage_kind: str = field(default="pose_landmarks_only", init=False)
