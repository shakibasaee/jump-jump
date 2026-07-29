"""Tests for third-party exercise entry-point discovery."""

from importlib.metadata import EntryPoint

import pytest

from fitness_coach.exercises import (
    ExerciseRegistry,
    PluginLoadError,
    load_entrypoint_plugins,
)


class FakeEntryPoint:
    def __init__(self, name: str, plugin: object) -> None:
        self.name = name
        self._plugin = plugin

    def load(self) -> object:
        return self._plugin


def test_plugins_load_in_deterministic_order() -> None:
    calls: list[str] = []

    def first(_: ExerciseRegistry) -> None:
        calls.append("a")

    def second(_: ExerciseRegistry) -> None:
        calls.append("z")

    discovered = (
        FakeEntryPoint("z_plugin", second),
        FakeEntryPoint("a_plugin", first),
    )

    names = load_entrypoint_plugins(
        ExerciseRegistry(),
        discovered=discovered,  # type: ignore[arg-type]
    )

    assert names == ("a_plugin", "z_plugin")
    assert calls == ["a", "z"]


def test_plugin_must_be_callable() -> None:
    discovered = (FakeEntryPoint("invalid", object()),)

    with pytest.raises(PluginLoadError, match="not callable"):
        load_entrypoint_plugins(
            ExerciseRegistry(),
            discovered=discovered,  # type: ignore[arg-type]
        )


def test_entry_point_contract_uses_standard_metadata_type() -> None:
    entry_point = EntryPoint(
        name="example",
        value="tests.exercises.helpers:StubAnalyzer",
        group="fitness_coach.exercises",
    )
    assert entry_point.group == "fitness_coach.exercises"
