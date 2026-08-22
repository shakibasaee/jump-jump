# Phase 0.2 contract audit and freeze

Status: **COMPLETE - P0.3 CALIBRATION INPUT FROZEN**  
Prepared: 2026-08-22 (Iran Standard Time)  
Base revision: `eaada90d0400bb1c992c2f7405bb92088f4e871e` (`main`)  
Scope: movement, capture, annotation, runtime, lineage, and reference contracts for
Squat, Push-up, and Vertical Jump. No collection, training, or exercise algorithm
was added.

This record is the P0.2 audit, decision record, canonical contract, compatibility
policy, and P0.3 readiness assessment. It must be read with the executable
contracts. It does not turn calibration candidates into clinical claims or
authorize participant recruitment.

## Evidence and authority

The audit used the Git revision above and the dirty working tree left by the
reviewed P0.1 remediation. No staged files were present. The validation host was
Windows 10 Pro 10.0.19045 x64, Python 3.11.13 through uv 0.12.0, Node 24.18.0,
and npm 10.2.5. P0.1's platform matrix and environment caveats remain recorded in
[`phase-0-evidence-baseline.md`](phase-0-evidence-baseline.md),
[`p0-1-remediation.md`](p0-1-remediation.md), and
[`p0-2-preflight-review.md`](p0-2-preflight-review.md).

Authority is scoped, not global:

1. `ml/squat_target.py` is the semantic authority for the current Squat
   annotation/calibration target.
2. Pydantic models are the structural authority for persisted records. Generated
   JSON Schemas are projections and must remain byte-equivalent.
3. Exercise TOML plus its analyzer is the authority for current online runtime
   state, rep counting, metrics, and coaching-rule inputs.
4. Content JSON plus `catalog/content.py` is the authority for presentation and
   demonstration metadata, not dataset capture geometry.
5. `reference_motion.py` is the structural authority for reference artifact v1.
6. Phase documents express protocol intent. Where prose conflicts with executable
   structure, the conflict is recorded rather than silently resolved.
7. Examples, CVAT configuration, frontend strings, and tests are consumers. They
   cannot independently redefine semantics.

## Contract inventory

| Concept | Source | Current definition | Type | Authority | Consumers | Conflict | Risk | Action |
|---|---|---|---|---|---|---|---|---|
| Exercise identity | Exercise TOML, `ExerciseProtocolRef`, `TrialAnnotation`, ML schemas | `squat`, `push_up`, `vertical_jump`; active annotation and Phase 5 ML are Squat-only | Stable identifier | Structural: HIGH | API, runtime, manifests, ML | Broad manifest versus narrow annotation | Cross-exercise label leakage | Preserve broad manifest and Squat-only annotation |
| Squat camera vocabulary | `CameraView`, Phase 1, `SQUAT_FORM_ERROR_VIEWS` | Directional `front`, `front_oblique`, `side_left`, `side_right`, `rear`, `rear_oblique`, plus `unknown`; Phase 1 asks for front-oblique | Capture/data category plus physical protocol | Dataset structure: HIGH; exact empirical geometry: MEDIUM | Capture metadata, observability, slicing | UI uses coarse names and prefers side | Unobservable labels or perspective bias | Use detailed values for data; calibrate front-oblique before collection |
| Presentation viewpoint | `Viewpoint`, content JSON, API | `front`, `side`, `three_quarter` | UI/presentation category | HIGH in presentation only | Web setup and demonstration | Cannot encode direction or angle | Accidental use as ground truth | Keep separate; allow only documented lossy projections |
| Squat annotation phases | `squat_target.py`, dataset schema, CVAT | `standing`, `eccentric`, `bottom`, `concentric` | Human temporal label | Semantic: HIGH for P0.3 input | Annotation and ML | Runtime uses same names with different boundaries | Runtime labels mistaken for truth | Freeze names; preserve semantic separation |
| Squat runtime states | Squat TOML/analyzer | Same four IDs, threshold-triggered online state | Online state | Runtime: HIGH | API, sessions, cues | Same spelling hides different timing | Auto-label contamination | Keep algorithm unchanged; no runtime-to-label conversion |
| Squat rep definition | `squat_target.py`, Phase 1, analyzer | Annotation: sustained eccentric after stable standing through stable standing after concentric. Runtime: first sampled threshold crossing through standing threshold, minimum 500 ms | Event semantics | Annotation and runtime each HIGH in own layer | Labels, count, metrics | Stability and boundary localization differ | Biased boundary training | Annotation definition is ground truth; runtime is a prediction |
| Squat form targets | `squat_target.py`, CVAT, dataset schema | Independent depth, torso lean, and left/right knee timing states with uncertainty/unobservable | Human per-rep target | Semantic: HIGH for P0.3 input | Annotation and ML | Runtime cues use different features/thresholds | False labels and shortcut learning | Freeze the three targets; calibrate thresholds; no `good_form` |
| Squat derived features | Squat components and ML features | Joint angles, normalized hip/knee position, trunk inclination, bilateral angles/timing, confidences and masks | Computed measurement | Implementation-specific | Runtime and ML | Similar names do not guarantee identical preprocessing | Hidden feature drift | Version feature schemas; define target evidence independently |
| Coaching cues | Squat TOML and coaching engine | `chest_up`, `even_knees`, `squat_deeper`, with debounce/cooldown and live thresholds | Product decision | Runtime: HIGH | User feedback | Not equivalent to form targets | Cue events used as annotations | Preserve behavior and forbid cue-derived ground truth |
| Protocol identity | Dataset and prediction schemas | Compound `exercise_id` plus SemVer string | Semantic lineage | HIGH for new data/ML | Manifests, predictions, evaluation | Legacy integer fields have no proven equivalence | Invalid joins and irreproducible results | Canonicalize new data/ML only; require explicit legacy compatibility rows |
| Schema identity | Each Pydantic envelope | Integer scoped to that serialized structure | Serialization lineage | HIGH | Readers, generators | Often displayed beside protocol version | Semantic changes hidden as schema changes | Keep independent; never infer one from the other |
| Dataset identity | Dataset/split manifests, `VERSIONING.md` | Dataset name plus SemVer and canonical source-manifest checksum | Release lineage | HIGH | Split, ML, reports | ML builder did not compare split identity | Wrong split joined to data | Fail closed on name, version, and canonical hash |
| Push-up phases | Phase 1/dataset versus TOML/analyzer | Annotation candidate: four movement phases. Runtime: five online states | Separate namespaces | Each HIGH in own layer | Future annotation, current API | No framewise equivalence is proven | Corrupt future ground truth | Explicitly unresolved; do not map automatically |
| Vertical Jump phases | Phase 1/dataset versus TOML/analyzer | Annotation candidate: six biomechanical phases. Runtime: calibration plus three coarse states | Separate namespaces | Each HIGH in own layer | Future annotation, current API | `jumping` aggregates and misses phases | Invalid phase evaluation | Explicitly unresolved; keep runtime state unchanged |
| Reference motion | `reference_motion.py`, Phase 11/12 docs | Checksummed v1, integer protocol, coarse viewpoint, ordered unique phase markers, boundary timestamps | Persisted artifact | Structural: HIGH | Comparison and replay | Coarse view/version and single-cycle-shaped phase structure do not match data contract | Wrong reference compatibility | Preserve v1; require explicit migration before ML/data joins |
| Manifest representation | Dataset schema/examples | Manifest v1 is broad; annotation v2 is Squat-only; split v1 binds manifest hash | Persisted metadata | HIGH | Dataset CLI and ML | Version numbers refer to different envelopes | Scope/version confusion | Keep and document the hierarchy |

## Squat camera contract

### Separate concepts

- **Physical capture geometry** is the participant-relative azimuth, elevation,
  distance, height, lens/perspective, and mirroring of the camera. The repository
  does not currently persist all of these values.
- **Canonical capture category** is `CameraView`. Left/right is the participant's
  side, as stated by Phase 1. It is a categorical observation, not a calibrated
  angle measurement.
- **Dataset representation** is `TrialRecord.camera_view`; annotation resolves the
  view through its `trial_id` and does not duplicate it.
- **Presentation viewpoint** is `Viewpoint`. It is deliberately coarse and only
  supports setup/demo UX.
- **Runtime terminology** has no camera-view classifier or validated mapping. The
  browser's framing checks do not establish participant-relative azimuth.

The evidence-backed flow is:

```text
physical capture geometry
        -> reviewed canonical CameraView
        -> TrialRecord.camera_view
        -> per-label observability mask during annotation
```

The presentation flow is separate:

```text
ExerciseContent.camera / DemonstrationAsset.viewpoint
        -> setup and demonstration UI
        -X-> dataset or annotation ground truth
```

### Allowed presentation projections

| Canonical capture value | Presentation projection | Status |
|---|---|---|
| `front` | `front` | Same coarse direction; still does not prove angle tolerance |
| `side_left`, `side_right` | `side` | Allowed only for display; loses anatomical side |
| `front_oblique` | none | `three_quarter` equivalence is unproven |
| `rear_oblique` | none | `three_quarter` has no front/rear direction |
| `rear` | none | No presentation value exists |
| `unknown` | none | Must stay unknown |

`front_oblique == three_quarter` is therefore forbidden unless a future
compatibility decision defines the physical ranges and direction. A UI value
must never be copied directly into `TrialRecord.camera_view`.

For the P0.3 Squat calibration set, `front_oblique` is the protocol candidate
because Phase 1 specifies 30-45 degrees from the participant's front and it is
the only Phase 1 view that can make all three active labels observable. This is
an input to a dry-run, not permission for recruitment or bulk collection. The
dry-run must measure rater agreement and pose stability across the intended
angle range before the allowed tolerance is approved.

## Squat semantic contract

Current identity is:

```yaml
exercise_id: squat
protocol_version: 1.0.0
annotation_schema_version: 2
```

This identity applies to the Squat annotation/calibration contract. It does not
state that runtime `version = 1`, content `protocol_version = 1`, or reference
motion `protocol_version = 1` is automatically compatible.

### Tasks and labels

The four independent tasks are trial validity, phase classification, rep-boundary
detection, and per-rep form-error assessment. `squat_target.py` holds the complete
definitions, required landmarks/views, uncertainty rules, and abstention rules.
The frozen vocabularies are:

- validity outcome: `valid`, `invalid`, or explicit `uncertain` in persistence;
- phases: `standing`, `eccentric`, `bottom`, `concentric`;
- form targets: `insufficient_depth`, `excessive_torso_lean`, and
  `left_right_knee_timing_difference`;
- per-form state: `present`, `absent`, `uncertain`, or `unobservable`.

There is no general `good_form` label. Missing, uncertain, and unobservable never
mean absent. Invalid or uncertain trials carry no movement labels. Phase and form
tasks require defensible rep boundaries.

### Measurement-to-feedback layers

| Layer | Squat examples | Contract meaning |
|---|---|---|
| Observable property | timestamped shoulders/hips/knees/ankles, confidence, visibility, image-plane motion | Evidence from a reviewed frame/trace |
| Derived feature | joint angles, torso-normalized hip/knee offset, trunk inclination, knee transition time difference | Reproducible calculation with its own feature schema |
| Annotation target | depth threshold at deepest frame; torso threshold/duration; bilateral transition difference | Human ground truth candidate with uncertainty/abstention |
| Runtime decision | threshold state transition, rep acceptance, heuristic form score | Low-latency online prediction, not truth |
| Coaching cue | `squat_deeper`, `chest_up`, `even_knees` after debounce/cooldown | Rate-limited product message, not a target |

The annotation depth target uses hip versus knee centres normalized by torso
length. Runtime rep state uses mean knee-angle thresholds. The torso target uses
45 degrees for 150 ms in eccentric/bottom; `chest_up` uses 30 degrees for 250 ms
across eccentric/bottom/concentric. The knee-timing target is an event-time
difference; `even_knees` uses an angle symmetry score. These differences are
intentional contract separation, not values to reconcile.

### Rep and phase semantics

For annotation, a rep begins at the first frame of sustained eccentric movement
after stable standing and ends at the first stable-standing frame after
concentric movement. An ambiguous boundary beyond the two-decoded-frame tolerance
causes task uncertainty, not an approximate positive.

Runtime state names are compatible identifiers but not compatible boundaries.
The analyzer begins after a sampled knee-angle crossing following observed
standing, enters bottom at a numeric angle, detects ascent after a delta, and
finishes at the standing angle after the minimum duration. Runtime outputs must
be evaluated as predictions against annotations and must never populate them.

## Push-up contract decision

The runtime namespace is `ready`, `descending`, `bottom`, `ascending`, and
`locked_out`. The future annotation vocabulary is `high_plank`, `descent`,
`bottom`, and `ascent`.

There is no proven deterministic framewise mapping. In particular, `ready` is an
initial/recovery state that can exist before a valid high plank is observed;
`locked_out` is entered from an elbow-angle threshold without the annotation's
500 ms stability and full setup semantics. The movement state boundaries are
also numeric online thresholds, not human phase boundaries. Similar spelling of
`descending`/`descent` and `ascending`/`ascent` is insufficient evidence.

The namespaces are frozen separately. Runtime behavior and API history remain
compatible. No push-up annotation may be generated from runtime states. A future
push-up guide must either define and validate a lossy diagnostic projection or
annotate the four phases independently.

## Vertical Jump contract decision

The runtime namespace is `calibrating`, `ready`, `jumping`, and `landed`. The
future Phase 1/dataset vocabulary is `ready`, `countermovement`, `propulsion`,
`flight`, `landing`, and `recovery`.

The current runtime `jumping` state begins when normalized hip displacement
crosses a takeoff-named threshold and ends when displacement returns below a
landing threshold after minimum time. It does not observe foot contact, cannot
separate propulsion from flight, does not label countermovement, and does not
measure recovery stability. It is sufficient only for the current coarse
heuristic rep/displacement behavior. It is insufficient for annotation, phase
evaluation, or biomechanical analysis.

The existing six-label vocabulary is the minimal repository-supported candidate
for a future annotation guide because both Phase 1 and `EXERCISE_PHASES` contain
it. It is not an active annotation schema and is not adopted as runtime output.
No `jumping -> phase` mapping exists.

## Decision matrix

| Issue | Current sources | Conflict | Evidence | Decision | Confidence | Action |
|---|---|---|---|---|---|---|
| Detailed versus presentation views | Dataset enum, Phase 1, content/API, reference | Directional categories versus coarse UI names | Types reject cross-vocabulary values; UI cannot encode side/direction | Separate namespaces; only front and side display projections above | HIGH | Document and regression-test non-coercion |
| Squat capture view | Phase 1 versus content | Front-oblique protocol versus side-preferred UX | Front-oblique is specified and supports all targets; content is presentation | Use front-oblique for P0.3 calibration only; keep UI behavior | MEDIUM | Calibrate angles/observability before collection |
| Squat semantic authority | Target module, schema, CVAT, prose | Definitions were copied | Target holds operational meanings; schema holds structure; tests bind projections | `squat_target.py` is current semantic authority | HIGH | Add identity constants and drift tests |
| Squat runtime versus annotation | Analyzer/TOML versus target | Same phase words, different timing/features | Executable thresholds and definitions differ | Preserve two contracts; no auto-labeling | HIGH | Document five layers; no algorithm change |
| Protocol representation | Dataset/ML SemVer versus legacy integers | No compatibility proof | Names and values alone cannot establish equivalence | New data/ML use compound SemVer identity; legacy stays isolated | HIGH | No implicit conversion; owner-approved table required |
| Dataset/split identity | Manifest/split schema and feature builder | Builder accepted mismatched name/version/hash | Split contract carries all three fields and the repository defines canonical hashing | Fail closed on all three | HIGH | Implement and test |
| Push-up mapping | Runtime, Phase 1, reserved dataset labels | Five threshold states versus four human phases | `ready`/`locked_out` are not stable high-plank labels | No deterministic semantic mapping | HIGH | Freeze as unresolved; no mapping code |
| Vertical Jump mapping | Runtime, Phase 1, reserved dataset labels | One aggregate active state versus six phases | Runtime lacks contact/countermovement/recovery evidence | No deterministic mapping; six labels remain future candidate | HIGH | Freeze as unresolved; no mapping code |
| Broad manifest versus annotation v2 | Dataset models/docs | Three exercise refs but Squat-only labels | Different envelopes have independent scope/version | Preserve intentionally | HIGH | Document hierarchy |
| Reference version/view | Reference v1 versus data/content | Integer version, coarse viewpoint | No packaged reviewed artifact proves compatibility | Preserve v1 and isolate | HIGH | Explicit migration before comparison data joins |
| Reference phase/boundary shape | Reference schema and Phase 11 | Unique phase IDs and untyped boundary timestamps limit multi-rep meaning | Validator enforces unique phase IDs globally | Treat v1 as a reviewed single-cycle representation only | MEDIUM | Revisit with schema bump before multi-rep artifacts |
| Generated schemas | Pydantic and tracked JSON | Potential drift | Generator is deterministic and P0.1 added byte checks | Pydantic remains structural authority | HIGH | Keep byte-equivalence tests |
| Prediction lineage | ML schema | Outputs could be untraceable | Provenance requires model, feature, protocol, and dataset versions | Existing structure is canonical | HIGH | Protect required fields and SemVer validation |

## Unresolved contract decisions

### Camera angle and presentation compatibility

**UNRESOLVED CONTRACT DECISION**

Question: What measured azimuth tolerance defines accepted `front_oblique`, and
can any UI `three_quarter` capture be converted to it?  
Option A: Define `front_oblique` as the Phase 1 30-45 degree range and reject
everything else; never convert `three_quarter`.  
Option B: Define protocol-specific front/rear oblique ranges and an explicitly
lossy UI mapping after camera-classifier calibration.  
Evidence for A: Phase 1 names the range and current first-ML example uses
`front_oblique`.  
Evidence for B: Per-label observability includes front and rear oblique, while
content deliberately uses a coarse oblique category.  
Risk of choosing A: Limited device/space coverage and possible perspective bias.  
Risk of choosing B: A coarse UI label may admit angles that make targets
unobservable.  
Recommended decision: Start P0.3 with A as the calibration hypothesis; approve a
range only after measured rater/pose results.  
Owner approval required: **YES**.

### Legacy protocol compatibility

**UNRESOLVED CONTRACT DECISION**

Question: Does each legacy integer `1` artifact represent semantic protocol
`1.0.0` for the same exercise?  
Option A: Approve explicit per-artifact compatibility rows after reviewing
exercise TOML, content/demo, and reference trace.  
Option B: Migrate all legacy schemas and payloads to SemVer immediately.  
Evidence for A: Current values are all numerically one and content cross-checks
camera/demo integers.  
Evidence for B: Dataset and prediction lineage already require SemVer.  
Risk of choosing A: Review work and a temporary dual representation.  
Risk of choosing B: Silent semantic equivalence and breaking persisted/API
compatibility.  
Recommended decision: A; never use a generic `1 -> 1.0.0` converter.  
Owner approval required: **YES**.

### Push-up runtime-to-annotation mapping

**UNRESOLVED CONTRACT DECISION**

Question: Should runtime states be projected to future human phases?  
Option A: Use a many-to-one name projection, including both high states as
`high_plank`.  
Option B: Annotate phases independently and treat runtime states as predictions.  
Evidence for A: The order and three movement names are similar.  
Evidence for B: Runtime `ready` and `locked_out` do not enforce stable high-plank
semantics, and online thresholds do not define human boundaries.  
Risk of choosing A: Systematic label leakage and incorrect high-plank positives.  
Risk of choosing B: Additional annotation/evaluation work.  
Recommended decision: B; allow a diagnostic projection only after evaluation.  
Owner approval required: **YES**.

### Vertical Jump online phase model

**UNRESOLVED CONTRACT DECISION**

Question: Should runtime gain six observable phases or remain a coarse rep state
machine with a separate future annotation model?  
Option A: Extend runtime with foot-contact and temporal phase evidence.  
Option B: Keep runtime coarse and build a separate annotation/ML phase estimator.  
Evidence for A: Phase 1 evaluation needs the six phase concepts.  
Evidence for B: Current runtime has only hip displacement and is stable for its
limited purpose.  
Risk of choosing A: Speculative algorithm behavior and regressions without data.  
Risk of choosing B: Runtime cannot yet provide phase-specific coaching.  
Recommended decision: B for now; evaluate richer evidence before changing
runtime.  
Owner approval required: **YES**.

## Canonical contract

### 1. Exercise identity

Use stable snake-case IDs. The active learned/annotation target is exactly
`squat`. Push-up and Vertical Jump remain available as heuristic runtime
exercises but have no active normalized annotation model.

### 2. Camera/view vocabulary

Use participant-relative `CameraView` values in data. Record `unknown` rather
than infer an unsupported value. `Viewpoint` is presentation-only. Mirroring is
separate device metadata and never swaps the participant's anatomical left/right
meaning. P0.3 calibrates `front_oblique`; bulk collection remains prohibited.

### 3. Phase vocabulary

Squat annotation uses the four target labels. Squat runtime exposes four online
states with the same IDs but independent boundaries. Push-up and Vertical Jump
runtime/annotation namespaces remain distinct and unmapped.

### 4. Annotation semantics

`squat_target.py` defines tasks, phase meanings, rep boundaries, three form
targets, required evidence, uncertainty, and abstention. CVAT and prose must match
it. Annotation schema v2 is Squat-only. Runtime events never create labels.

### 5. Runtime semantics

Exercise TOML and analyzers define online states, rep events, metrics, and
heuristic scores. These are predictions optimized for latency. Current algorithms
are compatibility-frozen by their existing tests; P0.2 changes none of them.

### 6. Coaching semantics

Coaching rules consume runtime metrics/states, then apply duration, priority, and
cooldown. A cue is a product action, not a biomechanical fact, annotation target,
or clinical conclusion. A future learned-output-to-cue policy needs its own
version and held-out evaluation.

### 7. Protocol identity

New dataset and ML records use `exercise_id + protocol_version`, where protocol
version is SemVer. Current Squat calibration identity is `squat/1.0.0`. Legacy
integer fields are not compatible until a reviewed table says so.

### 8. Schema identity

`schema_version` identifies one serialized envelope only. Current relevant values
are dataset manifest v1, split v1, Squat annotation v2, feature/model/prediction
v2, content v1, exercise config v1, and reference motion v1. A shared integer
does not imply compatible semantics.

### 9. Compatibility rules

- Never coerce UI and data view enums.
- Never infer SemVer from an integer.
- Never generate annotations from runtime states, cues, or heuristic scores.
- Never mix exercise IDs in the Squat feature builder.
- Dataset and split name/version must match, and the split's canonical source hash
  must equal the parsed dataset manifest's canonical hash.
- Generated schemas must match their Pydantic sources byte for byte.
- Any future mapping must name source namespace, target namespace, protocol
  versions, lossiness, unsupported values, and approval evidence.

### 10. Versioning policy

- Protocol major: incompatible task, label, phase, rep, validity, observability,
  camera eligibility, or threshold semantic change.
- Protocol minor: backward-compatible additive optional semantics, after review.
- Protocol patch: clarification that provably changes no interpretation.
- Schema version: bump the owning envelope for incompatible serialization change;
  it is independent of protocol SemVer.
- Dataset version: follow `dataset/VERSIONING.md`; any protocol interpretation,
  labels, boundaries, membership, or split change receives the required dataset
  bump and a new frozen-test identity.
- Model, feature, landmark, reference, and application versions remain independent
  and must be recorded at their applicable boundaries.

## Implementation record

P0.2 made only these contract-level changes:

- declared the Squat exercise/protocol/annotation identity beside the semantic
  authority and clarified that numerical thresholds still require calibration;
- made the Phase 5 feature builder reject a split manifest whose dataset name,
  version, or canonical source hash differs from the dataset manifest;
- added cross-layer tests for Squat labels/views/identity, view namespace
  non-coercion, schema/protocol separation, prediction lineage, and the exact
  separate Push-up/Vertical Jump namespaces;
- added this audit/freeze record and linked it from active documentation.

No exercise algorithm, camera behavior, cue threshold, API schema, generated
schema, dataset example, reference artifact, or frontend behavior changed.

## Validation report

All final gates passed:

| Check | Command/scope | Result |
|---|---|---|
| CI lock tool | `uvx uv@0.11.32 lock --check` | PASS; 100 packages resolved, lock unchanged |
| Ruff | `uv run ruff check .` | PASS |
| Formatting | `uv run ruff format --check .` | PASS; 250 files |
| Mypy | default, `--platform linux`, and `--platform win32` | PASS; 191 files in each mode |
| Backend | full `uv run pytest` with controlled basetemp | PASS; 352 tests, 90.59% branch coverage |
| Frontend | `npm test` | PASS; 8 tests |
| Generated schemas | dataset (3), Phase 4 (2), Phase 5 (3) | PASS; all 8 SHA-256 values equal tracked bytes |
| Dataset validation | example manifest with missing-video allowance | PASS; `valid: true`, zero issues |
| Agreement | both example Squat annotations | PASS; report produced for all 3 labels |
| Split CLI | example manifest, seed `phase3-v1` | PASS |
| Package | build, isolated wheel install, application/content smoke | PASS on Python 3.12.13 |
| Wheel identity | SHA-256 | `23FB8966474E3001B8044166045A17C674468F7EEEA81767EA165688C324BC4F` |
| Git hygiene | `git diff --check`, status, untracked audit | PASS; no new cache/build output in the worktree |

Authoring runs exposed one incorrect test assumption about the CVAT JSON key and
one stale split hash in a deliberately mutated fixture; the intentionally partial
run also did not meet the global coverage threshold. Both assertions were
corrected. The final targeted run passed 14 tests and the final full gate has zero
failures.

Final temporary/cache/build output was routed to drive E because drive C finished
with about 0.04 GiB free and the repository's default pytest cache has a known ACL
problem. Existing ignored `dist` and `.pytest_cache` paths were not removed; the
first targeted run updated the ignored `.coverage` file before final coverage was
redirected to E. No Git-visible build/cache artifact was created. The host
condition is not a source failure, but it remains an operational risk.

## P0.3 readiness

**READY**

The repository is safe to begin a Squat-only P0.3 Annotation Guide and calibration
dry-run because the active task, label, phase, uncertainty, abstention, identity,
and layer boundaries are now explicit and test-enforced. P0.3 must not recruit or
collect a large dataset. It must:

1. turn the target definitions into frame-level annotator instructions and worked
   examples;
2. calibrate the front-oblique geometry, each threshold, boundary tolerance, and
   per-label observability with independent raters;
3. report agreement and ambiguity instead of forcing consensus;
4. obtain owner approval for the camera/protocol decision;
5. bump protocol/schema/dataset versions as applicable if calibration changes a
   semantic definition before any pilot collection.

Push-up and Vertical Jump unresolved decisions do not block this narrowly scoped
Squat guide. They do block corresponding annotation collection and learned phase
work. Legacy content/reference compatibility also remains blocked until an
explicit owner-approved compatibility table exists.
