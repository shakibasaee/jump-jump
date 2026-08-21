"""Push-up exercise plugin."""

from fitness_coach.exercises.push_up.analyzer import PushUpAnalyzer, PushUpConfig
from fitness_coach.exercises.push_up.plugin import register_push_up

__all__ = ["PushUpAnalyzer", "PushUpConfig", "register_push_up"]
