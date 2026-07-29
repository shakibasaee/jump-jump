"""Tests for stability and bilateral symmetry features."""

from dataclasses import dataclass

import pytest

from fitness_coach.biomechanics import asymmetry_ratio, stability, symmetry_score


@dataclass(frozen=True)
class Point:
    x: float
    y: float
    z: float = 0.0


def test_stability_is_rms_distance_from_centroid() -> None:
    assert stability([Point(1, 2, 3), Point(1, 2, 3)]) == 0
    assert stability([Point(-1, 0), Point(1, 0)]) == pytest.approx(1)
    assert stability([Point(0, -2), Point(0, 2)]) == pytest.approx(2)


def test_stability_rejects_empty_or_non_finite_points() -> None:
    with pytest.raises(ValueError, match="must not be empty"):
        stability([])
    with pytest.raises(ValueError, match="finite"):
        stability([Point(float("inf"), 0)])


@pytest.mark.parametrize(
    ("left", "right", "ratio", "score"),
    [
        (100.0, 100.0, 0.0, 100.0),
        (100.0, 80.0, 0.2, 80.0),
        (0.0, 0.0, 0.0, 100.0),
        (10.0, -10.0, 2.0, 0.0),
    ],
)
def test_symmetry_features_are_scale_relative(
    left: float, right: float, ratio: float, score: float
) -> None:
    assert asymmetry_ratio(left, right) == pytest.approx(ratio)
    assert symmetry_score(left, right) == pytest.approx(score)


def test_symmetry_rejects_non_finite_values() -> None:
    with pytest.raises(ValueError, match="finite"):
        asymmetry_ratio(float("nan"), 1)
