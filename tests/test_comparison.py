from fitness_coach.comparison import compare_repetition, constrained_dtw
from fitness_coach.reference_motion import (
    PhaseMarker,
    ReferenceFrame,
    ReferenceMotion,
    ReferencePoint,
)
from tests.test_reference_motion import payload


def frame(timestamp: int, x: float) -> ReferenceFrame:
    return ReferenceFrame(
        timestamp_ms=timestamp,
        landmarks={
            "left_hip": ReferencePoint(x=x, y=0.5, z=0, confidence=1),
            "left_shoulder": ReferencePoint(x=x, y=0.3, z=0, confidence=1),
        },
    )


def artifact() -> ReferenceMotion:
    data = payload()
    data["frames"] = [frame(0, 0.5).model_dump(), frame(100, 0.5).model_dump()]
    data["phases"] = [
        {"phase_id": "ready", "start_ms": 0, "end_ms": 50},
        {"phase_id": "bottom", "start_ms": 50, "end_ms": 100},
    ]
    return ReferenceMotion.model_validate(data)


def test_dtw_aligns_different_tempos() -> None:
    reference = artifact()
    pairs = constrained_dtw(
        (frame(0, 0.5), frame(40, 0.5), frame(100, 0.5)),
        reference.frames,
        user_phases=(
            PhaseMarker(phase_id="ready", start_ms=0, end_ms=20),
            PhaseMarker(phase_id="bottom", start_ms=20, end_ms=100),
        ),
        reference_phases=reference.phases,
    )
    assert pairs
    for user_index, reference_index in pairs:
        assert (user_index == 0) == (reference_index == 0)


def test_dtw_rejects_missing_or_out_of_order_phases() -> None:
    reference = artifact()
    assert not constrained_dtw(
        (frame(0, 0.5), frame(100, 0.5)),
        reference.frames,
        user_phases=(
            PhaseMarker(phase_id="bottom", start_ms=0, end_ms=50),
            PhaseMarker(phase_id="ready", start_ms=50, end_ms=100),
        ),
        reference_phases=reference.phases,
    )
    assert not constrained_dtw(
        (frame(0, 0.5), frame(100, 0.5)),
        reference.frames,
        user_phases=(PhaseMarker(phase_id="ready", start_ms=0, end_ms=100),),
        reference_phases=reference.phases,
    )


def test_comparison_abstains_when_user_pose_is_not_compatible() -> None:
    result = compare_repetition(
        (
            ReferenceFrame(
                timestamp_ms=0,
                landmarks={"nose": ReferencePoint(x=0.5, y=0.5, z=0, confidence=1)},
            ),
        ),
        artifact(),
        user_phases=(PhaseMarker(phase_id="ready", start_ms=0, end_ms=1),),
    )
    assert result.abstention_reason == "incompatible_or_low_confidence"
