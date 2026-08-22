# Phase 5 - squat-only first ML target

Status: software and annotation contract implemented; no trained model or accuracy
claim exists.

## Scope

The first learned target is one exercise (`squat`) and exactly four independent
tasks:

1. trial validity;
2. phase classification;
3. rep-boundary detection;
4. three observable form-error labels.

Exercise recognition, push-up learning, vertical-jump learning, difficulty scoring,
and a general `good_form` target are outside this phase. The wider application may
still run those exercises heuristically, but their data must not enter the first ML
feature dataset.

The participant is always the split unit. Training uses `train`; calibration and
threshold selection use `validation`; final reporting uses `frozen_test`;
`difficult_test` is reported separately. A camera/setup abstention remains
mandatory, and rollout starts in shadow mode.

## Contract authority and runtime separation

`src/fitness_coach/ml/squat_target.py` is the semantic source for the current
candidate task and form-error definitions. `src/fitness_coach/dataset/schema.py`
is the structural persistence contract, and the JSON Schemas are generated from
the Pydantic models. This document and the CVAT setup are human-facing projections
of those sources. Candidate authority does not mean the thresholds are approved
for collection: the camera protocol and rater calibration still have to be
reviewed and frozen.

The [Phase 0.2 contract freeze](p0-2-contract-audit-and-freeze.md) binds this
calibration target to `exercise_id: squat`, semantic `protocol_version: 1.0.0`,
and annotation `schema_version: 2`. It does not declare legacy integer protocol
fields compatible with `1.0.0`, and it does not authorize bulk collection.

Runtime coaching cues are a separate contract. They are low-latency heuristic
messages based on online signals and do not define ML positives or negatives.
For example, `chest_up` fires from a live torso-angle rule, whereas
`excessive_torso_lean` has its own annotation angle, duration, and phase rule.
Never generate annotations from cue events or change either threshold merely to
make the numbers equal. Any future connection between model outputs and coaching
must be an explicit, versioned mapping evaluated on held-out data.

## Task definitions

| Task | Positive/label definition | Uncertainty | Required abstention behavior |
|---|---|---|---|
| Trial validity | `valid` means exactly one visible participant attempts at least one complete bodyweight squat under a supported camera protocol. `invalid` requires a positively observable protocol violation. | Use `uncertain` when evidence cannot distinguish valid from invalid. Never map uncertain to invalid. | Mask every movement task for invalid or uncertain trials. Record a controlled reason. |
| Phase classification | `standing`: stable upright posture. `eccentric`: sustained downward hip/knee flexion. `bottom`: transition interval around maximum depth. `concentric`: sustained upward extension toward standing. | Leave ambiguous transition frames unlabeled. Mark the task uncertain if no defensible sequence can be produced. | Unlabeled frames have no phase loss. Abstain for occlusion, tracking discontinuity, non-squat motion, or ambiguous reversal. |
| Rep boundaries | Start is the first frame of sustained eccentric motion after stable standing. End is the first frame of stable standing after concentric motion. | Mark uncertain if either event cannot be localized within two decoded frames after frame-by-frame review. | Do not create approximate positives for clipped, interrupted, or ambiguous attempts; mask this task for the trial. |
| Form errors | Every rep receives an independent state for each controlled error: `present`, `absent`, `uncertain`, or `unobservable`. | Uncertainty and observability are per error, not per trial. Missing is not absent. | Mask only the unsupported error where possible and require a controlled reason. There is no `good_form` label. |

`confidence` is supporting metadata; it does not replace the explicit uncertainty
state. A model must never train on `uncertain` or `unobservable` as if it were a
negative example.

## Controlled squat form labels

These are operational bodyweight-squat protocol thresholds, not clinical or injury
risk claims. They must be checked in the rater calibration dry-run before the
protocol is frozen.

### `insufficient_depth`

- Present when, at the deepest confidently visible frame, the hip-joint centre
  remains more than `0.05` torso lengths vertically above the knee-joint centre.
- Supported views: left/right side and front/rear oblique.
- Uncertain when the margin is within `+/-0.05` torso lengths of the threshold or
  the deepest frame is ambiguous.
- Unobservable for frontal-only views, occluded hip/knee landmarks, or perspective
  that prevents a defensible comparison.

### `excessive_torso_lean`

- Present when the shoulder-midpoint to hip-midpoint trunk axis is more than
  `45 degrees` from vertical for at least `150 ms` during eccentric or bottom.
- Supported views: left/right side and front/rear oblique.
- Uncertain within `5 degrees` or one decoded frame of the threshold.
- Unobservable when the trunk axis or supported sagittal/oblique view is missing.

### `left_right_knee_timing_difference`

- Present when left and right knees reach either direction-changing transition at
  least `200 ms` apart.
- Supported views: front, rear, and front/rear oblique with both legs visible.
- Uncertain for a `150-250 ms` observed difference or an unstable transition-frame
  selection.
- Unobservable for side-only views, a hidden leg, identity swaps, or fewer than six
  usable frames around the transition.

## Feature and model contract

`fitness-coach-ml build-features` now accepts squat trials only and writes feature
schema v2. It contains normalized pose features plus independent targets and masks:

- `trial_validity_labels` and `trial_validity_mask`;
- `phase_labels` and `phase_label_mask`;
- `boundary_labels` and `boundary_label_mask`;
- `form_error_labels` and `form_error_mask`;
- frame padding, landmark confidence, trial, participant, and immutable split data.

The temporal model exposes exactly four heads. Each task loss can be optimized or
weighted independently. Padded, uncertain, unobservable, and unlabeled values have
zero loss contribution. The feature artifact is pickle-free and embeds the exact
ordered vocabularies and feature names.

Every prediction records model ID/version, feature-schema version, protocol
version, and dataset version. Model artifacts additionally record checksums, pose
backend, random seed, dependency versions, calibration temperatures, and frozen
abstention thresholds.

## Evaluation gates

| Task | Required primary metrics |
|---|---|
| Trial validity | invalid-class precision/recall/F1, AUROC, calibration, coverage |
| Phase classification | macro frame F1, per-phase F1, transition timing error |
| Rep boundaries | event precision/recall/F1 at frozen tolerance, start/end timing MAE, count MAE |
| Form errors | per-label precision/recall/F1, macro F1, coverage, selective risk |

Also report calibration, abstention reasons, p50/p95 latency, peak memory, camera
view, device, and participant subgroup slices. Learned and heuristic systems must
receive identical canonical traces and trial keys. Thresholds and tolerances are
selected on validation data, frozen, and then applied once to the untouched test
set.

## Reproducible commands

```powershell
uv sync --all-groups --extra ml
uv run fitness-coach-dataset validate dataset/examples/manifest.json --allow-missing-videos
uv run fitness-coach-dataset agreement `
  dataset/examples/annotations/trial001-rater-a.json `
  dataset/examples/annotations/trial001-rater-b.json
uv run fitness-coach-dataset schema --output-directory dataset/schemas
uv run fitness-coach-ml schema --output-directory benchmarks/phase5/schemas
uv run fitness-coach-ml build-features benchmarks/phase5/feature-dataset.example.json --output artifacts/ml/features.npz
uv run fitness-coach-ml inspect artifacts/ml/features.npz
```

The example feature manifest is a contract template. It references restricted data
that is intentionally not committed.
