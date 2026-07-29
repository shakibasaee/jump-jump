"""Squat plugin registration."""

from fitness_coach.exercises import ExerciseRegistry, ExerciseSpec
from fitness_coach.exercises.squat.analyzer import SquatAnalyzer


def register_squat(registry: ExerciseRegistry, spec: ExerciseSpec) -> None:
    """Register the squat analyzer factory with an exercise registry."""

    registry.register(spec, SquatAnalyzer)
