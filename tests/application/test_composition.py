"""Tests for the application composition root."""

from pathlib import Path

import pytest

from fitness_coach.application import CompositionError, build_application
from fitness_coach.config import DEFAULT_EXERCISE_CONFIG_DIRECTORY, Settings


def config_directory() -> Path:
    return DEFAULT_EXERCISE_CONFIG_DIRECTORY


def test_composition_builds_complete_builtin_catalog() -> None:
    container = build_application(
        Settings(_env_file=None),
        config_directory=config_directory(),
        load_plugins=False,
    )

    assert tuple(container.registry) == ("push_up", "squat", "vertical_jump")
    assert [item.exercise_id for item in container.service.catalog()] == [
        "push_up",
        "squat",
        "vertical_jump",
    ]
    assert container.loaded_entrypoints == ()


def test_composition_rejects_configuration_without_analyzer(
    tmp_path: Path,
) -> None:
    (tmp_path / "unknown.toml").write_text(
        """
exercise_id = "unknown"
display_name = "Unknown"
version = 1
required_landmarks = ["left_hip"]
initial_phase = "ready"
[[phases]]
phase_id = "ready"
""".strip(),
        encoding="utf-8",
    )

    with pytest.raises(CompositionError, match="no analyzer registrar"):
        build_application(
            Settings(_env_file=None),
            config_directory=tmp_path,
            load_plugins=False,
        )
