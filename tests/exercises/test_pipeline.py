"""Composable temporal analyzer pipeline tests."""

from dataclasses import dataclass

from fitness_coach.domain import (
    AbstentionReason,
    ExercisePhase,
    FeedbackEvent,
    MetricValue,
    PoseFrame,
    RepEvent,
)
from fitness_coach.exercises import StagedTemporalAnalyzer


class Extractor:
    def extract(self, frame: PoseFrame) -> int:
        return frame.timestamp_ms


@dataclass
class Phase:
    resets: int = 0

    def update(self, _: int, timestamp_ms: int) -> ExercisePhase:
        return ExercisePhase(
            exercise_id="test",
            phase_id="ready",
            entered_at_ms=timestamp_ms,
            sequence_index=0,
            confidence=0.8,
        )

    def reset(self) -> None:
        self.resets += 1


@dataclass
class Reps:
    resets: int = 0

    def update(
        self, _: int, phase: ExercisePhase, timestamp_ms: int
    ) -> tuple[RepEvent, ...]:
        return ()

    def reset(self) -> None:
        self.resets += 1


@dataclass
class Quality:
    resets: int = 0

    def evaluate(self, _: int, phase: ExercisePhase) -> tuple[MetricValue, ...]:
        return (MetricValue(name="quality", value=1, confidence=0.7),)

    def reset(self) -> None:
        self.resets += 1


@dataclass
class Feedback:
    resets: int = 0

    def generate(self, _: int, phase: ExercisePhase) -> tuple[FeedbackEvent, ...]:
        return ()

    def reset(self) -> None:
        self.resets += 1


@dataclass
class Policy:
    reason: AbstentionReason | None = None

    def evaluate(self, _: PoseFrame) -> AbstentionReason | None:
        return self.reason


def test_staged_pipeline_runs_and_abstains() -> None:
    phase = Phase()
    reps = Reps()
    quality = Quality()
    feedback = Feedback()
    policy = Policy()
    analyzer = StagedTemporalAnalyzer(
        feature_extractor=Extractor(),
        phase_estimator=phase,
        rep_segmenter=reps,
        quality_evaluator=quality,
        feedback_generator=feedback,
        abstention_policy=policy,
    )
    result = analyzer.process(PoseFrame(timestamp_ms=10, landmarks={}))
    assert result.phase is not None and result.phase.confidence == 0.8
    assert result.metrics[0].confidence == 0.7

    policy.reason = AbstentionReason.CROPPING
    assert analyzer.process(PoseFrame(timestamp_ms=20, landmarks={})).abstention_reason
    analyzer.reset()
    assert [phase.resets, reps.resets, quality.resets, feedback.resets] == [1, 1, 1, 1]
