"""Configuration-driven vertical-jump calibration and repetition analyzer."""

import math
import statistics
from collections import deque
from dataclasses import dataclass

from fitness_coach.biomechanics import signed_vertical_displacement
from fitness_coach.domain import (
    AbstentionReason,
    AnalysisResult,
    ExerciseDefinition,
    ExercisePhase,
    LandmarkName,
    MetricUnit,
    MetricValue,
    PoseFrame,
    RepEvent,
)
from fitness_coach.exercises import ExerciseSpec
from fitness_coach.landmarks import (
    LandmarkGate,
    LandmarkGatePolicy,
    TrackingLossMonitor,
    TrackingLossPolicy,
    TrackingState,
)

PHASE_CALIBRATING = "calibrating"
PHASE_READY = "ready"
PHASE_JUMPING = "jumping"
PHASE_LANDED = "landed"
REQUIRED_PHASES = frozenset(
    {PHASE_CALIBRATING, PHASE_READY, PHASE_JUMPING, PHASE_LANDED}
)


def _numeric_parameter(spec: ExerciseSpec, name: str, default: float) -> float:
    value = spec.parameters.get(name, default)
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"vertical jump parameter must be numeric: {name}")
    return float(value)


def _transition_threshold(
    spec: ExerciseSpec, from_phase: str, to_phase: str
) -> tuple[float, int]:
    matches = tuple(
        transition
        for transition in spec.transitions
        if transition.from_phase == from_phase and transition.to_phase == to_phase
    )
    if len(matches) != 1 or len(matches[0].conditions) != 1:
        raise ValueError(
            "vertical jump requires one single-condition "
            f"{from_phase}->{to_phase} transition"
        )
    condition = matches[0].conditions[0]
    if condition.metric != "normalized_vertical_displacement":
        raise ValueError(
            "vertical jump transitions must use normalized_vertical_displacement"
        )
    return condition.threshold, matches[0].minimum_duration_ms


@dataclass(frozen=True, slots=True, kw_only=True)
class VerticalJumpConfig:
    """Validated thresholds controlling the vertical-jump state machine."""

    calibration_samples: int = 30
    stability_tolerance: float = 0.02
    minimum_visibility: float = 0.6
    minimum_presence: float = 0.6
    lost_after_ms: int = 500
    takeoff_ratio: float = 0.08
    landing_ratio: float = 0.04
    minimum_air_time_ms: int = 100
    score_low_max: float = 0.18
    score_medium_max: float = 0.32
    minimum_torso_length: float = 1e-6

    def __post_init__(self) -> None:
        if self.calibration_samples < 2:
            raise ValueError("calibration_samples must be at least 2")
        for name in (
            "stability_tolerance",
            "takeoff_ratio",
            "landing_ratio",
            "score_low_max",
            "score_medium_max",
            "minimum_torso_length",
        ):
            value = getattr(self, name)
            if not math.isfinite(value) or value <= 0:
                raise ValueError(f"{name} must be finite and greater than zero")
        for name in ("minimum_visibility", "minimum_presence"):
            value = getattr(self, name)
            if not math.isfinite(value) or not 0 <= value <= 1:
                raise ValueError(f"{name} must be between 0 and 1")
        if self.lost_after_ms < 1:
            raise ValueError("lost_after_ms must be at least 1")
        if self.minimum_air_time_ms < 0:
            raise ValueError("minimum_air_time_ms must be non-negative")
        if self.landing_ratio >= self.takeoff_ratio:
            raise ValueError("landing_ratio must be less than takeoff_ratio")
        if self.score_low_max >= self.score_medium_max:
            raise ValueError("score_low_max must be less than score_medium_max")

    @classmethod
    def from_spec(cls, spec: ExerciseSpec) -> "VerticalJumpConfig":
        """Build analyzer thresholds from a validated exercise definition."""

        takeoff_ratio, _ = _transition_threshold(spec, PHASE_READY, PHASE_JUMPING)
        landing_ratio, minimum_air_time_ms = _transition_threshold(
            spec, PHASE_JUMPING, PHASE_LANDED
        )
        return cls(
            calibration_samples=int(
                _numeric_parameter(spec, "calibration_samples", 30)
            ),
            stability_tolerance=_numeric_parameter(spec, "stability_tolerance", 0.02),
            minimum_visibility=_numeric_parameter(spec, "minimum_visibility", 0.6),
            minimum_presence=_numeric_parameter(spec, "minimum_presence", 0.6),
            lost_after_ms=int(_numeric_parameter(spec, "lost_after_ms", 500)),
            takeoff_ratio=takeoff_ratio,
            landing_ratio=landing_ratio,
            minimum_air_time_ms=minimum_air_time_ms,
            score_low_max=_numeric_parameter(spec, "score_low_max", 0.18),
            score_medium_max=_numeric_parameter(spec, "score_medium_max", 0.32),
        )


class VerticalJumpAnalyzer:
    """Stateful single-track vertical-jump analyzer reconstructed from README."""

    def __init__(
        self, spec: ExerciseSpec, config: VerticalJumpConfig | None = None
    ) -> None:
        if spec.exercise_id != "vertical_jump":
            raise ValueError(
                "vertical jump analyzer requires exercise_id vertical_jump"
            )
        phase_ids = frozenset(phase.phase_id for phase in spec.phases)
        if not phase_ids >= REQUIRED_PHASES:
            raise ValueError("vertical jump definition is missing required phases")
        self._spec = spec
        self._definition = spec.to_domain()
        self._config = config or VerticalJumpConfig.from_spec(spec)
        self._gate = LandmarkGate(
            LandmarkGatePolicy(
                required_landmarks=self._definition.required_landmarks,
                minimum_visibility=self.config.minimum_visibility,
                minimum_presence=self.config.minimum_presence,
            )
        )
        self._tracking = TrackingLossMonitor(
            TrackingLossPolicy(lost_after_ms=self.config.lost_after_ms)
        )
        self._calibration_hips: deque[float] = deque(
            maxlen=self.config.calibration_samples
        )
        self._calibration_torsos: deque[float] = deque(
            maxlen=self.config.calibration_samples
        )
        self._phase_id = PHASE_CALIBRATING
        self._phase_entered_at_ms: int | None = None
        self._phase_sequence = 0
        self._baseline_hip_y: float | None = None
        self._baseline_torso_length: float | None = None
        self._takeoff_at_ms: int | None = None
        self._peak_displacement = 0.0
        self._repetition_count = 0
        self._last_score: int | None = None
        self._track_id: str | None = None
        self._last_timestamp_ms: int | None = None
        self._tracking_lost = False
        self._last_pose_confidence = 0.0

    @property
    def definition(self) -> ExerciseDefinition:
        return self._definition

    @property
    def config(self) -> VerticalJumpConfig:
        return self._config

    @property
    def repetition_count(self) -> int:
        return self._repetition_count

    @property
    def last_score(self) -> int | None:
        return self._last_score

    def process(self, frame: PoseFrame) -> AnalysisResult:
        """Process one chronological pose for a single tracked subject."""

        self._validate_frame_identity(frame)
        if self._phase_entered_at_ms is None:
            self._phase_entered_at_ms = frame.timestamp_ms

        gate_result = self._gate.evaluate(frame)
        self._last_pose_confidence = gate_result.confidence
        tracking_state = self._tracking.update(
            track_id=frame.track_id,
            timestamp_ms=frame.timestamp_ms,
            pose_accepted=gate_result.accepted,
        )
        if not gate_result.accepted:
            if tracking_state is TrackingState.LOST and not self._tracking_lost:
                self._tracking_lost = True
                self._recalibrate(frame.timestamp_ms)
            return self._result(
                frame.timestamp_ms,
                metrics=(
                    MetricValue(
                        name="pose_accepted",
                        value=0,
                        unit=MetricUnit.RATIO,
                        timestamp_ms=frame.timestamp_ms,
                    ),
                ),
                abstention_reason=AbstentionReason.LOW_CONFIDENCE,
            )

        if tracking_state is TrackingState.RECOVERED:
            self._tracking_lost = False

        hip_y, torso_length = self._pose_reference(frame)
        if self._phase_id == PHASE_CALIBRATING:
            calibration_metrics = self._calibrate(
                frame.timestamp_ms, hip_y, torso_length
            )
            return self._result(frame.timestamp_ms, metrics=calibration_metrics)

        displacement = self._displacement(hip_y)
        metrics: list[MetricValue] = [
            self._metric("normalized_vertical_displacement", displacement, frame)
        ]
        events: tuple[RepEvent, ...] = ()

        if self._phase_id in {PHASE_READY, PHASE_LANDED}:
            if displacement >= self.config.takeoff_ratio:
                self._transition(PHASE_JUMPING, frame.timestamp_ms)
                self._takeoff_at_ms = frame.timestamp_ms
                self._peak_displacement = displacement
        elif self._phase_id == PHASE_JUMPING:
            self._peak_displacement = max(self._peak_displacement, displacement)
            metrics.append(
                self._metric("peak_displacement", self._peak_displacement, frame)
            )
            if self._has_landed(frame.timestamp_ms, displacement):
                duration_ms = frame.timestamp_ms - self._require_takeoff_timestamp()
                self._repetition_count += 1
                self._last_score = self._score(self._peak_displacement)
                events = (
                    RepEvent(
                        exercise_id=self.definition.exercise_id,
                        repetition_index=self._repetition_count,
                        timestamp_ms=frame.timestamp_ms,
                        duration_ms=duration_ms,
                        score=float(self._last_score),
                        confidence=self._last_pose_confidence,
                    ),
                )
                metrics.append(
                    MetricValue(
                        name="heuristic_form_score",
                        value=float(self._last_score),
                        unit=MetricUnit.SCORE,
                        timestamp_ms=frame.timestamp_ms,
                    )
                )
                self._transition(PHASE_LANDED, frame.timestamp_ms)

        metrics.append(
            MetricValue(
                name="repetition_count",
                value=float(self._repetition_count),
                unit=MetricUnit.COUNT,
                timestamp_ms=frame.timestamp_ms,
            )
        )
        return self._result(frame.timestamp_ms, metrics=tuple(metrics), events=events)

    def reset(self) -> None:
        """Reset calibration, tracking, and accumulated repetition state."""

        self._tracking.reset()
        self._track_id = None
        self._last_timestamp_ms = None
        self._repetition_count = 0
        self._last_score = None
        self._tracking_lost = False
        self._last_pose_confidence = 0.0
        self._phase_sequence = 0
        self._phase_entered_at_ms = None
        self._recalibrate(0, increment_sequence=False)

    def _validate_frame_identity(self, frame: PoseFrame) -> None:
        if self._track_id is None:
            self._track_id = frame.track_id
        elif frame.track_id != self._track_id:
            raise ValueError("vertical jump analyzer accepts one track per instance")
        if (
            self._last_timestamp_ms is not None
            and frame.timestamp_ms <= self._last_timestamp_ms
        ):
            raise ValueError("pose timestamps must increase")
        self._last_timestamp_ms = frame.timestamp_ms

    def _pose_reference(self, frame: PoseFrame) -> tuple[float, float]:
        left_shoulder, right_shoulder, left_hip, right_hip = frame.require(
            (
                LandmarkName.LEFT_SHOULDER,
                LandmarkName.RIGHT_SHOULDER,
                LandmarkName.LEFT_HIP,
                LandmarkName.RIGHT_HIP,
            )
        )
        shoulder_y = (left_shoulder.y + right_shoulder.y) / 2
        hip_y = (left_hip.y + right_hip.y) / 2
        torso_length = abs(hip_y - shoulder_y)
        if torso_length < self.config.minimum_torso_length:
            raise ValueError("torso length is too small for vertical jump analysis")
        return hip_y, torso_length

    def _calibrate(
        self, timestamp_ms: int, hip_y: float, torso_length: float
    ) -> tuple[MetricValue, ...]:
        self._calibration_hips.append(hip_y)
        self._calibration_torsos.append(torso_length)
        progress = len(self._calibration_hips) / self.config.calibration_samples
        if len(self._calibration_hips) == self.config.calibration_samples:
            stability = statistics.pstdev(self._calibration_hips)
            if stability <= self.config.stability_tolerance:
                self._baseline_hip_y = statistics.fmean(self._calibration_hips)
                self._baseline_torso_length = statistics.fmean(self._calibration_torsos)
                self._transition(PHASE_READY, timestamp_ms)
        return (
            MetricValue(
                name="calibration_progress",
                value=progress,
                unit=MetricUnit.RATIO,
                timestamp_ms=timestamp_ms,
            ),
        )

    def _displacement(self, hip_y: float) -> float:
        if self._baseline_hip_y is None or self._baseline_torso_length is None:
            raise RuntimeError("vertical jump baseline is not calibrated")
        displacement = signed_vertical_displacement(
            baseline_y=self._baseline_hip_y,
            current_y=hip_y,
        )
        return displacement / self._baseline_torso_length

    def _has_landed(self, timestamp_ms: int, displacement: float) -> bool:
        takeoff_at_ms = self._require_takeoff_timestamp()
        return (
            displacement <= self.config.landing_ratio
            and timestamp_ms - takeoff_at_ms >= self.config.minimum_air_time_ms
        )

    def _require_takeoff_timestamp(self) -> int:
        if self._takeoff_at_ms is None:
            raise RuntimeError("jumping phase has no takeoff timestamp")
        return self._takeoff_at_ms

    def _score(self, peak_displacement: float) -> int:
        if peak_displacement < self.config.score_low_max:
            return 1
        if peak_displacement < self.config.score_medium_max:
            return 2
        return 3

    def _metric(self, name: str, value: float, frame: PoseFrame) -> MetricValue:
        return MetricValue(
            name=name,
            value=value,
            unit=MetricUnit.NORMALIZED,
            timestamp_ms=frame.timestamp_ms,
            confidence=self._last_pose_confidence,
        )

    def _transition(self, phase_id: str, timestamp_ms: int) -> None:
        self._phase_id = phase_id
        self._phase_entered_at_ms = timestamp_ms
        self._phase_sequence += 1

    def _recalibrate(
        self, timestamp_ms: int, *, increment_sequence: bool = True
    ) -> None:
        self._calibration_hips.clear()
        self._calibration_torsos.clear()
        self._baseline_hip_y = None
        self._baseline_torso_length = None
        self._takeoff_at_ms = None
        self._peak_displacement = 0
        self._phase_id = PHASE_CALIBRATING
        self._phase_entered_at_ms = timestamp_ms
        if increment_sequence:
            self._phase_sequence += 1

    def _phase(self) -> ExercisePhase:
        if self._phase_entered_at_ms is None:
            raise RuntimeError("vertical jump phase has not started")
        return ExercisePhase(
            exercise_id=self.definition.exercise_id,
            phase_id=self._phase_id,
            entered_at_ms=self._phase_entered_at_ms,
            sequence_index=self._phase_sequence,
            confidence=self._last_pose_confidence,
        )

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
            phase=self._phase(),
            metrics=metrics,
            events=events,
            abstention_reason=abstention_reason,
        )
