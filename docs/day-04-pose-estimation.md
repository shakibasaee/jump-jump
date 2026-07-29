# Day 4 — Pose Estimation Boundary

**Status:** Complete  
**Date:** 2026-07-29

## Delivered

- Borrowed RGB `ImageFrame` input contract with validated shape, dtype, source,
  and timestamp.
- Runtime-checkable `PoseEstimator` strategy protocol.
- Discoverable `EstimatorCapabilities`.
- Explicit closed-estimator, timestamp, and inference error taxonomy.
- Deterministic `FakePoseEstimator` for downstream development and tests.
- Synchronous MediaPipe Tasks VIDEO-mode adapter.
- Complete 33-landmark mapping to canonical domain names.
- Empty and multi-pose result handling.
- Strict monotonic timestamp enforcement.
- Idempotent native-resource lifecycle and context-manager support.
- Validated model and confidence configuration.

## Boundary rules

- MediaPipe objects never leave `fitness_coach.pose.mediapipe`.
- Image arrays never enter the domain package.
- Estimator output is always an immutable tuple of canonical `PoseFrame` values.
- No pose is represented by an empty tuple, not by fabricated landmarks.
- The model must already exist locally; the adapter does not perform hidden
  network downloads.
- Backend exceptions are chained into stable application exceptions.

## Dependency decision

MediaPipe is pinned to `0.10.21` for this sprint because it publishes a Windows
x64 CPython 3.12 wheel. Newer MediaPipe releases must not be adopted until their
target-platform wheel matrix and adapter regression suite are verified.

NumPy is a direct dependency because `ImageFrame` explicitly uses its array and
typing contracts. NumPy remains outside the domain layer.

## Current limitations

- The adapter returns normalized image coordinates only. World landmarks can be
  added through an explicit paired-result design after their semantics are
  validated.
- MediaPipe pose indices are labeled `primary`, `pose-1`, and so on; these are
  not stable cross-frame person identities.
- Camera and video decoding are not part of the estimator. Frame sources belong
  to the pipeline/application layer.
- Automated tests use an injected fake MediaPipe task. A real model smoke test
  requires a separately provisioned `.task` artifact.

## Day 5 readiness

Day 5 can build confidence policies, required-landmark gates, normalization,
midpoints, smoothing, and tracking-loss handling entirely against canonical
`PoseFrame` values.

