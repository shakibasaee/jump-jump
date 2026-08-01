# Day 5 — Landmark Processing

**Status:** Complete  
**Date:** 2026-07-29

## Delivered

- Exercise-selectable required-landmark confidence policies.
- Gate results that preserve every rejection reason rather than a single bool.
- Torso-relative 3D normalization around the hip midpoint.
- Explicit missing-reference and degenerate-scale failures.
- Per-track exponential moving-average coordinate smoothing.
- No stale landmark resurrection when a point disappears.
- Current-frame confidence preservation during smoothing.
- Per-track chronological timestamp enforcement.
- Frame-rate-independent tracking-loss monitoring using elapsed milliseconds.
- Explicit tracking, degraded, lost, and recovered states.
- Per-track and global state reset operations.

## Processing order

```text
PoseFrame
  -> required landmark/confidence gate
  -> tracking-loss monitor
  -> coordinate smoothing (accepted poses only)
  -> torso-relative normalization
  -> biomechanics feature calculation (Day 6)
```

Smoothing should not run on rejected frames. Rejected observations update the
tracking-loss monitor, while accepted observations can recover the track.

## Design decisions

- Missing and low-confidence landmarks remain distinct failure categories.
- Visibility and presence thresholds are independent.
- Tracking loss uses elapsed time, not frame counts, so behavior is stable across
  frame rates.
- Smoothing state is isolated by `track_id` in preparation for multi-person
  tracking.
- Image/world coordinates are normalized in 3D using shoulder-to-hip midpoint
  distance. The original body scale and origin are retained for diagnostics.
- Normalization does not manufacture absent landmarks.

## Day 6 readiness

Day 6 can implement pure biomechanical features—joint angles, ROM, displacement,
velocity, cadence, stability, and bilateral comparisons—using canonical or
normalized pose values without depending on MediaPipe or OpenCV.

