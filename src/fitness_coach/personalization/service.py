"""Application service joining history, deterioration evidence, and replay."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from fitness_coach.personalization.analysis import (
    DeteriorationPolicy,
    build_rep_replay,
    build_user_baseline,
    detect_within_set_deterioration,
    longitudinal_changes,
)
from fitness_coach.personalization.history import PersonalHistoryStore
from fitness_coach.personalization.models import (
    CoachingPacket,
    LongitudinalChange,
    ReplayFrame,
    RepProfile,
    RepReplay,
    UserBaseline,
)


@dataclass(frozen=True, slots=True, kw_only=True)
class PersonalizedSetResult:
    baseline_before_set: UserBaseline | None
    longitudinal_changes: tuple[LongitudinalChange, ...]
    coaching: CoachingPacket
    replays: tuple[RepReplay, ...]


class PersonalCoachingService:
    """Analyze one completed set, then append it to personal history."""

    def __init__(
        self,
        store: PersonalHistoryStore,
        *,
        deterioration_policy: DeteriorationPolicy | None = None,
    ) -> None:
        self._store = store
        self._policy = deterioration_policy or DeteriorationPolicy()

    def record_set(
        self, reps: Sequence[RepProfile], *, replay_frames: Sequence[ReplayFrame] = ()
    ) -> PersonalizedSetResult:
        if not reps:
            raise ValueError("record_set requires at least one repetition")
        first = min(reps, key=lambda item: item.started_at_ms)
        history = self._store.for_user_exercise(first.user_id, first.exercise_id)
        baseline = build_user_baseline(
            tuple(item for item in history if item.ended_at_ms < first.started_at_ms)
        )
        coaching = detect_within_set_deterioration(reps, policy=self._policy)
        replays = tuple(
            build_rep_replay(rep, replay_frames, coaching.observations) for rep in reps
        )
        self._store.add(reps)
        updated = self._store.for_user_exercise(first.user_id, first.exercise_id)
        return PersonalizedSetResult(
            baseline_before_set=baseline,
            longitudinal_changes=longitudinal_changes(updated),
            coaching=coaching,
            replays=replays,
        )
