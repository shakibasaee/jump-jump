"""Framework-independent contracts for movement analysis."""

from fitness_coach.domain.events import FeedbackEvent, FeedbackSeverity, RepEvent
from fitness_coach.domain.exercise import (
    AbstentionReason,
    AnalysisResult,
    ExerciseAnalyzer,
    ExerciseDefinition,
    ExercisePhase,
    TemporalAnalyzer,
)
from fitness_coach.domain.landmarks import (
    CoordinateSpace,
    EstimatorMetadata,
    InferenceDevice,
    Landmark,
    LandmarkName,
    MissingLandmarksError,
    PoseFrame,
)
from fitness_coach.domain.metrics import (
    BodySide,
    JointAngle,
    MetricUnit,
    MetricValue,
    SessionMetrics,
)
from fitness_coach.domain.sessions import SessionRecord, SetSummary

__all__ = [
    "AbstentionReason",
    "AnalysisResult",
    "BodySide",
    "CoordinateSpace",
    "EstimatorMetadata",
    "ExerciseAnalyzer",
    "ExerciseDefinition",
    "ExercisePhase",
    "FeedbackEvent",
    "FeedbackSeverity",
    "InferenceDevice",
    "JointAngle",
    "Landmark",
    "LandmarkName",
    "MetricUnit",
    "MetricValue",
    "MissingLandmarksError",
    "PoseFrame",
    "RepEvent",
    "SessionMetrics",
    "SessionRecord",
    "SetSummary",
    "TemporalAnalyzer",
]
