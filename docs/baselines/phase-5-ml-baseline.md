# Phase 5 ML baseline report

Status: **DRAFT — NOT TRAINED OR PUBLISHABLE**

The active baseline is squat-only feature schema v2. It contains four independently
masked targets: trial validity, phase classification, rep boundaries, and three
observable form errors. Exercise recognition and the prior cross-exercise target
mix are retired from the first model.

As of 2026-08-14, this repository contains the feature builder, subject-disjoint
window contract, gradient-boosted and neural baseline implementations, calibration,
abstention, learned-versus-heuristic comparison contracts, and model catalog.

It contains no consented training corpus, frozen predictions, trained checkpoints,
or empirical Phase 5 result. Therefore no model score, improvement over a state
machine, latency number, or deployment claim is reported. Synthetic unit tests only
verify software behavior.

Publication requires:

- versioned dataset and annotation manifests with participant-disjoint splits;
- a frozen test and difficult/failure test set not used for fitting or thresholds;
- estimator/model checksums and complete training metadata;
- learned and heuristic predictions on identical examples;
- calibration, coverage, abstention, per-stratum quality, latency, and memory results;
- independent rerun of the report generator from immutable artifacts.
