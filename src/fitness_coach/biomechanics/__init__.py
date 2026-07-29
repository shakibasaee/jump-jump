"""Pure biomechanical feature calculations."""

from fitness_coach.biomechanics.geometry import (
    AxisPlane,
    DegenerateVectorError,
    Point3D,
    angle_degrees,
    distance,
    joint_angle,
)
from fitness_coach.biomechanics.motion import (
    Vector3,
    cadence,
    displacement,
    range_of_motion,
    signed_vertical_displacement,
    velocity,
)
from fitness_coach.biomechanics.quality import (
    asymmetry_ratio,
    stability,
    symmetry_score,
)

__all__ = [
    "AxisPlane",
    "DegenerateVectorError",
    "Point3D",
    "Vector3",
    "angle_degrees",
    "asymmetry_ratio",
    "cadence",
    "displacement",
    "distance",
    "joint_angle",
    "range_of_motion",
    "signed_vertical_displacement",
    "stability",
    "symmetry_score",
    "velocity",
]
