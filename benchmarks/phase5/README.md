# Phase 5 benchmark artifacts

Tracked files are schemas, manifests, catalogs, and report templates only. Generated
features, checkpoints, logits, predictions, and reports belong under ignored
`benchmarks/phase5/runs/` or `artifacts/ml/` directories.

The example feature manifest is intentionally non-runnable until its referenced
Phase 3 dataset/split/annotation and Phase 4 pose-trace files are supplied.

The active target is `squat` feature schema v2 with four independent tasks. A run
is invalid if it includes non-squat sources, treats uncertain/unobservable labels
as negatives, or reports a general good-form score.
