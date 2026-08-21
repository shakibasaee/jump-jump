# Phase 10 - Push-up vertical slice

Phase 10 adds push-up as the first new exercise after the reference-media
foundation. It tests horizontal-body pose, a different camera protocol, partial
occlusion, trunk alignment, and a new phase graph.

## Protocol

The initial protocol supports a side or validated oblique view and phases
`ready`, `descending`, `bottom`, `ascending`, and `locked_out`. The first
observable errors are insufficient depth, hip sag/pike, incomplete lockout, and
high-confidence bilateral timing differences. Unsupported views must abstain.

## Delivery shape

Push-up requires its own definition, plugin components, analyzer, regression
traces, demonstration, reference artifact, and real-video benchmark. It must
enter the UI through the Phase 9 catalog and must not add a push-up branch to
shared frontend or application code.

## Exit evidence

Report participant-disjoint rep-count, phase, invalid-trial, form-error,
abstention, and latency metrics. Synthetic landmarks remain regression tests,
not evidence of real-world accuracy. See [TODO.md](../TODO.md) for tasks.

## Current implementation boundary

The first slice includes the plugin, strict side/oblique protocol, local owned
reference diagram, full-body landmark gate, deterministic phase/rep regression,
and low-confidence abstention. It does not claim camera-viewpoint
classification: front-only rejection must be connected to a validated
camera-quality classifier. Likewise, pilot-video collection and frozen
participant-disjoint metrics remain required release evidence; they are not
substituted with synthetic fixtures.
