"""Composable stages for chronological exercise analysis."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Generic, Protocol, TypeVar

from fitness_coach.domain import AnalysisResult, FeedbackEvent, PoseFrame, RepEvent
from fitness_coach.domain.exercise import AbstentionReason, ExercisePhase
from fitness_coach.domain.metrics import MetricValue

FeaturesT = TypeVar("FeaturesT")
FeaturesOutT = TypeVar("FeaturesOutT", covariant=True)
FeaturesInT = TypeVar("FeaturesInT", contravariant=True)


class FeatureExtractor(Protocol[FeaturesOutT]):
    def extract(self, frame: PoseFrame) -> FeaturesOutT: ...


class PhaseEstimator(Protocol[FeaturesInT]):
    def update(self, features: FeaturesInT, timestamp_ms: int) -> ExercisePhase: ...

    def reset(self) -> None: ...


class RepSegmenter(Protocol[FeaturesInT]):
    def update(
        self, features: FeaturesInT, phase: ExercisePhase, timestamp_ms: int
    ) -> tuple[RepEvent, ...]: ...

    def reset(self) -> None: ...


class QualityEvaluator(Protocol[FeaturesInT]):
    def evaluate(
        self, features: FeaturesInT, phase: ExercisePhase
    ) -> tuple[MetricValue, ...]: ...

    def reset(self) -> None: ...


class FeedbackGenerator(Protocol[FeaturesInT]):
    def generate(
        self, features: FeaturesInT, phase: ExercisePhase
    ) -> tuple[FeedbackEvent, ...]: ...

    def reset(self) -> None: ...


class AbstentionPolicy(Protocol):
    def evaluate(self, frame: PoseFrame) -> AbstentionReason | None: ...


@dataclass(slots=True)
class StagedTemporalAnalyzer(Generic[FeaturesT]):
    """Reusable orchestration of the five Phase 2 analyzer stages."""

    feature_extractor: FeatureExtractor[FeaturesT]
    phase_estimator: PhaseEstimator[FeaturesT]
    rep_segmenter: RepSegmenter[FeaturesT]
    quality_evaluator: QualityEvaluator[FeaturesT]
    feedback_generator: FeedbackGenerator[FeaturesT]
    abstention_policy: AbstentionPolicy

    def process(self, frame: PoseFrame) -> AnalysisResult:
        reason = self.abstention_policy.evaluate(frame)
        if reason is not None:
            return AnalysisResult(
                frame_timestamp_ms=frame.timestamp_ms,
                abstention_reason=reason,
            )
        features = self.feature_extractor.extract(frame)
        phase = self.phase_estimator.update(features, frame.timestamp_ms)
        metrics = self.quality_evaluator.evaluate(features, phase)
        reps = self.rep_segmenter.update(features, phase, frame.timestamp_ms)
        feedback = self.feedback_generator.generate(features, phase)
        return AnalysisResult(
            frame_timestamp_ms=frame.timestamp_ms,
            phase=phase,
            metrics=metrics,
            events=(*reps, *feedback),
        )

    def reset(self) -> None:
        self.phase_estimator.reset()
        self.rep_segmenter.reset()
        self.quality_evaluator.reset()
        self.feedback_generator.reset()
