# Phase 0.1 repository evidence baseline

Status: **evidence captured; baseline is not green**  
Captured: 2026-08-21 (Iran Standard Time)  
Scope: P0.1 only. No exercise behavior, schema, architecture, or protocol was
changed while producing this record.

## Repository identity

| Field | Recorded value |
|---|---|
| Repository | `https://github.com/shakibasaee/jump-jump.git` |
| Branch | `main`, synchronized with `origin/main` at capture start |
| Revision | `d5ddb74a1721c307e1bb26abbfacca08cd57fda5` |
| Short revision | `d5ddb74` |
| Commit time | `2026-08-21T18:41:00+03:30` |
| Commit subject | `Correct uncertain trial validity label expectation` |
| Tag at revision | none |
| Worktree at capture start | clean |
| Tracked files | 333 |
| Python files under `src/` | 114 |
| Test files | 80 Python/JavaScript files |
| Markdown files under `docs/` | 43 |

The evidence below applies only to this revision. Generated validation files
were written under ignored `artifacts/` paths.

## Execution environment

| Component | Recorded value |
|---|---|
| Host OS | Microsoft Windows 10 Pro 10.0.19045, 64-bit |
| PowerShell | 5.1.19041.6456 |
| CPU | AMD Ryzen 7 5800H, 16 logical processors |
| Visible memory | 7.4 GiB |
| Time zone | Iran Standard Time |
| Git | 2.47.1.windows.2 |
| Local `uv` | 0.12.0 (`b88d7c5c4`) |
| CI/Docker `uv` pin | 0.11.32 |
| Shell `python` | CPython 3.13.3; outside the project's supported range |
| Project Python selected by `uv` | CPython 3.11.13 at `.venv/Scripts/python.exe` |
| Isolated wheel-smoke Python | CPython 3.12.13 |
| Node.js | 24.18.0 |
| npm | 10.2.5 |

The global Python mismatch did not affect commands invoked through `uv`.
However, local `uv` differs from the version pinned by CI and Docker, and the
repository does not pin Node.js or npm.

### Input fingerprints

| File | SHA-256 |
|---|---|
| `pyproject.toml` | `c519c87c644709d248b58d49dca3065f819eda5514b05ec32d267693aefb8d38` |
| `uv.lock` | `819aea00bfb9c3159d17a0353c24abe079141802b9cc3a506f9455688d0a7612` |
| `package.json` | `41f91f507ca4617ccaeb11164f330e7620ae44f18a0c781c1872b587cfd4ab56` |
| `.github/workflows/ci.yml` | `3652df7887788ff94b5238b68c3e744809814bc776a53151a5c4b29a1828e261` |

## Validation evidence

| Check | Result | Evidence and qualification |
|---|---|---|
| `uv lock --check` | PASS | 100 packages resolved; lock accepted |
| `uv sync --locked --all-groups` | PASS | 44 installed packages checked |
| `uv run ruff check .` | PASS WITH HOST WARNING | All checks passed; local `.ruff_cache` was not writable |
| `uv run ruff format --check .` | PASS | 245 files already formatted |
| `uv run mypy` | PASS ON WINDOWS | 190 source files |
| `uv run mypy src tests benchmarks` | PASS ON WINDOWS | 191 source files; this is the broader command documented in the README |
| `uv run pytest` | HOST-ENVIRONMENT FAILURE | 311 passed and 32 fixture setup errors because the default Windows pytest temp directory was inaccessible; resulting 80.36% coverage was not a code result |
| Isolated pytest rerun | PASS | Same 343-test suite with workspace-local `--basetemp` and cache disabled: 343 passed, 90.56% branch coverage |
| `npm test` | PASS | 8 frontend tests passed |
| `uv build` | PASS | Source distribution and wheel built |
| Fresh wheel install/smoke test | PASS | Python 3.12.13; runtime catalog and content registry each contained 3 exercises |
| Wheel SHA-256 | RECORDED | `f92b8c48c24f576a99fb48e047c71292e558b597d52acd3ea8b1cff3599c46e8` |
| Squat analyzer benchmark | PASS | 10,000 iterations; median 0.0794 ms, p95 0.1048 ms, maximum 0.1848 ms on this host |
| Synthetic dataset validation | PASS | `jump_jump_pilot_example` version `0.1.0`; missing videos explicitly allowed as documented |
| Dataset example agreement | PASS AS TOOL SMOKE TEST | One comparable synthetic trial; not empirical agreement evidence |

The default pytest failure is retained because exact-command reproducibility is
part of the baseline. The controlled rerun demonstrates that source assertions
pass. The successful GitHub Windows jobs provide an independent clean-run check.

### Remote CI for the recorded revision

GitHub Actions run
`https://github.com/shakibasaee/jump-jump/actions/runs/32496314020` completed with
an overall **failure**:

| Job | Result |
|---|---|
| Python 3.11 / Windows | PASS |
| Python 3.12 / Windows | PASS |
| Python 3.11 / Ubuntu | FAIL at mypy |
| Python 3.12 / Ubuntu | FAIL at mypy |
| Build and smoke-test wheel / Ubuntu | PASS |

Both Ubuntu jobs report:

```text
src/fitness_coach/evaluation/pose_video.py:155: error: Module has no attribute "WinDLL"
src/fitness_coach/evaluation/pose_video.py:156: error: Module has no attribute "WinDLL"
```

Tests and frontend checks were skipped in the Ubuntu jobs after type checking
failed. Therefore this revision does not satisfy its declared cross-platform CI
gate even though Windows validation passes.

## Generated-contract consistency

Schemas were regenerated into new ignored directories and compared byte for byte
with the tracked schemas.

| Contract group | Result |
|---|---|
| Dataset manifest schema | MATCH |
| Squat trial-annotation schema v2 | MATCH |
| Dataset split schema | MATCH |
| Phase 4 pose-trace schema | MATCH |
| Phase 4 pose-benchmark manifest schema | MATCH |
| Phase 5 feature-dataset schema | MATCH |
| Phase 5 model-artifact schema | **STALE** |
| Phase 5 prediction-record schema | **STALE** |

The generated Phase 5 model-artifact schema is v2 and includes
`exercise_id: "squat"`; the tracked file is still v1 and lacks `exercise_id`.
The generated prediction-record schema includes schema version 2 and
`exercise_id: "squat"`; both fields are absent from the tracked file. The Python
Pydantic models and checked-in JSON schemas therefore disagree at this revision.

## Authority map for the current revision

This map describes effective authority, not a claim that the hierarchy is
already well documented.

| Concern | Effective authority | Supporting or generated material | Finding |
|---|---|---|---|
| Package metadata and supported Python | `pyproject.toml` | `.python-version`, `uv.lock` | Clear; Python 3.11/3.12 are supported |
| CI commands and matrix | `.github/workflows/ci.yml` | README and development guide | CI is operational authority; documentation omits frontend and installed-wheel smoke checks |
| Architecture boundaries | Executable package structure and `docs/architecture.md` | Archived day records | `docs/current-architecture.md` is not current and must not be treated as authority |
| Runtime exercise definitions | Packaged `resources/exercises/*.toml`, validated by `ExerciseSpec`, interpreted by analyzers | README configuration section | Clear for built-in defaults; the external override was unset during capture |
| UI camera/content contract | `resources/content/*.json`, validated by `ExerciseContent` | Browser UI | Clear for the UI, but not aligned with the dataset camera vocabulary |
| Dataset persisted contracts | Pydantic models in `dataset/schema.py` | Generated files under `dataset/schemas/` | Dataset generated schemas match their source models |
| Squat annotation structure | `TrialAnnotation` v2 in `dataset/schema.py` | CVAT vocabulary and generated JSON Schema | Structurally authoritative and squat-only |
| Squat label meaning | `ml/squat_target.py` | Phase 5 document and CVAT guide | Definitions are duplicated; no document explicitly declares a single semantic authority |
| ML feature/model/prediction contracts | Pydantic models in `ml/schema.py` | Phase 5 generated schemas | Tracked model and prediction schemas are stale |
| Pose benchmark contracts | Pydantic models in `evaluation/pose_schema.py` | Phase 4 generated schemas and protocol document | Generated schemas match |
| Reference-motion artifacts | `reference_motion.py` | Phase 11 document | Checksum and schema validation are implemented and tested |

## Contradictions and ambiguities

### Blocking or high-priority

1. **Declared CI is red on Linux.** The project claims Windows and Linux support,
   but both Ubuntu matrix jobs fail strict mypy on Windows-only `ctypes.WinDLL`
   access.

2. **Tracked Phase 5 schemas do not match runtime models.** Consumers using the
   checked-in JSON schemas can accept or produce a different contract from the
   current Pydantic implementation.

3. **Squat camera contracts use incompatible vocabularies and preferences.**
   `docs/phase-1-baseline.md` requires a 30-45 degree front-oblique view. The UI
   content contract supports `side` and `three_quarter`, preferring `side`. The
   dataset contract uses `front_oblique`, `rear_oblique`, `side_left`, and
   `side_right` and has no `three_quarter` value. Reference motion again uses
   `front`, `side`, and `three_quarter`. A capture cannot be assigned consistently
   across these contracts without an undocumented mapping.

4. **Runtime coaching cues and annotation targets use different definitions for
   similarly named concepts.** Runtime `chest_up` triggers above 30 degrees for
   250 ms, whereas the annotation target `excessive_torso_lean` uses above 45
   degrees for 150 ms. Runtime `squat_deeper` uses mean knee angle above 100
   degrees during eccentric motion, whereas `insufficient_depth` uses hip-center
   height relative to knee center at the deepest frame. Runtime `even_knees` uses
   a symmetry score below 85; the annotation target uses a 200 ms difference
   between left/right transition times. These may intentionally be different
   signals, but no versioned mapping says so.

5. **Protocol-version representations are not interoperable.** Runtime exercise
   and content contracts use integers, dataset and prediction provenance require
   semantic-version strings, and reference-motion artifacts use integers. There
   is no canonical protocol identifier tying these values together.

### Documentation and scope drift

6. **Supported-exercise documentation is stale.** The README says the release
   supports squat and vertical jump, while runtime and wheel-smoke evidence show
   squat, vertical jump, and push-up.

7. **`docs/current-architecture.md` describes a different historical repository.**
   It says the only tracked file is README and that no executable application
   exists. The current revision has 333 tracked files and a working application.

8. **Phase 3 describes a three-exercise version-1 annotation foundation while the
   active learning annotation contract is squat-only version 2.** `dataset/README`
   explains some of this split, but there is no top-level authority hierarchy.

9. **Non-squat phase vocabularies diverge.** Push-up runtime phases are `ready`,
   `descending`, `bottom`, `ascending`, and `locked_out`; dataset/docs use
   `high_plank`, `descent`, `bottom`, and `ascent`. Vertical-jump runtime phases
   are `calibrating`, `ready`, `jumping`, and `landed`; dataset/docs specify a
   six-stage sequence including `countermovement`, `propulsion`, and `flight`.
   This does not block the squat-only Phase 0 scope, but it invalidates the notion
   of one repository-wide exercise contract.

10. **Quality-gate documentation and CI are not identical.** README/development
    use explicit `src tests benchmarks` paths and list only `uv build`; CI checks
    the whole repository, adds frontend tests, and performs a fresh installed-wheel
    composition smoke test. CI's bare `uv run mypy` follows configured `files =
    ["src", "tests"]`, so benchmarks are not type-checked in CI.

11. **Project-phase documentation is not synchronized with the newly selected
    Phase 0.** The backlog still labels Phase 9 as "Now". This is planning drift,
    not a runtime defect.

## Confirmed alignments

- Squat phase vocabulary is consistently `standing`, `eccentric`, `bottom`, and
  `concentric` across runtime configuration, dataset schema, and Phase 5 target.
- The active annotation schema is squat-only v2 and enforces the four independent
  tasks plus explicit uncertain/unobservable states.
- Dataset and Phase 4 checked-in schemas are reproducible from their current
  Pydantic sources.
- Built-in TOML exercise resources load and survive a fresh wheel installation.
- Prediction records require model, feature-schema, protocol, and dataset
  provenance.
- No external exercise-configuration directory was active during this baseline.

## P0.1 decision

**P0.1 evidence capture is complete, but the repository baseline is not green.**

Do not begin P0.2 until this record is reviewed. The minimum blockers to a green
baseline are:

1. Restore the declared Linux mypy CI jobs.
2. Regenerate or otherwise reconcile the two stale Phase 5 schemas and add a
   drift check so this cannot recur silently.
3. Decide and document the authoritative squat camera vocabulary and mapping.
4. Decide whether runtime coaching rules and annotation targets are intentionally
   distinct; give each an explicit identity/version rather than relying on similar
   names.
5. Select one interoperable squat protocol identifier/version representation.
6. Remove, archive, or clearly mark historical documents that currently present
   themselves as current authority.

These are findings only. No fixes were made as part of P0.1.
