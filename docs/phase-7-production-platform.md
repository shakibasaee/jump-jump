# Phase 7 production platform

This phase establishes production boundaries; it does not claim that the local
SQLite profile is a globally distributed deployment.

## Identity and authorization

The API supports high-entropy bearer API keys in the form `credential_id.secret`.
Only SHA-256 digests remain in the authenticator after composition. Roles are
deny-by-default: athletes and coaches can read exercises and operate sessions,
operators can read operational/model state, and administrators have all
permissions. Session access also checks tenant and subject ownership, independently
of role permission.

Human-facing deployments should terminate TLS at a trusted gateway and replace
static API keys with an OIDC provider supporting short-lived tokens and MFA. Never
place credentials in query strings. WebSockets authenticate with their first JSON
message (`{"token":"..."}`) when an Authorization header is unavailable.

Production startup requires authentication and durable storage. Example:

```text
FITNESS_COACH_ENVIRONMENT=production
FITNESS_COACH_STORAGE_BACKEND=sqlite
FITNESS_COACH_AUTH_ENABLED=true
FITNESS_COACH_AUTH_CREDENTIALS_JSON=[{"credential_id":"athlete-a","token":"athlete-a.<at-least-32-total-characters>","subject_id":"user-a","tenant_id":"tenant-a","roles":["athlete"]}]
FITNESS_COACH_SECURITY_HTTPS_ONLY=true
```

Supply secrets through the deployment secret manager, not a committed `.env`.

## Data placement and retention

- `sessions.sqlite3` contains compact completed-session summaries.
- `pose.sqlite3` contains compressed high-frequency landmarks and estimator
  metadata. It deliberately stores no image pixels or audio.
- `control.sqlite3` contains object ownership, active-session leases, model
  versions, experiments, and deployment history.

`DELETE /v1/history/{session_id}` removes the high-frequency pose series, completed
summary, and access metadata after object authorization. Aborting an active session
also deletes its accumulated pose series. A deployment must schedule retention
deletion and apply approved subject-deletion requests to backups according to its
documented erasure policy. Backups require the same retention and access controls as
primary data.

## Scaling boundary

SQLite WAL and leases support a modest single-host, multi-process profile. Active
temporal analyzers remain in the owning process, so the load balancer must route a
session consistently to its owner. Leases prevent simultaneous ownership but do
not serialize analyzer state for failover.

For multi-host production, implement the existing ports with PostgreSQL (summaries,
ACL, registry), an append-optimized time-series/object store (pose samples), and
Redis or another consensus-capable lease service. Route by session ID or forward
to the recorded owner. A lease expiry permits takeover only after live analyzer
state has been reconstructed or the trial has been explicitly restarted.

## Model operations

The SQLite registry records immutable `(model_id, version, checksum)` identities,
experiment parameters/metrics, deployment revisions, deterministic percentage
rollouts, and rollback history. Shadow routing never substitutes a shadow result
for the primary response. `ShadowEvaluator` records agreement, labeled accuracy,
and latency delta over a bounded window.

## Operations

- `/internal/metrics` exposes bounded HTTP aggregates.
- `/internal/metrics/prometheus` exposes platform counters.
- `/internal/dashboard` exposes node, storage, HTTP, and data-quality state.
- `ops/prometheus/alerts.yml` defines initial availability, latency, abstention,
  tracking, and drift alerts.
- `ops/grafana/fitness-coach-dashboard.json` is a provisionable dashboard starter.

Operational endpoints require `operations:read`. Alert thresholds are starting
values and must be tuned from a measured baseline. Metrics contain no credentials,
landmarks, images, or subject identifiers.

## Security checklist

- TLS and HSTS at the public edge; explicit trusted hosts.
- Secret-manager injection and key rotation.
- Separate athlete, coach, operator, and administrator credentials.
- Log redaction and no pose payloads in logs.
- Database and backup encryption, least-privilege filesystem permissions.
- Rate limits at both gateway and application boundary.
- Retention/deletion jobs and audited restore tests.
- Dependency, container, and infrastructure scanning in CI.
- Incident response runbook and tested credential revocation.
