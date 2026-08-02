"""Session object ownership, independent from function-level role permissions."""

from __future__ import annotations

import sqlite3
from pathlib import Path
from threading import RLock
from typing import Protocol, runtime_checkable

from fitness_coach.production.auth import AuthorizationError, Principal, Role


@runtime_checkable
class SessionAccessStore(Protocol):
    def register(self, session_id: str, principal: Principal) -> None: ...

    def authorize(self, session_id: str, principal: Principal) -> None: ...

    def can_access(self, session_id: str, principal: Principal) -> bool: ...

    def grant(self, session_id: str, tenant_id: str, subject_id: str) -> None: ...

    def delete(self, session_id: str) -> None: ...


class InMemorySessionAccessStore:
    def __init__(self) -> None:
        self._owners: dict[str, tuple[str, str]] = {}
        self._grants: dict[str, set[tuple[str, str]]] = {}
        self._lock = RLock()

    def register(self, session_id: str, principal: Principal) -> None:
        with self._lock:
            if session_id in self._owners:
                raise ValueError(f"session access already registered: {session_id}")
            self._owners[session_id] = (principal.tenant_id, principal.subject_id)
            self._grants[session_id] = set()

    def authorize(self, session_id: str, principal: Principal) -> None:
        if not self.can_access(session_id, principal):
            raise AuthorizationError("session is not accessible to this principal")

    def can_access(self, session_id: str, principal: Principal) -> bool:
        if Role.ADMIN in principal.roles:
            return True
        with self._lock:
            owner = self._owners.get(session_id)
            grants = self._grants.get(session_id, set())
        identity = (principal.tenant_id, principal.subject_id)
        return owner == identity or identity in grants

    def grant(self, session_id: str, tenant_id: str, subject_id: str) -> None:
        with self._lock:
            if session_id not in self._owners:
                raise LookupError(f"session access not found: {session_id}")
            self._grants[session_id].add((tenant_id, subject_id))

    def delete(self, session_id: str) -> None:
        with self._lock:
            self._owners.pop(session_id, None)
            self._grants.pop(session_id, None)


class SQLiteSessionAccessStore(InMemorySessionAccessStore):
    """Cross-process ownership metadata stored separately from session content."""

    def __init__(self, path: Path) -> None:
        self._path = path
        path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as connection:
            connection.execute(
                """CREATE TABLE IF NOT EXISTS session_access (
                session_id TEXT PRIMARY KEY,
                tenant_id TEXT NOT NULL,
                subject_id TEXT NOT NULL
                )"""
            )
            connection.execute(
                """CREATE TABLE IF NOT EXISTS session_grants (
                session_id TEXT NOT NULL,
                tenant_id TEXT NOT NULL,
                subject_id TEXT NOT NULL,
                PRIMARY KEY(session_id, tenant_id, subject_id),
                FOREIGN KEY(session_id) REFERENCES session_access(session_id)
                )"""
            )

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self._path, timeout=10)
        connection.execute("PRAGMA journal_mode=WAL")
        connection.execute("PRAGMA foreign_keys=ON")
        return connection

    def register(self, session_id: str, principal: Principal) -> None:
        try:
            with self._connect() as connection:
                connection.execute(
                    "INSERT INTO session_access VALUES (?, ?, ?)",
                    (session_id, principal.tenant_id, principal.subject_id),
                )
        except sqlite3.IntegrityError as error:
            raise ValueError(
                f"session access already registered: {session_id}"
            ) from error

    def can_access(self, session_id: str, principal: Principal) -> bool:
        if Role.ADMIN in principal.roles:
            return True
        with self._connect() as connection:
            owner = connection.execute(
                "SELECT tenant_id, subject_id FROM session_access WHERE session_id = ?",
                (session_id,),
            ).fetchone()
            grant = connection.execute(
                "SELECT 1 FROM session_grants WHERE session_id = ? "
                "AND tenant_id = ? AND subject_id = ?",
                (session_id, principal.tenant_id, principal.subject_id),
            ).fetchone()
        return bool(
            (
                owner is not None
                and owner[0] == principal.tenant_id
                and owner[1] == principal.subject_id
            )
            or grant is not None
        )

    def grant(self, session_id: str, tenant_id: str, subject_id: str) -> None:
        try:
            with self._connect() as connection:
                connection.execute(
                    "INSERT OR IGNORE INTO session_grants VALUES (?, ?, ?)",
                    (session_id, tenant_id, subject_id),
                )
        except sqlite3.IntegrityError as error:
            raise LookupError(f"session access not found: {session_id}") from error

    def delete(self, session_id: str) -> None:
        with self._connect() as connection:
            connection.execute(
                "DELETE FROM session_grants WHERE session_id = ?", (session_id,)
            )
            connection.execute(
                "DELETE FROM session_access WHERE session_id = ?", (session_id,)
            )
