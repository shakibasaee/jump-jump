"""Personal baselines, deterioration evidence, separation, and replay tests."""

from dataclasses import replace

import pytest

from fitness_coach.personalization import (
    DeteriorationPolicy,
    InMemoryPersonalHistoryStore,
    PersonalCoachingService,
    PersonalMetric,
    RepProfile,
    build_rep_replay,
    build_user_baseline,
    detect_within_set_deterioration,
    longitudinal_changes,
)
from fitness_coach.personalization.models import ReplayFrame, ReplayLandmark


def profile(
    repetition: int,
    *,
    session: str = "session001",
    set_index: int = 1,
    base_time: int = 0,
    rom: float = 1.0,
    concentric: float = 500,
    symmetry: float = 0.95,
    stability: float = 0.9,
    consistency: float = 0.9,
    confidence: float = 0.9,
) -> RepProfile:
    started = base_time + repetition * 1000
    values = {
        PersonalMetric.RANGE_OF_MOTION: rom,
        PersonalMetric.ECCENTRIC_TEMPO: 700,
        PersonalMetric.CONCENTRIC_TEMPO: concentric,
        PersonalMetric.SYMMETRY: symmetry,
        PersonalMetric.STABILITY: stability,
        PersonalMetric.CONSISTENCY: consistency,
    }
    return RepProfile(
        user_id="user001",
        exercise_id="squat",
        session_id=session,
        set_index=set_index,
        repetition_index=repetition,
        started_at_ms=started,
        ended_at_ms=started + 800,
        values=values,
        confidence=dict.fromkeys(values, confidence),
    )


def test_robust_user_baseline_requires_enough_confident_reps() -> None:
    reps = tuple(
        profile(index, rom=value)
        for index, value in enumerate((1, 1.1, 0.9, 1, 4), start=1)
    )
    baseline = build_user_baseline(reps)
    assert baseline is not None
    rom = baseline.metrics[PersonalMetric.RANGE_OF_MOTION]
    assert rom.median == 1
    assert rom.median_absolute_deviation == pytest.approx(0.1)
    assert rom.sample_size == 5
    assert build_user_baseline(reps[:4]) is None
    assert build_user_baseline(()) is None

    with pytest.raises(ValueError, match="one user and exercise"):
        build_user_baseline((*reps, replace(profile(6), user_id="user002")))


def test_longitudinal_changes_and_history_are_subject_scoped() -> None:
    first = tuple(
        profile(index, session="session001", rom=1.0) for index in range(1, 6)
    )
    second = tuple(
        profile(index, session="session002", base_time=10_000, rom=1.1, concentric=600)
        for index in range(1, 6)
    )
    changes = longitudinal_changes((*first, *second))
    rom = next(
        item for item in changes if item.metric is PersonalMetric.RANGE_OF_MOTION
    )
    assert rom.relative_change == pytest.approx(0.1)
    assert rom.direction == "increased"

    store = InMemoryPersonalHistoryStore()
    store.add(first)
    assert store.baseline("user001", "squat") is not None
    store.add(second)
    assert store.changes("user001", "squat")
    with pytest.raises(ValueError, match="duplicate"):
        store.add(first)


def test_within_set_deterioration_has_evidence_one_cue_and_separate_categories() -> (
    None
):
    reps = [profile(index) for index in range(1, 4)]
    reps.append(
        profile(
            4,
            rom=0.8,
            concentric=700,
            symmetry=0.75,
            consistency=0.65,
        )
    )
    packet = detect_within_set_deterioration(reps)
    assert {item.kind.value for item in packet.observations} == {
        "rom_loss",
        "slower_concentric",
        "increasing_asymmetry",
        "technique_inconsistency",
    }
    assert len(packet.coaching_recommendations) == len(packet.observations) == 4
    assert all(
        item.supporting_metric.observed_value is not None
        for item in packet.observations
    )
    assert all(item.confidence == pytest.approx(0.9) for item in packet.observations)
    assert packet.safety_warnings == ()
    assert packet.clinical_interpretations == ()
    assert detect_within_set_deterioration(reps[:3]).observations == ()

    with pytest.raises(ValueError, match="at least two"):
        DeteriorationPolicy(reference_repetitions=1)


def test_pose_only_rep_replay_filters_frames_and_places_error_markers() -> None:
    reps = [profile(index) for index in range(1, 4)]
    rep = profile(4, rom=0.8)
    packet = detect_within_set_deterioration((*reps, rep))
    frames = tuple(
        ReplayFrame(
            timestamp_ms=timestamp,
            landmarks={"left_hip": ReplayLandmark(x=0.4, y=0.5, confidence=0.9)},
        )
        for timestamp in (3900, 4000, 4500, 4800, 5000)
    )
    replay = build_rep_replay(rep, frames, packet.observations)
    assert [item.timestamp_ms for item in replay.frames] == [4000, 4500, 4800]
    assert replay.storage_kind == "pose_landmarks_only"
    assert len(replay.error_markers) == 1
    assert (
        replay.error_markers[0].supporting_metric.metric
        is PersonalMetric.RANGE_OF_MOTION
    )


def test_personal_coaching_service_uses_only_prior_history_for_baseline() -> None:
    store = InMemoryPersonalHistoryStore()
    service = PersonalCoachingService(store)
    first = tuple(profile(index, session="session001") for index in range(1, 6))
    first_result = service.record_set(first)
    assert first_result.baseline_before_set is None

    second = tuple(
        profile(index, session="session002", base_time=10_000, rom=1.1)
        for index in range(1, 6)
    )
    second_result = service.record_set(second)
    assert second_result.baseline_before_set is not None
    assert second_result.baseline_before_set.built_through_ms < second[0].started_at_ms
    assert second_result.longitudinal_changes
    assert len(second_result.replays) == 5


def test_rep_profile_rejects_mismatched_or_invalid_metric_confidence() -> None:
    valid = profile(1)
    with pytest.raises(ValueError, match="every personal metric"):
        RepProfile(
            user_id=valid.user_id,
            exercise_id=valid.exercise_id,
            session_id=valid.session_id,
            set_index=1,
            repetition_index=1,
            started_at_ms=0,
            ended_at_ms=1,
            values={PersonalMetric.SYMMETRY: 0.8},
            confidence={},
        )
    with pytest.raises(ValueError, match="symmetry"):
        profile(1, symmetry=1.2)
