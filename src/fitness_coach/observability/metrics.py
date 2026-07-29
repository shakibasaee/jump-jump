"""Thread-safe process-local HTTP metrics."""

from dataclasses import dataclass
from threading import Lock
from types import MappingProxyType
from collections.abc import Mapping


@dataclass(frozen=True, slots=True, kw_only=True)
class MetricsSnapshot:
    """Point-in-time operational counters safe for external serialization."""

    requests_total: int
    requests_in_flight: int
    average_duration_ms: float
    maximum_duration_ms: float
    responses_by_status: Mapping[str, int]

    def __post_init__(self) -> None:
        object.__setattr__(
            self,
            "responses_by_status",
            MappingProxyType(dict(self.responses_by_status)),
        )


class OperationalMetrics:
    """Collect bounded aggregate request metrics without retaining request data."""

    def __init__(self) -> None:
        self._lock = Lock()
        self._requests_total = 0
        self._requests_in_flight = 0
        self._total_duration_ms = 0.0
        self._maximum_duration_ms = 0.0
        self._responses_by_status: dict[str, int] = {}

    def request_started(self) -> None:
        with self._lock:
            self._requests_total += 1
            self._requests_in_flight += 1

    def request_finished(self, *, status_code: int, duration_ms: float) -> None:
        if duration_ms < 0:
            raise ValueError("duration_ms must be non-negative")
        status_family = f"{status_code // 100}xx"
        with self._lock:
            if self._requests_in_flight < 1:
                raise RuntimeError("no request is in flight")
            self._requests_in_flight -= 1
            self._total_duration_ms += duration_ms
            self._maximum_duration_ms = max(self._maximum_duration_ms, duration_ms)
            self._responses_by_status[status_family] = (
                self._responses_by_status.get(status_family, 0) + 1
            )

    def snapshot(self) -> MetricsSnapshot:
        with self._lock:
            completed = self._requests_total - self._requests_in_flight
            average = 0.0 if completed == 0 else self._total_duration_ms / completed
            return MetricsSnapshot(
                requests_total=self._requests_total,
                requests_in_flight=self._requests_in_flight,
                average_duration_ms=average,
                maximum_duration_ms=self._maximum_duration_ms,
                responses_by_status=self._responses_by_status,
            )
