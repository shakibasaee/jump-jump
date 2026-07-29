"""Tests for displacement, velocity, ROM, and cadence."""

from dataclasses import dataclass

import pytest

from fitness_coach.biomechanics import (
    Vector3,
    cadence,
    displacement,
    range_of_motion,
    signed_vertical_displacement,
    velocity,
)


@dataclass(frozen=True)
class Point:
    x: float
    y: float
    z: float = 0.0


def test_displacement_and_velocity_preserve_direction() -> None:
    start = Point(1, 2, 3)
    end = Point(3, -2, 4)

    delta = displacement(start, end)
    speed = velocity(start, end, elapsed_ms=500)

    assert delta == Vector3(2, -4, 1)
    assert delta.magnitude == pytest.approx(21**0.5)
    assert speed == Vector3(4, -8, 2)


def test_vector_rejects_non_finite_components() -> None:
    with pytest.raises(ValueError, match="finite"):
        Vector3(float("inf"), 0, 0)


def test_velocity_requires_positive_elapsed_time() -> None:
    with pytest.raises(ValueError, match="elapsed_ms"):
        velocity(Point(0, 0), Point(1, 1), elapsed_ms=0)


def test_vertical_displacement_is_upward_positive_for_image_coordinates() -> None:
    assert signed_vertical_displacement(baseline_y=0.5, current_y=0.3) == pytest.approx(
        0.2
    )
    assert signed_vertical_displacement(
        baseline_y=0.5,
        current_y=0.7,
        image_y_increases_downward=False,
    ) == pytest.approx(0.2)
    with pytest.raises(ValueError, match="finite"):
        signed_vertical_displacement(baseline_y=float("nan"), current_y=0)


def test_range_of_motion_returns_peak_to_peak_value() -> None:
    assert range_of_motion([170, 90, 110, 160]) == 80
    assert range_of_motion((5,)) == 0
    with pytest.raises(ValueError, match="must not be empty"):
        range_of_motion([])
    with pytest.raises(ValueError, match="finite"):
        range_of_motion([1, float("nan")])


def test_cadence_returns_repetitions_per_minute() -> None:
    assert cadence(repetition_count=10, elapsed_ms=30_000) == pytest.approx(20)
    assert cadence(repetition_count=0, elapsed_ms=1_000) == 0
    with pytest.raises(ValueError, match="repetition_count"):
        cadence(repetition_count=-1, elapsed_ms=1_000)
    with pytest.raises(ValueError, match="elapsed_ms"):
        cadence(repetition_count=1, elapsed_ms=0)
