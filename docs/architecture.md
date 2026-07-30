# Architecture

## Boundaries

```text
Transport (FastAPI)
        |
Application service / composition root
        |
Session coordinator ---- SessionStore port
        |
Coaching decorator
        |
Exercise analyzer ---- Exercise registry / TOML definitions
        |
Biomechanics and landmark processing
        |
PoseFrame domain contract
        |
PoseEstimator port ---- MediaPipe / fake adapters
```

Dependencies point inward toward framework-neutral contracts. Domain,
biomechanics, exercise, coaching, and session code do not depend on FastAPI or
MediaPipe. Concrete technology is selected at the composition root.

## Extension points

- `PoseEstimator` for alternate inference backends such as MoveNet or ONNX.
- `ExerciseAnalyzer` and `ExerciseRegistry` for movement plugins.
- Declarative `coaching_rules` for cues without analyzer edits.
- `SessionStore` for SQL, cloud, or event-store persistence.
- Application service for HTTP, desktop, mobile, or streaming transports.
- Operational metrics adapter for OpenTelemetry or Prometheus export.

## Runtime state

Analyzers and coaching engines are stateful per tracked subject and session.
The application service creates a fresh stack per active session and serializes
commands for that session. Separate sessions do not share movement state.

## Data policy

The core retains scalar session aggregates, not images or video. Pose frames are
ephemeral unless an external adapter explicitly persists them. This minimizes
default privacy exposure but does not replace a deployment retention policy.

## Current scaling limits

- In-memory history is not durable or shared between workers.
- Operational metrics are process-local.
- One analyzer instance supports one stable track.
- The HTTP API accepts canonical landmarks, not raw media streams.
- CPU/GPU inference scaling and backpressure remain deployment responsibilities.
