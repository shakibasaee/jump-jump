"""Third-party exercise discovery through Python package entry points."""

from collections.abc import Iterable
from importlib.metadata import EntryPoint, entry_points
from typing import Protocol

from fitness_coach.exercises.registry import ExerciseRegistry

EXERCISE_ENTRY_POINT_GROUP = "fitness_coach.exercises"


class PluginLoadError(RuntimeError):
    """Raised when an exercise entry point does not expose a valid plugin."""


class ExercisePlugin(Protocol):
    """Callable loaded from an entry point to populate an exercise registry."""

    def __call__(self, registry: ExerciseRegistry) -> None: ...


def load_entrypoint_plugins(
    registry: ExerciseRegistry,
    *,
    discovered: Iterable[EntryPoint] | None = None,
) -> tuple[str, ...]:
    """Load exercise plugins in deterministic entry-point name order."""

    selected = (
        tuple(entry_points(group=EXERCISE_ENTRY_POINT_GROUP))
        if discovered is None
        else tuple(discovered)
    )
    loaded_names: list[str] = []
    for entry_point in sorted(selected, key=lambda item: item.name):
        plugin = entry_point.load()
        if not callable(plugin):
            raise PluginLoadError(
                f"exercise plugin is not callable: {entry_point.name}"
            )
        plugin(registry)
        loaded_names.append(entry_point.name)
    return tuple(loaded_names)
