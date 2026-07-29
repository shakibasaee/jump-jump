"""End-to-end tests for session lifecycle and automatic set grouping."""

from collections.abc import Iterable

import pytest

from fitness_coach.coaching import CoachedAnalyzer, FeedbackRuleEngine
from fitness_coach.domain import MetricValue
from fitness_coach.exercises import ExerciseSpec
from fitness_coach.exercises.squat import SquatAnalyzer
from fitness_coach.sessions import (
    InMemorySessionStore,
    SessionCoordinator,
    SessionError,
    SessionPolicy,
    SessionStatus,
)
from tests.exercises.squat.conftest import squat_pose, squat_spec

__all__ = ["squat_spec"]


def metric(metrics: Iterable[MetricValue], name: str) -> float:
    return next(item.value for item in metrics if item.name == name)


def complete_squat(
    coordinator: SessionCoordinator, *, start_ms: int, lean: float = 0
) -> None:
    coordinator.process(squat_pose(start_ms, knee_angle=150, torso_lean=lean))
    coordinator.process(squat_pose(start_ms + 100, knee_angle=95, torso_lean=lean))
    coordinator.process(squat_pose(start_ms + 200, knee_angle=110, torso_lean=lean))
    coordinator.process(squat_pose(start_ms + 300, knee_angle=120, torso_lean=lean))
    coordinator.process(squat_pose(start_ms + 600, knee_angle=165, torso_lean=lean))


def test_coordinator_groups_sets_aggregates_and_persists(
    squat_spec: ExerciseSpec,
) -> None:
    store = InMemorySessionStore()
    coached = CoachedAnalyzer(SquatAnalyzer(squat_spec), FeedbackRuleEngine(squat_spec))
    coordinator = SessionCoordinator(
        coached, policy=SessionPolicy(rest_after_ms=1000), store=store
    )
    started = coordinator.start(session_id="workout-1", started_at_ms=0)
    assert started.repetitions == 0
    coordinator.process(squat_pose(0, knee_angle=170))
    complete_squat(coordinator, start_ms=100, lean=40)
    complete_squat(coordinator, start_ms=2000)

    assert coordinator.snapshot.repetitions == 2
    assert coordinator.snapshot.sets == 2
    record = coordinator.finish(ended_at_ms=3000)

    assert coordinator.status is SessionStatus.COMPLETED
    assert record.summary.repetitions == 2
    assert record.summary.sets == 2
    assert [item.repetitions for item in record.set_summaries] == [1, 1]
    assert metric(record.summary.values, "average_rep_duration") == 600
    assert metric(record.summary.values, "session_cadence") == 40
    assert metric(record.summary.values, "feedback_count") >= 1
    assert store.get("workout-1") == record


def test_empty_session_can_finish_without_creating_a_set(
    squat_spec: ExerciseSpec,
) -> None:
    coordinator = SessionCoordinator(SquatAnalyzer(squat_spec))
    coordinator.start(session_id="empty", started_at_ms=100)

    record = coordinator.finish(ended_at_ms=200)

    assert record.summary.repetitions == 0
    assert record.summary.sets == 0
    assert not record.set_summaries


def test_lifecycle_guards_and_abort(squat_spec: ExerciseSpec) -> None:
    coordinator = SessionCoordinator(SquatAnalyzer(squat_spec))
    with pytest.raises(SessionError, match="not active"):
        _ = coordinator.snapshot
    with pytest.raises(ValueError, match="session_id"):
        coordinator.start(session_id=" ", started_at_ms=0)
    with pytest.raises(ValueError, match="started_at_ms"):
        coordinator.start(session_id="test", started_at_ms=-1)

    coordinator.start(session_id="test", started_at_ms=100)
    with pytest.raises(SessionError, match="cannot start"):
        coordinator.start(session_id="other", started_at_ms=100)
    with pytest.raises(SessionError, match="precede session"):
        coordinator.process(squat_pose(99, knee_angle=170))
    coordinator.process(squat_pose(100, knee_angle=170))
    with pytest.raises(SessionError, match="precede processed"):
        coordinator.finish(ended_at_ms=99)

    coordinator.abort()
    assert coordinator.status is SessionStatus.IDLE
    with pytest.raises(SessionError, match="not active"):
        coordinator.abort()


def test_policy_requires_positive_rest_threshold() -> None:
    with pytest.raises(ValueError, match="at least 1"):
        SessionPolicy(rest_after_ms=0)
