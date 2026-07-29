"""End-to-end tests for framework-neutral application use cases."""

from pathlib import Path

import pytest

from fitness_coach.application import (
    ActiveSessionNotFoundError,
    FitnessCoachService,
    SessionAlreadyExistsError,
    build_application,
)
from fitness_coach.config import Settings
from tests.exercises.squat.conftest import squat_pose


def service() -> FitnessCoachService:
    root = Path(__file__).parents[2]
    return build_application(
        Settings(session_rest_after_ms=1000, _env_file=None),
        config_directory=root / "configs" / "exercises",
        load_plugins=False,
    ).service


def test_service_runs_session_and_exposes_history() -> None:
    application = service()
    snapshot = application.start_session(
        exercise_id="squat", session_id="session-1", started_at_ms=0
    )
    assert snapshot.exercise_id == "squat"

    application.analyze("session-1", squat_pose(0, knee_angle=170))
    application.analyze("session-1", squat_pose(100, knee_angle=150))
    application.analyze("session-1", squat_pose(200, knee_angle=95))
    application.analyze("session-1", squat_pose(300, knee_angle=110))
    completed = application.analyze("session-1", squat_pose(700, knee_angle=165))

    assert completed.events
    assert application.session_snapshot("session-1").repetitions == 1
    record = application.finish_session("session-1", ended_at_ms=800)
    assert record.summary.repetitions == 1
    assert application.get_session("session-1") == record
    assert application.history(exercise_id="squat") == (record,)
    assert application.history(exercise_id="vertical_jump") == ()
    with pytest.raises(ActiveSessionNotFoundError):
        application.session_snapshot("session-1")


def test_service_prevents_duplicate_active_and_historical_ids() -> None:
    application = service()
    application.start_session(
        exercise_id="squat", session_id="duplicate", started_at_ms=0
    )
    with pytest.raises(SessionAlreadyExistsError, match="already exists"):
        application.start_session(
            exercise_id="squat", session_id="duplicate", started_at_ms=0
        )
    application.finish_session("duplicate", ended_at_ms=0)
    with pytest.raises(SessionAlreadyExistsError, match="already exists"):
        application.start_session(
            exercise_id="squat", session_id="duplicate", started_at_ms=1
        )


def test_service_aborts_without_history() -> None:
    application = service()
    application.start_session(
        exercise_id="squat", session_id="aborted", started_at_ms=0
    )

    application.abort_session("aborted")

    assert application.history() == ()
    with pytest.raises(ActiveSessionNotFoundError):
        application.analyze("aborted", squat_pose(0, knee_angle=170))
