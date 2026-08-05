# Phase 13 - Learned reference similarity

Phase 13 evaluates whether learned temporal representations improve on the
interpretable Phase 12 baseline. It begins only after real labeled comparison
pairs and a frozen test set exist.

## Modeling

Start with a Siamese or contrastive causal temporal encoder over canonical pose,
motion features, masks, and phase context. Similarity is not corrective feedback;
separate supervised heads predict narrow, protocol-defined errors. Camera-quality
abstention remains mandatory.

Training data must include acceptable human variation, incorrect movements,
invalid trials, difficult capture conditions, and participant-disjoint splits.
Calibration and operating thresholds use validation data only.

## Rollout

Compare the learned model with identical Phase 12 inputs and trials. Register all
artifacts, begin in shadow mode, inspect disagreement cases, and use canary rollout
with rollback. Do not replace the heuristic path merely because a checkpoint can
run.

## Exit evidence

The learned system must improve frozen-test task metrics while satisfying
calibration, selective-risk, subgroup, memory, and latency gates. See
[TODO.md](../TODO.md) for tasks.
