"""Stability and bilateral symmetry features."""

import math
from collections.abc import Iterable

from fitness_coach.biomechanics.geometry import Point3D


def stability(points: Iterable[Point3D]) -> float:
    """Return RMS 3D deviation from the trajectory centroid; lower is steadier."""

    samples = tuple(points)
    if not samples:
        raise ValueError("points must not be empty")
    coordinates = tuple((point.x, point.y, point.z) for point in samples)
    if not all(math.isfinite(value) for item in coordinates for value in item):
        raise ValueError("point coordinates must be finite")
    count = len(coordinates)
    centroid = tuple(
        sum(item[axis] for item in coordinates) / count for axis in range(3)
    )
    mean_squared_distance = (
        sum(
            sum((item[axis] - centroid[axis]) ** 2 for axis in range(3))
            for item in coordinates
        )
        / count
    )
    return math.sqrt(mean_squared_distance)


def asymmetry_ratio(left: float, right: float) -> float:
    """Return absolute bilateral difference relative to the larger magnitude."""

    if not math.isfinite(left) or not math.isfinite(right):
        raise ValueError("bilateral values must be finite")
    denominator = max(abs(left), abs(right))
    if denominator == 0:
        return 0.0
    return abs(left - right) / denominator


def symmetry_score(left: float, right: float) -> float:
    """Return a clamped 0-100 score where equal bilateral values score 100."""

    return max(0.0, 100.0 * (1.0 - asymmetry_ratio(left, right)))
