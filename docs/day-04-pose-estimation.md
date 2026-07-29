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

MediaPipe is an optional backend extra, installed with
`uv sync --extra mediapipe`. It is pinned to `0.10.21` for this sprint because
that release publishes a Windows x64 CPython 3.12 wheel. Newer MediaPipe
releases must not be adopted until their target-platform wheel matrix and
adapter regression suite are verified. Keeping it optional prevents its large
JAX, SciPy, and OpenCV dependency tree from burdening non-MediaPipe deployments.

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
- Automated tests use an injected fake MediaPipe task. The local runtime smoke
  test additionally loaded the official lite model and processed a synthetic
  RGB frame; webcam/video validation remains an application-layer concern once
  frame sources are introduced.

## Runtime verification

The optional backend was verified locally with:

- MediaPipe `0.10.21`.
- JAXLIB `0.7.1`.
- Google `pose_landmarker_lite`, float16 version 1.
- Model SHA-256:
  `59929E1D1EE95287735DDD833B19CF4AC46D29BC7AFDDBBF6753C459690D574A`.
- A 256×256 black RGB frame in VIDEO mode at timestamp zero.
- Successful zero-pose response and native-resource cleanup.

The model is stored under the ignored `models/` directory and is not committed.

## Day 5 readiness

Day 5 can build confidence policies, required-landmark gates, normalization,
midpoints, smoothing, and tracking-loss handling entirely against canonical
`PoseFrame` values.
