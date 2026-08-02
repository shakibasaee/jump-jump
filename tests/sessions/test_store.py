"""Tests for the in-memory session persistence adapter."""

import pytest

from fitness_coach.domain import SessionMetrics, SessionRecord
from fitness_coach.sessions import (
    DuplicateSessionError,
    InMemorySessionStore,
    SessionNotFoundError,
    SessionStore,
)


def record(session_id: str, exercise_id: str, started_at_ms: int) -> SessionRecord:
    return SessionRecord(
        summary=SessionMetrics(
            session_id=session_id,
            exercise_id=exercise_id,
            started_at_ms=started_at_ms,
            ended_at_ms=started_at_ms + 100,
        )
    )


def test_store_saves_gets_filters_and_orders_history() -> None:
    store = InMemorySessionStore()
    assert isinstance(store, SessionStore)
    later = record("later", "squat", 200)
    earlier = record("earlier", "jump", 100)
    store.save(later)
    store.save(earlier)

    assert store.get("later") is later
    assert store.list_sessions() == (earlier, later)
    assert store.list_sessions(exercise_id="squat") == (later,)


def test_store_rejects_duplicates_and_missing_identifiers() -> None:
    store = InMemorySessionStore()
    item = record("same", "squat", 0)
    store.save(item)

    with pytest.raises(DuplicateSessionError, match="already exists"):
        store.save(item)
    with pytest.raises(SessionNotFoundError, match="not found"):
        store.get("missing")

    store.delete("same")
    with pytest.raises(SessionNotFoundError):
        store.get("same")
    with pytest.raises(SessionNotFoundError):
        store.delete("same")
