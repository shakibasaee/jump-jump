"""Cross-process session leases for deterministic distributed ownership."""

from __future__ import annotations

import sqlite3
import time
from pathlib import Path
from typing import Protocol, runtime_checkable


class SessionOwnershipError(RuntimeError):
    pass


@runtime_checkable
class SessionLeaseStore(Protocol):
    def claim(self, session_id: str, node_id: str, *, ttl_seconds: float) -> None: ...

    def renew(self, session_id: str, node_id: str, *, ttl_seconds: float) -> None: ...

    def release(self, session_id: str, node_id: str) -> None: ...


class NullSessionLeaseStore:
    def claim(self, session_id: str, node_id: str, *, ttl_seconds: float) -> None:
        del session_id, node_id, ttl_seconds

    def renew(self, session_id: str, node_id: str, *, ttl_seconds: float) -> None:
        del session_id, node_id, ttl_seconds

    def release(self, session_id: str, node_id: str) -> None:
        del session_id, node_id


class SQLiteSessionLeaseStore:
    """Shared-database lease adapter suitable for a modest multi-process deployment."""

    def __init__(self, path: Path) -> None:
        self._path = path
        path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as connection:
            connection.execute(
                """CREATE TABLE IF NOT EXISTS session_leases (
                session_id TEXT PRIMARY KEY,
                node_id TEXT NOT NULL,
                expires_at REAL NOT NULL
                )"""
            )

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self._path, timeout=10, isolation_level=None)
        connection.execute("PRAGMA journal_mode=WAL")
        return connection

    def claim(self, session_id: str, node_id: str, *, ttl_seconds: float) -> None:
        _validate(node_id, ttl_seconds)
        now = time.time()
        with self._connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            row = connection.execute(
                "SELECT node_id, expires_at FROM session_leases WHERE session_id = ?",
                (session_id,),
            ).fetchone()
            if row is not None and row[0] != node_id and float(row[1]) > now:
                connection.rollback()
                raise SessionOwnershipError(
                    f"session is owned by another node: {session_id}"
                )
            connection.execute(
                "INSERT INTO session_leases VALUES (?, ?, ?) "
                "ON CONFLICT(session_id) DO UPDATE SET node_id=excluded.node_id, "
                "expires_at=excluded.expires_at",
                (session_id, node_id, now + ttl_seconds),
            )
            connection.commit()

    def renew(self, session_id: str, node_id: str, *, ttl_seconds: float) -> None:
        _validate(node_id, ttl_seconds)
        with self._connect() as connection:
            cursor = connection.execute(
                "UPDATE session_leases SET expires_at = ? "
                "WHERE session_id = ? AND node_id = ? AND expires_at > ?",
                (time.time() + ttl_seconds, session_id, node_id, time.time()),
            )
        if cursor.rowcount != 1:
            raise SessionOwnershipError(f"session lease is unavailable: {session_id}")

    def release(self, session_id: str, node_id: str) -> None:
        with self._connect() as connection:
            connection.execute(
                "DELETE FROM session_leases WHERE session_id = ? AND node_id = ?",
                (session_id, node_id),
            )


def _validate(node_id: str, ttl_seconds: float) -> None:
    if not node_id.strip() or ttl_seconds <= 0:
        raise ValueError("node_id and positive ttl_seconds are required")
