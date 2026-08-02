"""Contracts and quality metadata for exploratory monocular 3D pose backends."""

from dataclasses import dataclass
from typing import Protocol, runtime_checkable

from fitness_coach.domain import LandmarkName, PoseFrame


@dataclass(frozen=True, slots=True, kw_only=True)
class Joint3D:
    name: LandmarkName
    x: float
    y: float
    z: float
    confidence: float

    def __post_init__(self) -> None:
        if not 0 <= self.confidence <= 1:
            raise ValueError("confidence must be between zero and one")


@dataclass(frozen=True, slots=True, kw_only=True)
class Monocular3DResult:
    timestamp_ms: int
    joints: tuple[Joint3D, ...]
    model_name: str
    model_version: str
    coordinate_system: str
    confidence: float
    scale_ambiguous: bool = True
    abstention_reason: str | None = None

    def __post_init__(self) -> None:
        if not 0 <= self.confidence <= 1:
            raise ValueError("confidence must be between zero and one")
        if not self.joints and self.abstention_reason is None:
            raise ValueError("empty 3D output requires an abstention reason")


@runtime_checkable
class Monocular3DEstimator(Protocol):
    def estimate(self, frame: PoseFrame) -> Monocular3DResult: ...
