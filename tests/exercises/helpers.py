"""Test-only exercise analyzer used to verify the public plugin seam."""

from fitness_coach.domain import (
    AnalysisResult,
    ExerciseDefinition,
    PoseFrame,
)
from fitness_coach.exercises import ExerciseSpec


class StubAnalyzer:
    """Minimal structural implementation of the analyzer protocol."""

    def __init__(self, spec: ExerciseSpec) -> None:
        self._definition = spec.to_domain()
        self.reset_calls = 0

    @property
    def definition(self) -> ExerciseDefinition:
        return self._definition

    def process(self, frame: PoseFrame) -> AnalysisResult:
        return AnalysisResult(frame_timestamp_ms=frame.timestamp_ms)

    def reset(self) -> None:
        self.reset_calls += 1
