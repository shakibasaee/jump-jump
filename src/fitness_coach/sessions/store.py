"""Persistence port and deterministic in-memory session adapter."""

from threading import RLock
from typing import Protocol, runtime_checkable

from fitness_coach.domain import SessionRecord


class DuplicateSessionError(ValueError):
    """Raised when an existing session identifier would be overwritten."""


class SessionNotFoundError(LookupError):
    """Raised when a requested session does not exist."""


@runtime_checkable
class SessionStore(Protocol):
    """Persistence boundary for completed exercise sessions."""

    def save(self, record: SessionRecord) -> None: ...

    def get(self, session_id: str) -> SessionRecord: ...

    def list_sessions(
        self, *, exercise_id: str | None = None
    ) -> tuple[SessionRecord, ...]: ...

    def delete(self, session_id: str) -> None: ...


class InMemorySessionStore:
    """Thread-safe adapter for tests, local runs, and future API composition."""

    def __init__(self) -> None:
        self._records: dict[str, SessionRecord] = {}
        self._lock = RLock()

    def save(self, record: SessionRecord) -> None:
        """Store a completed record without silently overwriting history."""

        session_id = record.summary.session_id
        with self._lock:
            if session_id in self._records:
                raise DuplicateSessionError(f"session already exists: {session_id}")
            self._records[session_id] = record

    def get(self, session_id: str) -> SessionRecord:
        """Return one record by its stable identifier."""

        with self._lock:
            try:
                return self._records[session_id]
            except KeyError as error:
                raise SessionNotFoundError(
                    f"session not found: {session_id}"
                ) from error

    def list_sessions(
        self, *, exercise_id: str | None = None
    ) -> tuple[SessionRecord, ...]:
        """List history in chronological order with an optional exercise filter."""

        with self._lock:
            records = (
                record
                for record in self._records.values()
                if exercise_id is None or record.summary.exercise_id == exercise_id
            )
            return tuple(
                sorted(
                    records,
                    key=lambda item: (
                        item.summary.started_at_ms,
                        item.summary.session_id,
                    ),
                )
            )

    def delete(self, session_id: str) -> None:
        with self._lock:
            if self._records.pop(session_id, None) is None:
                raise SessionNotFoundError(f"session not found: {session_id}")
