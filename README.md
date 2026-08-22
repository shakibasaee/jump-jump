# Jump Jump — AI Fitness Coach Foundation

Jump Jump is a typed, configuration-driven Python platform for real-time human
movement analysis. It converts estimator-neutral pose landmarks into exercise
phases, repetitions, biomechanics metrics, coaching feedback, sets, and session
history through a versioned HTTP API.

The current release supports **squats**, **vertical jumps**, and **push-ups**. It is a
production-oriented engineering foundation, not a clinical device or a fully
validated commercial coaching product.

## Capabilities

- MediaPipe Pose adapter behind a backend-neutral estimator protocol.
- Landmark confidence gating, normalization, smoothing, and loss recovery.
- Joint angles, ROM, cadence, symmetry, displacement, and quality scores.
- Plugin-based exercise analyzers with validated TOML definitions.
- Configurable real-time coaching rules with debounce and cooldown.
- Session lifecycle, automatic set grouping, and immutable history records.
- Framework-neutral application service and typed FastAPI transport.
- Correlation IDs, structured logs, health probes, metrics, request limits, and
  trusted-host enforcement.
- Deterministic regression fixtures, strict typing, coverage gates, and latency
  benchmarks.

## Architecture

```text
ImageFrame -> PoseEstimator -> PoseFrame -> ExerciseAnalyzer
                                              |
                                              v
                                      FeedbackRuleEngine
                                              |
                                              v
                                      SessionCoordinator
                                              |
                  HTTP API <- ApplicationService -> SessionStore
```

Domain and exercise logic do not import FastAPI, OpenCV, or MediaPipe. New
exercise packages register a validated definition and analyzer factory without
changing the analysis engine.

## Requirements

- Python 3.11 or 3.12
- [uv](https://docs.astral.sh/uv/)
- MediaPipe extra only when running local pose inference

## Setup

```powershell
uv sync --all-groups
```

Include MediaPipe when needed:

```powershell
uv sync --all-groups --extra mediapipe
```

Include offline model-training dependencies when working on Phase 5:

```powershell
uv sync --all-groups --extra ml
```

## Run the API

```powershell
uv run fitness-coach-api
```

Default URLs:

- Live workout interface: `http://127.0.0.1:8000/`
- API documentation: `http://127.0.0.1:8000/docs`
- Readiness: `http://127.0.0.1:8000/health/ready`
- Operational metrics: `http://127.0.0.1:8000/internal/metrics`

The live workout interface performs MediaPipe pose detection in the browser and
sends canonical pose landmarks to the API. Camera frames remain in the browser
and are not retained by the default application. The first model load requires
internet access; subsequent caching depends on the browser.

## Quality gates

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

The CI package job also installs the built wheel into a clean Python 3.12
environment and verifies that all three exercise definitions and content records
are packaged. The workflow file is the operational source of truth for this
smoke test.

Run the analyzer-only latency benchmark:

```powershell
uv run python benchmarks/benchmark_squat.py --iterations 10000
```

## Configuration

Deployment settings use the `FITNESS_COACH_` prefix. See [.env.example](.env.example)
for supported operational values. Exercise and coaching thresholds are
versioned package resources and can be replaced with an external directory via
`FITNESS_COACH_EXERCISE_CONFIG_DIRECTORY`.

## Documentation

- [Architecture](docs/architecture.md)
- [Development](docs/development.md)
- [Deployment](docs/deployment.md)
- [Security policy](SECURITY.md)
- [Release checklist](docs/release-checklist.md)
- [Phase 1 baseline and evaluation protocol](docs/phase-1-baseline.md)
- [Phase 0.2 contract audit and freeze](docs/p0-2-contract-audit-and-freeze.md)
- [Phase 2 probabilistic analysis foundation](docs/phase-2-foundation.md)
- [Phase 3 dataset foundation](docs/phase-3-dataset-foundation.md)
- [Phase 4 pose-pipeline validation](docs/phase-4-pipeline-validation.md)
- [Phase 4 baseline report](docs/baselines/phase-4-pose-pipeline-baseline.md)
- [Phase 5 first ML models](docs/phase-5-first-ml-models.md)
- [Phase 5 baseline report](docs/baselines/phase-5-ml-baseline.md)
- [Phase 6 personalized coaching](docs/phase-6-personalized-coaching.md)
- [Phase 7 production platform](docs/phase-7-production-platform.md)
- [Phase 8 edge and advanced capabilities](docs/phase-8-edge-and-advanced.md)
- [Phase 9 exercise catalog and demonstration media](docs/phase-9-exercise-catalog-and-media.md)
- [Phase 10 push-up vertical slice](docs/phase-10-push-up-vertical-slice.md)
- [Phase 11 reference-motion artifacts](docs/phase-11-reference-motion-artifacts.md)
- [Phase 12 reference comparison and synchronized replay](docs/phase-12-reference-comparison.md)
- [Phase 13 learned reference similarity](docs/phase-13-learned-reference-similarity.md)
- [Phase 14 validated exercise expansion](docs/phase-14-validated-exercise-expansion.md)
- [Implementation backlog](TODO.md)
- [Historical implementation diary](docs/archive/README.md)

## Important limitations

- Outputs are image-plane estimates, not clinical measurements.
- No dataset-backed accuracy claim has been established yet.
- Development defaults remain process-local; the production profile requires
  authentication and durable storage.
- The SQLite production adapter supports a modest single-host profile and requires
  sticky routing for active temporal sessions; multi-host deployments need shared
  implementations of the existing persistence and lease ports.
- The bundled model is not downloaded automatically; operators must provision
  and verify their chosen MediaPipe model artifact.

## License

[MIT](LICENSE)
