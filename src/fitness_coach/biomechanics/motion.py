"""Range-of-motion and time-aware movement calculations."""

import math
from dataclasses import dataclass

from fitness_coach.biomechanics._validation import finite_values
from fitness_coach.biomechanics.geometry import Point3D


@dataclass(frozen=True, slots=True)
class Vector3:
    """Three-axis displacement or velocity vector."""

    x: float
    y: float
    z: float

    def __post_init__(self) -> None:
        if not all(math.isfinite(value) for value in (self.x, self.y, self.z)):
            raise ValueError("vector components must be finite")

    @property
    def magnitude(self) -> float:
        """Return Euclidean vector magnitude."""

        return math.sqrt(self.x**2 + self.y**2 + self.z**2)


def displacement(start: Point3D, end: Point3D) -> Vector3:
    """Return signed coordinate displacement from start to end."""

    return Vector3(x=end.x - start.x, y=end.y - start.y, z=end.z - start.z)


def velocity(start: Point3D, end: Point3D, *, elapsed_ms: int) -> Vector3:
    """Return average coordinate velocity per second."""

    if elapsed_ms <= 0:
        raise ValueError("elapsed_ms must be greater than zero")
    seconds = elapsed_ms / 1000.0
    delta = displacement(start, end)
    return Vector3(x=delta.x / seconds, y=delta.y / seconds, z=delta.z / seconds)


def signed_vertical_displacement(
    *, baseline_y: float, current_y: float, image_y_increases_downward: bool = True
) -> float:
    """Return upward-positive vertical displacement for image or world axes."""

    if not math.isfinite(baseline_y) or not math.isfinite(current_y):
        raise ValueError("vertical coordinates must be finite")
    raw = current_y - baseline_y
    return -raw if image_y_increases_downward else raw


def range_of_motion(values: tuple[float, ...] | list[float]) -> float:
    """Return peak-to-peak range for a non-empty scalar sequence."""

    valid = finite_values(values, name="values")
    return max(valid) - min(valid)


def cadence(*, repetition_count: int, elapsed_ms: int) -> float:
    """Return repetitions per minute over a positive observation interval."""

    if repetition_count < 0:
        raise ValueError("repetition_count must be non-negative")
    if elapsed_ms <= 0:
        raise ValueError("elapsed_ms must be greater than zero")
    return repetition_count * 60_000.0 / elapsed_ms
