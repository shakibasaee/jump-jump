"""Deterministic tests for the latency benchmark harness."""

import math

import pytest

from fitness_coach.evaluation import benchmark_operation


class FakeClock:
    def __init__(self, values: list[int]) -> None:
        self._values = iter(values)

    def __call__(self) -> int:
        return next(self._values)


def test_benchmark_calculates_latency_percentiles_and_throughput() -> None:
    result = benchmark_operation(
        lambda _: None,
        iterations=4,
        warmup=1,
        clock=FakeClock([0, 1_000_000, 0, 2_000_000, 0, 3_000_000, 0, 4_000_000]),
    )

    assert result.iterations == 4
    assert result.median_ms == 2.5
    assert result.p95_ms == 4
    assert result.maximum_ms == 4
    assert result.operations_per_second == 400


def test_benchmark_handles_zero_time_and_rejects_invalid_inputs() -> None:
    zero = benchmark_operation(
        lambda _: None, iterations=1, warmup=0, clock=FakeClock([0, 0])
    )
    assert math.isinf(zero.operations_per_second)

    with pytest.raises(ValueError, match="iterations"):
        benchmark_operation(lambda _: None, iterations=0)
    with pytest.raises(ValueError, match="warmup"):
        benchmark_operation(lambda _: None, warmup=-1)
    with pytest.raises(ValueError, match="monotonic"):
        benchmark_operation(
            lambda _: None, iterations=1, warmup=0, clock=FakeClock([2, 1])
        )
