"""Push-up plugin registration."""

from fitness_coach.exercises import ExerciseRegistry, ExerciseSpec
from fitness_coach.exercises.push_up.analyzer import PushUpAnalyzer


def register_push_up(registry: ExerciseRegistry, spec: ExerciseSpec) -> None:
    registry.register(spec, PushUpAnalyzer)
