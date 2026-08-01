# Day 14 — Observability, Regression, and Performance Hardening

**Status:** Complete  
**Date:** 2026-07-30

## Delivered

- Validated or generated request correlation IDs.
- Structured access logs with method, path, status, and duration.
- Slow-request warning threshold.
- Thread-safe request, latency, in-flight, and status-family metrics.
- Operational JSON metrics endpoint.
- Trusted-host enforcement and bounded request bodies.
- `nosniff` and clickjacking protection response headers.
- Configurable graceful server shutdown.
- Dependency-free latency benchmark harness with median, p95, maximum, and throughput.
- Executable canonical squat benchmark and generous CI regression budget.
- Reviewable JSON regression scenarios for squat and vertical jump behavior.
- Readiness metadata that confirms registered exercise availability.

## Operational endpoints

```text
GET /health/live
GET /health/ready
GET /internal/metrics
```

The metrics collector stores only bounded aggregates and never retains request
bodies, landmarks, or user information. It is intentionally process-local; a
multi-worker production deployment should export equivalent measurements to a
shared OpenTelemetry or Prometheus backend.

## Safety defaults

- Bind to loopback unless explicitly configured otherwise.
- Accept requests only for configured trusted hosts.
- Reject declared bodies larger than one megabyte by default.
- Never log pose payloads or landmark coordinates.
- Generate correlation IDs when an incoming identifier is missing or unsafe.
- Allow ten seconds for graceful shutdown by default.

## Regression strategy

Human-readable JSON fixtures lock the expected phase sequence, repetition
count, timing, ROM, and score for canonical squat and jump cycles. Threshold
changes that alter behavior must therefore update a reviewable fixture rather
than silently changing production outcomes.

Run the analyzer benchmark independently from ML inference with:

```powershell
.venv\Scripts\python.exe benchmarks\benchmark_squat.py --iterations 10000
```

This benchmark measures landmark-domain construction and squat analysis. Camera
capture and MediaPipe inference must be benchmarked separately on each target
device because those results depend on the model, resolution, CPU/GPU, and
driver stack.

## Day 15 readiness

The system now has production-oriented runtime boundaries and evidence for
correctness. Day 15 can perform the final architecture review, package audit,
security and deployment checklist, updated project documentation, and release
candidate verification.
