"""Vertical-jump plugin registration."""

from fitness_coach.exercises import ExerciseRegistry, ExerciseSpec
from fitness_coach.exercises.vertical_jump.analyzer import VerticalJumpAnalyzer


def register_vertical_jump(registry: ExerciseRegistry, spec: ExerciseSpec) -> None:
    """Register the vertical-jump analyzer factory with an exercise registry."""

    registry.register(spec, VerticalJumpAnalyzer)
