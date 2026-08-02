"""Separate high-frequency pose storage with bounded reads and retention deletion."""

from __future__ import annotations

import json
import sqlite3
import zlib
from pathlib import Path
from typing import Protocol, runtime_checkable

from fitness_coach.domain import PoseFrame


@runtime_checkable
class PoseSampleStore(Protocol):
    def append(self, session_id: str, frame: PoseFrame) -> None: ...

    def count(self, session_id: str) -> int: ...

    def delete_session(self, session_id: str) -> int: ...


class NullPoseSampleStore:
    def append(self, session_id: str, frame: PoseFrame) -> None:
        del session_id, frame

    def count(self, session_id: str) -> int:
        del session_id
        return 0

    def delete_session(self, session_id: str) -> int:
        del session_id
        return 0


class SQLitePoseSampleStore:
    """Pose-only time series; deliberately excludes image pixels and audio."""

    def __init__(self, path: Path) -> None:
        self._path = path
        path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as connection:
            connection.execute(
                """CREATE TABLE IF NOT EXISTS pose_samples (
                session_id TEXT NOT NULL,
                timestamp_ms INTEGER NOT NULL,
                payload_zlib BLOB NOT NULL,
                PRIMARY KEY(session_id, timestamp_ms)
                ) WITHOUT ROWID"""
            )

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self._path, timeout=10)
        connection.execute("PRAGMA journal_mode=WAL")
        return connection

    def append(self, session_id: str, frame: PoseFrame) -> None:
        payload = {
            "schema_version": 1,
            "coordinate_space": frame.coordinate_space.value,
            "track_id": frame.track_id,
            "landmarks": {
                name.value: {
                    "x": point.x,
                    "y": point.y,
                    "z": point.z,
                    "visibility": point.visibility,
                    "presence": point.presence,
                }
                for name, point in frame.landmarks.items()
            },
            "estimator": None
            if frame.estimator is None
            else {
                "model_name": frame.estimator.model_name,
                "model_version": frame.estimator.model_version,
                "model_checksum": frame.estimator.model_checksum,
                "landmark_schema_version": frame.estimator.landmark_schema_version,
                "mirrored": frame.estimator.mirrored,
                "image_width": frame.estimator.image_width,
                "image_height": frame.estimator.image_height,
            },
        }
        compressed = zlib.compress(
            json.dumps(payload, separators=(",", ":")).encode(), level=6
        )
        try:
            with self._connect() as connection:
                connection.execute(
                    "INSERT INTO pose_samples VALUES (?, ?, ?)",
                    (session_id, frame.timestamp_ms, compressed),
                )
        except sqlite3.IntegrityError as error:
            raise ValueError("duplicate pose timestamp for session") from error

    def count(self, session_id: str) -> int:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT COUNT(*) FROM pose_samples WHERE session_id = ?",
                (session_id,),
            ).fetchone()
        return 0 if row is None else int(row[0])

    def delete_session(self, session_id: str) -> int:
        with self._connect() as connection:
            cursor = connection.execute(
                "DELETE FROM pose_samples WHERE session_id = ?", (session_id,)
            )
        return cursor.rowcount
