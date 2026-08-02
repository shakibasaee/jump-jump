# Phase 8 edge and advanced capabilities

Phase 8 separates implemented infrastructure from empirical claims. Hardware
results, quantization acceptance, 3D accuracy, sensor validity, and assessment
validity must come from versioned experiments—not from the presence of an API.

## Edge deployment matrix

| Target | Primary interchange | Precision candidates | Runtime dimensions |
|---|---|---|---|
| Browser | ONNX | FP32, FP16 | WebAssembly and WebGPU |
| Android | TFLite | FP16, INT8 | CPU and NNAPI delegate |
| iOS | Core ML | FP16, INT8 | CPU/GPU and Neural Engine |
| Desktop | ONNX | FP32, FP16, INT8 | Each execution provider |
| Jetson | ONNX into TensorRT | FP16, INT8 | Exact JetPack/TensorRT build |

`fitness-coach-edge plan <target>` prints the target contract. Framework-specific
adapters implement `ModelExportBackend`; `export_model` enforces target compatibility,
requires a named representative dataset for INT8, and records artifact checksum and
size. No trained Phase 5 checkpoint is committed, so this phase does not fabricate
binary exports. Register each produced artifact in the Phase 7 model registry.

Every physical target must run `benchmark_callable` around the complete inference
operation, including preprocessing and required device transfers. Record at least
100 measured samples after warmup, median and P95 latency, throughput, peak memory,
model version, precision, OS/runtime, device model, thermal/power mode, input shape,
and delegate/execution provider. Do not compare numbers collected with different
preprocessing or output heads.

FP16 and INT8 candidates pass only when the frozen test metric drop is within the
declared gate. Use `fitness-coach-edge compare-quantization ...` to record metric,
latency, and size tradeoffs. INT8 calibration participants must remain disjoint from
the frozen test participants.

## Multiple people

`StableMultiPersonTracker` replaces unstable per-frame detector IDs using gated
centroid matching and a bounded occlusion memory. It supports detector batches but
does not make the existing single-person exercise analyzers multi-user: create one
analyzer/session per selected stable track. Abstain when identity is ambiguous,
tracks cross inside the gate, reliable landmarks disappear, or more people are
present than the product flow supports. Appearance embeddings and a global assignment
solver are the next benchmark candidates for crowded scenes.

## Monocular 3D

`Monocular3DEstimator` standardizes model/version, coordinate system, confidence,
joint output, and abstention. Results are marked `scale_ambiguous=true` by default.
Before using 3D-derived metrics, evaluate MPJPE/PA-MPJPE and temporal stability on a
subject-disjoint dataset by view, device, clothing, occlusion, and movement speed.
Monocular depth is exploratory and must not be presented as a clinical measurement.

## Sensor fusion

`TemporalFusionBuffer` supports phone camera, smartwatch IMU, depth camera, second
phone, jump mat, and force sensor samples. Every sample has a source, kind, monotonic
sequence number, timestamp, values, and confidence. Fusion applies an explicit clock
offset, selects the nearest sample inside a declared tolerance, and reports missing
sensors, maximum skew, and confidence. Missing inputs are never silently replaced.

Calibration protocols still required:

- clock offset and drift before and after each trial;
- camera intrinsics/extrinsics for depth or second-camera geometry;
- IMU orientation, axis convention, sampling rate, and dropped-packet checks;
- jump-mat/force-sensor zeroing, firmware, units, and trigger latency;
- synchronized reference event visible to every modality.

## Assessments and review

`AssessmentDefinition` supports exploratory, pilot, and validated states. Validated
status fails closed without a versioned protocol, subject-disjoint frozen test,
minimum evidence gate, reliability/criterion metrics, and report location. The
numeric defaults are release guardrails, not universal scientific thresholds; each
assessment still needs a preregistered protocol and expert review.

`/review` is a responsive read-only coach/reviewer dashboard. It keeps the bearer
credential only in page memory and displays observations from sessions explicitly
shared with the reviewer. Owners share a session using
`POST /v1/sessions/{session_id}/access` with `{"subject_id":"reviewer-id"}`. Sharing
is tenant-scoped and the reviewer must still hold `session:read`. The dashboard does
not provide diagnoses, safety clearance, or clinical interpretations.

## Exit evidence

Phase 8 is empirically complete only after the repository contains device reports
for all intended targets, checksummed exports, FP16/INT8 frozen-test comparisons,
multi-person identity metrics, a 3D baseline report, synchronized fusion trials,
and validation reports for every assessment labeled validated. Until then these
capabilities remain foundations or investigations.
