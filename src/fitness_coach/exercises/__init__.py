"""Configuration-driven exercise plugin framework."""

from fitness_coach.exercises.config import (
    ConditionOperator,
    ConditionSpec,
    ExerciseSpec,
    FeedbackRuleSpec,
    MetricSpec,
    PhaseSpec,
    TransitionSpec,
)
from fitness_coach.exercises.loader import (
    ExerciseConfigError,
    load_exercise_directory,
    load_exercise_spec,
)
from fitness_coach.exercises.pipeline import (
    AbstentionPolicy,
    FeatureExtractor,
    FeedbackGenerator,
    PhaseEstimator,
    QualityEvaluator,
    RepSegmenter,
    StagedTemporalAnalyzer,
)
from fitness_coach.exercises.plugins import (
    EXERCISE_ENTRY_POINT_GROUP,
    ExercisePlugin,
    PluginLoadError,
    load_entrypoint_plugins,
)
from fitness_coach.exercises.registry import (
    AnalyzerFactory,
    DuplicateExerciseError,
    ExerciseRegistry,
    InvalidAnalyzerError,
    UnknownExerciseError,
)
from fitness_coach.exercises.temporal import (
    RepetitionSegmenter,
    TemporalPhaseEstimator,
)

__all__ = [
    "EXERCISE_ENTRY_POINT_GROUP",
    "AbstentionPolicy",
    "AnalyzerFactory",
    "ConditionOperator",
    "ConditionSpec",
    "DuplicateExerciseError",
    "ExerciseConfigError",
    "ExercisePlugin",
    "ExerciseRegistry",
    "ExerciseSpec",
    "FeatureExtractor",
    "FeedbackGenerator",
    "FeedbackRuleSpec",
    "InvalidAnalyzerError",
    "MetricSpec",
    "PhaseEstimator",
    "PhaseSpec",
    "PluginLoadError",
    "QualityEvaluator",
    "RepSegmenter",
    "RepetitionSegmenter",
    "StagedTemporalAnalyzer",
    "TemporalPhaseEstimator",
    "TransitionSpec",
    "UnknownExerciseError",
    "load_entrypoint_plugins",
    "load_exercise_directory",
    "load_exercise_spec",
]
