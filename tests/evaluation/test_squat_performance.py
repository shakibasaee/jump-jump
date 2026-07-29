"""Generous CI latency budget for the deterministic squat analysis path."""

import pytest

from fitness_coach.evaluation import benchmark_operation
from fitness_coach.exercises import ExerciseSpec
from fitness_coach.exercises.squat import SquatAnalyzer
from tests.exercises.squat.conftest import squat_pose, squat_spec

__all__ = ["squat_spec"]


@pytest.mark.performance
def test_squat_analysis_stays_within_ci_latency_budget(
    squat_spec: ExerciseSpec,
) -> None:
    analyzer = SquatAnalyzer(squat_spec)
    result = benchmark_operation(
        lambda index: analyzer.process(squat_pose(index, knee_angle=170)),
        iterations=500,
        warmup=20,
    )

    assert result.p95_ms < 50
    assert result.operations_per_second > 20
