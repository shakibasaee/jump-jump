# Day 12 — Composition Root and Application Service

**Status:** Complete  
**Date:** 2026-07-30

## Delivered

- One composition root for validated configuration and concrete dependencies.
- Automatic loading and registration of built-in exercise definitions.
- Installed entry-point plugin discovery at the application boundary.
- Framework-neutral service suitable for CLI, HTTP, desktop, or mobile adapters.
- Exercise catalog use case.
- Start, analyze, inspect, finish, and abort session use cases.
- Completed-session lookup and filtered history use cases.
- Automatic analyzer, coaching engine, and session coordinator composition.
- Multiple isolated active sessions with per-session synchronization.
- Duplicate active and historical session identifier protection.
- Environment-configurable exercise directory and set-rest policy.

## Dependency graph

```text
Settings + Exercise TOML + Entry Points + SessionStore
                         |
                         v
                 ApplicationContainer
                         |
                         v
                FitnessCoachService
                  |              |
                  v              v
        Active session map   Session history
                  |
                  v
    Analyzer -> Coaching -> SessionCoordinator
```

Only the composition root knows concrete squat and vertical-jump registrars.
The application service depends on registry and storage contracts, while UI and
transport adapters need only call its stable use cases.

## Concurrency model

Each active session owns a fresh stateful analyzer and a dedicated lock.
Different sessions can progress independently; operations targeting the same
session are serialized to protect temporal state and event ordering.

## Day 13 readiness

The service layer is transport-neutral and now provides the exact boundary
needed for an HTTP API, typed request/response schemas, and health endpoints.
