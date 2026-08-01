# Day 2 — Project Foundation

**Status:** Complete  
**Date:** 2026-07-29

## Delivered

- Installable `src/fitness_coach` Python package.
- Python 3.11–3.12 support policy with Python 3.11 preferred locally.
- Reproducible `uv.lock` dependency lock.
- Separate runtime and development dependency groups.
- Validated, environment-driven application settings.
- Central structured-logging configuration.
- Diagnostic `fitness-coach` command-line entry point.
- Ruff linting and formatting policy.
- Strict Mypy configuration.
- Pytest with branch coverage and a 90% minimum gate.
- Pre-commit configuration.
- Windows and Linux GitHub Actions matrix for Python 3.11 and 3.12.
- Environment template, ignore rules, and line-ending policy.
- Development and dependency-management documentation.

Pose estimation, landmarks, exercise state, and biomechanics are intentionally
absent. Their domain contracts belong to Day 3 and must not depend on OpenCV or
MediaPipe.

## Verification

The foundation was verified on Windows with CPython 3.12.13:

| Check | Result |
|---|---|
| `ruff check .` | Passed |
| `ruff format --check .` | Passed |
| `mypy` | Passed, strict mode |
| `pytest` | 7 passed |
| Branch coverage | 100% |
| Diagnostic CLI | Returned status `ready` |
| `uv lock --check` | Passed |
| `git diff --check` | Passed |

## Architecture boundaries established

- Root settings contain deployment concerns only.
- Exercise thresholds and model selection will use independent configuration.
- Logging is configured at the application boundary.
- The CLI imports application configuration but contains no analysis logic.
- Runtime code is importable from `src/`; repository-relative imports are not
  used.

## Day 3 readiness

Ready. Day 3 should define framework-independent domain contracts for pose
frames, landmarks, confidence, exercise phases, repetition events, feedback
events, and session metrics. Tests should use immutable deterministic objects
and must not require a camera or ML runtime.

