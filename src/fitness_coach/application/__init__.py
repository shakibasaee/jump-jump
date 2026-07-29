"""Application services and dependency composition."""

from fitness_coach.application.composition import (
    ApplicationContainer,
    CompositionError,
    build_application,
    build_exercise_registry,
)
from fitness_coach.application.service import (
    ActiveSessionNotFoundError,
    FitnessCoachService,
    InvalidFrameError,
    SessionAlreadyExistsError,
)

__all__ = [
    "ActiveSessionNotFoundError",
    "ApplicationContainer",
    "CompositionError",
    "FitnessCoachService",
    "InvalidFrameError",
    "SessionAlreadyExistsError",
    "build_application",
    "build_exercise_registry",
]
