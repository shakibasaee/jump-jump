"""Tests for extension without core-engine modification."""

from typing import cast

import pytest

from fitness_coach.domain import AnalysisResult, ExerciseAnalyzer, ExerciseDefinition
from fitness_coach.exercises import (
    AnalyzerFactory,
    DuplicateExerciseError,
    ExerciseRegistry,
    ExerciseSpec,
    InvalidAnalyzerError,
    UnknownExerciseError,
)
from tests.exercises.helpers import StubAnalyzer


def spec(exercise_id: str = "test_move") -> ExerciseSpec:
    return ExerciseSpec.model_validate(
        {
            "exercise_id": exercise_id,
            "display_name": exercise_id.replace("_", " ").title(),
            "version": 1,
            "required_landmarks": ["left_hip"],
            "initial_phase": "ready",
            "phases": [{"phase_id": "ready"}],
        }
    )


def test_new_exercise_registers_and_creates_without_core_changes() -> None:
    registry = ExerciseRegistry()
    registry.register(spec("brand_new_move"), StubAnalyzer)

    analyzer = registry.create("brand_new_move")

    assert isinstance(analyzer, ExerciseAnalyzer)
    assert analyzer.definition.exercise_id == "brand_new_move"
    assert "brand_new_move" in registry
    assert len(registry) == 1


def test_factory_creates_independent_stateful_analyzers() -> None:
    registry = ExerciseRegistry()
    registry.register(spec(), StubAnalyzer)

    first = registry.create("test_move")
    second = registry.create("test_move")

    assert first is not second


def test_registry_rejects_duplicate_and_unknown_exercises() -> None:
    registry = ExerciseRegistry()
    registry.register(spec(), StubAnalyzer)
    with pytest.raises(DuplicateExerciseError, match="already registered"):
        registry.register(spec(), StubAnalyzer)
    with pytest.raises(UnknownExerciseError, match="unknown"):
        registry.create("missing")
    with pytest.raises(UnknownExerciseError, match="unknown"):
        registry.definition("missing")


def test_registry_catalog_is_sorted_and_read_only() -> None:
    registry = ExerciseRegistry()
    registry.register(spec("z_move"), StubAnalyzer)
    registry.register(spec("a_move"), StubAnalyzer)

    assert tuple(registry) == ("a_move", "z_move")
    assert tuple(registry.definitions) == ("a_move", "z_move")
    assert registry.definition("z_move").exercise_id == "z_move"
    with pytest.raises(TypeError):
        registry.definitions["x"] = registry.definition("z_move")  # type: ignore[index]


def test_registry_rejects_non_analyzer_factory_result() -> None:
    registry = ExerciseRegistry()
    registry.register(spec(), cast(AnalyzerFactory, lambda _: object()))

    with pytest.raises(InvalidAnalyzerError, match="invalid analyzer"):
        registry.create("test_move")


def test_registry_rejects_non_callable_factory() -> None:
    registry = ExerciseRegistry()

    with pytest.raises(InvalidAnalyzerError, match="not callable"):
        registry.register(spec(), cast(AnalyzerFactory, object()))


def test_registry_rejects_mismatched_analyzer_definition() -> None:
    class WrongAnalyzer:
        @property
        def definition(self) -> ExerciseDefinition:
            return spec("wrong").to_domain()

        def process(self, frame: object) -> AnalysisResult:
            return AnalysisResult(frame_timestamp_ms=0)

        def reset(self) -> None:
            return None

    registry = ExerciseRegistry()
    registry.register(spec(), cast(AnalyzerFactory, lambda _: WrongAnalyzer()))

    with pytest.raises(InvalidAnalyzerError, match="does not match"):
        registry.create("test_move")
