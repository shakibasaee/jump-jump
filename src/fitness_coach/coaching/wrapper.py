"""Exercise analyzer decorator that adds coaching without coupling layers."""

from fitness_coach.coaching.engine import FeedbackRuleEngine
from fitness_coach.domain import AnalysisResult, ExerciseAnalyzer, ExerciseDefinition
from fitness_coach.domain.landmarks import PoseFrame


class CoachedAnalyzer:
    """Decorate any analyzer with feedback generated from its result metrics."""

    def __init__(
        self, analyzer: ExerciseAnalyzer, rule_engine: FeedbackRuleEngine
    ) -> None:
        if analyzer.definition.exercise_id != rule_engine.exercise_id:
            raise ValueError("analyzer and rule engine exercises must match")
        self._analyzer = analyzer
        self._rule_engine = rule_engine

    @property
    def definition(self) -> ExerciseDefinition:
        return self._analyzer.definition

    def process(self, frame: PoseFrame) -> AnalysisResult:
        """Analyze a pose frame and append any generated feedback events."""

        result = self._analyzer.process(frame)
        feedback = self._rule_engine.evaluate(result)
        return AnalysisResult(
            frame_timestamp_ms=result.frame_timestamp_ms,
            phase=result.phase,
            metrics=result.metrics,
            events=(*result.events, *feedback),
            abstention_reason=result.abstention_reason,
            end_to_end_latency_ms=result.end_to_end_latency_ms,
        )

    def reset(self) -> None:
        """Reset both movement analysis and coaching temporal state."""

        self._analyzer.reset()
        self._rule_engine.reset()
