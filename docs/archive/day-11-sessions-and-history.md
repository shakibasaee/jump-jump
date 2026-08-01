# Day 11 — Sessions, Sets, and Performance History

**Status:** Complete  
**Date:** 2026-07-30

## Delivered

- Explicit idle, active, and completed session lifecycle.
- Reusable session coordinator around any exercise analyzer.
- Automatic set boundaries based on configurable inter-repetition rest time.
- Immutable completed-session and per-set records.
- Compact aggregation of repetition duration, cadence, scores, and feedback.
- Storage protocol independent of database technology.
- Thread-safe in-memory storage adapter with duplicate protection.
- Chronological history queries with exercise filtering.
- Session abort behavior that never writes partial history.
- End-to-end coverage using the coached squat analyzer.

## Runtime flow

```text
PoseFrame -> Coached ExerciseAnalyzer -> AnalysisResult
                                             |
                                             v
                                     SessionCoordinator
                                      | reps / feedback
                                      | set boundaries
                                      v
                                      SessionRecord
                                             |
                                             v
                                         SessionStore
```

The coordinator stores compact aggregates rather than every live pose metric.
Raw telemetry can later be routed to a dedicated time-series adapter without
inflating the core session record.

## Set detection

Repetitions remain in the same set until the gap between completed repetition
events reaches `rest_after_ms`. The next repetition starts a new set. Finishing
a session closes any active set; sessions with no completed repetitions contain
zero sets.

## Persistence boundary

`SessionStore` exposes save, lookup, and filtered history operations. The
in-memory implementation is suitable for tests and local composition. A SQL or
cloud adapter can implement the same protocol without changing analyzers,
coaching, or session coordination.

## Day 12 readiness

The application now has stable pose, analysis, feedback, session, and storage
boundaries. Day 12 can expose them through a composition root and API-facing
service without leaking exercise-specific implementation details.
