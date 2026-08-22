# Phase 3 dataset foundation

Status: **historical workflow foundation; current schema scope clarified below**.

Phase 3 established a consent-first, subject-disjoint dataset workflow for the
three versioned exercise protocols. The current executable contract has since
split its versions by responsibility: `DatasetManifest` and `SplitManifest`
remain broad version-1 contracts, while `TrialAnnotation` is now the active
squat-only version-2 annotation contract. There is no active push-up or
vertical-jump annotation contract. This phase creates contracts and tooling; it
does not claim that a real pilot has already been recorded or that model accuracy
is dataset-validated.

## Deliverables

- Strict version-1 manifest and split schemas connect pseudonymous participants,
  sessions, capture devices, protocol versions, trials, consent, and immutable
  subject-level assignments. The squat-only version-2 annotation schema connects
  trial validity, rep boundaries, phases, controlled form labels, occlusions,
  task uncertainty, annotator confidence, and abstention reasons.
- Validation checks references, consent status, relative paths, hashes, trial
  IDs, annotation bounds, and schema conformance.
- Deterministic subject-level splitting keeps every session and device for a
  participant in exactly one of `train`, `validation`, `frozen_test`, or
  `difficult_test`.
- Pairwise binary Cohen's kappa is reported per form label together with unit
  count, observed/expected agreement, and positive prevalence. Raw agreement is
  retained because kappa can be unstable for rare labels.
- CVAT is the adopted annotation interface; normalized versioned JSON remains
  the evaluation contract.
- Governance templates cover consent, privacy, access, retention, withdrawal,
  and deletion. Project owners must adapt them to applicable law and obtain any
  required ethics or institutional review before recruitment.

## Workflow

1. Approve the governance documents and freeze the protocol and label versions.
2. Assign a pseudonymous participant ID; store the identity lookup and signed
   consent separately from the dataset.
3. Record according to the pilot plan and immediately calculate each media
   SHA-256 checksum.
4. Add metadata to the manifest and run validation without the missing-video
   exception.
5. Annotate in CVAT, normalize to the JSON annotation schema, and double-label
   the audit subset without showing model predictions.
6. Measure agreement and adjudicate material disagreements. Do not overwrite
   original rater files.
7. Generate the subject-disjoint split once. A changed participant set, label,
   protocol, annotation, or split requires a dataset version bump.
8. complete a data card, seal the frozen test labels from developers, and record
   all access and release decisions.

## Commands

```powershell
uv run fitness-coach-dataset schema --output-directory dataset/schemas
uv run fitness-coach-dataset validate path/to/manifest.json
uv run fitness-coach-dataset split path/to/manifest.json --output path/to/splits.json --seed phase3-v1
uv run fitness-coach-dataset agreement annotation-a.json annotation-b.json --output agreement.json
```

Split output is intentionally write-once. The CLI refuses to replace an existing
file so a test set cannot drift silently.

## Acceptance criteria

- All media and annotation files validate with no missing-file exception.
- Consent is current and withdrawal requests have no linked trials in a release.
- Participant IDs are disjoint across all four splits.
- Each difficult-test participant has at least one deliberate failure trial.
- The audit subset has two independent annotations plus adjudication provenance.
- Agreement results, limitations, source licenses, version history, and counts by
  exercise/device/view/failure category are included in the data card.

The implementation is in `src/fitness_coach/dataset`; the working layout and
synthetic example are in `dataset/`.
