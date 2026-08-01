# Day 15 — Release Candidate and Production-Readiness Audit

**Status:** Complete  
**Date:** 2026-07-30
**Candidate:** `0.1.0`

## Delivered

- Built-in exercise definitions relocated into installable package resources.
- Typed-package marker and package metadata.
- Clean wheel build and isolated installed-wheel composition smoke test.
- Cross-platform Python 3.11/3.12 CI plus a dedicated packaging job.
- Non-root, health-checked container definition.
- Safe environment template and updated development workflow.
- Current architecture and deployment documentation.
- Security disclosure, privacy, model supply-chain, and safety guidance.
- Release checklist and changelog.
- README replaced with the implemented system rather than the missing legacy app.

## Acceptance assessment

The repository now provides a modular, typed, testable, configuration-driven
movement-analysis backend. Pose estimation, landmark processing, biomechanics,
exercise plugins, coaching, sessions, application services, HTTP transport, and
operations are separated behind explicit contracts. Squat and vertical-jump
behavior is covered by deterministic and data-driven regression tests.

## Release evidence

- The complete suite passes with 234 tests and 96.94% statement coverage.
- Ruff formatting and lint checks, strict Mypy analysis, and the lockfile check pass.
- Both the source distribution and `fitness_coach-0.1.0-py3-none-any.whl` build cleanly.
- The wheel contains the typed-package marker and both built-in exercise TOML resources.
- A clean virtual environment installed from the wheel composes `squat` and
  `vertical_jump` and generates an OpenAPI document with 11 paths.
- The deterministic squat-domain benchmark processes about 10,012 operations
  per second, with a 0.0904 ms median and 0.1489 ms p95 on the development host.

The benchmark excludes camera capture and MediaPipe inference, so it measures
domain overhead rather than end-to-end frame latency.

## Honest release boundary

`0.1.0` is a production-oriented **foundation release**, not a clinically
validated or internet-ready fitness product. The following remain required for
a public multi-user production deployment:

- authentication, authorization, TLS, and distributed rate limiting;
- durable encrypted session storage and migrations;
- shared metrics/tracing export for multi-worker deployments;
- approved, checksum-verified model provisioning;
- raw-media ingestion or a documented client-side pose pipeline;
- dataset-backed accuracy, bias, reliability, and device benchmarks;
- privacy, retention, consent, accessibility, and safety validation.

These items require product policy, infrastructure, representative datasets, or
external validation and should not be simulated inside the repository.
