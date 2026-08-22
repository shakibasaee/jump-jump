# Development Guide

## Supported environment

- Python 3.11 and 3.12
- Windows and Linux
- `uv` 0.11.32 for dependency and environment management (the CI/Docker pin)

## Bootstrap

```powershell
uv python install 3.12
uv sync --all-groups
```

For local MediaPipe inference:

```powershell
uv sync --all-groups --extra mediapipe
```

## Required checks

```powershell
uv lock --check
uv sync --locked --all-groups
uv run ruff check .
uv run ruff format --check .
uv run mypy
uv run pytest
npm test
uv build
```

The CI package job additionally installs the wheel into a clean Python 3.12
environment and verifies the packaged three-exercise catalog and content
composition. Treat `.github/workflows/ci.yml` as the operational source of truth
when changing these gates.

### Windows pytest directory permissions

If `uv run pytest` reports access denied for `.pytest_cache` or a
`%TEMP%\pytest-of-*` directory, repair that user-owned directory's ACL/ownership
outside the repository. The source tree does not require a custom temp path.
For diagnosis only, the following keeps the same tests and coverage gate while
bypassing the two cache locations:

```powershell
uv run pytest --basetemp=artifacts/pytest-basetemp -p no:cacheprovider
```

Do not treat that workaround as a substitute for the standard command in CI.

## Applications

```powershell
uv run fitness-coach --json
uv run fitness-coach-api
```

API documentation is available at `http://127.0.0.1:8000/docs`.

## Configuration policy

Deployment settings use the `FITNESS_COACH_` prefix. Built-in exercise and
coaching definitions are packaged under `fitness_coach/resources/exercises` so
wheel installs work independently of the repository. Set
`FITNESS_COACH_EXERCISE_CONFIG_DIRECTORY` to use an external validated catalog.

Application settings must not contain exercise thresholds. Exercise-specific
behavior belongs in a versioned definition, while secret material belongs in a
deployment secret manager rather than `.env` or source control.

## Dependency policy

- Runtime dependencies belong under `[project].dependencies`.
- Developer tools belong in `[dependency-groups].dev`.
- Optional inference backends belong in named extras.
- Commit `uv.lock` and install with `--locked` in CI and containers.
- Run the full gate and wheel smoke test after dependency changes.
