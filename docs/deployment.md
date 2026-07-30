# Deployment Guide

## Local release mode

```powershell
uv sync --locked
$env:FITNESS_COACH_ENVIRONMENT = "production"
$env:FITNESS_COACH_LOG_JSON = "true"
uv run fitness-coach-api
```

## Container

```bash
docker build -t jump-jump:0.1.0 .
docker run --rm -p 8000:8000 \
  -e FITNESS_COACH_API_ALLOWED_HOSTS=localhost,127.0.0.1,your-api.example.com \
  jump-jump:0.1.0
```

The image is a non-root landmark-analysis API and does not install the optional
MediaPipe backend. Build a separate inference image with the extra and required
native libraries when server-side image inference is part of the deployment.

## Required production controls

1. Terminate TLS at an authenticated gateway.
2. Configure exact trusted hosts and external rate/body limits.
3. Restrict `/internal/metrics` to the operator network.
4. Replace `InMemorySessionStore` with durable encrypted storage.
5. Define consent, retention, deletion, and audit procedures.
6. Provision model artifacts offline and verify recorded SHA-256 values.
7. Export logs and metrics without pose payloads or user health information.
8. Run vulnerability, secret, dependency, and container scans.
9. Validate accuracy and thresholds for the target camera, population, and use.
10. Use rolling deployment with `/health/ready` and graceful termination.

## Health and shutdown

- `/health/live` confirms the process is responding.
- `/health/ready` confirms exercise composition succeeded.
- `FITNESS_COACH_API_GRACEFUL_SHUTDOWN_SECONDS` controls Uvicorn drain time.

Readiness does not validate an external database or pose model because neither
is part of the default container. Adapters must extend readiness when added.
