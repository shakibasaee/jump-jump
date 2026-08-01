"""Tests for exercise metadata, results, and analyzer protocol."""

import pytest

from fitness_coach.domain import (
    AnalysisResult,
    ExerciseAnalyzer,
    ExerciseDefinition,
    ExercisePhase,
    LandmarkName,
    PoseFrame,
)


def make_definition() -> ExerciseDefinition:
    return ExerciseDefinition(
        exercise_id="squat",
        display_name="Squat",
        version=1,
        required_landmarks=frozenset({LandmarkName.LEFT_HIP, LandmarkName.LEFT_KNEE}),
        phase_ids=("standing", "eccentric", "bottom", "concentric"),
    )


def test_exercise_definition_is_versioned_and_immutable() -> None:
    item = make_definition()

    assert item.version == 1
    assert item.phase_ids[0] == "standing"


@pytest.mark.parametrize(
    ("kwargs", "message"),
    [
        ({"exercise_id": ""}, "exercise_id"),
        ({"display_name": ""}, "display_name"),
        ({"version": 0}, "version"),
        ({"required_landmarks": frozenset()}, "required_landmarks"),
        ({"phase_ids": ()}, "phase_ids"),
        ({"phase_ids": ("standing", "")}, "phase_id"),
        ({"phase_ids": ("standing", "standing")}, "unique"),
    ],
)
def test_exercise_definition_rejects_invalid_metadata(
    kwargs: dict[str, object], message: str
) -> None:
    defaults: dict[str, object] = {
        "exercise_id": "squat",
        "display_name": "Squat",
        "version": 1,
        "required_landmarks": frozenset({LandmarkName.LEFT_HIP}),
        "phase_ids": ("standing",),
    }
    with pytest.raises((TypeError, ValueError), match=message):
        ExerciseDefinition(**(defaults | kwargs))  # type: ignore[arg-type]


def test_phase_and_analysis_result_enforce_chronology() -> None:
    phase = ExercisePhase(
        exercise_id="squat",
        phase_id="standing",
        entered_at_ms=100,
        sequence_index=0,
    )
    result = AnalysisResult(frame_timestamp_ms=100, phase=phase)

    assert result.phase is phase
    with pytest.raises(ValueError, match="after the analyzed frame"):
        AnalysisResult(frame_timestamp_ms=99, phase=phase)
    with pytest.raises(ValueError, match="end_to_end_latency_ms"):
        AnalysisResult(frame_timestamp_ms=100, end_to_end_latency_ms=-1)
    with pytest.raises(ValueError, match="confidence"):
        ExercisePhase(
            exercise_id="squat",
            phase_id="standing",
            entered_at_ms=0,
            sequence_index=0,
            confidence=1.1,
        )


@pytest.mark.parametrize(
    ("kwargs", "message"),
    [
        ({"exercise_id": ""}, "exercise_id"),
        ({"phase_id": ""}, "phase_id"),
        ({"entered_at_ms": -1}, "entered_at_ms"),
        ({"sequence_index": -1}, "sequence_index"),
    ],
)
def test_phase_rejects_invalid_data(kwargs: dict[str, object], message: str) -> None:
    defaults: dict[str, object] = {
        "exercise_id": "squat",
        "phase_id": "standing",
        "entered_at_ms": 0,
        "sequence_index": 0,
    }
    with pytest.raises((TypeError, ValueError), match=message):
        ExercisePhase(**(defaults | kwargs))  # type: ignore[arg-type]


def test_analysis_result_copies_sequences_and_validates_timestamp() -> None:
    metrics: list[object] = []
    events: list[object] = []
    result = AnalysisResult(
        frame_timestamp_ms=0,
        metrics=metrics,  # type: ignore[arg-type]
        events=events,  # type: ignore[arg-type]
    )
    metrics.append(object())
    events.append(object())

    assert result.metrics == ()
    assert result.events == ()
    with pytest.raises(ValueError, match="frame_timestamp_ms"):
        AnalysisResult(frame_timestamp_ms=-1)


def test_analyzer_protocol_supports_structural_implementations() -> None:
    class StubAnalyzer:
        @property
        def definition(self) -> ExerciseDefinition:
            return make_definition()

        def process(self, frame: PoseFrame) -> AnalysisResult:
            return AnalysisResult(frame_timestamp_ms=frame.timestamp_ms)

        def reset(self) -> None:
            return None

    analyzer = StubAnalyzer()

    assert isinstance(analyzer, ExerciseAnalyzer)
    assert analyzer.process(PoseFrame(timestamp_ms=0, landmarks={})).events == ()
