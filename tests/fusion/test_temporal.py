"""Multi-sensor timestamp alignment tests."""

import pytest

from fitness_coach.fusion import (
    SensorKind,
    SensorSample,
    TemporalFusionBuffer,
)


def sample(
    source: str,
    kind: SensorKind,
    timestamp: int,
    sequence: int,
    confidence: float = 1,
) -> SensorSample:
    return SensorSample(
        source_id=source,
        kind=kind,
        timestamp_ms=timestamp,
        sequence_number=sequence,
        values={"value": 1.0},
        confidence=confidence,
    )


def test_fusion_aligns_clock_offsets_and_reports_missing_sources() -> None:
    buffer = TemporalFusionBuffer(tolerance_ms=10)
    buffer.set_clock_offset("watch", -20)
    buffer.append(sample("phone", SensorKind.PHONE_CAMERA, 100, 1))
    buffer.append(sample("watch", SensorKind.SMARTWATCH_IMU, 120, 1, 0.8))

    window = buffer.align(
        100,
        (
            SensorKind.PHONE_CAMERA,
            SensorKind.SMARTWATCH_IMU,
            SensorKind.JUMP_MAT,
        ),
    )
    assert set(window.samples) == {
        SensorKind.PHONE_CAMERA,
        SensorKind.SMARTWATCH_IMU,
    }
    assert window.missing == (SensorKind.JUMP_MAT,)
    assert window.maximum_skew_ms == 0
    assert window.confidence == pytest.approx(0.6)


def test_fusion_rejects_nonmonotonic_sequences_and_bad_configuration() -> None:
    buffer = TemporalFusionBuffer()
    buffer.append(sample("watch", SensorKind.SMARTWATCH_IMU, 1, 2))
    with pytest.raises(ValueError, match="increase"):
        buffer.append(sample("watch", SensorKind.SMARTWATCH_IMU, 2, 2))
    with pytest.raises(ValueError):
        buffer.set_clock_offset(" ", 0)
    with pytest.raises(ValueError):
        TemporalFusionBuffer(capacity_per_source=1)
