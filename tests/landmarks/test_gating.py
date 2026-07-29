"""Tests for required-landmark confidence gating."""

import pytest

from fitness_coach.domain import Landmark, LandmarkName, PoseFrame
from fitness_coach.landmarks import LandmarkGate, LandmarkGatePolicy, LandmarkGateResult


REQUIRED = frozenset({LandmarkName.LEFT_HIP, LandmarkName.RIGHT_HIP})


def pose(*landmarks: Landmark) -> PoseFrame:
    return PoseFrame(timestamp_ms=0, landmarks={item.name: item for item in landmarks})


def point(
    name: LandmarkName, *, visibility: float = 1.0, presence: float = 1.0
) -> Landmark:
    return Landmark(
        name=name,
        x=0,
        y=0,
        visibility=visibility,
        presence=presence,
    )


def test_gate_accepts_complete_confident_pose() -> None:
    gate = LandmarkGate(LandmarkGatePolicy(required_landmarks=REQUIRED))

    result = gate.evaluate(
        pose(point(LandmarkName.LEFT_HIP), point(LandmarkName.RIGHT_HIP))
    )

    assert result.accepted
    assert not result.missing


def test_gate_reports_every_rejection_reason() -> None:
    gate = LandmarkGate(
        LandmarkGatePolicy(
            required_landmarks=REQUIRED | {LandmarkName.LEFT_KNEE},
            minimum_visibility=0.7,
            minimum_presence=0.8,
        )
    )
    result = gate.evaluate(
        pose(
            point(LandmarkName.LEFT_HIP, visibility=0.6),
            point(LandmarkName.RIGHT_HIP, presence=0.7),
        )
    )

    assert not result.accepted
    assert result.missing == {LandmarkName.LEFT_KNEE}
    assert result.low_visibility == {LandmarkName.LEFT_HIP}
    assert result.low_presence == {LandmarkName.RIGHT_HIP}


def test_gate_policy_and_result_validate_consistency() -> None:
    with pytest.raises(ValueError, match="required_landmarks"):
        LandmarkGatePolicy(required_landmarks=frozenset())
    with pytest.raises(ValueError, match="minimum_visibility"):
        LandmarkGatePolicy(required_landmarks=REQUIRED, minimum_visibility=-1)
    with pytest.raises(ValueError, match="minimum_presence"):
        LandmarkGatePolicy(required_landmarks=REQUIRED, minimum_presence=2)
    with pytest.raises(ValueError, match="inverse"):
        LandmarkGateResult(accepted=True, missing=REQUIRED)
    with pytest.raises(ValueError, match="inverse"):
        LandmarkGateResult(accepted=False)

