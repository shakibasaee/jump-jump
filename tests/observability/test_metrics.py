"""Tests for bounded process-local metrics aggregation."""

import pytest

from fitness_coach.observability import OperationalMetrics


def test_metrics_track_concurrency_latency_and_status_families() -> None:
    metrics = OperationalMetrics()
    metrics.request_started()
    metrics.request_started()
    assert metrics.snapshot().requests_in_flight == 2

    metrics.request_finished(status_code=200, duration_ms=10)
    metrics.request_finished(status_code=404, duration_ms=30)
    snapshot = metrics.snapshot()

    assert snapshot.requests_total == 2
    assert snapshot.requests_in_flight == 0
    assert snapshot.average_duration_ms == 20
    assert snapshot.maximum_duration_ms == 30
    assert snapshot.responses_by_status == {"2xx": 1, "4xx": 1}
    with pytest.raises(TypeError):
        snapshot.responses_by_status["5xx"] = 1


def test_metrics_reject_invalid_completion() -> None:
    metrics = OperationalMetrics()
    with pytest.raises(ValueError, match="non-negative"):
        metrics.request_finished(status_code=200, duration_ms=-1)
    with pytest.raises(RuntimeError, match="in flight"):
        metrics.request_finished(status_code=200, duration_ms=1)
