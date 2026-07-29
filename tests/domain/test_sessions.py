"""Tests for immutable set and completed-session records."""

import pytest

from fitness_coach.domain import SessionMetrics, SessionRecord, SetSummary


def test_session_record_freezes_and_validates_set_details() -> None:
    sets = [
        SetSummary(
            session_id="session-1",
            exercise_id="squat",
            set_index=1,
            started_at_ms=100,
            ended_at_ms=500,
            repetitions=2,
        )
    ]
    record = SessionRecord(
        summary=SessionMetrics(
            session_id="session-1",
            exercise_id="squat",
            started_at_ms=0,
            ended_at_ms=600,
            repetitions=2,
            sets=1,
        ),
        set_summaries=sets,  # type: ignore[arg-type]
    )
    sets.clear()

    assert len(record.set_summaries) == 1
    assert record.set_summaries[0].duration_ms == 400


@pytest.mark.parametrize(
    ("set_changes", "message"),
    [
        ({"session_id": ""}, "session_id"),
        ({"exercise_id": ""}, "exercise_id"),
        ({"set_index": 0}, "set_index"),
        ({"started_at_ms": -1}, "started_at_ms"),
        ({"ended_at_ms": -1}, "ended_at_ms"),
        ({"started_at_ms": 5, "ended_at_ms": 4}, "must not precede"),
        ({"repetitions": 0}, "repetitions"),
    ],
)
def test_set_summary_rejects_invalid_values(
    set_changes: dict[str, object], message: str
) -> None:
    defaults: dict[str, object] = {
        "session_id": "session-1",
        "exercise_id": "squat",
        "set_index": 1,
        "started_at_ms": 0,
        "ended_at_ms": 1,
        "repetitions": 1,
    }
    with pytest.raises((TypeError, ValueError), match=message):
        SetSummary(**(defaults | set_changes))  # type: ignore[arg-type]


def test_session_record_requires_completed_consistent_summary() -> None:
    active = SessionMetrics(
        session_id="session-1", exercise_id="squat", started_at_ms=0
    )
    with pytest.raises(ValueError, match="completed"):
        SessionRecord(summary=active)

    completed = SessionMetrics(
        session_id="session-1",
        exercise_id="squat",
        started_at_ms=0,
        ended_at_ms=100,
        repetitions=1,
        sets=1,
    )
    with pytest.raises(ValueError, match="set count"):
        SessionRecord(summary=completed)
