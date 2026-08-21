"""Conservative, stateful push-up phase and repetition analyzer."""

from __future__ import annotations

import math
from dataclasses import dataclass, fields

from fitness_coach.biomechanics import cadence
from fitness_coach.domain import (
    AbstentionReason,
    AnalysisResult,
    ExerciseDefinition,
    MetricUnit,
    MetricValue,
    PoseFrame,
    RepEvent,
)
from fitness_coach.exercises import (
    ExerciseSpec,
    RepetitionSegmenter,
    TemporalPhaseEstimator,
)
from fitness_coach.exercises.push_up.components import (
    PushUpFeatureExtractor,
    PushUpFeatures,
)
from fitness_coach.landmarks import (
    LandmarkGate,
    LandmarkGatePolicy,
    TrackingLossMonitor,
    TrackingLossPolicy,
    TrackingState,
)

PHASE_READY = "ready"
PHASE_DESCENDING = "descending"
PHASE_BOTTOM = "bottom"
PHASE_ASCENDING = "ascending"
PHASE_LOCKED_OUT = "locked_out"
REQUIRED_PHASES = frozenset(
    {
        PHASE_READY,
        PHASE_DESCENDING,
        PHASE_BOTTOM,
        PHASE_ASCENDING,
        PHASE_LOCKED_OUT,
    }
)


def _numeric_parameter(spec: ExerciseSpec, name: str, default: float) -> float:
    value = spec.parameters.get(name, default)
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"push-up parameter must be numeric: {name}")
    return float(value)


@dataclass(frozen=True, slots=True, kw_only=True)
class PushUpConfig:
    """Validated thresholds controlling push-up phase detection."""

    minimum_visibility: float = 0.65
    minimum_presence: float = 0.65
    lost_after_ms: int = 500
    locked_out_elbow_angle: float = 155.0
    descending_elbow_angle: float = 145.0
    bottom_elbow_angle: float = 95.0
    ascending_delta: float = 8.0
    minimum_rep_duration_ms: int = 600
    minimum_depth_rom: float = 45.0
    max_trunk_deviation: float = 20.0
    max_elbow_asymmetry: float = 25.0

    def __post_init__(self) -> None:
        for name in ("minimum_visibility", "minimum_presence"):
            value = getattr(self, name)
            if not math.isfinite(value) or not 0 <= value <= 1:
                raise ValueError(f"{name} must be between zero and one")
        if self.lost_after_ms < 1:
            raise ValueError("lost_after_ms must be at least one")
        if self.minimum_rep_duration_ms < 0:
            raise ValueError("minimum_rep_duration_ms must be non-negative")
        for item in fields(self):
            if item.name in {
                "minimum_visibility",
                "minimum_presence",
                "lost_after_ms",
                "minimum_rep_duration_ms",
            }:
                continue
            value = getattr(self, item.name)
            if not math.isfinite(value) or value <= 0:
                raise ValueError(f"{item.name} must be finite and greater than zero")
        if not (
            self.bottom_elbow_angle
            < self.descending_elbow_angle
            < self.locked_out_elbow_angle
            <= 180
        ):
            raise ValueError(
                "elbow thresholds must satisfy bottom < descending < locked-out <= 180"
            )
        if self.bottom_elbow_angle + self.ascending_delta >= 180:
            raise ValueError("ascending_delta is incompatible with the elbow range")

    @classmethod
    def from_spec(cls, spec: ExerciseSpec) -> PushUpConfig:
        """Build validated push-up thresholds from an exercise definition."""

        return cls(
            minimum_visibility=_numeric_parameter(spec, "minimum_visibility", 0.65),
            minimum_presence=_numeric_parameter(spec, "minimum_presence", 0.65),
            lost_after_ms=int(_numeric_parameter(spec, "lost_after_ms", 500)),
            locked_out_elbow_angle=_numeric_parameter(
                spec, "locked_out_elbow_angle", 155
            ),
            descending_elbow_angle=_numeric_parameter(
                spec, "descending_elbow_angle", 145
            ),
            bottom_elbow_angle=_numeric_parameter(spec, "bottom_elbow_angle", 95),
            ascending_delta=_numeric_parameter(spec, "ascending_delta", 8),
            minimum_rep_duration_ms=int(
                _numeric_parameter(spec, "minimum_rep_duration_ms", 600)
            ),
            minimum_depth_rom=_numeric_parameter(spec, "minimum_depth_rom", 45),
            max_trunk_deviation=_numeric_parameter(spec, "max_trunk_deviation", 20),
            max_elbow_asymmetry=_numeric_parameter(spec, "max_elbow_asymmetry", 25),
        )


class PushUpAnalyzer:
    """Analyze chronological poses for exactly one push-up subject track."""

    def __init__(self, spec: ExerciseSpec, config: PushUpConfig | None = None) -> None:
        if spec.exercise_id != "push_up":
            raise ValueError("push-up analyzer requires exercise_id push_up")
        phases = frozenset(item.phase_id for item in spec.phases)
        if phases != REQUIRED_PHASES:
            raise ValueError("push-up definition phases are invalid")
        self._definition = spec.to_domain()
        self._config = config or PushUpConfig.from_spec(spec)
        self._gate = LandmarkGate(
            LandmarkGatePolicy(
                required_landmarks=self.definition.required_landmarks,
                minimum_visibility=self.config.minimum_visibility,
                minimum_presence=self.config.minimum_presence,
            )
        )
        self._tracking = TrackingLossMonitor(
            TrackingLossPolicy(lost_after_ms=self.config.lost_after_ms)
        )
        self._feature_extractor = PushUpFeatureExtractor()
        self._phase_estimator = TemporalPhaseEstimator(
            self.definition.exercise_id, PHASE_READY
        )
        self._rep_segmenter = RepetitionSegmenter(self.definition.exercise_id)
        self._rep_started_at_ms: int | None = None
        self._locked_out_angle: float | None = None
        self._start_angle: float | None = None
        self._minimum_angle: float | None = None
        self._maximum_trunk_deviation: float | None = None
        self._maximum_elbow_asymmetry: float | None = None
        self._session_started_at_ms: int | None = None
        self._last_timestamp_ms: int | None = None
        self._track_id: str | None = None
        self._tracking_lost = False
        self._last_pose_confidence = 0.0

    @property
    def definition(self) -> ExerciseDefinition:
        return self._definition

    @property
    def config(self) -> PushUpConfig:
        return self._config

    @property
    def repetition_count(self) -> int:
        return self._rep_segmenter.count

    @property
    def features(self) -> PushUpFeatureExtractor:
        """Expose the extractor for deterministic adapter and regression tests."""

        return self._feature_extractor

    def process(self, frame: PoseFrame) -> AnalysisResult:
        """Process one chronological pose observation."""

        self._validate_frame_identity(frame)
        self._phase_estimator.start(frame.timestamp_ms)
        if self._session_started_at_ms is None:
            self._session_started_at_ms = frame.timestamp_ms

        gate = self._gate.evaluate(frame)
        self._last_pose_confidence = gate.confidence
        tracking_state = self._tracking.update(
            track_id=frame.track_id,
            timestamp_ms=frame.timestamp_ms,
            pose_accepted=gate.accepted,
        )
        if not gate.accepted:
            if tracking_state is TrackingState.LOST and not self._tracking_lost:
                self._tracking_lost = True
                self._cancel_active_rep(frame.timestamp_ms)
            return self._result(
                frame.timestamp_ms,
                abstention_reason=AbstentionReason.LOW_CONFIDENCE,
            )
        if tracking_state is TrackingState.RECOVERED:
            self._tracking_lost = False

        features = self._feature_extractor.extract(frame)
        events: tuple[RepEvent, ...] = ()
        completion_metrics: tuple[MetricValue, ...] = ()
        current = self._phase_estimator.phase_id

        if current == PHASE_READY:
            if features.mean_elbow_angle >= self.config.locked_out_elbow_angle:
                self._locked_out_angle = features.mean_elbow_angle
                self._transition(PHASE_LOCKED_OUT, frame.timestamp_ms)
        elif current == PHASE_LOCKED_OUT:
            if features.mean_elbow_angle >= self.config.locked_out_elbow_angle:
                prior = self._locked_out_angle
                self._locked_out_angle = max(
                    features.mean_elbow_angle if prior is None else prior,
                    features.mean_elbow_angle,
                )
            elif features.mean_elbow_angle <= self.config.descending_elbow_angle:
                self._start_rep(frame.timestamp_ms, features)
                self._transition(PHASE_DESCENDING, frame.timestamp_ms)
        elif current == PHASE_DESCENDING:
            self._observe(features)
            if features.mean_elbow_angle <= self.config.bottom_elbow_angle:
                self._transition(PHASE_BOTTOM, frame.timestamp_ms)
            elif features.mean_elbow_angle >= self.config.locked_out_elbow_angle:
                self._cancel_active_rep(frame.timestamp_ms, locked_out=True)
        elif current == PHASE_BOTTOM:
            self._observe(features)
            if features.mean_elbow_angle >= self._ascent_threshold():
                self._transition(PHASE_ASCENDING, frame.timestamp_ms)
        elif current == PHASE_ASCENDING:
            self._observe(features)
            if features.mean_elbow_angle >= self.config.locked_out_elbow_angle:
                events, completion_metrics = self._complete_or_reject_rep(frame)
                self._locked_out_angle = features.mean_elbow_angle
                self._transition(PHASE_LOCKED_OUT, frame.timestamp_ms)
            elif features.mean_elbow_angle <= self.config.bottom_elbow_angle:
                self._transition(PHASE_BOTTOM, frame.timestamp_ms)

        metrics = self._feature_metrics(frame, features)
        metrics.extend(completion_metrics)
        return self._result(
            frame.timestamp_ms,
            metrics=tuple(metrics),
            events=events,
        )

    def reset(self) -> None:
        """Reset temporal, tracking, repetition, and session state."""

        self._tracking.reset()
        self._phase_estimator.reset()
        self._rep_segmenter.reset()
        self._clear_rep_state()
        self._locked_out_angle = None
        self._session_started_at_ms = None
        self._last_timestamp_ms = None
        self._track_id = None
        self._tracking_lost = False
        self._last_pose_confidence = 0.0

    def _validate_frame_identity(self, frame: PoseFrame) -> None:
        if self._track_id is None:
            self._track_id = frame.track_id
        elif frame.track_id != self._track_id:
            raise ValueError("push-up analyzer accepts one track per instance")
        if (
            self._last_timestamp_ms is not None
            and frame.timestamp_ms <= self._last_timestamp_ms
        ):
            raise ValueError("pose timestamps must increase")
        self._last_timestamp_ms = frame.timestamp_ms

    def _start_rep(self, timestamp_ms: int, features: PushUpFeatures) -> None:
        self._rep_started_at_ms = timestamp_ms
        self._start_angle = (
            features.mean_elbow_angle
            if self._locked_out_angle is None
            else self._locked_out_angle
        )
        self._minimum_angle = features.mean_elbow_angle
        self._maximum_trunk_deviation = abs(features.trunk_deviation)
        self._maximum_elbow_asymmetry = features.elbow_asymmetry

    def _observe(self, features: PushUpFeatures) -> None:
        self._minimum_angle = min(
            self._require_value(self._minimum_angle, "minimum elbow angle"),
            features.mean_elbow_angle,
        )
        self._maximum_trunk_deviation = max(
            self._require_value(
                self._maximum_trunk_deviation, "maximum trunk deviation"
            ),
            abs(features.trunk_deviation),
        )
        self._maximum_elbow_asymmetry = max(
            self._require_value(
                self._maximum_elbow_asymmetry, "maximum elbow asymmetry"
            ),
            features.elbow_asymmetry,
        )

    def _ascent_threshold(self) -> float:
        minimum = self._require_value(self._minimum_angle, "minimum elbow angle")
        return minimum + self.config.ascending_delta

    def _complete_or_reject_rep(
        self, frame: PoseFrame
    ) -> tuple[tuple[RepEvent, ...], tuple[MetricValue, ...]]:
        started_at_ms = self._require_rep_start()
        duration_ms = frame.timestamp_ms - started_at_ms
        elbow_rom = self._require_value(
            self._start_angle, "start elbow angle"
        ) - self._require_value(self._minimum_angle, "minimum elbow angle")
        maximum_trunk = self._require_value(
            self._maximum_trunk_deviation, "maximum trunk deviation"
        )
        maximum_asymmetry = self._require_value(
            self._maximum_elbow_asymmetry, "maximum elbow asymmetry"
        )
        valid = (
            duration_ms >= self.config.minimum_rep_duration_ms
            and elbow_rom >= self.config.minimum_depth_rom
        )
        score = (
            3.0
            if valid
            and maximum_trunk <= self.config.max_trunk_deviation
            and maximum_asymmetry <= self.config.max_elbow_asymmetry
            else 1.0
        )
        metrics = [
            self._metric("elbow_rom", elbow_rom, MetricUnit.DEGREES, frame),
            self._metric(
                "maximum_trunk_deviation",
                maximum_trunk,
                MetricUnit.DEGREES,
                frame,
            ),
            self._metric(
                "maximum_elbow_asymmetry",
                maximum_asymmetry,
                MetricUnit.DEGREES,
                frame,
            ),
        ]
        events: tuple[RepEvent, ...] = ()
        if valid:
            metrics.append(
                self._metric("heuristic_form_score", score, MetricUnit.SCORE, frame)
            )
            events = (
                self._rep_segmenter.complete(
                    timestamp_ms=frame.timestamp_ms,
                    duration_ms=duration_ms,
                    heuristic_form_score=score,
                    confidence=self._last_pose_confidence,
                ),
            )
        self._clear_rep_state()
        return events, tuple(metrics)

    def _cancel_active_rep(
        self, timestamp_ms: int, *, locked_out: bool = False
    ) -> None:
        self._clear_rep_state()
        self._locked_out_angle = None
        self._transition(
            PHASE_LOCKED_OUT if locked_out else PHASE_READY,
            timestamp_ms,
        )

    def _clear_rep_state(self) -> None:
        self._rep_started_at_ms = None
        self._start_angle = None
        self._minimum_angle = None
        self._maximum_trunk_deviation = None
        self._maximum_elbow_asymmetry = None

    def _feature_metrics(
        self, frame: PoseFrame, features: PushUpFeatures
    ) -> list[MetricValue]:
        session_start = self._require_session_start()
        elapsed_ms = frame.timestamp_ms - session_start
        current_cadence = (
            cadence(repetition_count=self.repetition_count, elapsed_ms=elapsed_ms)
            if elapsed_ms > 0
            else 0.0
        )
        return [
            self._metric(
                "mean_elbow_angle",
                features.mean_elbow_angle,
                MetricUnit.DEGREES,
                frame,
            ),
            self._metric(
                "trunk_deviation",
                abs(features.trunk_deviation),
                MetricUnit.DEGREES,
                frame,
            ),
            self._metric(
                "elbow_asymmetry",
                features.elbow_asymmetry,
                MetricUnit.DEGREES,
                frame,
            ),
            self._metric(
                "repetition_count",
                float(self.repetition_count),
                MetricUnit.COUNT,
                frame,
            ),
            self._metric(
                "cadence",
                current_cadence,
                MetricUnit.REPETITIONS_PER_MINUTE,
                frame,
            ),
        ]

    def _metric(
        self, name: str, value: float, unit: MetricUnit, frame: PoseFrame
    ) -> MetricValue:
        return MetricValue(
            name=name,
            value=value,
            unit=unit,
            timestamp_ms=frame.timestamp_ms,
            confidence=self._last_pose_confidence,
        )

    def _transition(self, phase_id: str, timestamp_ms: int) -> None:
        if self._phase_estimator.phase_id != phase_id:
            self._phase_estimator.transition(phase_id, timestamp_ms)

    def _require_rep_start(self) -> int:
        if self._rep_started_at_ms is None:
            raise RuntimeError("active push-up repetition has no start timestamp")
        return self._rep_started_at_ms

    def _require_session_start(self) -> int:
        if self._session_started_at_ms is None:
            raise RuntimeError("push-up session has not started")
        return self._session_started_at_ms

    @staticmethod
    def _require_value(value: float | None, name: str) -> float:
        if value is None:
            raise RuntimeError(f"active push-up repetition has no {name}")
        return value

    def _result(
        self,
        timestamp_ms: int,
        *,
        metrics: tuple[MetricValue, ...] = (),
        events: tuple[RepEvent, ...] = (),
        abstention_reason: AbstentionReason | None = None,
    ) -> AnalysisResult:
        return AnalysisResult(
            frame_timestamp_ms=timestamp_ms,
            phase=self._phase_estimator.snapshot(confidence=self._last_pose_confidence),
            metrics=metrics,
            events=events,
            abstention_reason=abstention_reason,
        )
