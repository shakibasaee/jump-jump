"""Reproducible callable benchmarks for browser, mobile, desktop, and Jetson."""

from __future__ import annotations

import platform
import statistics
import time
import tracemalloc
from collections.abc import Callable
from dataclasses import dataclass
from enum import StrEnum
from typing import TypeVar

InputT = TypeVar("InputT")


class EdgeTarget(StrEnum):
    BROWSER = "browser"
    ANDROID = "android"
    IOS = "ios"
    DESKTOP = "desktop"
    JETSON = "jetson"


@dataclass(frozen=True, slots=True, kw_only=True)
class EdgeBenchmarkReport:
    target: EdgeTarget
    runtime: str
    samples: int
    warmup_samples: int
    median_latency_ms: float
    p95_latency_ms: float
    throughput_fps: float
    peak_python_memory_bytes: int
    model_version: str
    precision: str


def benchmark_callable(
    operation: Callable[[InputT], object],
    sample: InputT,
    *,
    target: EdgeTarget,
    model_version: str,
    precision: str,
    samples: int = 100,
    warmup_samples: int = 10,
) -> EdgeBenchmarkReport:
    """Measure one already-configured runtime without hiding transfer costs."""

    if samples < 2 or warmup_samples < 0:
        raise ValueError("samples must be >= 2 and warmup_samples non-negative")
    for _ in range(warmup_samples):
        operation(sample)
    latencies: list[float] = []
    tracemalloc.start()
    try:
        for _ in range(samples):
            started = time.perf_counter_ns()
            operation(sample)
            latencies.append((time.perf_counter_ns() - started) / 1_000_000)
        _, peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
    ordered = sorted(latencies)
    p95_index = min(len(ordered) - 1, int(len(ordered) * 0.95))
    mean_ms = statistics.fmean(latencies)
    return EdgeBenchmarkReport(
        target=target,
        runtime=f"{platform.system()}-{platform.machine()}",
        samples=samples,
        warmup_samples=warmup_samples,
        median_latency_ms=statistics.median(latencies),
        p95_latency_ms=ordered[p95_index],
        throughput_fps=1000 / mean_ms if mean_ms > 0 else float("inf"),
        peak_python_memory_bytes=peak,
        model_version=model_version,
        precision=precision,
    )
