"""Framework-neutral use cases exposed to CLI, web, desktop, and mobile APIs."""

from dataclasses import dataclass, field, replace
from threading import RLock
from time import perf_counter

from fitness_coach.coaching import CoachedAnalyzer, FeedbackRuleEngine
from fitness_coach.domain import (
    AnalysisResult,
    ExerciseDefinition,
    PoseFrame,
    SessionMetrics,
    SessionRecord,
)
from fitness_coach.exercises import ExerciseRegistry
from fitness_coach.production.leases import NullSessionLeaseStore, SessionLeaseStore
from fitness_coach.production.pose_store import NullPoseSampleStore, PoseSampleStore
from fitness_coach.sessions import SessionCoordinator, SessionPolicy, SessionStore
from fitness_coach.sessions.store import SessionNotFoundError


class ActiveSessionNotFoundError(LookupError):
    """Raised when a command targets a session that is not currently active."""


class SessionAlreadyExistsError(ValueError):
    """Raised when a session identifier is active or already in history."""


class InvalidFrameError(ValueError):
    """Raised when a pose frame violates active analyzer requirements."""


@dataclass(slots=True)
class _ActiveSession:
    coordinator: SessionCoordinator
    lock: RLock = field(default_factory=RLock)


class FitnessCoachService:
    """Coordinate exercise, coaching, session, and history use cases."""

    def __init__(
        self,
        registry: ExerciseRegistry,
        store: SessionStore,
        *,
        session_policy: SessionPolicy | None = None,
        pose_store: PoseSampleStore | None = None,
        lease_store: SessionLeaseStore | None = None,
        node_id: str = "local-node",
        lease_ttl_seconds: float = 30.0,
    ) -> None:
        self._registry = registry
        self._store = store
        self._session_policy = session_policy or SessionPolicy()
        self._pose_store = pose_store or NullPoseSampleStore()
        self._lease_store = lease_store or NullSessionLeaseStore()
        self._node_id = node_id
        self._lease_ttl_seconds = lease_ttl_seconds
        self._active: dict[str, _ActiveSession] = {}
        self._lock = RLock()

    def catalog(self) -> tuple[ExerciseDefinition, ...]:
        """Return the registered exercise catalog in identifier order."""

        return tuple(self._registry.definitions.values())

    def start_session(
        self, *, exercise_id: str, session_id: str, started_at_ms: int
    ) -> SessionMetrics:
        """Create an isolated coached analyzer and begin a session."""

        with self._lock:
            if session_id in self._active or self._history_contains(session_id):
                raise SessionAlreadyExistsError(
                    f"session identifier already exists: {session_id}"
                )
            analyzer = CoachedAnalyzer(
                self._registry.create(exercise_id),
                FeedbackRuleEngine(self._registry.spec(exercise_id)),
            )
            coordinator = SessionCoordinator(
                analyzer, policy=self._session_policy, store=self._store
            )
            snapshot = coordinator.start(
                session_id=session_id, started_at_ms=started_at_ms
            )
            self._lease_store.claim(
                session_id, self._node_id, ttl_seconds=self._lease_ttl_seconds
            )
            self._active[session_id] = _ActiveSession(coordinator)
            return snapshot

    def analyze(self, session_id: str, frame: PoseFrame) -> AnalysisResult:
        """Process one canonical pose frame in an active session."""

        active = self._get_active(session_id)
        with active.lock:
            self._lease_store.renew(
                session_id, self._node_id, ttl_seconds=self._lease_ttl_seconds
            )
            started_at = perf_counter()
            try:
                result = active.coordinator.process(frame)
            except ValueError as error:
                raise InvalidFrameError(str(error)) from error
            completed = replace(
                result,
                end_to_end_latency_ms=(perf_counter() - started_at) * 1000,
            )
            self._pose_store.append(session_id, frame)
            return completed

    def session_snapshot(self, session_id: str) -> SessionMetrics:
        """Read immutable live counters for an active session."""

        active = self._get_active(session_id)
        with active.lock:
            self._lease_store.renew(
                session_id, self._node_id, ttl_seconds=self._lease_ttl_seconds
            )
            return active.coordinator.snapshot

    def finish_session(self, session_id: str, *, ended_at_ms: int) -> SessionRecord:
        """Finalize, persist, and remove an active session."""

        active = self._get_active(session_id)
        with active.lock:
            self._lease_store.renew(
                session_id, self._node_id, ttl_seconds=self._lease_ttl_seconds
            )
            record = active.coordinator.finish(ended_at_ms=ended_at_ms)
        with self._lock:
            if self._active.get(session_id) is active:
                del self._active[session_id]
        self._lease_store.release(session_id, self._node_id)
        return record

    def abort_session(self, session_id: str) -> None:
        """Discard and remove an active session without writing history."""

        active = self._get_active(session_id)
        with active.lock:
            self._lease_store.renew(
                session_id, self._node_id, ttl_seconds=self._lease_ttl_seconds
            )
            active.coordinator.abort()
        with self._lock:
            if self._active.get(session_id) is active:
                del self._active[session_id]
        self._lease_store.release(session_id, self._node_id)
        self._pose_store.delete_session(session_id)

    def get_session(self, session_id: str) -> SessionRecord:
        """Retrieve one completed session from durable history."""

        return self._store.get(session_id)

    def history(self, *, exercise_id: str | None = None) -> tuple[SessionRecord, ...]:
        """List completed session history with optional exercise filtering."""

        return self._store.list_sessions(exercise_id=exercise_id)

    def delete_session_data(self, session_id: str) -> None:
        """Delete completed summary and high-frequency pose samples."""

        self._pose_store.delete_session(session_id)
        self._store.delete(session_id)

    def _get_active(self, session_id: str) -> _ActiveSession:
        with self._lock:
            try:
                return self._active[session_id]
            except KeyError as error:
                raise ActiveSessionNotFoundError(
                    f"active session not found: {session_id}"
                ) from error

    def _history_contains(self, session_id: str) -> bool:
        try:
            self._store.get(session_id)
        except SessionNotFoundError:
            return False
        return True
