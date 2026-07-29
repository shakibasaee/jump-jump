"""Integration test for vertical-jump plugin registration."""

from fitness_coach.exercises import ExerciseRegistry, ExerciseSpec
from fitness_coach.exercises.vertical_jump import (
    VerticalJumpAnalyzer,
    register_vertical_jump,
)


def test_vertical_jump_registers_through_public_plugin_seam(
    vertical_jump_spec: ExerciseSpec,
) -> None:
    registry = ExerciseRegistry()

    register_vertical_jump(registry, vertical_jump_spec)
    analyzer = registry.create("vertical_jump")

    assert isinstance(analyzer, VerticalJumpAnalyzer)
