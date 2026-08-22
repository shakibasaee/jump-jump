# Phase 0.1 finding remediation record

Status: **safe fixes complete; contract decisions deferred**  
Prepared: 2026-08-21 (Iran Standard Time)  
Base revision: `d5ddb74a1721c307e1bb26abbfacca08cd57fda5`  
Input evidence: [phase-0-evidence-baseline.md](phase-0-evidence-baseline.md)

This record handles only findings identified by P0.1. It does not choose new
exercise contracts, change movement behavior, collect data, or begin P0.2.

## Post-publication verification

The remediation was published as commit
`eaada90d0400bb1c992c2f7405bb92088f4e871e` on 2026-08-22. GitHub Actions run
`32561563800` completed successfully for Python 3.11 and 3.12 on both Ubuntu and
Windows, including lock verification, Ruff, formatting, mypy, backend tests, and
frontend tests. The independent Ubuntu wheel build/install smoke job also
passed. This resolves the hosted-rerun item recorded below; statements that the
rerun was still pending describe the pre-publication state of this remediation.

## Complete classification and disposition

| ID | Finding | Category | Fix Now? | Reason | Risk | Validation |
|---|---|---|---|---|---|---|
| F01 | Ubuntu mypy fails on `ctypes.WinDLL` | A | Yes | Objective platform typing defect | Windows RSS regression | Targeted test; Linux/Windows mypy; full suite |
| F02 | Two Phase 5 schemas are stale | B | Yes | Pydantic generator is canonical | Future drift | Regenerate twice; hashes; Phase 5 tests |
| F03 | Local pytest/Ruff caches are inaccessible | E | No source fix | Host ACL failure; clean Windows CI passed | Can mask test execution | Reproduce ACL denial; isolated full suite |
| F04 | Squat camera-view contracts conflict | C | No | Needs canonical view/mapping decision | Invalid capture protocol | Source/test matrix in F04 |
| F05 | Coaching thresholds and annotation targets conflict | C | No | Signals may have different purposes | Behavior or label drift | Source/test matrix in F05 |
| F06 | Protocol-version representations conflict | C | No | Needs canonical identity design | Broken lineage/migration | Source/test matrix in F06 |
| F07 | README lists two exercises; runtime packages three | D1 | Yes | Runtime composition is deterministic | Low | Catalog/frontend/wheel smoke |
| F08 | Historical architecture report appears current | D1 | Yes | Active architecture is clear | Historical confusion | Link and diff checks |
| F09 | Push-up/jump phase vocabularies conflict | C | No | Needs state-versus-phase decision | Incompatible events/labels | Source/test matrix in F09 |
| F10 | Quality-gate docs differ from CI | D1 | Yes | CI is operational authority | Misstated gates | Workflow comparison; full gate |
| F11 | TODO calls historical Phase 9 current | D1 | Yes | Current remediation scope is explicit | Planning drift | Documentation review |
| F12 | Phase 3 says three-exercise v1; active annotations are squat v2 | D2 | No | Wording depends on scope/version decision | False contract claims | Source matrix in F12 |
| F13 | Squat label semantics have no declared single authority | C | No | Authority must be chosen deliberately | Semantic copies can drift | Source matrix in F13 |
| F14 | Local toolchain differs from or is less pinned than CI | E | No current pin | No demonstrated output discrepancy | Reproduction variance | Local/CI tool inventory |

Final status by ID: F01, F02, F07, F08, F10, and F11 are **RESOLVED**;
F03 is **ENVIRONMENT-SPECIFIC**; F04, F05, F06, F09, F12, and F13 are
**DEFERRED TO P0.2**; F14 **NEEDS MORE EVIDENCE**.

## Findings resolved now

### F01 - cross-platform RSS type checking

Root cause: `_windows_rss_mb()` referenced `ctypes.WinDLL` directly. Typeshed does
not expose that attribute when mypy targets Linux, even though runtime calls the
function only on Windows.

Minimal fix: obtain the optional attribute through `getattr` and return `None`
when unavailable. No RSS formula, Windows DLL call, public API, or pose behavior
changed. A test deletes the loader attribute and verifies fail-closed behavior.

Files changed: `src/fitness_coach/evaluation/pose_video.py` and
`tests/evaluation/test_pose_video.py`.

Evidence: 4 targeted tests passed; Linux- and Windows-platform mypy each checked
191 files without issues; the full Windows suite passed 344 tests at 90.56%
branch coverage; and the fresh installed-wheel RSS probe succeeded.

The old GitHub run remains red because it tested the base revision. A new hosted
Ubuntu run requires publishing these local changes.

### F02 - generated Phase 5 schemas

Canonical source: Pydantic models in `src/fitness_coach/ml/schema.py`, generated
by the existing `fitness-coach-ml schema` command.

The generator updated only the model-artifact and prediction-record schemas. The
model schema is now v2 and contains squat `exercise_id`; the prediction schema
now contains schema version 2 and squat `exercise_id`. A second isolated
generation matched all tracked Phase 5 schemas byte for byte:

| Schema | SHA-256 |
|---|---|
| Feature dataset | `a5267405407dc981eb5f8f619e0bbaaa6762db445414e73da9338e27cb935b34` |
| Model artifact | `10d5a160b78139058c166dcefde41f85b0fa94348062c57213259721f19815f1` |
| Prediction record | `880bc50f65aa237993654694d0fb36b4df2271af92b49598dc0ad33758a501ec` |

All 6 Phase 5 tests passed.

### F07, F08, F10, and F11 - safe documentation fixes

- README now lists all three packaged exercises.
- The old architecture review is clearly historical and links the active design.
- Quality commands now match CI and describe the wheel smoke job.
- TODO identifies P0.1 remediation as current and Phase 9 as historical.

Files changed: `README.md`, `TODO.md`, `docs/current-architecture.md`,
`docs/archive/README.md`, and `docs/development.md`. Catalog, frontend, full-gate,
and installed-wheel validation passed. No exercise contract or behavior changed.

## Findings deferred to P0.2

### F04 - squat camera-view decision

| Field | Evidence |
|---|---|
| Conflicting sources | Phase 1 protocol; squat UI content and `Viewpoint`; dataset `CameraView` and per-label observability; `ReferenceMotion.viewpoint` |
| Contradiction | Protocol requires 30-45 degree front-oblique. UI supports `side`/`three_quarter` and prefers `side`. Dataset has directional side/oblique values but no `three_quarter`. Reference motion uses `front`, `side`, `three_quarter`. |
| Runtime | Browser content instructs and demonstrates side view; analyzer has no canonical dataset-view mapping. |
| Tests | Catalog requires preferred view among supported views; dataset treats `side_left` as valid but bilateral timing as unobservable; reference tests use `side`. |
| Documentation | Phase 1 says front-oblique; Phase 5 has label-specific observability. |
| Candidates | Phase 1 capture protocol; dataset vocabulary; UI vocabulary; or an explicit mapping layer. |
| Risks | Front-oblique can compromise sagittal measures; side hides bilateral timing; collapsing variants loses observability; a mapping can hide unsupported angles. |
| Possible files | Phase 1 doc, content JSON/model, dataset schema, squat target, reference motion, CVAT files, and tests. |

No candidate was selected.

### F05 - runtime cues versus annotation targets

| Concept | Runtime behavior | Annotation target |
|---|---|---|
| Torso | `chest_up`: >30 degrees for 250 ms | `excessive_torso_lean`: >45 degrees for 150 ms in eccentric/bottom |
| Depth | `squat_deeper`: mean knee angle >100 degrees during eccentric for 700 ms | `insufficient_depth`: deepest hip center >0.05 torso lengths above knee center |
| Bilateral motion | `even_knees`: symmetry score <85 for 200 ms | Knee transition timing differs by at least 200 ms |

Runtime config/analyzer tests protect the current cue behavior. ML/dataset tests
protect the target identities and masks; `squat_target.py` and Phase 5 docs carry
the target meanings. P0.2 must decide whether these are deliberately separate
contracts, whether they need distinct names, and how they are versioned.
Arbitrary alignment could change user feedback or training labels. Possible files
include squat TOML/analyzer tests, squat target, annotation guide/schema, Phase 5
docs, and evaluation mappings. Nothing was changed.

### F06 - protocol identity and version representation

| Source | Representation |
|---|---|
| Exercise TOML | integer exercise `version` |
| UI content and demonstration | integer `protocol_version` |
| Reference motion | integer `protocol_version` |
| Dataset protocol | semantic-version string |
| Prediction provenance | semantic-version string |

Tests explicitly construct both forms. Candidate solutions are semantic version
everywhere, a structured identifier with independent schema revisions, or an
explicit compatibility record. Risks include breaking persisted artifacts,
confusing schema and protocol versions, and losing lineage. P0.2 must cover all
five contracts, their schemas, examples, builders, and tests. No type changed.

### F09 - non-squat phase vocabularies

| Exercise | Runtime/config and tests | Dataset/Phase 1 |
|---|---|---|
| Push-up | `ready`, `descending`, `bottom`, `ascending`, `locked_out` | `high_plank`, `descent`, `bottom`, `ascent` |
| Vertical jump | `calibrating`, `ready`, `jumping`, `landed` | `ready`, `countermovement`, `propulsion`, `flight`, `landing`, `recovery` |

Runtime tests assert `locked_out`, `calibrating`, `jumping`, and `landed`. The
dataset/document vocabulary appears intended for richer future annotation. P0.2
must decide whether runtime states and human phases are distinct concepts needing
a mapping, or whether one supersedes the other. Changing either now risks event
history, fixtures, and future labels. No non-squat implementation changed.

### F12 - Phase 3 v1 narrative versus squat annotation v2

Phase 3 says it establishes version-1 schemas for three exercise protocols. The
broad `DatasetManifest` remains v1 and can reference all three exercises, while
the active `TrialAnnotation` is v2 and squat-only. `dataset/README.md` partially
explains the split, but no top-level hierarchy resolves the presentation.

This is D2: P0.2 must decide whether the manifest intentionally remains broad,
whether Phase 3 is historical, and how annotation versions are named. A wording
edit could falsely imply push-up/jump annotation v2 exists or accidentally narrow
a future-facing manifest. Candidate authorities are current Pydantic models, the
Phase 3 document, or a new explicit hierarchy. Possible files include Phase 3
docs, dataset README/schema, generated schemas, examples, and tests. No change.

### F13 - semantic authority for squat labels

Structure is enforced in `dataset/schema.py`; operational definitions live in
`ml/squat_target.py`; Phase 5 docs duplicate the meanings; and CVAT has a separate
label configuration/workflow. Tests protect structure, but no source declares
which semantic copy is canonical or generated.

P0.2 must select a canonical semantic contract and decide which artifacts derive
from it. Candidates include `squat_target.py`, a dedicated versioned contract, or
a machine-readable definition. Each has migration/tooling consequences. Possible
files include those semantic sources, CVAT files, generation, and drift tests. No
authority was selected.

## Environment and infrastructure

### F03 - Windows pytest and cache directories

The account cannot enumerate or read ACLs for either:

- `C:\Users\Nitro 5\AppData\Local\Temp\pytest-of-Nitro 5`
- repository `.pytest_cache`

This caused 32 fixture setup errors in exact `uv run pytest`; clean GitHub Windows
3.11/3.12 jobs passed. The controlled command is:

```powershell
uv run pytest --basetemp=artifacts/pytest-basetemp -p no:cacheprovider
```

It produced 344 passing tests and 90.56% coverage. `.ruff_cache` is also
unwritable; Ruff passes without caching. A machine-level fix should restore the
directory ownership/permissions using an authorized Windows account. Production
code and committed pytest configuration were not changed.

### F14 - local toolchain drift

Local validation used `uv` 0.12.0 while CI/Docker pin 0.11.32. Global Python is
3.13.3, outside support, but all project commands resolved through `uv` to Python
3.11.13. Node 24.18.0/npm 10.2.5 are available, but the repository has no Node
version file or lockfile; the frontend currently has no third-party dependencies.

No result discrepancy was attributed to these differences. Reproduction should
use the CI/Docker `uv` pin and invoke Python through `uv`. Selecting a Node policy
needs more evidence, so no repository pin was added.

## Validation summary

### Passed

- Lock check: 100 packages resolved.
- Ruff passed; format check reported 246 files formatted.
- Default mypy: 190 files; Linux/Windows mypy including benchmarks: 191 each.
- Targeted tests: pose video 4, Phase 5 6, catalog/composition 5.
- Full backend: 344 passed, 90.56% branch coverage.
- Frontend: 8 passed.
- Phase 5 schemas: byte-identical independent regeneration.
- Source distribution and fresh Python 3.12.13 wheel succeeded.
- Wheel smoke: 3 exercise definitions, 3 content records, RSS probe succeeded.
- Wheel SHA-256:
  `03cff6025c18941114753abfd2a07977215825d0431f9b98ba324999105dd4a3`.
- `git diff --check` passed.

### Failed during implementation and corrected

- The first targeted pose command ran all 4 assertions but failed the global 90%
  coverage threshold because one file cannot cover the repository. The corrected
  targeted run used `--no-cov`; the full suite separately passed coverage.
- The first test referenced a non-exported module import. Strict mypy caught it;
  the test now patches standard-library `ctypes`, and both platform checks pass.

### Not run or externally blocked

- Exact default local pytest remains blocked by host ACLs; the controlled
  equivalent passed.
- Hosted Ubuntu CI has not rerun because these changes are not published. The
  exact failed mypy stage passes locally with `--platform linux`.
- No real video, participant data, model inference, collection, or ML training
  was run; all are outside scope.

## Remaining blockers and readiness

No Category A, B, or D1 fix remains open. F03 has a controlled workaround. F14
is a reproducibility risk without a demonstrated failure. F04, F05, F06, F09,
F12, and F13 are deliberate P0.2 decision inputs, not safe-fix defects.

**READY FOR P0.2 — SAFE FIXES COMPLETE**

This is a readiness decision only. P0.2 has not started.
