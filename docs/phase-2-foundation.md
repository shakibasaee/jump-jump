# Phase 2 foundation

Phase 2 turns analyzer behavior into explicit, confidence-bearing stages while
preserving the version-1 HTTP routes. The Phase 1 protocol remains normative.

## Temporal analysis pipeline

`StagedTemporalAnalyzer` composes five independently testable contracts:

1. `FeatureExtractor` converts accepted landmarks into exercise features.
2. `PhaseEstimator` updates the current phase and phase confidence.
3. `RepSegmenter` applies ordered completion rules and emits rep confidence.
4. `QualityEvaluator` emits observable metrics with metric confidence.
5. `FeedbackGenerator` emits rule feedback with feedback confidence.

An `AbstentionPolicy` runs before those stages. An abstained frame carries one
machine-readable `AbstentionReason`; it does not manufacture ordinary negative
outputs. Existing squat and vertical-jump analyzers implement the same shared
`TemporalAnalyzer` contract and now propagate landmark-gate confidence. Their
remaining exercise-specific state is migrated into the staged components as
behavior-preserving slices, guarded by the regression fixtures.

## Probabilistic output contract

- `ExercisePhase.confidence`
- `RepEvent.confidence`
- `MetricValue.confidence`
- `FeedbackEvent.confidence`
- `AnalysisResult.abstention_reason`
- `AnalysisResult.end_to_end_latency_ms`

Confidence is always in `[0, 1]`. It represents support for the corresponding
machine output, not a probability that the movement is safe or clinically
correct. The current deterministic rules derive confidence from the weakest
required landmark; future learned components must be calibrated offline.

## Estimator provenance

Every `PoseFrame` can carry `EstimatorMetadata`: model name/version/checksum,
coordinate system, source image dimensions, mirroring state, inference device,
and landmark schema version. Browser requests populate every available field;
the checksum remains null when the CDN artifact is not locally verified.
Server-side MediaPipe computes SHA-256 for the provisioned local model.

## Landmark processing

- `confidence_mask` exposes acceptance and confidence per joint.
- `LandmarkPlausibilityChecker` detects bone-length discontinuities and excessive
  velocity/acceleration without silently correcting them.
- `interpolate_short_gaps` linearly fills only bounded gaps and decays imputed
  confidence. It never extrapolates clip endpoints.
- `AdaptiveLandmarkSmoother` adjusts EMA response using current joint confidence
  and motion magnitude while retaining the deterministic fixed-alpha smoother.

## Camera quality

`analyze_camera_quality` reports full-body visibility, viewpoint class and
confidence, camera roll, normalized subject distance, resolution sufficiency,
lighting, blur, and floor visibility. These are observable screening signals;
causal failure labels such as loose clothing are not inferred without evidence.

The web positioning flow uses a dependency-free subset before opening a workout
session: full-body landmarks, crop margins, subject scale, horizontal centering,
and a 12-frame stable hold.

## Instrumentation and tests

Backend results record analyzer pipeline latency. The browser replaces that
display value with request start-to-complete-response latency, which includes
serialization, transport, server processing, and response parsing. Offline
evaluation continues to report p50 and p95 end-to-end latency.

Frontend positioning tests use Node's built-in runner and require no JavaScript
packages:

```powershell
node --test tests/frontend/framing.test.mjs
```

Backend quality gates remain the commands documented in `development.md`.
