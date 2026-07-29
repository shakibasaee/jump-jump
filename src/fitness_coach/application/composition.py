"""Single composition root for concrete production dependencies."""

from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from importlib.metadata import EntryPoint
from pathlib import Path

from fitness_coach.application.service import FitnessCoachService
from fitness_coach.config import Settings
from fitness_coach.exercises import (
    ExerciseRegistry,
    ExerciseSpec,
    load_entrypoint_plugins,
    load_exercise_directory,
)
from fitness_coach.exercises.squat.plugin import register_squat
from fitness_coach.exercises.vertical_jump.plugin import register_vertical_jump
from fitness_coach.sessions import InMemorySessionStore, SessionPolicy, SessionStore

ExerciseRegistrar = Callable[[ExerciseRegistry, ExerciseSpec], None]
BUILTIN_REGISTRARS: Mapping[str, ExerciseRegistrar] = {
    "squat": register_squat,
    "vertical_jump": register_vertical_jump,
}


class CompositionError(RuntimeError):
    """Raised when installed code and exercise configuration disagree."""


@dataclass(frozen=True, slots=True)
class ApplicationContainer:
    """Concrete dependencies built once at the application boundary."""

    settings: Settings
    registry: ExerciseRegistry
    store: SessionStore
    service: FitnessCoachService
    loaded_entrypoints: tuple[str, ...] = ()


def build_exercise_registry(
    config_directory: Path,
    *,
    registrars: Mapping[str, ExerciseRegistrar] = BUILTIN_REGISTRARS,
    load_plugins: bool = True,
    discovered_plugins: Iterable[EntryPoint] | None = None,
) -> tuple[ExerciseRegistry, tuple[str, ...]]:
    """Load definitions and register built-in plus installed exercise plugins."""

    registry = ExerciseRegistry()
    for spec in load_exercise_directory(config_directory):
        try:
            registrar = registrars[spec.exercise_id]
        except KeyError as error:
            raise CompositionError(
                f"no analyzer registrar for configured exercise: {spec.exercise_id}"
            ) from error
        registrar(registry, spec)
    loaded = (
        load_entrypoint_plugins(registry, discovered=discovered_plugins)
        if load_plugins
        else ()
    )
    return registry, loaded


def build_application(
    settings: Settings | None = None,
    *,
    config_directory: Path | None = None,
    store: SessionStore | None = None,
    load_plugins: bool = True,
    discovered_plugins: Iterable[EntryPoint] | None = None,
) -> ApplicationContainer:
    """Build the complete framework-neutral application dependency graph."""

    resolved_settings = settings or Settings()
    registry, loaded = build_exercise_registry(
        config_directory or resolved_settings.exercise_config_directory,
        load_plugins=load_plugins,
        discovered_plugins=discovered_plugins,
    )
    resolved_store = store or InMemorySessionStore()
    service = FitnessCoachService(
        registry,
        resolved_store,
        session_policy=SessionPolicy(
            rest_after_ms=resolved_settings.session_rest_after_ms
        ),
    )
    return ApplicationContainer(
        settings=resolved_settings,
        registry=registry,
        store=resolved_store,
        service=service,
        loaded_entrypoints=loaded,
    )
