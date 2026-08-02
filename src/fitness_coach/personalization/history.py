"""Persistence port and process-local implementation for personal rep history."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Sequence
from typing import Protocol, runtime_checkable

from fitness_coach.personalization.analysis import (
    build_user_baseline,
    longitudinal_changes,
)
from fitness_coach.personalization.models import (
    LongitudinalChange,
    RepProfile,
    UserBaseline,
)


@runtime_checkable
class PersonalHistoryStore(Protocol):
    def add(self, reps: Sequence[RepProfile]) -> None: ...

    def for_user_exercise(
        self, user_id: str, exercise_id: str
    ) -> tuple[RepProfile, ...]: ...


class InMemoryPersonalHistoryStore:
    """Reference adapter; production deployments need encrypted durable storage."""

    def __init__(self) -> None:
        self._reps: dict[tuple[str, str], list[RepProfile]] = defaultdict(list)
        self._identifiers: set[tuple[str, int, int]] = set()

    def add(self, reps: Sequence[RepProfile]) -> None:
        pending_ids = {
            (item.session_id, item.set_index, item.repetition_index) for item in reps
        }
        if len(pending_ids) != len(reps) or pending_ids & self._identifiers:
            raise ValueError("personal history cannot contain duplicate repetitions")
        for rep in reps:
            self._reps[(rep.user_id, rep.exercise_id)].append(rep)
        self._identifiers.update(pending_ids)

    def for_user_exercise(
        self, user_id: str, exercise_id: str
    ) -> tuple[RepProfile, ...]:
        return tuple(
            sorted(
                self._reps[(user_id, exercise_id)],
                key=lambda item: (item.started_at_ms, item.repetition_index),
            )
        )

    def baseline(
        self, user_id: str, exercise_id: str, *, before_ms: int | None = None
    ) -> UserBaseline | None:
        reps = self.for_user_exercise(user_id, exercise_id)
        if before_ms is not None:
            reps = tuple(item for item in reps if item.ended_at_ms < before_ms)
        return build_user_baseline(reps)

    def changes(self, user_id: str, exercise_id: str) -> tuple[LongitudinalChange, ...]:
        return longitudinal_changes(self.for_user_exercise(user_id, exercise_id))
