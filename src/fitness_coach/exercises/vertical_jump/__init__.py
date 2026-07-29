"""Vertical-jump exercise analyzer plugin."""

from fitness_coach.exercises.vertical_jump.analyzer import (
    VerticalJumpAnalyzer,
    VerticalJumpConfig,
)
from fitness_coach.exercises.vertical_jump.plugin import register_vertical_jump

__all__ = ["VerticalJumpAnalyzer", "VerticalJumpConfig", "register_vertical_jump"]
