"""Small dependency-free latency benchmark harness."""

import math
import statistics
from collections.abc import Callable
from dataclasses import dataclass
from time import perf_counter_ns


@dataclass(frozen=True, slots=True, kw_only=True)
class BenchmarkResult:
    iterations: int
    median_ms: float
    p95_ms: float
    maximum_ms: float
    operations_per_second: float


def benchmark_operation(
    operation: Callable[[int], object],
    *,
    iterations: int = 1000,
    warmup: int = 50,
    clock: Callable[[], int] = perf_counter_ns,
) -> BenchmarkResult:
    """Measure per-operation latency after unrecorded warmup iterations."""

    if iterations < 1:
        raise ValueError("iterations must be at least 1")
    if warmup < 0:
        raise ValueError("warmup must be non-negative")
    for index in range(warmup):
        operation(index)

    durations_ms: list[float] = []
    for index in range(iterations):
        started_ns = clock()
        operation(index + warmup)
        elapsed_ns = clock() - started_ns
        if elapsed_ns < 0:
            raise ValueError("benchmark clock must be monotonic")
        durations_ms.append(elapsed_ns / 1_000_000)

    ordered = sorted(durations_ms)
    p95_index = max(0, math.ceil(len(ordered) * 0.95) - 1)
    total_seconds = sum(durations_ms) / 1000
    throughput = math.inf if total_seconds == 0 else iterations / total_seconds
    return BenchmarkResult(
        iterations=iterations,
        median_ms=statistics.median(ordered),
        p95_ms=ordered[p95_index],
        maximum_ms=ordered[-1],
        operations_per_second=throughput,
    )
