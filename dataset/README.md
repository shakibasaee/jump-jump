# Dataset workspace

This directory holds versioned, non-identifying dataset specifications and
synthetic examples. It must not contain names, contact details, signed consent
forms, participant-ID lookup tables, or raw participant video in Git.

The active first-ML annotation contract is squat-only schema v2 with four tasks.
The broader manifest can describe future exercises, but the Phase 5 feature builder
rejects non-squat sources. Do not collect the larger pilot until the squat v2
protocol thresholds and inter-rater instructions pass the calibration dry-run.

For the current candidate contract, `src/fitness_coach/ml/squat_target.py` is the
semantic source for task and form-error meanings, while
`src/fitness_coach/dataset/schema.py` is the structural persistence source. The
tracked JSON Schemas are generated artifacts. Runtime coaching-rule outputs are
not annotation labels and must not be used as ground truth.

## Layout

- `schemas/`: generated JSON Schemas for manifests and normalized annotations.
- `examples/`: synthetic metadata and annotations used by tests and tutorials.
- `cvat/`: the controlled label vocabulary and CVAT annotation workflow.
- `DATACARD.template.md`: required dataset-release documentation.
- `VERSIONING.md`: immutable version and split rules.
- `raw/`, `private/`, and `exports/`: local-only paths ignored by Git.

Validate the example, create subject-disjoint splits, and measure agreement:

```powershell
uv run fitness-coach-dataset validate dataset/examples/manifest.json --allow-missing-videos
uv run fitness-coach-dataset split dataset/examples/manifest.json --output split.json
uv run fitness-coach-dataset agreement `
  dataset/examples/annotations/trial001-rater-a.json `
  dataset/examples/annotations/trial001-rater-b.json
uv run fitness-coach-dataset schema --output-directory dataset/schemas
```

The example video hashes and paths are placeholders. `--allow-missing-videos`
skips only video existence and checksum checks; annotations are still parsed and
cross-validated. Do not use that flag when accepting recorded data.
