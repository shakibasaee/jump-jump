# Day 3 — Domain Contracts

**Status:** Complete  
**Date:** 2026-07-29

## Objective

Define the stable, framework-independent language used between inference,
biomechanics, exercise analysis, coaching, storage, and presentation layers.

## Delivered contracts

- Canonical anatomical `LandmarkName` vocabulary.
- Immutable `Landmark` values with visibility and presence confidence.
- Immutable `PoseFrame` with track identity, timestamp, coordinate space,
  required-landmark access, and confidence filtering.
- Explicit `MissingLandmarksError` domain failure.
- Extensible `MetricValue` with units, side, timestamp, and tags.
- Specialized `JointAngle` that converts to the generic metric contract.
- Immutable `SessionMetrics` with open-ended metric values.
- `ExerciseDefinition` metadata and `ExercisePhase` state.
- `RepEvent` and prioritized `FeedbackEvent` notifications.
- `AnalysisResult` for one frame of exercise processing.
- Runtime-checkable `ExerciseAnalyzer` strategy protocol.

## Dependency rule

The `fitness_coach.domain` package uses only the Python standard library. It
must never import MediaPipe, OpenCV, NumPy, FastAPI, Pydantic, storage clients,
or user-interface code. External adapters translate to and from these contracts.

## Immutability policy

Domain objects are frozen and slot-based. Incoming sequences and mappings are
defensively copied; exposed mappings use read-only proxies. This prevents a
camera adapter, rule engine, or event sink from mutating observations after they
have entered the analysis pipeline.

## Extensibility policy

New measurements use `MetricValue(name, value, unit, side, tags)` and therefore
do not require changes to `SessionMetrics` or exercise implementations that do
not consume them. Specialized metric types may provide conversion to this
generic form when stronger validation is useful.

## Deferred decisions

- Backend-to-domain landmark mapping belongs to Day 4.
- Landmark normalization and temporal smoothing belong to Day 5.
- Numerical joint-angle calculation belongs to Day 6.
- Exercise discovery and configuration parsing belong to Day 7.
- Persistence serialization belongs to Day 12.

## Day 4 readiness

Day 4 can define a pose-estimator protocol at the application boundary and a
MediaPipe adapter that returns `PoseFrame` without leaking MediaPipe result
types into the rest of the system.

