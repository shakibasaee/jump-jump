"""Distances and plane-aware joint-angle calculations."""

import math
from enum import StrEnum
from typing import Protocol

from fitness_coach.domain import BodySide, JointAngle


class Point3D(Protocol):
    """Structural coordinate contract accepted by biomechanics functions."""

    @property
    def x(self) -> float: ...

    @property
    def y(self) -> float: ...

    @property
    def z(self) -> float: ...


class AxisPlane(StrEnum):
    """Projection plane used for an angle calculation."""

    XY = "xy"
    XZ = "xz"
    YZ = "yz"
    XYZ = "xyz"


class DegenerateVectorError(ValueError):
    """Raised when coincident points cannot define an angle."""


def _coordinates(point: Point3D, plane: AxisPlane) -> tuple[float, ...]:
    coordinates = {
        AxisPlane.XY: (point.x, point.y),
        AxisPlane.XZ: (point.x, point.z),
        AxisPlane.YZ: (point.y, point.z),
        AxisPlane.XYZ: (point.x, point.y, point.z),
    }[plane]
    if not all(math.isfinite(value) for value in coordinates):
        raise ValueError("point coordinates must be finite")
    return coordinates


def distance(
    first: Point3D, second: Point3D, *, plane: AxisPlane = AxisPlane.XYZ
) -> float:
    """Return Euclidean distance after projection onto the selected plane."""

    first_coordinates = _coordinates(first, plane)
    second_coordinates = _coordinates(second, plane)
    return math.dist(first_coordinates, second_coordinates)


def angle_degrees(
    first: Point3D,
    vertex: Point3D,
    last: Point3D,
    *,
    plane: AxisPlane = AxisPlane.XY,
    minimum_vector_length: float = 1e-9,
) -> float:
    """Return the unsigned interior angle at ``vertex`` in [0, 180]."""

    if not math.isfinite(minimum_vector_length) or minimum_vector_length <= 0:
        raise ValueError("minimum_vector_length must be finite and greater than zero")
    first_coordinates = _coordinates(first, plane)
    vertex_coordinates = _coordinates(vertex, plane)
    last_coordinates = _coordinates(last, plane)
    first_vector = tuple(
        value - origin
        for value, origin in zip(first_coordinates, vertex_coordinates, strict=True)
    )
    last_vector = tuple(
        value - origin
        for value, origin in zip(last_coordinates, vertex_coordinates, strict=True)
    )
    first_length = math.sqrt(sum(value * value for value in first_vector))
    last_length = math.sqrt(sum(value * value for value in last_vector))
    if first_length < minimum_vector_length or last_length < minimum_vector_length:
        raise DegenerateVectorError("angle vectors are too short")
    dot_product = sum(
        first_value * last_value
        for first_value, last_value in zip(first_vector, last_vector, strict=True)
    )
    cosine = dot_product / (first_length * last_length)
    return math.degrees(math.acos(max(-1.0, min(1.0, cosine))))


def joint_angle(
    first: Point3D,
    vertex: Point3D,
    last: Point3D,
    *,
    joint: str,
    side: BodySide,
    timestamp_ms: int,
    confidence: float = 1.0,
    plane: AxisPlane = AxisPlane.XY,
) -> JointAngle:
    """Calculate and package a validated domain joint-angle observation."""

    return JointAngle(
        joint=joint,
        degrees=angle_degrees(first, vertex, last, plane=plane),
        side=side,
        timestamp_ms=timestamp_ms,
        confidence=confidence,
    )
