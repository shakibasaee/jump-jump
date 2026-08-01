# Day 13 — Typed HTTP API

**Status:** Complete  
**Date:** 2026-07-30

## Delivered

- FastAPI transport adapter over the framework-neutral application service.
- Versioned `/v1` exercise, analysis, session, and history routes.
- Liveness and readiness health probes.
- Strict Pydantic request schemas with forbidden unknown fields.
- Canonical landmark-list input with duplicate-name rejection.
- Discriminated repetition and feedback event responses.
- Stable not-found and conflict error envelopes.
- Generated OpenAPI, Swagger UI, and ReDoc documentation.
- Uvicorn production server entry point with configurable host and port.
- Full HTTP contract tests through FastAPI's HTTPX-backed test client.

## Endpoints

```text
GET    /health/live
GET    /health/ready
GET    /v1/exercises
POST   /v1/exercises/{exercise_id}/sessions
POST   /v1/sessions/{session_id}/frames
GET    /v1/sessions/{session_id}/snapshot
POST   /v1/sessions/{session_id}/finish
DELETE /v1/sessions/{session_id}
GET    /v1/history
GET    /v1/history/{session_id}
```

Run locally with:

```powershell
fitness-coach-api
```

The default bind address is `127.0.0.1:8000`. Production deployments can set
`FITNESS_COACH_API_HOST` and `FITNESS_COACH_API_PORT`. Authentication and TLS
belong at the gateway or a future identity adapter; the API should not be
exposed publicly without them.

## Day 14 readiness

The production path is now externally callable and machine documented. Day 14
can focus on observability, performance benchmarks, regression fixtures, and
operational hardening before the final production-readiness day.
