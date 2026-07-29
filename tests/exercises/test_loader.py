"""Tests for deterministic TOML exercise loading."""

from pathlib import Path

import pytest

from fitness_coach.config import DEFAULT_EXERCISE_CONFIG_DIRECTORY
from fitness_coach.exercises import (
    ExerciseConfigError,
    load_exercise_directory,
    load_exercise_spec,
)

VALID_TOML = """
exercise_id = "test_move"
display_name = "Test Move"
version = 1
required_landmarks = ["left_hip"]
initial_phase = "ready"

[[phases]]
phase_id = "ready"
"""


def write(path: Path, content: str) -> Path:
    path.write_text(content, encoding="utf-8")
    return path


def test_load_exercise_spec_reads_toml(tmp_path: Path) -> None:
    spec = load_exercise_spec(write(tmp_path / "move.toml", VALID_TOML))

    assert spec.exercise_id == "test_move"


def test_load_exercise_spec_wraps_format_decode_and_validation_errors(
    tmp_path: Path,
) -> None:
    with pytest.raises(ExerciseConfigError, match="unsupported"):
        load_exercise_spec(tmp_path / "move.json")
    with pytest.raises(ExerciseConfigError, match="failed to read"):
        load_exercise_spec(tmp_path / "missing.toml")
    with pytest.raises(ExerciseConfigError, match="failed to read"):
        load_exercise_spec(write(tmp_path / "broken.toml", "[not valid"))
    with pytest.raises(ExerciseConfigError, match="invalid exercise"):
        load_exercise_spec(write(tmp_path / "invalid.toml", "exercise_id = 'x'"))


def test_load_directory_is_sorted_and_rejects_duplicates(tmp_path: Path) -> None:
    second = VALID_TOML.replace("test_move", "z_move").replace("Test Move", "Z Move")
    first = VALID_TOML.replace("test_move", "a_move").replace("Test Move", "A Move")
    write(tmp_path / "z.toml", second)
    write(tmp_path / "a.toml", first)

    assert [item.exercise_id for item in load_exercise_directory(tmp_path)] == [
        "a_move",
        "z_move",
    ]
    write(tmp_path / "duplicate.toml", first)
    with pytest.raises(ExerciseConfigError, match="unique"):
        load_exercise_directory(tmp_path)


def test_load_directory_requires_existing_directory(tmp_path: Path) -> None:
    with pytest.raises(ExerciseConfigError, match="not found"):
        load_exercise_directory(tmp_path / "missing")


def test_repository_vertical_jump_definition_is_valid() -> None:
    spec = load_exercise_spec(
        DEFAULT_EXERCISE_CONFIG_DIRECTORY / "vertical_jump.toml"
    )

    assert spec.exercise_id == "vertical_jump"
    assert len(spec.required_landmarks) == 8
    assert tuple(phase.phase_id for phase in spec.phases) == (
        "calibrating",
        "ready",
        "jumping",
        "landed",
    )
