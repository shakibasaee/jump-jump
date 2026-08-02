"""Timestamp-aware heterogeneous sensor fusion primitives."""

from fitness_coach.fusion.temporal import (
    FusionWindow,
    SensorKind,
    SensorSample,
    TemporalFusionBuffer,
)

__all__ = ["FusionWindow", "SensorKind", "SensorSample", "TemporalFusionBuffer"]
