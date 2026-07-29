# Development Guide

## Supported environment

- Python 3.11 or 3.12
- Windows or Linux
- `uv` for Python installation, dependency resolution, and task execution

Python 3.11 is the preferred local version because the pose stack introduced in
a later sprint must remain compatible with MediaPipe.

## Bootstrap

```bash
uv python install 3.11
uv sync --all-groups
```

Install the optional MediaPipe inference backend when needed:

```bash
uv sync --all-groups --extra mediapipe
```

Copy `.env.example` to `.env` only when overriding the safe defaults. `.env` is
ignored and must never contain committed credentials.

## Quality commands

```bash
uv run ruff check .
uv run ruff format --check .
uv run mypy
uv run pytest
uv run pre-commit run --all-files
```

To install the local Git hooks:

```bash
uv run pre-commit install
```

## Diagnostic CLI

```bash
uv run fitness-coach
uv run fitness-coach --json
uv run fitness-coach --version
```

The CLI currently verifies packaging, configuration, and logging. Exercise and
pose commands will be added only after their domain contracts are designed.

## Configuration policy

Application settings use the `FITNESS_COACH_` environment prefix. The root
settings object is reserved for deployment-level concerns. Exercise thresholds,
pose models, and coaching rules will use separate versioned configuration
objects so they can evolve independently.

## Dependency policy

- Declare runtime dependencies under `[project].dependencies`.
- Declare development-only tools under `[dependency-groups].dev`.
- Commit `uv.lock`.
- CI must install with `uv sync --locked --all-groups`.
- Dependency changes require a regenerated lockfile and the complete quality
  suite.
