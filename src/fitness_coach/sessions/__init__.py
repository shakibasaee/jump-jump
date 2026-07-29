"""Exercise-session coordination and persistence boundaries."""

from fitness_coach.sessions.coordinator import (
    SessionCoordinator,
    SessionError,
    SessionPolicy,
    SessionStatus,
)
from fitness_coach.sessions.store import (
    DuplicateSessionError,
    InMemorySessionStore,
    SessionNotFoundError,
    SessionStore,
)

__all__ = [
    "DuplicateSessionError",
    "InMemorySessionStore",
    "SessionCoordinator",
    "SessionError",
    "SessionNotFoundError",
    "SessionPolicy",
    "SessionStatus",
    "SessionStore",
]
