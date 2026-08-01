"""Deterministic tests for squat phases, repetitions, and metrics."""

from collections.abc import Iterable

import pytest

from fitness_coach.domain import MetricValue, RepEvent
from fitness_coach.exercises import ExerciseSpec
from fitness_coach.exercises.squat import SquatAnalyzer, SquatConfig
from tests.exercises.squat.conftest import squat_pose


def config(**changes: object) -> SquatConfig:
    defaults: dict[str, object] = {
        "lost_after_ms": 50,
        "minimum_rep_duration_ms": 500,
    }
    return SquatConfig(**(defaults | changes))  # type: ignore[arg-type]


def metric(metrics: Iterable[MetricValue], name: str) -> float:
    return next(item.value for item in metrics if item.name == name)


def test_complete_squat_tracks_phases_and_rep_metrics(squat_spec: ExerciseSpec) -> None:
    analyzer = SquatAnalyzer(squat_spec, config())

    standing = analyzer.process(squat_pose(0, knee_angle=170))
    eccentric = analyzer.process(squat_pose(100, knee_angle=150))
    bottom = analyzer.process(squat_pose(200, knee_angle=95))
    concentric = analyzer.process(squat_pose(300, knee_angle=105))
    completed = analyzer.process(squat_pose(700, knee_angle=165))

    assert standing.phase is not None and standing.phase.phase_id == "standing"
    assert eccentric.phase is not None and eccentric.phase.phase_id == "eccentric"
    assert bottom.phase is not None and bottom.phase.phase_id == "bottom"
    assert concentric.phase is not None and concentric.phase.phase_id == "concentric"
    assert completed.phase is not None and completed.phase.phase_id == "standing"
    event = completed.events[0]
    assert isinstance(event, RepEvent)
    assert event.repetition_index == 1
    assert event.duration_ms == 600
    assert event.score == 3
    assert metric(completed.metrics, "knee_rom") == pytest.approx(55)
    assert metric(completed.metrics, "hip_rom") == pytest.approx(55)
    assert metric(completed.metrics, "heuristic_form_score") == 3
    assert metric(completed.metrics, "repetition_count") == 1
    assert metric(completed.metrics, "cadence") == pytest.approx(60000 / 700)


def test_live_technique_metrics_include_depth_lean_and_symmetry(
    squat_spec: ExerciseSpec,
) -> None:
    analyzer = SquatAnalyzer(squat_spec, config())

    result = analyzer.process(
        squat_pose(
            0,
            knee_angle=100,
            right_knee_angle=80,
            hip_angle=90,
            torso_lean=20,
        )
    )

    assert metric(result.metrics, "left_knee_angle") == pytest.approx(100)
    assert metric(result.metrics, "right_knee_angle") == pytest.approx(80)
    assert metric(result.metrics, "mean_knee_angle") == pytest.approx(90)
    assert metric(result.metrics, "torso_lean") == pytest.approx(20)
    assert metric(result.metrics, "knee_symmetry_score") == pytest.approx(80)
    assert metric(result.metrics, "squat_depth") == pytest.approx(0, abs=1e-12)


@pytest.mark.parametrize(("torso_lean", "expected_score"), [(35, 2), (45, 1)])
def test_squat_heuristic_form_score_reflects_observable_rules(
    squat_spec: ExerciseSpec, torso_lean: float, expected_score: int
) -> None:
    analyzer = SquatAnalyzer(squat_spec, config())
    analyzer.process(squat_pose(0, knee_angle=170, torso_lean=torso_lean))
    analyzer.process(
        squat_pose(
            100,
            knee_angle=150,
            right_knee_angle=140,
            torso_lean=torso_lean,
        )
    )
    analyzer.process(
        squat_pose(
            200,
            knee_angle=95,
            right_knee_angle=80,
            torso_lean=torso_lean,
        )
    )
    analyzer.process(
        squat_pose(
            300,
            knee_angle=110,
            right_knee_angle=95,
            torso_lean=torso_lean,
        )
    )
    completed = analyzer.process(squat_pose(700, knee_angle=165, torso_lean=torso_lean))

    event = completed.events[0]
    assert isinstance(event, RepEvent)
    assert event.score == expected_score
    assert metric(completed.metrics, "heuristic_form_score") == expected_score


def test_partial_squat_is_cancelled_without_count(squat_spec: ExerciseSpec) -> None:
    analyzer = SquatAnalyzer(squat_spec, config())
    analyzer.process(squat_pose(0, knee_angle=170))
    analyzer.process(squat_pose(100, knee_angle=150))
    result = analyzer.process(squat_pose(300, knee_angle=165))

    assert result.phase is not None and result.phase.phase_id == "standing"
    assert not result.events
    assert analyzer.repetition_count == 0


def test_implausibly_fast_squat_is_rejected(squat_spec: ExerciseSpec) -> None:
    analyzer = SquatAnalyzer(squat_spec, config(minimum_rep_duration_ms=500))
    analyzer.process(squat_pose(0, knee_angle=170))
    analyzer.process(squat_pose(20, knee_angle=150))
    analyzer.process(squat_pose(40, knee_angle=95))
    analyzer.process(squat_pose(60, knee_angle=110))
    result = analyzer.process(squat_pose(100, knee_angle=165))

    assert not result.events
    assert analyzer.repetition_count == 0


def test_mid_squat_start_must_first_reach_standing(squat_spec: ExerciseSpec) -> None:
    analyzer = SquatAnalyzer(squat_spec, config())

    initial = analyzer.process(squat_pose(0, knee_angle=90))
    rising = analyzer.process(squat_pose(100, knee_angle=120))
    standing = analyzer.process(squat_pose(200, knee_angle=170))
    eccentric = analyzer.process(squat_pose(300, knee_angle=150))

    assert initial.phase is not None and initial.phase.phase_id == "standing"
    assert rising.phase is not None and rising.phase.phase_id == "standing"
    assert standing.phase is not None and standing.phase.phase_id == "standing"
    assert eccentric.phase is not None and eccentric.phase.phase_id == "eccentric"


def test_tracking_loss_cancels_active_rep_but_preserves_count(
    squat_spec: ExerciseSpec,
) -> None:
    analyzer = SquatAnalyzer(squat_spec, config())
    analyzer.process(squat_pose(0, knee_angle=170))
    analyzer.process(squat_pose(100, knee_angle=150))

    degraded = analyzer.process(squat_pose(200, knee_angle=100, confidence=0.1))
    lost = analyzer.process(squat_pose(250, knee_angle=100, confidence=0.1))
    recovered_mid_squat = analyzer.process(squat_pose(300, knee_angle=100))

    assert degraded.phase is not None and degraded.phase.phase_id == "eccentric"
    assert lost.phase is not None and lost.phase.phase_id == "standing"
    assert recovered_mid_squat.phase is not None
    assert recovered_mid_squat.phase.phase_id == "standing"
    assert analyzer.repetition_count == 0


def test_reset_allows_new_track_and_clears_session(squat_spec: ExerciseSpec) -> None:
    analyzer = SquatAnalyzer(squat_spec, config())
    analyzer.process(squat_pose(0, knee_angle=170))
    analyzer.reset()

    result = analyzer.process(squat_pose(0, knee_angle=170, track_id="new"))

    assert result.phase is not None and result.phase.phase_id == "standing"
    assert analyzer.repetition_count == 0
    assert metric(result.metrics, "cadence") == 0


def test_analyzer_rejects_identity_chronology_and_degenerate_torso(
    squat_spec: ExerciseSpec,
) -> None:
    analyzer = SquatAnalyzer(squat_spec, config())
    analyzer.process(squat_pose(10, knee_angle=170))
    with pytest.raises(ValueError, match="one track"):
        analyzer.process(squat_pose(20, knee_angle=170, track_id="other"))

    analyzer = SquatAnalyzer(squat_spec, config())
    analyzer.process(squat_pose(10, knee_angle=170))
    with pytest.raises(ValueError, match="timestamps"):
        analyzer.process(squat_pose(10, knee_angle=170))
