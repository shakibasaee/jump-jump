# Security Policy

## Supported version

Security fixes currently target the latest `0.1.x` release line.

## Reporting a vulnerability

Do not open a public issue for a suspected vulnerability. Use the repository's
GitHub **Security → Report a vulnerability** workflow. Include affected
versions, reproduction steps, impact, and any proposed mitigation. Do not
include real user images, video, landmarks, access tokens, or health data.

## Deployment boundary

The application does not provide built-in authentication, authorization, TLS,
distributed rate limiting, or tenant isolation. Deploy it behind an authenticated
TLS gateway and restrict `/internal/metrics` to operators. Configure exact
trusted hosts; do not use `*` for an internet-facing service.

The default in-memory session store is intended for development and single
process evaluation. Select a durable, access-controlled store before retaining
user history. Define consent, retention, deletion, encryption, and audit policy
before processing identifiable movement data.

## Model and dependency supply chain

- Provision pose models explicitly from an approved source.
- Record model version and SHA-256; verify before startup.
- Use `uv.lock` with `uv sync --locked`.
- Pin CI actions and production container base images by immutable digest where
  organizational policy requires full provenance.
- Review dependency and container vulnerability scans before release.

## Safety statement

This software is not a medical device. Its output must not diagnose injury,
prescribe rehabilitation, or replace a qualified clinician. Exercise thresholds
are engineering defaults and require population- and use-case-specific
validation.
