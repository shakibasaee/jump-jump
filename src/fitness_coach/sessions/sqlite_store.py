"""Durable SQLite adapter for low-frequency completed session summaries."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any

from fitness_coach.domain import (
    BodySide,
    MetricUnit,
    MetricValue,
    SessionMetrics,
    SessionRecord,
    SetSummary,
)
from fitness_coach.sessions.store import DuplicateSessionError, SessionNotFoundError


class SQLiteSessionStore:
    """Persist compact summaries with WAL and atomic uniqueness enforcement."""

    def __init__(self, path: Path) -> None:
        self._path = path
        path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as connection:
            connection.execute(
                """CREATE TABLE IF NOT EXISTS completed_sessions (
                session_id TEXT PRIMARY KEY,
                exercise_id TEXT NOT NULL,
                started_at_ms INTEGER NOT NULL,
                payload_json TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                )"""
            )
            connection.execute(
                "CREATE INDEX IF NOT EXISTS sessions_exercise_time "
                "ON completed_sessions(exercise_id, started_at_ms)"
            )

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self._path, timeout=10)
        connection.execute("PRAGMA journal_mode=WAL")
        connection.execute("PRAGMA foreign_keys=ON")
        return connection

    def save(self, record: SessionRecord) -> None:
        payload = json.dumps(_record_to_dict(record), separators=(",", ":"))
        try:
            with self._connect() as connection:
                connection.execute(
                    "INSERT INTO completed_sessions "
                    "(session_id, exercise_id, started_at_ms, payload_json) "
                    "VALUES (?, ?, ?, ?)",
                    (
                        record.summary.session_id,
                        record.summary.exercise_id,
                        record.summary.started_at_ms,
                        payload,
                    ),
                )
        except sqlite3.IntegrityError as error:
            raise DuplicateSessionError(
                f"session already exists: {record.summary.session_id}"
            ) from error

    def get(self, session_id: str) -> SessionRecord:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT payload_json FROM completed_sessions WHERE session_id = ?",
                (session_id,),
            ).fetchone()
        if row is None:
            raise SessionNotFoundError(f"session not found: {session_id}")
        return _record_from_dict(json.loads(str(row[0])))

    def list_sessions(
        self, *, exercise_id: str | None = None
    ) -> tuple[SessionRecord, ...]:
        query = "SELECT payload_json FROM completed_sessions"
        parameters: tuple[str, ...] = ()
        if exercise_id is not None:
            query += " WHERE exercise_id = ?"
            parameters = (exercise_id,)
        query += " ORDER BY started_at_ms, session_id"
        with self._connect() as connection:
            rows = connection.execute(query, parameters).fetchall()
        return tuple(_record_from_dict(json.loads(str(row[0]))) for row in rows)

    def delete(self, session_id: str) -> None:
        with self._connect() as connection:
            cursor = connection.execute(
                "DELETE FROM completed_sessions WHERE session_id = ?", (session_id,)
            )
        if cursor.rowcount != 1:
            raise SessionNotFoundError(f"session not found: {session_id}")


def _metric_to_dict(metric: MetricValue) -> dict[str, Any]:
    return {
        "name": metric.name,
        "value": metric.value,
        "unit": metric.unit.value,
        "timestamp_ms": metric.timestamp_ms,
        "side": None if metric.side is None else metric.side.value,
        "confidence": metric.confidence,
        "tags": dict(metric.tags),
    }


def _metric_from_dict(value: dict[str, Any]) -> MetricValue:
    side = value["side"]
    return MetricValue(
        name=value["name"],
        value=float(value["value"]),
        unit=MetricUnit(value["unit"]),
        timestamp_ms=value["timestamp_ms"],
        side=None if side is None else BodySide(side),
        confidence=float(value["confidence"]),
        tags=value["tags"],
    )


def _record_to_dict(record: SessionRecord) -> dict[str, Any]:
    summary = record.summary
    return {
        "schema_version": 1,
        "summary": {
            "session_id": summary.session_id,
            "exercise_id": summary.exercise_id,
            "started_at_ms": summary.started_at_ms,
            "ended_at_ms": summary.ended_at_ms,
            "repetitions": summary.repetitions,
            "sets": summary.sets,
            "values": [_metric_to_dict(item) for item in summary.values],
        },
        "sets": [
            {
                "session_id": item.session_id,
                "exercise_id": item.exercise_id,
                "set_index": item.set_index,
                "started_at_ms": item.started_at_ms,
                "ended_at_ms": item.ended_at_ms,
                "repetitions": item.repetitions,
                "values": [_metric_to_dict(metric) for metric in item.values],
            }
            for item in record.set_summaries
        ],
    }


def _record_from_dict(value: dict[str, Any]) -> SessionRecord:
    if value.get("schema_version") != 1:
        raise ValueError("unsupported persisted session schema")
    summary = value["summary"]
    metrics = SessionMetrics(
        session_id=summary["session_id"],
        exercise_id=summary["exercise_id"],
        started_at_ms=summary["started_at_ms"],
        ended_at_ms=summary["ended_at_ms"],
        repetitions=summary["repetitions"],
        sets=summary["sets"],
        values=tuple(_metric_from_dict(item) for item in summary["values"]),
    )
    sets = tuple(
        SetSummary(
            session_id=item["session_id"],
            exercise_id=item["exercise_id"],
            set_index=item["set_index"],
            started_at_ms=item["started_at_ms"],
            ended_at_ms=item["ended_at_ms"],
            repetitions=item["repetitions"],
            values=tuple(_metric_from_dict(metric) for metric in item["values"]),
        )
        for item in value["sets"]
    )
    return SessionRecord(summary=metrics, set_summaries=sets)
