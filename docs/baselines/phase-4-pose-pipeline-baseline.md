# Pose pipeline baseline: Phase 4

Status: **DRAFT — NOT PUBLISHABLE**

Evidence date: 2026-08-01. Empirical results: **not yet measured**.

## Blocking evidence

- No consented real exercise videos are present in the workspace.
- No independently annotated reference keypoint traces or stable intervals exist.
- The MediaPipe model artifact, RTMW/RTMPose checkpoint, and ViTPose-H checkpoint
  have not been provisioned and checksummed.
- Therefore runtime, memory, stability, tracking, viewpoint, and device results
  cannot be reported honestly.

## Registered comparison

The first publishable baseline will compare the existing MediaPipe Pose
Landmarker Lite VIDEO pipeline, RTMW-l 384x288 (RTMPose-l is the documented
fallback), and ViTPose-H 256x192 on identical decoded frames. It will use the
common body-13 landmarks and the definitions in the Phase 4 validation protocol.

Results will be reported per video/backend and by viewpoint and concrete device,
with participant/video counts. The report will include stationary keypoint NME,
stationary angle SD, human-reference NME and angle MAE, pose absence, tracking
failure, fragments, ID switches, inference p50/p95, throughput, peak RSS, RSS
growth, and evidence-gated error attribution.

This file is a publication placeholder and method registration, not a performance
claim. Replace it only with output produced using `--publish`; preserve this
version in history.
