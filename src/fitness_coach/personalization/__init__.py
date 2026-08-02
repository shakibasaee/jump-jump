"""Personal baselines and evidence-bearing, non-clinical coaching."""

from fitness_coach.personalization.analysis import (
    DeteriorationPolicy,
    build_rep_replay,
    build_user_baseline,
    detect_within_set_deterioration,
    longitudinal_changes,
)
from fitness_coach.personalization.history import (
    InMemoryPersonalHistoryStore,
    PersonalHistoryStore,
)
from fitness_coach.personalization.models import (
    CoachingObservation,
    CoachingPacket,
    CoachingRecommendation,
    PersonalMetric,
    RepProfile,
    RepReplay,
    UserBaseline,
)
from fitness_coach.personalization.service import (
    PersonalCoachingService,
    PersonalizedSetResult,
)

__all__ = [
    "CoachingObservation",
    "CoachingPacket",
    "CoachingRecommendation",
    "DeteriorationPolicy",
    "InMemoryPersonalHistoryStore",
    "PersonalCoachingService",
    "PersonalHistoryStore",
    "PersonalMetric",
    "PersonalizedSetResult",
    "RepProfile",
    "RepReplay",
    "UserBaseline",
    "build_rep_replay",
    "build_user_baseline",
    "detect_within_set_deterioration",
    "longitudinal_changes",
]
