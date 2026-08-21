# Phase 11 - Reference-motion artifacts

Phase 11 converts reviewed demonstration videos into immutable motion artifacts.
A displayed video is instructional content; it becomes a comparison reference
only after pose extraction, quality checks, annotation, and protocol review.

## Artifact contents

Each artifact includes canonical pose, confidence and missing-data masks, phase
intervals, repetition boundaries, joint angles, bone vectors, motion features,
viewpoint observability, acceptable tolerance bands, estimator metadata, and the
source checksum.

References describe an acceptable movement envelope rather than demanding an
exact copy of one instructor. Body proportions, mobility, pace, and valid
exercise variations must remain representable.

## Pipeline

An offline, reproducible command extracts the reference trace. A reviewer then
confirms phase boundaries, observability, and protocol compatibility before the
artifact can become active. Replacing a video or estimator produces a new
artifact version.

## Exit evidence

Every supported exercise resolves to a reviewed, checksummed reference artifact
that passes corruption, completeness, plausibility, and reproducibility checks.
See [TODO.md](../TODO.md) for tasks.

## Current implementation boundary

The artifact contract, deterministic builder, verified file and directory
loaders, immutable registry, artifact-tamper detection, and optional source-media
checksum verification are implemented. Loading fails closed before an artifact
can enter comparison. Reviewed reference traces for every exercise, automated
pose extraction from demonstrations, bone plausibility, and protocol-level
activation remain evidence tasks; recorded checksums alone do not make a trace a
valid movement reference.
