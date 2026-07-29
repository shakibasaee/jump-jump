# Technical Debt and Bottleneck Analysis

**Review date:** 2026-07-29  
**Basis:** Repository revision `bc02deb` and the behavior documented in
`README.md`.

## Severity model

- **Critical:** prevents building, running, or validating the product.
- **High:** creates material correctness, maintainability, security, or scaling
  risk.
- **Medium:** constrains future delivery or operational quality.
- **Low:** useful improvement that does not block the initial foundation.

## Debt register

| ID | Severity | Finding | Impact | Planned treatment |
|---|---|---|---|---|
| TD-001 | Critical | Application source is not committed. | The documented product cannot run, be reviewed, or be refactored. | Reconstruct from documented behavior; characterize any later-recovered source before reuse. |
| TD-002 | Critical | Dependency manifest and lockfile are absent. | Builds are not reproducible and compatibility cannot be verified. | Create a Python 3.11 `uv` project with constrained dependencies and committed lockfile. |
| TD-003 | Critical | No tests or representative fixtures exist. | Repetition counts and scores can regress silently. | Add deterministic landmark-sequence tests and short consented video fixtures. |
| TD-004 | High | Documented design concentrates capture, inference, domain logic, rendering, and configuration in one script. | High coupling and poor testability; every new exercise increases risk. | Separate domain, pose adapter, pipeline, exercise plugin, and presentation layers. |
| TD-005 | High | Exercise thresholds appear to be fields on a global `Config` object. | Exercise-specific tuning cannot scale cleanly or be versioned per exercise. | Validate versioned exercise definitions and keep runtime settings separate. |
| TD-006 | High | Domain rules likely consume MediaPipe landmarks directly. | Switching estimators or testing without MediaPipe becomes expensive. | Map backend output to an internal `PoseFrame` contract at the boundary. |
| TD-007 | High | Model artifact is auto-downloaded without a documented checksum. | Corrupted or changed artifacts undermine reproducibility and supply-chain integrity. | Pin model URL/version, verify SHA-256, use an explicit cache, and document offline provisioning. |
| TD-008 | High | No dataset-backed accuracy baseline exists. | Claims about jump detection quality are unsupported. | Define labeled evaluation clips and report count/phase error with known limitations. |
| TD-009 | High | No privacy or retention policy is defined for camera/video input. | Future persistence or APIs could retain sensitive biometric video unintentionally. | Default to frame-ephemeral processing; document consent, retention, and redaction boundaries. |
| TD-010 | High | No CI or quality gates exist. | Broken code and incompatible dependencies can enter `main`. | Add lint, types, unit/integration tests, coverage, and platform matrix checks. |
| TD-011 | Medium | Thresholds are documented as universal defaults. | Camera angle, body proportions, frame rate, and movement style can cause false results. | Use validated defaults, per-exercise profiles, calibration, and confidence reporting. |
| TD-012 | Medium | Torso-length normalization alone is sensitive to pose and foreshortening. | Displacement estimates can change with trunk flexion and camera perspective. | Keep the MVP behavior for compatibility; benchmark alternate body scales and world coordinates. |
| TD-013 | Medium | State transitions rely on frame observations and wall-clock timing without a documented time abstraction. | Tests can be nondeterministic and variable frame rates can change behavior. | Pass monotonic timestamps into a pure temporal engine and test variable sampling rates. |
| TD-014 | Medium | Tracking loss is represented only by a consecutive-frame limit. | Behavior varies by FPS and does not express landmark-specific confidence. | Prefer elapsed-time loss policies and preserve confidence reasons in events. |
| TD-015 | Medium | Inference exceptions are reportedly caught per frame without an error taxonomy. | Persistent failures may be hidden while the UI appears alive. | Distinguish recoverable frame errors from fatal initialization/runtime failures and expose health state. |
| TD-016 | Medium | Camera grab failures are skipped without a documented limit/backoff. | A disconnected camera may create a busy loop or hung session. | Add bounded retries, backoff, metrics, and a terminal source-failure event. |
| TD-017 | Medium | No structured session/event schema exists. | Metrics, APIs, storage, and analytics would become exercise-specific. | Define versioned events and extensible metric records. |
| TD-018 | Medium | No benchmark harness or hardware metadata exists. | FPS claims cannot be reproduced or compared across releases. | Add warm-up, latency percentiles, FPS, resolution, backend, and hardware reporting. |
| TD-019 | Medium | No supported-platform contract exists. | Python/MediaPipe installation may break across operating systems or versions. | Declare supported Python/OS matrix and enforce it in CI. |
| TD-020 | Low | README contains behavior but no limitations section. | Users may interpret relative jump displacement as physical jump height or clinical-grade scoring. | Clearly label outputs, units, confidence, camera constraints, and non-clinical status. |

## Scalability bottlenecks

### Adding exercises

A single-script conditional design would grow approximately with the number of
exercise states, metrics, and feedback rules. Shared behavior would be copied or
entangled. Introduce exercise definitions, a registry, reusable feature
calculators, and isolated temporal analyzers before adding the second exercise.

### Runtime throughput

Synchronous capture, inference, analysis, and drawing in one loop means the
slowest stage controls throughput. It also encourages dropping timing context
when frames are skipped. For the first release, retain a simple pipeline but
measure each stage separately. Introduce bounded queues and worker separation
only after profiling proves it necessary.

### Backend portability

Direct use of MediaPipe result types throughout the system would make alternate
desktop, mobile, GPU, or cloud backends invasive. A stable internal landmark
schema and estimator capability metadata should isolate backend differences.

### Data growth

Saving angle values for every frame can grow quickly and complicate schema
changes. Session storage should distinguish high-frequency samples from summary
metrics, include schema versions, and make raw-frame/video retention opt-in.

### Multi-person analysis

The documented baseline and state machine assume exactly one subject. Future
multi-person support requires stable track identifiers and an analyzer instance
per tracked person. Do not place singleton exercise state in the pipeline.

## Performance bottlenecks to measure

No runtime exists, so these are hypotheses rather than measured findings:

1. Pose inference will likely dominate frame latency.
2. Repeated color conversion and frame resizing may create avoidable copies.
3. Drawing full skeletons and text can materially reduce desktop FPS.
4. Model initialization and download can dominate cold start.
5. Unbounded history for angles or FPS can increase memory over long sessions.
6. Python loops over landmarks and metrics may become significant as the metric
   catalog grows.

Day 13 benchmarks must separate capture, preprocessing, inference,
post-processing, exercise analysis, rule evaluation, drawing, and total latency.

## SOLID and design-pattern assessment

The absent source prevents direct violation claims. The documented single-file
shape nevertheless signals these risks:

- **Single Responsibility:** camera, inference, state, scoring, and UI appear
  colocated.
- **Open/Closed:** adding exercises would likely require editing the main loop.
- **Liskov Substitution:** no estimator or frame-source abstraction is defined.
- **Interface Segregation:** no explicit interfaces exist.
- **Dependency Inversion:** domain behavior appears dependent on OpenCV and
  MediaPipe rather than internal contracts.

Patterns should be introduced only where they create a testable boundary:

- Strategy for pose estimators and exercise analyzers.
- Factory/registry for exercise discovery.
- Observer/event sinks for UI, storage, and API consumers.
- Dependency injection at a single composition root.
- State pattern or explicit transition tables for temporal exercise phases.

## Risk controls for reconstruction

1. Treat README rules as acceptance requirements, not executable truth.
2. Record ambiguities rather than silently inventing behavior.
3. Build pure landmark-sequence tests before camera integration.
4. Keep compatibility tests for calibration, takeoff, landing, scoring, and
   tracking loss.
5. Avoid clinical or physical-height claims without validated data.
6. Preserve any later-recovered legacy source as an immutable reference until
   comparison is complete.

## Exit criteria for technical-debt reduction

The critical items are considered controlled when:

- A clean checkout installs reproducibly.
- The vertical-jump behavior runs from a package entry point.
- Deterministic tests cover the documented state transitions.
- Domain logic has no imports from OpenCV or MediaPipe.
- Model acquisition is pinned and integrity-checked.
- CI blocks lint, type, test, and packaging regressions.

