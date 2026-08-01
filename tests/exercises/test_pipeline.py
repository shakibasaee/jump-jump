"""Composable temporal analyzer pipeline tests."""

from dataclasses import dataclass

from fitness_coach.domain import (
    AbstentionReason,
    ExercisePhase,
    MetricValue,
    PoseFrame,
    RepEvent,
)
from fitness_coach.exercises import StagedTemporalAnalyzer


@dataclass
class Stage:
    resets: int = 0

    def extract(self, frame: PoseFrame) -> int:
        return frame.timestamp_ms

    def update(self, *_: object) -> ExercisePhase | tuple[RepEvent, ...]:
        if len(_) == 2:
            return ExercisePhase(
                exercise_id="test",
                phase_id="ready",
                entered_at_ms=int(_[1]),
                sequence_index=0,
                confidence=0.8,
            )
        return ()

    def evaluate(self, *_: object) -> tuple[MetricValue, ...]:
        return (MetricValue(name="quality", value=1, confidence=0.7),)

    def generate(self, *_: object) -> tuple[()]:
        return ()

    def reset(self) -> None:
        self.resets += 1


@dataclass
class Policy:
    reason: AbstentionReason | None = None

    def evaluate(self, _: PoseFrame) -> AbstentionReason | None:
        return self.reason


def test_staged_pipeline_runs_and_abstains() -> None:
    stages = [Stage() for _ in range(5)]
    policy = Policy()
    analyzer = StagedTemporalAnalyzer(
        feature_extractor=stages[0],
        phase_estimator=stages[1],
        rep_segmenter=stages[2],
        quality_evaluator=stages[3],
        feedback_generator=stages[4],
        abstention_policy=policy,
    )
    result = analyzer.process(PoseFrame(timestamp_ms=10, landmarks={}))
    assert result.phase is not None and result.phase.confidence == 0.8
    assert result.metrics[0].confidence == 0.7

    policy.reason = AbstentionReason.CROPPING
    assert analyzer.process(PoseFrame(timestamp_ms=20, landmarks={})).abstention_reason
    analyzer.reset()
    assert [stage.resets for stage in stages[1:]] == [1, 1, 1, 1]
