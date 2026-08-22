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

## Runtime and learning contracts

Online analyzer states and coaching cues are not annotation ground truth.
Exercise TOML phase IDs describe the minimum states needed by a real-time state
machine, while dataset phase IDs describe intervals a human annotator can label.
Likewise, a coaching rule is a latency-sensitive product heuristic; an
annotation target is a reproducible definition used to train and evaluate a
model. A cue firing must never be converted into a training label.

The distinction is visible today: squat's `chest_up` rule uses live torso lean
and duration thresholds that differ from the `excessive_torso_lean` annotation
definition. Push-up and vertical-jump runtime states are also coarser than their
future annotation vocabularies. No mapping for those non-squat vocabularies is
approved yet, so they must remain separate until a versioned mapping is reviewed.

Schema, protocol, model, feature, and dataset versions identify different
contracts. Existing integer and semantic-version representations are not
implicitly interchangeable; compatibility requires an explicit migration or
mapping decision.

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
