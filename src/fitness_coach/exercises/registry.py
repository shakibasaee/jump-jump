"""Exercise analyzer registry and factory boundary."""

from collections.abc import Iterator, Mapping
from dataclasses import dataclass
from types import MappingProxyType
from typing import Protocol

from fitness_coach.domain import ExerciseAnalyzer, ExerciseDefinition
from fitness_coach.exercises.config import ExerciseSpec


class DuplicateExerciseError(ValueError):
    """Raised when an exercise identifier is registered more than once."""


class UnknownExerciseError(LookupError):
    """Raised when an unregistered exercise is requested."""


class InvalidAnalyzerError(TypeError):
    """Raised when a factory does not return an exercise analyzer."""


class AnalyzerFactory(Protocol):
    """Construct a fresh stateful analyzer from an immutable exercise spec."""

    def __call__(self, spec: ExerciseSpec) -> ExerciseAnalyzer: ...


@dataclass(frozen=True, slots=True)
class _Registration:
    spec: ExerciseSpec
    factory: AnalyzerFactory


class ExerciseRegistry:
    """Register exercise plugins without modifying analysis-engine code."""

    def __init__(self) -> None:
        self._registrations: dict[str, _Registration] = {}

    def register(self, spec: ExerciseSpec, factory: AnalyzerFactory) -> None:
        """Register one definition and analyzer factory."""

        if not callable(factory):
            raise InvalidAnalyzerError(
                f"exercise factory is not callable: {spec.exercise_id}"
            )
        if spec.exercise_id in self._registrations:
            raise DuplicateExerciseError(
                f"exercise already registered: {spec.exercise_id}"
            )
        self._registrations[spec.exercise_id] = _Registration(spec, factory)

    def create(self, exercise_id: str) -> ExerciseAnalyzer:
        """Create a fresh analyzer for a registered exercise identifier."""

        try:
            registration = self._registrations[exercise_id]
        except KeyError as error:
            raise UnknownExerciseError(f"unknown exercise: {exercise_id}") from error
        analyzer = registration.factory(registration.spec)
        if not isinstance(analyzer, ExerciseAnalyzer):
            raise InvalidAnalyzerError(
                f"factory returned an invalid analyzer for: {exercise_id}"
            )
        if analyzer.definition.exercise_id != exercise_id:
            raise InvalidAnalyzerError(
                "analyzer definition does not match registered exercise"
            )
        return analyzer

    def definition(self, exercise_id: str) -> ExerciseDefinition:
        """Return domain metadata for one registered exercise."""

        try:
            return self._registrations[exercise_id].spec.to_domain()
        except KeyError as error:
            raise UnknownExerciseError(f"unknown exercise: {exercise_id}") from error

    def spec(self, exercise_id: str) -> ExerciseSpec:
        """Return the immutable configuration used by an exercise factory."""

        try:
            return self._registrations[exercise_id].spec
        except KeyError as error:
            raise UnknownExerciseError(f"unknown exercise: {exercise_id}") from error

    @property
    def definitions(self) -> Mapping[str, ExerciseDefinition]:
        """Return an immutable, identifier-sorted catalog of definitions."""

        catalog = {
            exercise_id: registration.spec.to_domain()
            for exercise_id, registration in sorted(self._registrations.items())
        }
        return MappingProxyType(catalog)

    def __contains__(self, exercise_id: object) -> bool:
        return exercise_id in self._registrations

    def __len__(self) -> int:
        return len(self._registrations)

    def __iter__(self) -> Iterator[str]:
        return iter(sorted(self._registrations))
