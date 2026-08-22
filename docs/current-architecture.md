# Historical Repository Architecture Review

> **Historical status:** This is a recovery snapshot of revision
> `bc02deb3c50a7e9b45ffc522501a4ddf6c3fc5ce` from 2026-07-29. It does not
> describe the current executable repository and is retained only for engineering
> provenance. Use [architecture.md](architecture.md) for the active architecture.

**Review date:** 2026-07-29  
**Repository:** `shakibasaee/jump-jump`  
**Reviewed revision:** `bc02deb3c50a7e9b45ffc522501a4ddf6c3fc5ce`

## Executive summary

The repository does not currently contain an executable application. Its only
tracked file is `README.md`. The README describes a single-file vertical-jump
counter named `jump_counter.py` and a `pyproject.toml`, but neither file exists
in the repository, its branches, tags, local object database, or reachable Git
history.

Consequently, the current system can be reviewed only as a documented design,
not as an implementation. There are no Python modules, dependency declarations,
tests, model assets, CI workflows, or release artifacts to inspect. The next
implementation step is therefore a controlled reconstruction that preserves the
documented behavior, rather than a code refactor.

## Evidence and inventory

The Day 1 recovery audit established:

- The remote exposes one branch: `main`.
- The remote exposes no tags.
- `main` contains one commit: `bc02deb` (`first commit`).
- That commit contains one file: `README.md`.
- The local repository initially had an unborn `master` branch and no project
  commits or unreachable source objects.
- No alternate implementation exists elsewhere in the workspace.
- The workspace is now connected to `origin/main` and the local `main` branch
  tracks it.

### Tracked repository tree

```text
jump-jump/
└── README.md
```

## Documented runtime architecture

The following architecture is inferred from the README and is not present as
source code:

```text
Webcam / OpenCV VideoCapture
            |
            v
Downscaled video frame
            |
            v
MediaPipe Tasks PoseLandmarker (VIDEO mode, lite model)
            |
            v
Full-body visibility gate
            |
            v
Standing calibration and torso normalization
            |
            v
Vertical-jump state machine
  CALIBRATING -> READY -> JUMPING -> LANDED
            |
            +------> repetition count and heuristic form rating
            |
            v
OpenCV skeleton and HUD rendering
```

The README assigns all of these responsibilities to `jump_counter.py`. If that
description reflects the missing implementation, the application was a
monolithic script with direct dependencies on the camera, pose model, jump
algorithm, visualization, configuration, and model download mechanism.

## Documented behavior to preserve

These rules form the initial compatibility specification:

1. Both shoulders, hips, knees, and ankles must exceed a configurable
   visibility threshold before movement analysis runs.
2. Hip displacement is normalized using shoulder-to-hip torso length.
3. Calibration uses a stable rolling sample of hip position and torso length.
4. Image-space upward movement is represented by decreasing hip `y`.
5. Takeoff occurs when normalized displacement reaches the takeoff threshold.
6. Landing occurs after displacement returns below the landing threshold and
   minimum air time has elapsed.
7. A completed landing increments the count exactly once.
8. Peak normalized displacement determines a three-level, versioned heuristic
   form rating. It is not a physical jump-height measurement.
9. Prolonged tracking loss keeps the count but forces recalibration.
10. Inference errors and transient frame-grab failures should not crash the
    session.
11. Inference runs on a downscaled frame while visualization uses the original
    frame.
12. Camera and OpenCV resources are released on exit.

These requirements must be converted into automated characterization tests
before or alongside reconstruction.

## Module dependency analysis

There is no executable dependency graph to analyze. The documented design
implies the following tightly coupled dependency chain:

```text
jump_counter.py
├── OpenCV (capture, display, drawing, lifecycle)
├── MediaPipe (model and inference)
├── NumPy (numeric operations)
├── network/model download
├── calibration state
├── jump state machine
├── scoring thresholds
└── runtime configuration
```

This likely prevents isolated testing because domain decisions depend directly
on live frames, wall-clock time, MediaPipe landmark objects, and GUI state.
Reconstruction should invert these dependencies around explicit interfaces.

## Reusability assessment

### Reusable as specifications

- Full-body landmark gate.
- Torso-relative normalization concept.
- Calibration stability rule.
- Jump transition rules and hysteresis.
- Minimum-air-time debounce.
- Tracking-loss recalibration behavior.
- Three-band scoring behavior.
- Downscaled-inference optimization.
- Documented operator workflow and tuning parameters.

### Not currently reusable as code

No implementation is available. The future system should not claim code reuse
unless the missing files are recovered from outside the audited Git sources.

## Missing architecture elements

- Package and module boundaries.
- Framework-independent domain models.
- Pose-estimator abstraction.
- Frame-source abstraction.
- Landmark adapter and validation policy.
- Biomechanics feature layer.
- Exercise definition and registration mechanism.
- Generic temporal state-machine contract.
- Rule-based feedback engine.
- Event and metric contracts.
- Storage boundary and schema versioning.
- API/application boundary.
- Dependency injection/composition root.
- Automated tests and deterministic fixtures.
- Observability and structured error reporting.
- Model artifact integrity and lifecycle policy.
- Reproducible dependency lockfile.
- Continuous integration and release process.

## Current quality status

| Area | Status | Evidence |
|---|---|---|
| Executability | Blocked | Entry point is documented but absent. |
| Dependency reproducibility | Blocked | `pyproject.toml` and lockfile are absent. |
| Testability | Blocked | No code, tests, seams, or fixtures exist. |
| Extensibility | Blocked | Only a single documented exercise workflow exists. |
| Maintainability | High risk | Documented responsibilities are concentrated in one script. |
| Performance | Unverified | README claims optimizations but contains no benchmark artifact. |
| Reliability | Unverified | Error behavior is documented but not testable. |
| Security/supply chain | High risk | Model auto-download has no documented checksum or pin policy. |
| Deployment readiness | Blocked | No package, container, CI, or release artifact exists. |

## Architecture decision for Day 2

Proceed with a controlled reconstruction using the README as the legacy
behavioral contract. Keep the first vertical-jump implementation small, but
place it behind domain interfaces so camera, MediaPipe, visualization, storage,
and exercises can evolve independently.

If an external copy of `jump_counter.py` is later recovered, preserve it before
modification, run it against captured fixtures, and compare its results with the
reconstructed engine before deciding which logic to retain.
