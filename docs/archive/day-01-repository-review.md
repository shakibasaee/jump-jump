# Day 1 — Repository Review and Recovery Record

**Status:** Complete  
**Date:** 2026-07-29

## Objective

Recover and inspect the existing application before implementing new features.

## Recovery actions performed

1. Inspected all workspace files, including hidden files.
2. Inspected local refs and ran Git object integrity/recovery checks.
3. Queried all remote heads and tags.
4. Inspected the remote commit and tree.
5. Checked for alternate source files in the workspace.
6. Connected the local repository to `origin`.
7. Fetched `origin/main` and created a tracking local `main` branch.

## Result

No application implementation was recoverable from the sources available to
this workspace. The only available project artifact is `README.md` at commit
`bc02deb`.

GitHub CLI metadata queries could not add further evidence because the local
CLI is not authenticated. Authentication is not required to establish the
tracked-tree result: direct Git ref and object inspection confirms the only
advertised branch and commit contents.

## Decision

Day 2 may begin as a **controlled reconstruction**. The README is the legacy
behavioral specification. This decision must be revisited if the author later
provides an uncommitted `jump_counter.py`, `pyproject.toml`, model artifact, or
sample recordings.

## Inputs still valuable from the project owner

These are non-blocking for project scaffolding but important before accuracy is
claimed:

- Any local or backup copy of `jump_counter.py`.
- The missing `pyproject.toml` or dependency/version information.
- Videos previously used to tune the thresholds.
- Expected count and score for each video.
- Target camera, operating system, and minimum acceptable FPS.
- Consent and retention requirements for recorded video.

## Deliverables

- [`current-architecture.md`](current-architecture.md)
- [`technical-debt.md`](technical-debt.md)
- This recovery record

## Day 2 readiness

Ready. Day 2 should establish the package, dependency lock, quality tooling,
configuration boundary, and CI skeleton without yet adding new exercises.

