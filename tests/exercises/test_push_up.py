"""Regression coverage for the conservative push-up vertical slice."""

import pytest

from fitness_coach.config import DEFAULT_EXERCISE_CONFIG_DIRECTORY
from fitness_coach.domain import Landmark, PoseFrame, RepEvent
from fitness_coach.exercises import load_exercise_spec
from fitness_coach.exercises.push_up import PushUpAnalyzer, PushUpConfig
from fitness_coach.exercises.push_up.components import PushUpFeatures


def frame(timestamp_ms: int, confidence: float = 1.0) -> PoseFrame:
    names = load_exercise_spec(
        DEFAULT_EXERCISE_CONFIG_DIRECTORY / "push_up.toml"
    ).required_landmarks
    return PoseFrame(
        timestamp_ms=timestamp_ms,
        track_id="person",
        landmarks={
            name: Landmark(
                name=name, x=0.5, y=0.5, visibility=confidence, presence=confidence
            )
            for name in names
        },
    )


def test_push_up_counts_only_a_complete_depth_and_lockout() -> None:
    spec = load_exercise_spec(DEFAULT_EXERCISE_CONFIG_DIRECTORY / "push_up.toml")
    analyzer = PushUpAnalyzer(spec, PushUpConfig(minimum_rep_duration_ms=500))
    angles = iter((160.0, 140.0, 90.0, 110.0, 160.0))
    analyzer.features.extract = lambda _frame: PushUpFeatures(  # type: ignore[assignment]
        160.0, 160.0, next(angles), 0.0, 0.0
    )
    results = [analyzer.process(frame(t)) for t in (0, 100, 200, 300, 700)]
    assert isinstance(results[-1].events[0], RepEvent)
    assert results[-1].events[0].repetition_index == 1
    assert results[-1].phase is not None
    assert results[-1].phase.phase_id == "locked_out"
    metrics = {item.name: item.value for item in results[-1].metrics}
    assert metrics["repetition_count"] == 1
    assert metrics["cadence"] == pytest.approx(60000 / 700)


def test_push_up_abstains_when_required_landmarks_are_unreliable() -> None:
    spec = load_exercise_spec(DEFAULT_EXERCISE_CONFIG_DIRECTORY / "push_up.toml")
    result = PushUpAnalyzer(spec).process(frame(0, confidence=0.1))
    assert result.abstention_reason is not None


def test_locked_out_observations_do_not_reset_phase_chronology() -> None:
    analyzer = push_up_analyzer()
    install_angles(analyzer, 160.0, 162.0, 158.0)

    results = [analyzer.process(frame(timestamp)) for timestamp in (0, 100, 200)]

    assert [result.phase.sequence_index for result in results if result.phase] == [
        1,
        1,
        1,
    ]
    assert results[-1].phase is not None
    assert results[-1].phase.entered_at_ms == 0


def test_abandoned_descent_returns_to_locked_out_without_counting() -> None:
    analyzer = push_up_analyzer()
    install_angles(analyzer, 160.0, 140.0, 158.0, 140.0, 90.0, 110.0, 160.0)

    results = [
        analyzer.process(frame(timestamp))
        for timestamp in (0, 100, 200, 300, 400, 500, 900)
    ]

    assert analyzer.repetition_count == 1
    assert not results[2].events
    assert results[2].phase is not None
    assert results[2].phase.phase_id == "locked_out"


def test_sustained_tracking_loss_cancels_active_repetition() -> None:
    analyzer = push_up_analyzer(PushUpConfig(lost_after_ms=400))
    install_angles(analyzer, 160.0, 140.0, 160.0, 140.0, 90.0, 110.0, 160.0)

    analyzer.process(frame(0))
    analyzer.process(frame(100))
    analyzer.process(frame(200, confidence=0.1))
    lost = analyzer.process(frame(600, confidence=0.1))
    recovered = analyzer.process(frame(700))
    results = [
        analyzer.process(frame(timestamp)) for timestamp in (800, 900, 1000, 1400)
    ]

    assert lost.phase is not None and lost.phase.phase_id == "ready"
    assert recovered.phase is not None and recovered.phase.phase_id == "locked_out"
    assert analyzer.repetition_count == 1
    assert len(results[-1].events) == 1


def test_reset_allows_a_new_track_and_timestamp_sequence() -> None:
    analyzer = push_up_analyzer()
    install_angles(analyzer, 160.0, 160.0)
    analyzer.process(frame(100))

    analyzer.reset()
    result = analyzer.process(frame(0))

    assert result.phase is not None
    assert result.phase.entered_at_ms == 0
    assert result.phase.sequence_index == 1


def push_up_analyzer(config: PushUpConfig | None = None) -> PushUpAnalyzer:
    spec = load_exercise_spec(DEFAULT_EXERCISE_CONFIG_DIRECTORY / "push_up.toml")
    return PushUpAnalyzer(spec, config)


def install_angles(analyzer: PushUpAnalyzer, *angles: float) -> None:
    observations = iter(angles)
    analyzer.features.extract = lambda _frame: PushUpFeatures(  # type: ignore[assignment]
        160.0,
        160.0,
        next(observations),
        0.0,
        0.0,
    )
