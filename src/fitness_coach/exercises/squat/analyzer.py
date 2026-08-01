"""Configuration-driven squat phase and repetition analyzer."""

import math
from dataclasses import dataclass

from fitness_coach.biomechanics import angle_degrees, cadence, distance, symmetry_score
from fitness_coach.domain import (
    AbstentionReason,
    AnalysisResult,
    ExerciseDefinition,
    ExercisePhase,
    Landmark,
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

PHASE_STANDING = "standing"
PHASE_ECCENTRIC = "eccentric"
PHASE_BOTTOM = "bottom"
PHASE_CONCENTRIC = "concentric"
REQUIRED_PHASES = frozenset(
    {PHASE_STANDING, PHASE_ECCENTRIC, PHASE_BOTTOM, PHASE_CONCENTRIC}
)


@dataclass(frozen=True, slots=True)
class _Point:
    x: float
    y: float
    z: float = 0.0


@dataclass(frozen=True, slots=True)
class _Features:
    left_knee_angle: float
    right_knee_angle: float
    mean_knee_angle: float
    left_hip_angle: float
    right_hip_angle: float
    mean_hip_angle: float
    squat_depth: float
    torso_lean: float
    knee_symmetry_score: float


def _numeric_parameter(spec: ExerciseSpec, name: str, default: float) -> float:
    value = spec.parameters.get(name, default)
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"squat parameter must be numeric: {name}")
    return float(value)


@dataclass(frozen=True, slots=True, kw_only=True)
class SquatConfig:
    """Validated thresholds controlling squat phase detection."""

    minimum_visibility: float = 0.6
    minimum_presence: float = 0.6
    lost_after_ms: int = 500
    standing_knee_angle: float = 160.0
    eccentric_knee_angle: float = 155.0
    bottom_knee_angle: float = 100.0
    ascent_delta: float = 5.0
    minimum_rep_duration_ms: int = 500
    minimum_torso_length: float = 1e-6
    score_good_rom: float = 50.0
    score_mid_rom: float = 35.0
    score_good_symmetry: float = 90.0
    score_mid_symmetry: float = 80.0
    score_good_torso_lean: float = 30.0
    score_mid_torso_lean: float = 40.0

    def __post_init__(self) -> None:
        for name in ("minimum_visibility", "minimum_presence"):
            value = getattr(self, name)
            if not math.isfinite(value) or not 0 <= value <= 1:
                raise ValueError(f"{name} must be between 0 and 1")
        if self.lost_after_ms < 1:
            raise ValueError("lost_after_ms must be at least 1")
        if self.minimum_rep_duration_ms < 0:
            raise ValueError("minimum_rep_duration_ms must be non-negative")
        for name in (
            "standing_knee_angle",
            "eccentric_knee_angle",
            "bottom_knee_angle",
            "ascent_delta",
            "minimum_torso_length",
            "score_good_rom",
            "score_mid_rom",
            "score_good_symmetry",
            "score_mid_symmetry",
            "score_good_torso_lean",
            "score_mid_torso_lean",
        ):
            value = getattr(self, name)
            if not math.isfinite(value) or value <= 0:
                raise ValueError(f"{name} must be finite and greater than zero")
        if not (
            self.bottom_knee_angle
            < self.eccentric_knee_angle
            < self.standing_knee_angle
            <= 180
        ):
            raise ValueError(
                "knee thresholds must satisfy bottom < eccentric < standing <= 180"
            )
        if self.bottom_knee_angle + self.ascent_delta >= self.standing_knee_angle:
            raise ValueError("ascent_delta is incompatible with knee thresholds")
        if self.score_mid_rom >= self.score_good_rom:
            raise ValueError("score ROM thresholds must satisfy mid < good")
        if self.score_mid_symmetry >= self.score_good_symmetry:
            raise ValueError("score symmetry thresholds must satisfy mid < good")
        if self.score_good_torso_lean >= self.score_mid_torso_lean:
            raise ValueError("score torso thresholds must satisfy good < mid")

    @classmethod
    def from_spec(cls, spec: ExerciseSpec) -> "SquatConfig":
        """Build squat thresholds from a validated exercise definition."""

        return cls(
            minimum_visibility=_numeric_parameter(spec, "minimum_visibility", 0.6),
            minimum_presence=_numeric_parameter(spec, "minimum_presence", 0.6),
            lost_after_ms=int(_numeric_parameter(spec, "lost_after_ms", 500)),
            standing_knee_angle=_numeric_parameter(spec, "standing_knee_angle", 160),
            eccentric_knee_angle=_numeric_parameter(spec, "eccentric_knee_angle", 155),
            bottom_knee_angle=_numeric_parameter(spec, "bottom_knee_angle", 100),
            ascent_delta=_numeric_parameter(spec, "ascent_delta", 5),
            minimum_rep_duration_ms=int(
                _numeric_parameter(spec, "minimum_rep_duration_ms", 500)
            ),
            score_good_rom=_numeric_parameter(spec, "score_good_rom", 50),
            score_mid_rom=_numeric_parameter(spec, "score_mid_rom", 35),
            score_good_symmetry=_numeric_parameter(spec, "score_good_symmetry", 90),
            score_mid_symmetry=_numeric_parameter(spec, "score_mid_symmetry", 80),
            score_good_torso_lean=_numeric_parameter(spec, "score_good_torso_lean", 30),
            score_mid_torso_lean=_numeric_parameter(spec, "score_mid_torso_lean", 40),
        )


class SquatAnalyzer:
    """Stateful single-track squat phase, repetition, and quality analyzer."""

    def __init__(self, spec: ExerciseSpec, config: SquatConfig | None = None) -> None:
        if spec.exercise_id != "squat":
            raise ValueError("squat analyzer requires exercise_id squat")
        phase_ids = frozenset(phase.phase_id for phase in spec.phases)
        if not phase_ids >= REQUIRED_PHASES:
            raise ValueError("squat definition is missing required phases")
        self._definition = spec.to_domain()
        self._config = config or SquatConfig.from_spec(spec)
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
        self._phase_id = PHASE_STANDING
        self._phase_entered_at_ms: int | None = None
        self._phase_sequence = 0
        self._standing_confirmed = False
        self._rep_started_at_ms: int | None = None
        self._start_knee_angle: float | None = None
        self._start_hip_angle: float | None = None
        self._minimum_knee_angle: float | None = None
        self._minimum_hip_angle: float | None = None
        self._maximum_depth: float | None = None
        self._minimum_symmetry_score: float | None = None
        self._maximum_torso_lean: float | None = None
        self._repetition_count = 0
        self._session_started_at_ms: int | None = None
        self._track_id: str | None = None
        self._last_timestamp_ms: int | None = None
        self._tracking_lost = False
        self._last_pose_confidence = 0.0

    @property
    def definition(self) -> ExerciseDefinition:
        return self._definition

    @property
    def config(self) -> SquatConfig:
        return self._config

    @property
    def repetition_count(self) -> int:
        return self._repetition_count

    def process(self, frame: PoseFrame) -> AnalysisResult:
        """Process one chronological pose for a single tracked subject."""

        self._validate_frame_identity(frame)
        if self._phase_entered_at_ms is None:
            self._phase_entered_at_ms = frame.timestamp_ms
        if self._session_started_at_ms is None:
            self._session_started_at_ms = frame.timestamp_ms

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
                self._cancel_active_rep(frame.timestamp_ms)
            return self._result(
                frame.timestamp_ms,
                metrics=(self._metric("pose_accepted", 0, MetricUnit.RATIO, frame),),
                abstention_reason=AbstentionReason.LOW_CONFIDENCE,
            )
        if tracking_state is TrackingState.RECOVERED:
            self._tracking_lost = False

        features = self._features(frame)
        metrics = self._feature_metrics(features, frame)
        events: tuple[RepEvent, ...] = ()

        if self._phase_id == PHASE_STANDING:
            if features.mean_knee_angle >= self.config.standing_knee_angle:
                self._standing_confirmed = True
            elif (
                self._standing_confirmed
                and features.mean_knee_angle <= self.config.eccentric_knee_angle
            ):
                self._start_rep(frame.timestamp_ms, features)
                self._transition(PHASE_ECCENTRIC, frame.timestamp_ms)
        elif self._phase_id == PHASE_ECCENTRIC:
            self._update_rep_extrema(features)
            if features.mean_knee_angle <= self.config.bottom_knee_angle:
                self._transition(PHASE_BOTTOM, frame.timestamp_ms)
            elif features.mean_knee_angle >= self.config.standing_knee_angle:
                self._cancel_active_rep(frame.timestamp_ms)
        elif self._phase_id == PHASE_BOTTOM:
            self._update_rep_extrema(features)
            if features.mean_knee_angle >= self._ascent_threshold():
                self._transition(PHASE_CONCENTRIC, frame.timestamp_ms)
        elif self._phase_id == PHASE_CONCENTRIC:
            self._update_rep_extrema(features)
            if features.mean_knee_angle >= self.config.standing_knee_angle:
                events, completion_metrics = self._complete_or_reject_rep(
                    frame.timestamp_ms, frame
                )
                metrics.extend(completion_metrics)

        metrics.extend(self._session_metrics(frame))
        return self._result(frame.timestamp_ms, metrics=tuple(metrics), events=events)

    def reset(self) -> None:
        """Reset tracking, phase, repetition, and session state."""

        self._tracking.reset()
        self._phase_id = PHASE_STANDING
        self._phase_entered_at_ms = None
        self._phase_sequence = 0
        self._standing_confirmed = False
        self._clear_rep_state()
        self._repetition_count = 0
        self._session_started_at_ms = None
        self._track_id = None
        self._last_timestamp_ms = None
        self._tracking_lost = False
        self._last_pose_confidence = 0.0

    def _validate_frame_identity(self, frame: PoseFrame) -> None:
        if self._track_id is None:
            self._track_id = frame.track_id
        elif frame.track_id != self._track_id:
            raise ValueError("squat analyzer accepts one track per instance")
        if (
            self._last_timestamp_ms is not None
            and frame.timestamp_ms <= self._last_timestamp_ms
        ):
            raise ValueError("pose timestamps must increase")
        self._last_timestamp_ms = frame.timestamp_ms

    def _features(self, frame: PoseFrame) -> _Features:
        landmarks = frame.landmarks
        left_knee = angle_degrees(
            landmarks[LandmarkName.LEFT_HIP],
            landmarks[LandmarkName.LEFT_KNEE],
            landmarks[LandmarkName.LEFT_ANKLE],
        )
        right_knee = angle_degrees(
            landmarks[LandmarkName.RIGHT_HIP],
            landmarks[LandmarkName.RIGHT_KNEE],
            landmarks[LandmarkName.RIGHT_ANKLE],
        )
        left_hip = angle_degrees(
            landmarks[LandmarkName.LEFT_SHOULDER],
            landmarks[LandmarkName.LEFT_HIP],
            landmarks[LandmarkName.LEFT_KNEE],
        )
        right_hip = angle_degrees(
            landmarks[LandmarkName.RIGHT_SHOULDER],
            landmarks[LandmarkName.RIGHT_HIP],
            landmarks[LandmarkName.RIGHT_KNEE],
        )
        shoulder_midpoint = self._midpoint(
            landmarks[LandmarkName.LEFT_SHOULDER],
            landmarks[LandmarkName.RIGHT_SHOULDER],
        )
        hip_midpoint = self._midpoint(
            landmarks[LandmarkName.LEFT_HIP], landmarks[LandmarkName.RIGHT_HIP]
        )
        knee_midpoint = self._midpoint(
            landmarks[LandmarkName.LEFT_KNEE], landmarks[LandmarkName.RIGHT_KNEE]
        )
        torso_length = distance(shoulder_midpoint, hip_midpoint)
        if torso_length < self.config.minimum_torso_length:
            raise ValueError("torso length is too small for squat analysis")
        vertical_reference = _Point(hip_midpoint.x, hip_midpoint.y - 1, hip_midpoint.z)
        torso_lean = angle_degrees(shoulder_midpoint, hip_midpoint, vertical_reference)
        return _Features(
            left_knee_angle=left_knee,
            right_knee_angle=right_knee,
            mean_knee_angle=(left_knee + right_knee) / 2,
            left_hip_angle=left_hip,
            right_hip_angle=right_hip,
            mean_hip_angle=(left_hip + right_hip) / 2,
            squat_depth=(hip_midpoint.y - knee_midpoint.y) / torso_length,
            torso_lean=torso_lean,
            knee_symmetry_score=symmetry_score(left_knee, right_knee),
        )

    def _feature_metrics(
        self, features: _Features, frame: PoseFrame
    ) -> list[MetricValue]:
        values = (
            ("left_knee_angle", features.left_knee_angle, MetricUnit.DEGREES),
            ("right_knee_angle", features.right_knee_angle, MetricUnit.DEGREES),
            ("mean_knee_angle", features.mean_knee_angle, MetricUnit.DEGREES),
            ("left_hip_angle", features.left_hip_angle, MetricUnit.DEGREES),
            ("right_hip_angle", features.right_hip_angle, MetricUnit.DEGREES),
            ("mean_hip_angle", features.mean_hip_angle, MetricUnit.DEGREES),
            ("squat_depth", features.squat_depth, MetricUnit.NORMALIZED),
            ("torso_lean", features.torso_lean, MetricUnit.DEGREES),
            (
                "knee_symmetry_score",
                features.knee_symmetry_score,
                MetricUnit.PERCENT,
            ),
        )
        return [self._metric(name, value, unit, frame) for name, value, unit in values]

    def _session_metrics(self, frame: PoseFrame) -> list[MetricValue]:
        elapsed_ms = frame.timestamp_ms - self._require_session_start()
        current_cadence = (
            cadence(repetition_count=self.repetition_count, elapsed_ms=elapsed_ms)
            if elapsed_ms > 0
            else 0.0
        )
        return [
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

    def _start_rep(self, timestamp_ms: int, features: _Features) -> None:
        self._rep_started_at_ms = timestamp_ms
        self._start_knee_angle = features.mean_knee_angle
        self._start_hip_angle = features.mean_hip_angle
        self._minimum_knee_angle = features.mean_knee_angle
        self._minimum_hip_angle = features.mean_hip_angle
        self._maximum_depth = features.squat_depth
        self._minimum_symmetry_score = features.knee_symmetry_score
        self._maximum_torso_lean = features.torso_lean
        self._standing_confirmed = False

    def _update_rep_extrema(self, features: _Features) -> None:
        self._minimum_knee_angle = min(
            self._require_value(self._minimum_knee_angle, "minimum knee angle"),
            features.mean_knee_angle,
        )
        self._minimum_hip_angle = min(
            self._require_value(self._minimum_hip_angle, "minimum hip angle"),
            features.mean_hip_angle,
        )
        self._maximum_depth = max(
            self._require_value(self._maximum_depth, "maximum depth"),
            features.squat_depth,
        )
        self._minimum_symmetry_score = min(
            self._require_value(self._minimum_symmetry_score, "minimum symmetry"),
            features.knee_symmetry_score,
        )
        self._maximum_torso_lean = max(
            self._require_value(self._maximum_torso_lean, "maximum torso lean"),
            features.torso_lean,
        )

    def _ascent_threshold(self) -> float:
        minimum_angle = self._require_value(
            self._minimum_knee_angle, "minimum knee angle"
        )
        return minimum_angle + self.config.ascent_delta

    def _complete_or_reject_rep(
        self, timestamp_ms: int, frame: PoseFrame
    ) -> tuple[tuple[RepEvent, ...], list[MetricValue]]:
        started_at_ms = self._require_rep_start()
        duration_ms = timestamp_ms - started_at_ms
        events: tuple[RepEvent, ...] = ()
        metrics: list[MetricValue] = []
        if duration_ms >= self.config.minimum_rep_duration_ms:
            self._repetition_count += 1
            knee_rom = self._require_value(
                self._start_knee_angle, "start knee angle"
            ) - self._require_value(self._minimum_knee_angle, "minimum knee angle")
            hip_rom = self._require_value(
                self._start_hip_angle, "start hip angle"
            ) - self._require_value(self._minimum_hip_angle, "minimum hip angle")
            score = self._score_rep(knee_rom)
            metrics.extend(
                (
                    self._metric("knee_rom", knee_rom, MetricUnit.DEGREES, frame),
                    self._metric("hip_rom", hip_rom, MetricUnit.DEGREES, frame),
                    self._metric(
                        "maximum_depth",
                        self._require_value(self._maximum_depth, "maximum depth"),
                        MetricUnit.NORMALIZED,
                        frame,
                    ),
                    self._metric(
                        "heuristic_form_score", score, MetricUnit.SCORE, frame
                    ),
                )
            )
            events = (
                RepEvent(
                    exercise_id=self.definition.exercise_id,
                    repetition_index=self.repetition_count,
                    timestamp_ms=timestamp_ms,
                    duration_ms=duration_ms,
                    score=score,
                    confidence=self._last_pose_confidence,
                ),
            )
        self._clear_rep_state()
        self._standing_confirmed = True
        self._transition(PHASE_STANDING, timestamp_ms)
        return events, metrics

    def _score_rep(self, knee_rom: float) -> float:
        symmetry = self._require_value(self._minimum_symmetry_score, "minimum symmetry")
        torso_lean = self._require_value(self._maximum_torso_lean, "maximum torso lean")
        if (
            knee_rom >= self.config.score_good_rom
            and symmetry >= self.config.score_good_symmetry
            and torso_lean <= self.config.score_good_torso_lean
        ):
            return 3.0
        if (
            knee_rom >= self.config.score_mid_rom
            and symmetry >= self.config.score_mid_symmetry
            and torso_lean <= self.config.score_mid_torso_lean
        ):
            return 2.0
        return 1.0

    def _cancel_active_rep(self, timestamp_ms: int) -> None:
        self._clear_rep_state()
        self._standing_confirmed = False
        self._transition(PHASE_STANDING, timestamp_ms)

    def _clear_rep_state(self) -> None:
        self._rep_started_at_ms = None
        self._start_knee_angle = None
        self._start_hip_angle = None
        self._minimum_knee_angle = None
        self._minimum_hip_angle = None
        self._maximum_depth = None
        self._minimum_symmetry_score = None
        self._maximum_torso_lean = None

    def _require_rep_start(self) -> int:
        if self._rep_started_at_ms is None:
            raise RuntimeError("active squat repetition has no start timestamp")
        return self._rep_started_at_ms

    def _require_session_start(self) -> int:
        if self._session_started_at_ms is None:
            raise RuntimeError("squat session has not started")
        return self._session_started_at_ms

    @staticmethod
    def _require_value(value: float | None, name: str) -> float:
        if value is None:
            raise RuntimeError(f"active squat repetition has no {name}")
        return value

    @staticmethod
    def _midpoint(first: Landmark, second: Landmark) -> _Point:
        return _Point(
            x=(first.x + second.x) / 2,
            y=(first.y + second.y) / 2,
            z=(first.z + second.z) / 2,
        )

    @staticmethod
    def _metric(
        name: str, value: float, unit: MetricUnit, frame: PoseFrame
    ) -> MetricValue:
        return MetricValue(
            name=name,
            value=value,
            unit=unit,
            timestamp_ms=frame.timestamp_ms,
            confidence=self._last_pose_confidence,
        )

    def _transition(self, phase_id: str, timestamp_ms: int) -> None:
        self._phase_id = phase_id
        self._phase_entered_at_ms = timestamp_ms
        self._phase_sequence += 1

    def _phase(self) -> ExercisePhase:
        if self._phase_entered_at_ms is None:
            raise RuntimeError("squat phase has not started")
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
