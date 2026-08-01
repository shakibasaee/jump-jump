# Phase 5 ML baseline report

Status: **DRAFT — NOT TRAINED OR PUBLISHABLE**

As of 2026-08-01, this repository contains the feature builder, subject-disjoint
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

