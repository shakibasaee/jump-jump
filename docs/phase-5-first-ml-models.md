# Phase 5 — First machine-learning models

Status: implementation foundation complete; no trained production model or accuracy
claim exists yet.

## Scope and invariants

Phase 5 learns from the versioned Phase 3 annotations and the canonical Phase 4
pose traces. The split unit is always the participant. Training, calibration,
threshold selection, and final testing use `train`, `validation`, `validation`, and
`frozen_test` respectively. `difficult_test` is reported separately and never used
to tune a model.

The learning layer does not replace camera-quality abstention. A camera/setup
abstention is mandatory. A learned prediction is accepted only after calibration
and the configured confidence, probability-margin, and landmark-coverage gates.
Otherwise the existing state machine runs as `heuristic_fallback`; if that also
abstains, no result is emitted. Rollout begins in shadow mode.

## Feature dataset

`fitness-coach-ml build-features SPECIFICATION --output features.npz` creates fixed
windows with:

- hip-centred, torso-normalized `(x, y, z)` coordinates;
- directed bone vectors and bilateral elbow, hip, and knee angles;
- per-second velocities and accelerations computed only across adjacent valid
  observations;
- original joint confidence and explicit coordinate, bone, angle, velocity, and
  acceleration masks;
- exercise, frame-phase, rep-start/rep-end, invalid-trial, and narrow form-error
  targets;
- trial, participant, and immutable split identifiers.

NPZ files contain no Python object arrays and load with `allow_pickle=False`. The
feature order and schema version are embedded in the artifact. Padding has a
separate frame mask and phase label `-1`, so it cannot become training evidence.
Coordinates are normalized for learning only; they are not physical measurements.

The first form-error targets are deliberately limited to one protocol-defined,
observable label per exercise:

| Exercise | Label |
|---|---|
| Squat | `insufficient_depth` |
| Push-up | `hip_sag` |
| Vertical jump | `no_countermovement` |

## Baselines

The optional `ml` dependency group provides PyTorch and scikit-learn. Implemented
local baselines are:

- a histogram gradient-boosted classifier over masked temporal summary features;
- a temporal convolutional encoder;
- two-layer GRU and LSTM encoders;
- a causal temporal transformer;
- shared heads for exercise, per-frame phase, rep start/end, invalid trial, and
  the three form errors.

Multiclass heads consume logits with cross-entropy; boundary and form heads use
binary logits. Losses must ignore padded frames and use training-split class
weights. Checkpoints must record git revision, feature schema, model configuration,
random seed, dependency versions, training-manifest checksum, and estimator
metadata inherited from the pose trace.

## Calibration and abstention

Temperature scaling is fitted only on validation logits. Report pre/post negative
log likelihood, multiclass Brier score, expected calibration error, and reliability
bins. Thresholds are then selected on validation data and frozen. Every task reports:

- coverage and abstention-reason counts;
- accuracy/F1 on accepted examples;
- selective risk over confidence thresholds;
- calibration metrics overall and by exercise, device, and camera view.

The default gates are intentionally conservative placeholders (`confidence >=
0.70`, top-two margin `>= 0.15`, input coverage `>= 0.75`). They are configuration,
not validated operating points, until the frozen benchmark is run.

## Learned-versus-heuristic evaluation

Both systems must receive the same canonical trace and identical trial keys. Compare
on the frozen and difficult splits:

| Task | Primary metrics |
|---|---|
| Exercise recognition | macro F1, accuracy, calibration, coverage |
| Phase classification | macro frame F1, transition timing error |
| Rep boundaries | event precision/recall/F1 at 100 ms tolerance, timing MAE |
| Invalid trial | precision/recall/F1, AUROC, calibration, coverage |
| Form errors | per-label precision/recall/F1, coverage |

Also report end-to-end p50/p95 latency and peak memory on the Phase 4 device strata.
Never compare a learned model on one set of trials with a heuristic on another.

## Skeleton-model evaluation ladder

The advanced models remain benchmark adapters, not default runtime choices:

1. ST-GCN and CTR-GCN consume graph-form joint/bone streams. Map the 13-joint
   canonical schema explicitly and do not silently substitute a 17/25-joint graph.
2. PoseC3D consumes keypoint/limb heatmap volumes, so evaluate the information and
   compute cost of reconstructing heatmaps rather than treating it as a coordinate
   model.
3. MotionBERT-style representations require an explicit 13-to-17 joint conversion,
   a maximum input-length policy, and license/checksum records for pretrained
   weights.
4. The local causal transformer is the online candidate; non-causal models are
   offline upper bounds unless a streaming conversion is separately validated.

The catalog in `benchmarks/phase5/model-catalog.json` records each adapter's status.
No row may be marked evaluated without a checkpoint checksum, exact inputs, frozen
predictions, runtime measurements, and a generated report.

## Reproducible commands

```powershell
uv sync --all-groups --extra ml
uv run fitness-coach-ml schema --output-directory benchmarks/phase5/schemas
uv run fitness-coach-ml build-features benchmarks/phase5/feature-dataset.example.json --output artifacts/ml/features.npz
uv run fitness-coach-ml inspect artifacts/ml/features.npz
```

The example manifest is a contract template. It intentionally references files that
are not committed because participant videos, annotations, traces, and trained
weights are restricted artifacts.

