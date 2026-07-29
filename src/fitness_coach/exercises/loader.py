"""Exercise-definition loading from safe, non-executable TOML files."""

import tomllib
from pathlib import Path

from pydantic import ValidationError

from fitness_coach.exercises.config import ExerciseSpec


class ExerciseConfigError(ValueError):
    """Raised when an exercise configuration cannot be decoded or validated."""


def load_exercise_spec(path: Path) -> ExerciseSpec:
    """Load and validate one TOML exercise definition."""

    path = Path(path)
    if path.suffix.lower() != ".toml":
        raise ExerciseConfigError(f"unsupported exercise config format: {path.suffix}")
    try:
        with path.open("rb") as stream:
            data = tomllib.load(stream)
    except (OSError, tomllib.TOMLDecodeError) as error:
        raise ExerciseConfigError(f"failed to read exercise config: {path}") from error
    try:
        return ExerciseSpec.model_validate(data)
    except ValidationError as error:
        raise ExerciseConfigError(f"invalid exercise config: {path}") from error


def load_exercise_directory(directory: Path) -> tuple[ExerciseSpec, ...]:
    """Load all top-level TOML definitions in deterministic filename order."""

    directory = Path(directory)
    if not directory.is_dir():
        raise ExerciseConfigError(f"exercise config directory not found: {directory}")
    specs = tuple(load_exercise_spec(path) for path in sorted(directory.glob("*.toml")))
    exercise_ids = tuple(spec.exercise_id for spec in specs)
    if len(exercise_ids) != len(set(exercise_ids)):
        raise ExerciseConfigError(
            "exercise identifiers must be unique within a directory"
        )
    return specs
