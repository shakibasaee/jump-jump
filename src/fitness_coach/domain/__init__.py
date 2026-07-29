"""Framework-independent contracts for movement analysis."""

from fitness_coach.domain.events import FeedbackEvent, FeedbackSeverity, RepEvent
from fitness_coach.domain.exercise import (
    AnalysisResult,
    ExerciseAnalyzer,
    ExerciseDefinition,
    ExercisePhase,
)
from fitness_coach.domain.landmarks import (
    CoordinateSpace,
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
    "AnalysisResult",
    "BodySide",
    "CoordinateSpace",
    "ExerciseAnalyzer",
    "ExerciseDefinition",
    "ExercisePhase",
    "FeedbackEvent",
    "FeedbackSeverity",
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
]
