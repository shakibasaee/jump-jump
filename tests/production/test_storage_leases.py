"""Durable summary, pose time-series, and ownership lease tests."""

from pathlib import Path

import pytest

from fitness_coach.domain import Landmark, LandmarkName, PoseFrame, SessionMetrics
from fitness_coach.domain.sessions import SessionRecord
from fitness_coach.production.leases import (
    SessionOwnershipError,
    SQLiteSessionLeaseStore,
)
from fitness_coach.production.pose_store import SQLitePoseSampleStore
from fitness_coach.sessions import (
    DuplicateSessionError,
    SessionNotFoundError,
    SQLiteSessionStore,
)


def test_sqlite_summary_store_round_trips_and_filters(tmp_path: Path) -> None:
    store = SQLiteSessionStore(tmp_path / "summary.sqlite3")
    record = SessionRecord(
        summary=SessionMetrics(
            session_id="s1",
            exercise_id="squat",
            started_at_ms=10,
            ended_at_ms=20,
        )
    )
    store.save(record)

    assert store.get("s1") == record
    assert store.list_sessions(exercise_id="squat") == (record,)
    assert store.list_sessions(exercise_id="vertical_jump") == ()
    with pytest.raises(DuplicateSessionError):
        store.save(record)
    with pytest.raises(SessionNotFoundError):
        store.get("missing")
    store.delete("s1")
    with pytest.raises(SessionNotFoundError):
        store.get("s1")


def test_pose_samples_are_separate_and_deletable(tmp_path: Path) -> None:
    store = SQLitePoseSampleStore(tmp_path / "pose.sqlite3")
    frame = PoseFrame(
        timestamp_ms=10,
        landmarks={
            LandmarkName.NOSE: Landmark(name=LandmarkName.NOSE, x=0.5, y=0.2)
        },
    )
    store.append("s1", frame)
    assert store.count("s1") == 1
    with pytest.raises(ValueError, match="duplicate"):
        store.append("s1", frame)
    assert store.delete_session("s1") == 1
    assert store.count("s1") == 0


def test_sqlite_leases_exclude_other_nodes_and_can_be_released(
    tmp_path: Path,
) -> None:
    store = SQLiteSessionLeaseStore(tmp_path / "control.sqlite3")
    store.claim("s1", "node-a", ttl_seconds=30)
    store.renew("s1", "node-a", ttl_seconds=30)
    with pytest.raises(SessionOwnershipError):
        store.claim("s1", "node-b", ttl_seconds=30)
    with pytest.raises(SessionOwnershipError):
        store.renew("s1", "node-b", ttl_seconds=30)
    store.release("s1", "node-a")
    store.claim("s1", "node-b", ttl_seconds=30)

    with pytest.raises(ValueError):
        store.claim("s2", "", ttl_seconds=30)
