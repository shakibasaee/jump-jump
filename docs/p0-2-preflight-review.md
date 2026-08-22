# P0.2 preflight current-state review

Status: **READY FOR P0.2 — CONTRACT AUDIT**  
Prepared: 2026-08-22 (Iran Standard Time)  
Committed revision reviewed: `eaada90d0400bb1c992c2f7405bb92088f4e871e`  
Branch at review start: `main`, synchronized with `origin/main`

This review is the gate before P0.2. It does not begin dataset collection,
advanced ML development, or mobile work. Safe fixes made during the review remain
an uncommitted working-tree delta and therefore do not yet have hosted CI evidence.

## Current state in plain language

### Quality-gate documentation now matches CI

The command lists in `README.md` and `docs/development.md` now name the same
checks that `.github/workflows/ci.yml` actually executes: lock verification,
locked dependency installation, Ruff lint and formatting, strict mypy, backend
pytest with its coverage floor, frontend tests, and package build/smoke testing.
The workflow is the operational authority if prose and automation ever disagree.

This alignment prevents a developer from following a weaker or simply different
local checklist and calling it CI-equivalent. It does not mean every local machine
is healthy. On this host, for example, the literal pytest command is still blocked
by an inaccessible user temp directory even though clean hosted Windows jobs pass.

### Runtime coaching cues and annotation targets are different contracts

A runtime cue is a fast heuristic used to decide whether to show a message during
a session. An annotation target is a reproducible human-labeling rule used as ML
ground truth. Cue events must not be copied into training labels.

Concrete squat examples show why:

| Concept | Runtime coaching rule | Annotation target |
|---|---|---|
| Torso | `chest_up`: torso lean over 30 degrees for 250 ms | `excessive_torso_lean`: over 45 degrees for 150 ms during eccentric/bottom |
| Depth | `squat_deeper`: mean knee angle over 100 degrees during eccentric for 700 ms | `insufficient_depth`: hip centre more than 0.05 torso lengths above knee centre at the deepest visible frame |
| Bilateral motion | `even_knees`: knee symmetry score below 85 for 200 ms | `left_right_knee_timing_difference`: left/right transition times at least 200 ms apart |

These are different signals, timings, and product purposes. Making the numbers
equal without validation could degrade live feedback, corrupt labels, or both.
The architecture now declares the separation. A future learned-coaching policy
still needs an explicit versioned mapping from calibrated model output to cues.

## Effective authority map

| Concern | Current authority | Supporting or generated artifacts |
|---|---|---|
| CI quality gate | `.github/workflows/ci.yml` | README and development guide |
| Online exercise state/cues | Versioned exercise TOML plus the matching analyzer implementation | Analyzer/config tests and API events |
| Candidate squat ML semantics | `src/fitness_coach/ml/squat_target.py` | Phase 5 prose and CVAT configuration |
| Dataset wire structure | Pydantic models in `src/fitness_coach/dataset/schema.py` | Generated JSON Schemas and synthetic examples |
| Phase 4/5 generated schemas | Their Pydantic models and existing schema CLI commands | Tracked JSON Schema files, now guarded by byte-comparison tests |
| Presentation media/camera content | `src/fitness_coach/catalog/content.py` plus reviewed content JSON | API/frontend presentation models |
| Reference-motion artifact structure | `src/fitness_coach/reference_motion.py` | Builder/loader tests and future reviewed artifacts |

“Candidate authority” identifies where a discrepancy must be fixed. It does not
approve the camera protocol or thresholds for participant collection.

## Complete unresolved-finding audit

| ID | Issue | Type | Root cause | Can fix now? | Required decision | Risk | Recommended action |
|---|---|---|---|---|---|---|---|
| F03 | Local Windows pytest temp/cache permissions | Environment | The user cannot enumerate `%TEMP%/pytest-of-Nitro 5` or repository `.pytest_cache`; clean hosted Windows runs do not reproduce it | No source fix; diagnostic workaround documented | Authorized Windows owner/admin must repair or replace those user-owned directories | Literal local gate fails and secondary coverage output is misleading | Repair ACL/ownership; until then use an accessible `TEMP`/`TMP` or the documented controlled basetemp without changing validation |
| F04 | Squat camera-view vocabulary and mapping | Semantic contract | Phase 1 requires 30-45 degree `front_oblique`; UI uses coarse `side`/`three_quarter` and prefers side; dataset uses directional front/side/oblique values; reference motion uses another coarse enum | **NEEDS HUMAN DECISION** | Choose capture vocabulary, presentation vocabulary, allowed angle ranges, and explicit mappings after a calibration dry-run | Wrong view can make depth or bilateral timing unobservable and invalidate collected data | Use the detailed dataset enum as the candidate capture vocabulary and keep coarse UI names presentation-only; empirically validate front-oblique before freezing |
| F05 | Runtime cues versus annotation targets | Layering/semantic | Similar product language hid different signals and thresholds | Separation fixed; learned-to-cue mapping remains **NEEDS HUMAN DECISION** | Version runtime heuristics and annotation definitions independently; approve any prediction-to-cue policy on held-out data | Automatic equality would change user feedback or ground truth | Keep separate, never label from cue events, and define a later calibrated coaching-policy mapping |
| F06 | Canonical protocol identity/version representation | Data contract | Exercise, content, API, and reference artifacts use integers; dataset and prediction provenance use semantic-version strings; no cross-contract compatibility check exists | **NEEDS HUMAN DECISION** | Decide whether protocol identity is semantic version everywhere and define migrations; keep schema versions independent | Silent `1` to `1.0.0` equivalence may join incompatible persisted artifacts and data lineage | Prefer `exercise_id + protocol_version` with SemVer, integer `schema_version`, and an explicit compatibility/migration table |
| F09-PU | Push-up phase vocabulary | Semantic contract | Online state machine uses `ready/descending/bottom/ascending/locked_out`; future annotation vocabulary uses `high_plank/descent/bottom/ascent` | **NEEDS HUMAN DECISION** | Declare runtime states and human movement phases as separate namespaces and approve a mapping | Renaming breaks API/session history; conflating states can corrupt labels | Preserve runtime compatibility; define a versioned mapping before any push-up annotation collection |
| F09-VJ | Vertical-jump phase vocabulary | Semantic contract | Online state machine uses `calibrating/ready/jumping/landed`; future annotation vocabulary uses six movement phases | **NEEDS HUMAN DECISION** | Decide whether to add richer segmentation or keep the online aggregate state plus a separate annotation model | One `jumping` state cannot represent countermovement, propulsion, flight, and landing | Keep namespaces separate; do not create a fake one-to-one mapping or collect labels against it |
| F12 | Phase 3 v1 versus squat annotation v2 scope | Documentation/scope | Phase 3 prose predated the squat-only v2 annotation migration | Yes - **RESOLVED** | None for current scope | Old prose implied active three-exercise annotations | Phase 3 now states that manifest/split remain broad v1 while active annotation is squat-only v2 |
| F13 | Canonical semantic authority for squat labels | Semantic governance | Meanings were copied across Python, prose, schema vocabulary, and CVAT without a declared winner | Yes - **RESOLVED for current candidates** | P0.2 must still freeze/version the candidate protocol after rater calibration | Copies could drift or provisional thresholds could be mistaken for approved labels | `squat_target.py` is now declared authoritative; tests bind dataset vocab/views and CVAT definitions to it |
| F14 | Local toolchain drift | Reproducibility | Local uv is 0.12.0, CI/Docker use 0.11.32; shell Python is unsupported 3.13; Node has no repository pin | Partly - pin documented and verified | Choose a Node policy only if third-party frontend dependencies are added | Developer-only behavior may differ from CI | Invoke Python through uv, use uv 0.11.32 for reproduction, and rely on the 3.11/3.12 CI matrix |
| F15 | Generated schema drift could recur | Build/contract | Tests asserted generated files existed but did not compare them to tracked output | Yes - **RESOLVED** | None | Code and checked-in schemas could diverge silently again | Dataset, Phase 4, and Phase 5 tests now compare every generated schema byte-for-byte |
| F16 | Generated pytest outputs were committed | Repository hygiene | Two manually chosen basetemp directories were not ignored and were added in an earlier commit | Yes - **RESOLVED** | None | Noise, repository growth, and false contract artifacts | Remove the 21 generated files and ignore `.test-tmp-*/` |
| F17 | Hosted Ubuntu rerun | CI evidence | The first remediation report predated publication | Yes - **RESOLVED for committed revision** | Current working-tree delta still needs normal CI after commit/push | Platform regressions can be missed by Windows-only local execution | GitHub run 32561563800 is green on Ubuntu/Windows and Python 3.11/3.12; rerun after publishing this delta |
| F18 | Windows RSS probe returned `None` | Cross-platform defect | `ctypes` native functions lacked 64-bit HANDLE/argument signatures; Windows rejected the truncated handle with error 6 | Yes - **RESOLVED** | None | Memory benchmarks silently lose RSS evidence | Set explicit native signatures and require a positive RSS value on Windows tests |
| F19 | Documented PowerShell agreement command failed | Documentation/CLI | PowerShell passed `*.json` literally to the Python console script | Yes - **RESOLVED** | None | The documented calibration workflow fails on the stated shell | Replace the wildcard with the two explicit synthetic annotation paths |
| F20 | C: disk exhaustion | Environment/resource | Reproducible dependency caches and validation environments accumulated on the system drive | Yes - **MITIGATED** | User should decide broader machine cleanup and retention of E: audit artifacts | Builds can fail or truncate files when free space reaches zero | Pruned only uv caches, moved validation work to E:, and retained active environment, source, data, models, and Git history |

## Proposed canonical decisions for P0.2

### Camera views

Use a detailed, directional capture vocabulary (`front`, `front_oblique`,
`side_left`, `side_right`, `rear`, `rear_oblique`, `unknown`) for datasets and
reference artifacts. Keep `side` and `three_quarter` only as presentation labels.
Mappings must be explicit and one-way because a coarse label cannot recover
left/right or front/rear orientation.

The current candidate observability matrix makes front/rear oblique the only view
family supporting all three squat form targets, and Phase 1 specifically proposes
front-oblique at 30-45 degrees. That is stronger evidence than the UI's preferred
side view, but it is still not empirical evidence. Run a small rater/pose dry-run
across the intended angle range before changing UI, reference, or collection
contracts. A change would affect content JSON/API, dataset examples/schema rules,
reference artifacts, CVAT instructions, tests, and any already captured media.

### Protocol identity

Prefer an explicit compound identity: `exercise_id` plus SemVer
`protocol_version`. Keep integer `schema_version` scoped to each serialized
envelope, and keep model/feature/dataset versions independent. Do not silently
assume integer `1` means protocol `1.0.0`; first produce a compatibility table and
migration reader for existing exercise content, API payloads, and reference
artifacts.

### Non-squat phases

Name online values `runtime_state_id` and human labels `annotation_phase_id`.
Push-up can probably map `ready` and `locked_out` to `high_plank`, `descending` to
`descent`, and `ascending` to `ascent`, but that needs event-history and boundary
review. Vertical jump cannot map cleanly: `jumping` is an aggregate state rather
than four observable phases. It needs additional segmentation or a separate phase
model before annotation collection.

## Environment conclusion

The pytest problem is environmental, not a source or project-configuration bug.
The literal command collected 344 tests but produced 32 `tmp_path` setup errors;
312 tests passed and the reported 80.40% coverage was a consequence of skipped
test bodies. With only `TEMP` and `TMP` redirected to an accessible E: directory,
the unchanged command passed 344 tests and the coverage gate. The inaccessible
repository cache then produced only a warning.

Adding a permanent repository `--basetemp` and disabling pytest's cache globally
would hide the host ACL defect, remove useful cache behavior for everyone, and
create collisions for concurrent local runs. No such project-level change was
made. The safe fix is to restore ownership/permissions using an authorized
Windows account. A controlled diagnostic command is documented.

## Safe fixes made in this preflight

| Root cause | Minimal fix | Main files | Validation |
|---|---|---|---|
| No explicit runtime/annotation boundary | Documented separate namespaces and prohibited cue-derived labels | `docs/architecture.md`, Phase 5 and dataset/CVAT docs | Documentation/source review; full tests |
| Phase 3 scope was stale | Clarified broad manifest/split v1 versus squat annotation v2 | `docs/phase-3-dataset-foundation.md` | Pydantic/schema comparison; full tests |
| Squat semantics had no declared authority | Declared candidate authority, aligned CVAT wording, added semantic drift assertions | `squat_target.py`, CVAT JSON, Phase 5/dataset docs, Phase 5 tests | Targeted tests and full suite |
| Generated schemas were not regression-protected | Compare all eight generated schemas with tracked bytes in existing CLI tests | Dataset, Phase 4, and Phase 5 tests | Independent regeneration and full suite |
| Generated test outputs were tracked | Removed two generated trees and added ignore rule | `.gitignore`, `.test-tmp-squat-v2*` | Git inventory and full suite |
| uv reproduction pin was implicit | Documented uv 0.11.32 and verified the lock with that version | `docs/development.md` | uv 0.11.32 lock check |
| Windows native RSS handle was truncated | Declared native signatures and strengthened platform assertion | `pose_video.py`, pose-video tests | Real RSS probe, Python 3.12 wheel smoke, both-platform mypy, full suite |
| PowerShell wildcard did not expand | Documented explicit example annotation files | Dataset README and Phase 5 doc | CLI agreement command passed |
| Hosted status in remediation record was stale | Added a post-publication CI addendum | `docs/p0-1-remediation.md` | GitHub run/job inspection |

## Validation matrix

### PASS

| Check | Evidence |
|---|---|
| Lock and environment | 100 packages resolved; 44 installed packages checked |
| Pinned uv reproduction | uv 0.11.32 accepted the lock |
| Ruff | All checks passed |
| Formatting | 247 files formatted |
| Default strict mypy | 190 source files |
| Linux-target mypy including benchmarks | 191 source files |
| Windows-target mypy including benchmarks | 191 source files |
| Backend controlled final run | 344 passed; 90.57% branch coverage |
| Frontend | 8 passed |
| Dataset example validation | Valid; missing videos explicitly allowed only for the synthetic example |
| Agreement CLI smoke | Two synthetic annotations processed; this is not empirical rater evidence |
| Schema consistency | All eight generated schemas byte-identical to tracked files |
| Packaging | Source distribution and wheel built; fresh Python 3.12.13 install passed |
| Wheel smoke | 3 exercise definitions, 3 content records, 4 squat tasks, positive Windows RSS |
| Wheel SHA-256 | `5f1658f9a1d70a517b070802690b62a8f90a674171d207bac8bbbaaa12f72787` |
| Hosted committed revision | Run 32561563800: Python 3.11/3.12 on Ubuntu/Windows plus Ubuntu wheel job all passed |
| Diff hygiene | `git diff --check` passed |

### FAIL

| Check | Evidence |
|---|---|
| Literal local `uv run pytest` with current host temp/cache | 312 passed, 32 temp-fixture errors; secondary coverage 80.40% |

### BLOCKED

| Check | Reason |
|---|---|
| Hosted CI for the current uncommitted delta | Publishing/committing was not authorized by this review |
| Repair of inaccessible Windows directories | Requires an authorized owner/admin machine-level action |

### NOT RUN

- Real participant video or dataset collection.
- Real camera/MediaPipe end-to-end inference.
- ML training, accuracy, calibration, or subgroup evaluation.
- Reviewed reference-motion activation for all exercises.
- Advanced ML, edge deployment, or mobile development.

## Resource and disk record

At review start, C: had 0.057 GiB free and E: had 51.401 GiB free. The repository
occupied about 1,213 MiB because a repository-local uv cache alone used 956 MiB.
The global uv cache used another 508 MiB.

Only reproducible caches were pruned: 956.0 MiB from `.uv-cache` and 508.3 MiB
from the global uv cache. No source, datasets, models, user files, Git objects, or
active `.venv` were removed. Validation caches and fresh wheel environments were
written to E:. At the end of validation:

| Resource | Current state |
|---|---|
| C: free | 1.033 GiB |
| E: free | 53.261 GiB |
| Repository logical size | 257.78 MiB, excluding the inaccessible cache subtree |
| Active `.venv` | 157.75 MiB; retained |
| Old ignored `artifacts/` | 71.19 MiB; reproducible and safe to review/prune later |
| Old C: `.mypy_cache` | 16.74 MiB; reproducible and safe to prune |
| Models | 5.51 MiB; protected and untouched |
| E: preflight/uv artifacts | About 503 MiB; reproducible and safe to remove after review |

C: remains low enough to require broader machine housekeeping, but the repository
is no longer at immediate zero-space failure. Future validation should continue to
put uv caches, temp directories, and disposable wheel environments on E:.

## Professional health assessment

- **Software engineering:** healthy alpha foundation with strong typing, modular
  boundaries, packaging, and meaningful tests; not production-complete.
- **Data-contract consistency:** structurally strong and now drift-protected, but
  camera and protocol identity decisions are deliberately unresolved.
- **ML readiness:** ready to audit and freeze the squat contract; not ready to
  collect training data or claim model performance.
- **Test reliability:** code assertions are reliable locally and in hosted CI;
  this host's default pytest temp directory remains broken.
- **Cross-platform readiness:** strong evidence from hosted 3.11/3.12
  Ubuntu/Windows CI, platform-targeted mypy, and a corrected native Windows probe.
- **Documentation accuracy:** materially improved; historical and active scopes
  are distinguished and executable commands were checked.

## Decision

**READY FOR P0.2 — CONTRACT AUDIT**

P0.2 is the correct next step because the remaining blockers are precisely
contract decisions: camera semantics/mapping, protocol identity/migration, and
non-squat runtime-state versus annotation-phase mappings. The repository is not
ready for Phase 0 data/annotation work until at least the squat camera and
protocol contracts pass that audit and a rater calibration dry-run.
