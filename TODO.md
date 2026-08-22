# Jump Jump implementation backlog

This backlog preserves the earlier exercise, media, reference-motion, and
corrective-coaching track. Current work is the Phase 0 evidence remediation gate;
P0.2 must not begin until its readiness review passes. The historical Phases 9-14
remain ordered dependencies, and a later phase must not be presented as complete
merely because its interfaces or placeholder models exist.

## Working rules

- Keep camera/setup abstention mandatory.
- Compare canonical pose and biomechanics, not raw user and reference pixels.
- Never treat one instructor's exact motion as universally correct.
- Prefer one high-confidence actionable cue over several weak observations.
- Split datasets by participant and freeze the final test set before tuning.
- Every video, pose trace, model, and protocol must be versioned and checksummed.
- Do not add clinical or safety claims without appropriate validation.

## Data-collection stabilization gate

Large-scale recording is blocked until this gate is complete. A small engineering
pilot may be authorized later to validate capture and annotation, but it must not
quietly become the training dataset.

- [x] Fix push-up timestamp-zero, phase chronology, abandoned-rep, tracking-loss,
  reset, and completion-metric behavior.
- [x] Run formatting, lint, strict typing, Python tests, and all frontend tests in
  CI.
- [x] Build the wheel and smoke-test the installed three-exercise composition and
  packaged media.
- [x] Load reference artifacts with artifact and optional source-media checksum
  verification.
- [x] Require same-phase, same-order alignment in Phase 12 DTW.
- [x] Require model, feature-schema, protocol, and dataset provenance on learned,
  heuristic, fallback, and offline-evaluation predictions.
- [x] Narrow the first ML target to squat and remove exercise recognition from its
  training contract.
- [x] Separate trial validity, phase classification, rep boundaries, and form
  errors into independently masked targets.
- [x] Limit squat form targets to insufficient depth, excessive torso lean, and
  clear left/right knee timing difference; do not add a `good_form` label.
- [x] Add explicit task/form uncertainty states, controlled abstention reasons,
  per-error observability, and camera-aware annotation rules.
- [ ] Run a double-blind rater calibration set and revise thresholds that do not
  meet the agreement gate.
- [ ] Freeze and review the squat protocol and squat-v2 annotation taxonomy after
  the calibration dry-run. Push-up and vertical-jump ML protocols remain deferred.
- [ ] Run a small capture dry-run and resolve protocol ambiguity before recruiting
  the larger pilot.

## Historical Phase 9: catalog and demonstration media

Priority: P0. This removes the frontend duplication that currently makes every
new exercise expensive.

- [x] Define strict `ExerciseContent`, `DemonstrationAsset`, and
  `CameraProtocol` models.
- [x] Keep presentation/media metadata separate from analyzer thresholds.
- [x] Extend the exercise catalog API with content, camera, cue, and media data.
- [x] Remove the hard-coded `EXERCISES` object from `web/app.js`.
- [x] Render exercise cards from the API catalog.
- [x] Replace the externally hosted squat GIF with an owned or licensed local
  MP4/WebM asset.
- [x] Add an owned or licensed vertical-jump demonstration.
- [x] Record asset license, checksum, duration, viewpoint, and protocol version.
- [x] Add poster, loading, failure, reduced-motion, keyboard, and screen-reader
  behavior to the reference player.
- [x] Split the growing frontend into catalog, camera, reference-player,
  session, replay, and presentation modules.
- [x] Add API, schema, and browser tests for catalog and media behavior.
- [x] Document the media publishing and replacement workflow.

Exit criteria:

- Adding presentation metadata for an existing exercise requires no JavaScript
  source edit.
- The application has no third-party hotlinked demonstration asset.
- The two existing exercises have tested, versioned demonstrations and explicit
  camera instructions.

## Next - Phase 10: push-up vertical slice

Priority: P0. Push-up proves that the exercise platform supports a different
body orientation and camera protocol.

- [x] Write the push-up protocol and supported side/oblique views.
- [x] Define phases: `ready`, `descending`, `bottom`, `ascending`, `locked_out`.
- [x] Define observable errors: insufficient depth, hip sag/pike, incomplete
  lockout, and clearly measurable bilateral timing differences.
- [x] Add the push-up TOML definition and plugin package.
- [x] Implement feature extraction, phase estimation, rep segmentation,
  heuristic quality evaluation, and abstention.
- [ ] Reject incompatible views and insufficient full-body framing.
- [x] Add configuration, component, analyzer, regression, API, and performance
  tests.
- [ ] Record pilot videos containing valid reps, invalid trials, natural errors,
  and non-exercise movement.
- [ ] Run the offline benchmark with participant-disjoint splits.
- [ ] Add the push-up demonstration and processed reference motion.

Exit criteria:

- Push-up appears through the catalog without a hard-coded UI branch.
- Rep and phase metrics are reported on a frozen pilot test set.
- Unsupported viewpoints abstain instead of generating form feedback.

## Next - Phase 11: reference-motion artifacts

Priority: P0. A displayed video is not yet a reference model.

- [x] Define a versioned `ReferenceMotion` schema.
- [ ] Build an offline command that extracts canonical pose from a demonstration.
- [x] Store estimator metadata, source checksum, landmark confidence, normalized
  coordinates, joint angles, velocities, and masks.
- [ ] Add manually reviewed phase markers and repetition boundaries.
- [ ] Define viewpoint-specific observable joints and metric weights.
- [x] Represent acceptable phase/metric ranges instead of a single exact pose.
- [ ] Validate reference traces for missing joints, implausible bones, timing,
  and protocol compatibility.
- [ ] Package small public metadata separately from restricted source video.
- [x] Add verified file/directory loading, registry lookup, reproducibility,
  source-integrity, and artifact-corruption tests.

Exit criteria:

- Every supported exercise resolves to a valid reference artifact.
- Rebuilding an artifact from the same inputs produces traceable metadata.
- A reference cannot be activated without review, licensing, and integrity data.

## Then - Phase 12: movement comparison and synchronized replay

Priority: P1. Start with an interpretable baseline before learned similarity.

- [ ] Capture a complete canonical pose sequence for each user repetition.
- [ ] Normalize user and reference by pelvis, scale, orientation, and viewpoint.
- [x] Implement phase-constrained Dynamic Time Warping.
- [ ] Compare relevant angle, bone-vector, ROM, timing, and stability trajectories.
- [ ] Weight differences by confidence, observability, phase, and exercise.
- [ ] Produce structured deviations with metric, phase, severity, confidence,
  evidence, and abstention reason.
- [ ] Rank deviations and emit at most one live cue and two post-rep observations.
- [ ] Add side-by-side synchronized reference/user replay.
- [ ] Add an optional skeleton ghost only for compatible viewpoints.
- [ ] Explain why a comparison was unavailable or uncertain.
- [ ] Evaluate alignment error and form-error precision/recall on frozen data.
- [ ] Measure end-to-end latency and memory on supported devices.

Exit criteria:

- Comparison uses pose/biomechanics rather than raw-pixel similarity.
- Playback remains synchronized for different repetition speeds.
- Low-confidence or incompatible comparisons abstain.
- Feedback identifies evidence and an actionable correction.

## Later - Phase 13: learned reference similarity

Priority: P2. Begin only after Phase 12 has a real benchmark and enough labeled
user/reference pairs.

- [ ] Define positive, acceptable-variation, incorrect, and invalid comparison
  pairs without participant leakage.
- [ ] Establish DTW and heuristic comparison baselines.
- [ ] Train a Siamese or contrastive causal temporal encoder.
- [ ] Train separate error heads; do not infer corrections from similarity alone.
- [ ] Implement class weighting and masked loss for the existing temporal models.
- [ ] Calibrate probabilities on validation data.
- [ ] Evaluate macro F1, per-error precision/recall, calibration, coverage,
  selective risk, latency, and subgroup performance.
- [ ] Register the model, dataset, feature schema, thresholds, and checksums.
- [ ] Integrate shadow inference and compare it with the heuristic system.
- [ ] Add canary rollout, rollback, and drift monitoring.

Exit criteria:

- The learned system beats the Phase 12 baseline on the untouched frozen test
  set within the deployment latency budget.
- Confidence thresholds are frozen and calibrated.
- The heuristic path remains available as a transparent fallback.

## Later - Phase 14: validated exercise expansion

Priority: P2. Expand only after the vertical slice is measurable and repeatable.

- [ ] Add lunge as the next dynamic unilateral movement.
- [ ] Add plank as the first isometric movement.
- [ ] Select later exercises from product evidence, not catalog size.
- [ ] Require a protocol, camera views, owned media, reference artifact,
  abstention policy, regression traces, and pilot benchmark for every exercise.
- [ ] Reuse shared features and temporal components; document unavoidable custom
  logic.
- [ ] Add longitudinal progress and consistency metrics only after repeatability
  testing.
- [ ] Run professional review before labeling an assessment physiotherapy-style.

Exit criteria:

- Each released exercise satisfies the same evidence template.
- Catalog expansion does not require edits to shared analysis or frontend code.
- Product claims remain scoped to the available validation evidence.

## Definition of done for every task

A task is complete only when relevant code, tests, documentation, schemas or
migrations, privacy/security review, and measurable acceptance evidence are
included. Placeholder files, synthetic-only fixtures, and untrained model
interfaces count as foundations, not completed ML capability.
