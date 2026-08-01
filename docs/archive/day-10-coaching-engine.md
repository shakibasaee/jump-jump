# Day 10 — Real-Time Coaching Rule Engine

**Status:** Complete  
**Date:** 2026-07-30

## Delivered

- Declarative coaching rules embedded in versioned exercise TOML.
- Reusable comparison engine for `gt`, `gte`, `lt`, and `lte` conditions.
- Optional phase filters and multi-condition rules.
- Persistent-fault debounce through `minimum_duration_ms`.
- Per-rule cooldowns that prevent feedback spam.
- Deterministic selection by severity, priority, then rule identifier.
- Configurable maximum feedback events per frame.
- Metric context attached to every feedback event for observability.
- Analyzer decorator that adds coaching without modifying exercise analyzers.
- Reset and chronology handling for stateful real-time sessions.
- Initial squat and vertical-jump coaching rule sets.

## Runtime flow

```text
PoseFrame -> ExerciseAnalyzer -> AnalysisResult -> FeedbackRuleEngine
                                      |                    |
                                      +---- metrics --------+
                                      |
                                      +-> Coached AnalysisResult
                                          (rep + feedback events)
```

The coaching layer depends only on stable domain results and exercise
configuration. Adding or tuning a cue does not require changing squat, jump, or
future exercise analyzer code.

## Initial rules

Squat feedback covers excessive torso lean, bilateral knee asymmetry, and a
prolonged shallow eccentric phase. Vertical-jump feedback responds to a low
completed-jump score. Thresholds are configurable engineering defaults and are
not clinical diagnoses.

## Day 11 readiness

Feedback and repetition events now share a stable output stream that can feed a
session coordinator, persistence adapter, API, or UI without coupling those
layers to pose estimation or exercise-specific state machines.
