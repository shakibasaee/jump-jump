# Dataset card: jump_jump_pilot_example 0.1.0

Status: synthetic example; no participant recordings

This four-subject manifest and its two annotation files contain invented metadata
only. Video paths and checksums are placeholders. It demonstrates validation,
four-way subject-disjoint splitting, and agreement reporting; it cannot support
accuracy, fairness, privacy, clinical, safety, or population claims.

The illustrative agreement report contains two reps labeled independently by two
fictional raters. `insufficient_depth` agrees on both binary rep units (kappa 1.0),
while `knee_inward` disagrees on both (kappa -1.0). Those numbers test the tool and
must never be reported as pilot results.

Protocols: Phase 1 version 1.0.0. Schema: version 1. Split seed:
`phase3-example-v1`. All four invented participant IDs are assigned to distinct
train, validation, frozen-test, and difficult-test groups. `p004` is the
difficult-test example because its trial declares deliberate occlusion and
incorrect-angle conditions.

No external dataset was downloaded or redistributed for this example. See the
project's public dataset selection and governance documents before real capture
or source acquisition.
