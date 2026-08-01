"""Regression tests for reconstructed vertical-jump behavior."""

from collections.abc import Iterable

import pytest

from fitness_coach.domain import MetricValue, RepEvent
from fitness_coach.exercises import ExerciseSpec
from fitness_coach.exercises.vertical_jump import (
    VerticalJumpAnalyzer,
    VerticalJumpConfig,
)
from tests.exercises.vertical_jump.conftest import jump_pose


def config(**changes: object) -> VerticalJumpConfig:
    defaults: dict[str, object] = {
        "calibration_samples": 3,
        "stability_tolerance": 0.002,
        "lost_after_ms": 50,
    }
    return VerticalJumpConfig(**(defaults | changes))  # type: ignore[arg-type]


def metric(metrics: Iterable[MetricValue], name: str) -> float:
    return next(item.value for item in metrics if item.name == name)


def calibrate(analyzer: VerticalJumpAnalyzer) -> None:
    assert analyzer.process(jump_pose(0)).phase.phase_id == "calibrating"  # type: ignore[union-attr]
    assert analyzer.process(jump_pose(20)).phase.phase_id == "calibrating"  # type: ignore[union-attr]
    result = analyzer.process(jump_pose(40))
    assert result.phase is not None
    assert result.phase.phase_id == "ready"


def test_calibration_locks_only_after_stable_window(
    vertical_jump_spec: ExerciseSpec,
) -> None:
    analyzer = VerticalJumpAnalyzer(vertical_jump_spec, config())

    first = analyzer.process(jump_pose(0, hip_y=0.50))
    analyzer.process(jump_pose(20, hip_y=0.53))
    unstable = analyzer.process(jump_pose(40, hip_y=0.47))
    analyzer.process(jump_pose(60, hip_y=0.50))
    analyzer.process(jump_pose(80, hip_y=0.50))
    stable = analyzer.process(jump_pose(100, hip_y=0.50))

    assert metric(first.metrics, "calibration_progress") == pytest.approx(1 / 3)
    assert unstable.phase is not None and unstable.phase.phase_id == "calibrating"
    assert stable.phase is not None and stable.phase.phase_id == "ready"


def test_complete_jump_counts_once_and_scores_peak(
    vertical_jump_spec: ExerciseSpec,
) -> None:
    analyzer = VerticalJumpAnalyzer(vertical_jump_spec, config())
    calibrate(analyzer)

    ready = analyzer.process(jump_pose(60, hip_y=0.49))
    takeoff = analyzer.process(jump_pose(80, hip_y=0.46))
    peak = analyzer.process(jump_pose(120, hip_y=0.40))
    early_low = analyzer.process(jump_pose(160, hip_y=0.49))
    landed = analyzer.process(jump_pose(200, hip_y=0.49))
    still_landed = analyzer.process(jump_pose(220, hip_y=0.50))

    assert ready.phase is not None and ready.phase.phase_id == "ready"
    assert takeoff.phase is not None and takeoff.phase.phase_id == "jumping"
    assert metric(peak.metrics, "peak_displacement") == pytest.approx(1 / 3)
    assert not early_low.events
    assert landed.phase is not None and landed.phase.phase_id == "landed"
    event = landed.events[0]
    assert isinstance(event, RepEvent)
    assert event.repetition_index == 1
    assert event.duration_ms == 120
    assert event.score == 3
    assert metric(landed.metrics, "heuristic_form_score") == 3
    assert not still_landed.events
    assert analyzer.repetition_count == 1
    assert analyzer.last_score == 3


@pytest.mark.parametrize(
    ("peak_hip_y", "expected_score"),
    [(0.455, 1), (0.44, 2), (0.40, 3)],
)
def test_documented_score_bands(
    vertical_jump_spec: ExerciseSpec, peak_hip_y: float, expected_score: int
) -> None:
    analyzer = VerticalJumpAnalyzer(vertical_jump_spec, config())
    calibrate(analyzer)
    analyzer.process(jump_pose(60, hip_y=peak_hip_y))
    result = analyzer.process(jump_pose(180, hip_y=0.50))

    assert result.events[0].score == expected_score  # type: ignore[union-attr]


def test_sub_threshold_jitter_never_counts(
    vertical_jump_spec: ExerciseSpec,
) -> None:
    analyzer = VerticalJumpAnalyzer(vertical_jump_spec, config())
    calibrate(analyzer)

    for timestamp, hip_y in ((60, 0.49), (80, 0.485), (100, 0.48), (120, 0.50)):
        result = analyzer.process(jump_pose(timestamp, hip_y=hip_y))
        assert not result.events

    assert analyzer.repetition_count == 0


def test_tracking_loss_recalibrates_but_preserves_count(
    vertical_jump_spec: ExerciseSpec,
) -> None:
    analyzer = VerticalJumpAnalyzer(vertical_jump_spec, config())
    calibrate(analyzer)
    analyzer.process(jump_pose(60, hip_y=0.44))
    analyzer.process(jump_pose(180, hip_y=0.50))
    assert analyzer.repetition_count == 1

    degraded = analyzer.process(jump_pose(200, confidence=0.1))
    lost = analyzer.process(jump_pose(250, confidence=0.1))
    recovered = analyzer.process(jump_pose(270))

    assert degraded.phase is not None and degraded.phase.phase_id == "landed"
    assert lost.phase is not None and lost.phase.phase_id == "calibrating"
    assert recovered.phase is not None and recovered.phase.phase_id == "calibrating"
    assert analyzer.repetition_count == 1


def test_reset_clears_count_identity_and_calibration(
    vertical_jump_spec: ExerciseSpec,
) -> None:
    analyzer = VerticalJumpAnalyzer(vertical_jump_spec, config())
    calibrate(analyzer)
    analyzer.process(jump_pose(60, hip_y=0.44))
    analyzer.process(jump_pose(180))

    analyzer.reset()
    result = analyzer.process(jump_pose(0, track_id="new-track"))

    assert analyzer.repetition_count == 0
    assert analyzer.last_score is None
    assert result.phase is not None and result.phase.phase_id == "calibrating"


def test_analyzer_rejects_multiple_tracks_and_nonchronological_frames(
    vertical_jump_spec: ExerciseSpec,
) -> None:
    analyzer = VerticalJumpAnalyzer(vertical_jump_spec, config())
    analyzer.process(jump_pose(10))
    with pytest.raises(ValueError, match="one track"):
        analyzer.process(jump_pose(20, track_id="other"))

    analyzer = VerticalJumpAnalyzer(vertical_jump_spec, config())
    analyzer.process(jump_pose(10))
    with pytest.raises(ValueError, match="timestamps"):
        analyzer.process(jump_pose(10))


def test_analyzer_rejects_degenerate_torso(
    vertical_jump_spec: ExerciseSpec,
) -> None:
    analyzer = VerticalJumpAnalyzer(vertical_jump_spec, config())

    with pytest.raises(ValueError, match="torso length"):
        analyzer.process(jump_pose(0, hip_y=0.2, shoulder_y=0.2))
