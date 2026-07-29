"""Tests for biomechanical distance and angle calculations."""

from dataclasses import dataclass

import pytest

from fitness_coach.biomechanics import (
    AxisPlane,
    DegenerateVectorError,
    angle_degrees,
    distance,
    joint_angle,
)
from fitness_coach.domain import BodySide


@dataclass(frozen=True)
class Point:
    x: float
    y: float
    z: float = 0.0


def test_distance_supports_2d_and_3d_planes() -> None:
    first = Point(0, 0, 0)
    second = Point(3, 4, 12)

    assert distance(first, second, plane=AxisPlane.XY) == pytest.approx(5)
    assert distance(first, second, plane=AxisPlane.XYZ) == pytest.approx(13)
    assert distance(first, second, plane=AxisPlane.XZ) == pytest.approx((153) ** 0.5)
    assert distance(first, second, plane=AxisPlane.YZ) == pytest.approx((160) ** 0.5)


@pytest.mark.parametrize(
    ("first", "vertex", "last", "expected"),
    [
        (Point(1, 0), Point(0, 0), Point(0, 1), 90.0),
        (Point(-1, 0), Point(0, 0), Point(1, 0), 180.0),
        (Point(1, 0), Point(0, 0), Point(1, 0), 0.0),
        (Point(1, 0), Point(0, 0), Point(1, 1), 45.0),
    ],
)
def test_angle_degrees_returns_interior_angle(
    first: Point, vertex: Point, last: Point, expected: float
) -> None:
    assert angle_degrees(first, vertex, last) == pytest.approx(expected)


def test_angle_projection_changes_result() -> None:
    first = Point(1, 0, 0)
    vertex = Point(0, 0, 0)
    last = Point(0, 0, 1)

    assert angle_degrees(first, vertex, last, plane=AxisPlane.XYZ) == 90
    with pytest.raises(DegenerateVectorError):
        angle_degrees(first, vertex, last, plane=AxisPlane.XY)


def test_angle_rejects_degenerate_or_invalid_coordinates() -> None:
    origin = Point(0, 0)
    with pytest.raises(DegenerateVectorError, match="too short"):
        angle_degrees(origin, origin, Point(1, 0))
    with pytest.raises(ValueError, match="minimum_vector_length"):
        angle_degrees(Point(1, 0), origin, Point(0, 1), minimum_vector_length=0)
    with pytest.raises(ValueError, match="finite"):
        angle_degrees(Point(float("nan"), 0), origin, Point(0, 1))


def test_joint_angle_packages_domain_metadata() -> None:
    result = joint_angle(
        Point(0, 0),
        Point(0, 1),
        Point(1, 1),
        joint="knee",
        side=BodySide.LEFT,
        timestamp_ms=250,
        confidence=0.8,
    )

    assert result.degrees == pytest.approx(90)
    assert result.joint == "knee"
    assert result.side is BodySide.LEFT
    assert result.timestamp_ms == 250
    assert result.confidence == 0.8
