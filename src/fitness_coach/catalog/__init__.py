"""Versioned exercise presentation catalog, independent from analyzer settings."""

from fitness_coach.catalog.content import (
    CameraProtocol,
    DemonstrationAsset,
    ExerciseContent,
    ExerciseContentRegistry,
    Viewpoint,
    load_content_directory,
)

__all__ = [
    "CameraProtocol",
    "DemonstrationAsset",
    "ExerciseContent",
    "ExerciseContentRegistry",
    "Viewpoint",
    "load_content_directory",
]
