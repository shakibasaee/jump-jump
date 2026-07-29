"""Integration tests for adding coaching to an exercise analyzer."""

import pytest

from fitness_coach.coaching import CoachedAnalyzer, FeedbackRuleEngine
from fitness_coach.domain import ExerciseAnalyzer, FeedbackEvent, RepEvent
from fitness_coach.exercises import ExerciseSpec
from fitness_coach.exercises.squat import SquatAnalyzer
from tests.exercises.squat.conftest import squat_pose, squat_spec

__all__ = ["squat_spec"]


def test_wrapper_adds_feedback_without_changing_analyzer(
    squat_spec: ExerciseSpec,
) -> None:
    analyzer = CoachedAnalyzer(
        SquatAnalyzer(squat_spec), FeedbackRuleEngine(squat_spec)
    )
    assert isinstance(analyzer, ExerciseAnalyzer)

    analyzer.process(squat_pose(0, knee_angle=170))
    analyzer.process(squat_pose(100, knee_angle=150, torso_lean=40))
    coached = analyzer.process(squat_pose(400, knee_angle=140, torso_lean=40))

    feedback = [event for event in coached.events if isinstance(event, FeedbackEvent)]
    assert len(feedback) == 1
    assert feedback[0].rule_id == "chest_up"


def test_wrapper_preserves_rep_events_and_resets_both_layers(
    squat_spec: ExerciseSpec,
) -> None:
    analyzer = CoachedAnalyzer(
        SquatAnalyzer(squat_spec), FeedbackRuleEngine(squat_spec)
    )
    analyzer.process(squat_pose(0, knee_angle=170))
    analyzer.process(squat_pose(100, knee_angle=150))
    analyzer.process(squat_pose(200, knee_angle=95))
    analyzer.process(squat_pose(300, knee_angle=110))
    completed = analyzer.process(squat_pose(700, knee_angle=165))

    assert any(isinstance(event, RepEvent) for event in completed.events)
    analyzer.reset()
    restarted = analyzer.process(squat_pose(0, knee_angle=170, track_id="new"))
    assert not restarted.events


def test_wrapper_rejects_mismatched_engine(squat_spec: ExerciseSpec) -> None:
    other_spec = squat_spec.model_copy(update={"exercise_id": "other"})

    with pytest.raises(ValueError, match="must match"):
        CoachedAnalyzer(SquatAnalyzer(squat_spec), FeedbackRuleEngine(other_spec))
