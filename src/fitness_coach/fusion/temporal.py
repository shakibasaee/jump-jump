"""Clock-offset-aware alignment without pretending unsynchronized data agree."""

from __future__ import annotations

from collections import defaultdict, deque
from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum
from threading import Lock
from types import MappingProxyType


class SensorKind(StrEnum):
    PHONE_CAMERA = "phone_camera"
    SMARTWATCH_IMU = "smartwatch_imu"
    DEPTH_CAMERA = "depth_camera"
    SECOND_PHONE = "second_phone"
    JUMP_MAT = "jump_mat"
    FORCE_SENSOR = "force_sensor"


@dataclass(frozen=True, slots=True, kw_only=True)
class SensorSample:
    source_id: str
    kind: SensorKind
    timestamp_ms: int
    sequence_number: int
    values: Mapping[str, float]
    confidence: float = 1

    def __post_init__(self) -> None:
        if (
            not self.source_id.strip()
            or self.timestamp_ms < 0
            or self.sequence_number < 0
        ):
            raise ValueError("sensor identity and timestamps must be valid")
        if not 0 <= self.confidence <= 1 or not self.values:
            raise ValueError("sensor values and bounded confidence are required")
        object.__setattr__(self, "values", MappingProxyType(dict(self.values)))


@dataclass(frozen=True, slots=True, kw_only=True)
class FusionWindow:
    reference_timestamp_ms: int
    samples: Mapping[SensorKind, SensorSample]
    missing: tuple[SensorKind, ...]
    maximum_skew_ms: int
    confidence: float

    def __post_init__(self) -> None:
        object.__setattr__(self, "samples", MappingProxyType(dict(self.samples)))


class TemporalFusionBuffer:
    """Align nearest samples after applying explicitly calibrated clock offsets."""

    def __init__(self, *, tolerance_ms: int = 30, capacity_per_source: int = 300):
        if tolerance_ms < 0 or capacity_per_source < 2:
            raise ValueError("fusion buffer settings are invalid")
        self._tolerance_ms = tolerance_ms
        self._capacity = capacity_per_source
        self._samples: dict[str, deque[SensorSample]] = defaultdict(
            lambda: deque(maxlen=self._capacity)
        )
        self._offsets: dict[str, int] = {}
        self._last_sequence: dict[str, int] = {}
        self._lock = Lock()

    def set_clock_offset(self, source_id: str, offset_ms: int) -> None:
        if not source_id.strip():
            raise ValueError("source_id cannot be empty")
        with self._lock:
            self._offsets[source_id] = offset_ms

    def append(self, sample: SensorSample) -> None:
        with self._lock:
            previous = self._last_sequence.get(sample.source_id)
            if previous is not None and sample.sequence_number <= previous:
                raise ValueError("sensor sequence numbers must increase")
            self._last_sequence[sample.source_id] = sample.sequence_number
            self._samples[sample.source_id].append(sample)

    def align(
        self,
        reference_timestamp_ms: int,
        required: tuple[SensorKind, ...],
    ) -> FusionWindow:
        selected: dict[SensorKind, SensorSample] = {}
        skews: list[int] = []
        with self._lock:
            all_samples = tuple(
                sample for source in self._samples.values() for sample in source
            )
            offsets = dict(self._offsets)
        for kind in required:
            candidates = tuple(sample for sample in all_samples if sample.kind is kind)
            if not candidates:
                continue
            nearest = min(
                candidates,
                key=lambda item: abs(
                    item.timestamp_ms
                    + offsets.get(item.source_id, 0)
                    - reference_timestamp_ms
                ),
            )
            skew = abs(
                nearest.timestamp_ms
                + offsets.get(nearest.source_id, 0)
                - reference_timestamp_ms
            )
            if skew <= self._tolerance_ms:
                selected[kind] = nearest
                skews.append(skew)
        missing = tuple(kind for kind in required if kind not in selected)
        confidence = (
            0
            if not selected
            else sum(item.confidence for item in selected.values()) / len(required)
        )
        return FusionWindow(
            reference_timestamp_ms=reference_timestamp_ms,
            samples=selected,
            missing=missing,
            maximum_skew_ms=max(skews, default=0),
            confidence=confidence,
        )
