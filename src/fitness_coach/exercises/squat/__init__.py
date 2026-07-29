"""Squat exercise analyzer plugin."""

from fitness_coach.exercises.squat.analyzer import SquatAnalyzer, SquatConfig
from fitness_coach.exercises.squat.plugin import register_squat

__all__ = ["SquatAnalyzer", "SquatConfig", "register_squat"]
