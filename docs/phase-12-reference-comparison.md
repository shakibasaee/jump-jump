# Phase 12 - Reference comparison and synchronized replay

Phase 12 implements an interpretable comparison baseline. It compares canonical
pose and biomechanics, never raw user and instructor pixels.

## Comparison pipeline

1. Buffer one complete user repetition.
2. Validate camera, viewpoint, landmarks, and phase coverage.
3. Normalize user and reference pose by pelvis, scale, and orientation.
4. Align corresponding phases with constrained Dynamic Time Warping.
5. Compare exercise-relevant angle, ROM, timing, bone-vector, and stability
   trajectories.
6. Weight evidence by confidence and viewpoint observability.
7. Rank deviations and produce a small number of actionable observations.

The primary UX is a synchronized post-repetition replay with a phase timeline
and highlighted evidence. Live coaching remains deliberately sparse: at most one
cue, rate-limited, and only when delaying feedback is less useful than speaking.

## Output contract

A deviation identifies the protocol, reference, metric, phase, direction,
magnitude, tolerance, confidence, supporting timestamps, and abstention reason.
It is an observation, not a diagnosis or guarantee of safety.

## Exit evidence

Evaluate alignment timing, per-error precision/recall, calibration, coverage,
abstention, latency, and memory on frozen participant-disjoint data. See
[TODO.md](../TODO.md) for tasks.

## Current implementation boundary

The baseline aligner now requires phase markers for both sequences, requires the
same ordered phase sequence, rejects uncovered frames, and permits DTW cells only
when user and reference phases match. This is a genuine phase constraint, not a
label attached after unconstrained alignment. Full viewpoint normalization,
metric-specific deviations, synchronized product replay, and frozen-data
evaluation are still required before Phase 12 is complete.
