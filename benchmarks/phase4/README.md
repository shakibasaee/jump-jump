# Phase 4 benchmark workspace

`manifest.template.json` defines the real-video experiment. Copy it to a versioned
benchmark directory, replace placeholders, add one run per backend and video, and
generate canonical trace files with `fitness-coach-pose-benchmark`.

Do not commit raw participant video, unrestricted pose overlays, downloaded model
checkpoints, or large run traces. Store them in controlled artifact storage and
retain their hashes and access provenance. Small reviewed reports and schemas may
be committed.

The MMPose exporter uses the official `MMPoseInferencer` prediction structure and
maps the first 17 COCO/COCO-WholeBody body keypoints into the canonical namespace.
For the single-person exercise protocol the first returned instance is `primary`.
Multiple-person trials remain failure cases; use an external documented tracker
if comparable identity-switch measurement is required.
