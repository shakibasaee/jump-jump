"""Integration test for squat plugin registration."""

from fitness_coach.exercises import ExerciseRegistry, ExerciseSpec
from fitness_coach.exercises.squat import SquatAnalyzer, register_squat


def test_squat_registers_through_public_plugin_seam(squat_spec: ExerciseSpec) -> None:
    registry = ExerciseRegistry()

    register_squat(registry, squat_spec)
    analyzer = registry.create("squat")

    assert isinstance(analyzer, SquatAnalyzer)
