# Release Checklist

## Automated gate

- [ ] Lockfile check passes.
- [ ] Ruff format and lint pass.
- [ ] Strict Mypy passes for source, tests, and benchmarks.
- [ ] Tests pass above 90% branch-aware coverage.
- [ ] Regression fixtures pass unchanged or receive explicit review.
- [ ] Performance budget passes and benchmark evidence is recorded.
- [ ] Source distribution and wheel build successfully.
- [ ] Wheel installs in a clean environment and loads both built-in exercises.

## Security and operations

- [ ] Dependency, secret, and container scans are reviewed.
- [ ] Model origin, version, license, and SHA-256 are recorded.
- [ ] TLS, identity, rate limiting, and exact trusted hosts are configured.
- [ ] Durable storage, backup, retention, deletion, and encryption are defined.
- [ ] Logs and telemetry contain no pose payloads or personal health data.
- [ ] Runbooks cover startup, readiness failure, rollback, and data incidents.

## Product evidence

- [ ] Accuracy is evaluated on consented representative data.
- [ ] False count, phase, feedback, and tracking-loss rates meet target criteria.
- [ ] Camera placement and supported-device constraints are documented.
- [ ] Accessibility and user-safety review is complete.
- [ ] Clinical claims are absent unless separately validated and approved.
