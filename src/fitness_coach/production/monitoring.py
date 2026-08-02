"""Bounded data-quality/drift windows, alerts, and Prometheus rendering."""

from __future__ import annotations

import math
import statistics
from collections import Counter, deque
from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum
from threading import Lock


@dataclass(frozen=True, slots=True, kw_only=True)
class DataQualitySample:
    landmark_coverage: float
    mean_confidence: float
    abstained: bool
    camera_valid: bool
    tracking_failure: bool

    def __post_init__(self) -> None:
        if not 0 <= self.landmark_coverage <= 1 or not 0 <= self.mean_confidence <= 1:
            raise ValueError("coverage and confidence must be between zero and one")


@dataclass(frozen=True, slots=True, kw_only=True)
class DataQualitySnapshot:
    samples: int
    mean_landmark_coverage: float
    mean_confidence: float
    abstention_rate: float
    invalid_camera_rate: float
    tracking_failure_rate: float


class DataQualityMonitor:
    def __init__(self, *, window_size: int = 1000) -> None:
        if window_size < 10:
            raise ValueError("window_size must be at least 10")
        self._samples: deque[DataQualitySample] = deque(maxlen=window_size)
        self._lock = Lock()

    def observe(self, sample: DataQualitySample) -> None:
        with self._lock:
            self._samples.append(sample)

    def snapshot(self) -> DataQualitySnapshot:
        with self._lock:
            samples = tuple(self._samples)
        if not samples:
            return DataQualitySnapshot(
                samples=0,
                mean_landmark_coverage=0,
                mean_confidence=0,
                abstention_rate=0,
                invalid_camera_rate=0,
                tracking_failure_rate=0,
            )
        count = len(samples)
        return DataQualitySnapshot(
            samples=count,
            mean_landmark_coverage=statistics.fmean(
                item.landmark_coverage for item in samples
            ),
            mean_confidence=statistics.fmean(item.mean_confidence for item in samples),
            abstention_rate=sum(item.abstained for item in samples) / count,
            invalid_camera_rate=sum(not item.camera_valid for item in samples) / count,
            tracking_failure_rate=(
                sum(item.tracking_failure for item in samples) / count
            ),
        )


@dataclass(frozen=True, slots=True, kw_only=True)
class DriftReference:
    means: Mapping[str, float]
    standard_deviations: Mapping[str, float]
    minimum_samples: int = 100


@dataclass(frozen=True, slots=True, kw_only=True)
class DriftReport:
    samples: int
    shifted_features: tuple[str, ...]
    maximum_standardized_shift: float
    drifted: bool


class DriftMonitor:
    """Detect mean shifts against frozen references; retain no raw samples."""

    def __init__(
        self,
        reference: DriftReference,
        *,
        standardized_shift_threshold: float = 1.0,
        window_size: int = 1000,
    ) -> None:
        if standardized_shift_threshold <= 0:
            raise ValueError("standardized_shift_threshold must be positive")
        if set(reference.means) != set(reference.standard_deviations):
            raise ValueError("drift reference mean and deviation keys must match")
        self._reference = reference
        self._threshold = standardized_shift_threshold
        self._values: dict[str, deque[float]] = {
            name: deque(maxlen=window_size) for name in reference.means
        }
        self._lock = Lock()

    def observe(self, features: Mapping[str, float]) -> None:
        with self._lock:
            for name, values in self._values.items():
                value = features.get(name)
                if value is not None and math.isfinite(value):
                    values.append(value)

    def report(self) -> DriftReport:
        shifts: dict[str, float] = {}
        with self._lock:
            samples = min((len(values) for values in self._values.values()), default=0)
            if samples >= self._reference.minimum_samples:
                for name, values in self._values.items():
                    deviation = self._reference.standard_deviations[name]
                    denominator = max(abs(deviation), 1e-9)
                    shifts[name] = abs(
                        statistics.fmean(values) - self._reference.means[name]
                    ) / denominator
        shifted = tuple(
            sorted(
                name for name, value in shifts.items() if value >= self._threshold
            )
        )
        maximum = max(shifts.values(), default=0.0)
        return DriftReport(
            samples=samples,
            shifted_features=shifted,
            maximum_standardized_shift=maximum,
            drifted=bool(shifted),
        )


class AlertSeverity(StrEnum):
    WARNING = "warning"
    CRITICAL = "critical"


@dataclass(frozen=True, slots=True, kw_only=True)
class AlertRule:
    rule_id: str
    metric: str
    threshold: float
    severity: AlertSeverity
    comparison: str = "greater_than"

    def __post_init__(self) -> None:
        if self.comparison not in {"greater_than", "less_than"}:
            raise ValueError("comparison must be greater_than or less_than")


@dataclass(frozen=True, slots=True, kw_only=True)
class OperationalAlert:
    rule_id: str
    metric: str
    observed_value: float
    threshold: float
    severity: AlertSeverity


def evaluate_alerts(
    values: Mapping[str, float], rules: tuple[AlertRule, ...]
) -> tuple[OperationalAlert, ...]:
    alerts: list[OperationalAlert] = []
    for rule in rules:
        observed = values.get(rule.metric)
        if observed is None:
            continue
        triggered = (
            observed > rule.threshold
            if rule.comparison == "greater_than"
            else observed < rule.threshold
        )
        if triggered:
            alerts.append(
                OperationalAlert(
                    rule_id=rule.rule_id,
                    metric=rule.metric,
                    observed_value=observed,
                    threshold=rule.threshold,
                    severity=rule.severity,
                )
            )
    return tuple(alerts)


class ProductionCounters:
    def __init__(self) -> None:
        self._counter: Counter[str] = Counter()
        self._gauges: dict[str, float] = {}
        self._lock = Lock()

    def increment(self, name: str, amount: int = 1) -> None:
        if amount < 0:
            raise ValueError("counter increments cannot be negative")
        with self._lock:
            self._counter[name] += amount

    def gauge(self, name: str, value: float) -> None:
        if not math.isfinite(value):
            raise ValueError("gauge value must be finite")
        with self._lock:
            self._gauges[name] = value

    def snapshot(self) -> dict[str, float]:
        with self._lock:
            return {**self._counter, **self._gauges}

    def prometheus(self) -> str:
        lines = []
        for name, value in sorted(self.snapshot().items()):
            safe_name = "fitness_coach_" + "".join(
                character if character.isalnum() or character == "_" else "_"
                for character in name
            )
            lines.append(f"# TYPE {safe_name} gauge")
            lines.append(f"{safe_name} {value}")
        return "\n".join(lines) + ("\n" if lines else "")
