"""Configuration-driven real-time coaching feedback."""

from fitness_coach.coaching.engine import FeedbackRuleEngine
from fitness_coach.coaching.wrapper import CoachedAnalyzer

__all__ = ["CoachedAnalyzer", "FeedbackRuleEngine"]
