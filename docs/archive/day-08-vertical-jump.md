# Day 8 — Vertical-Jump Analyzer

**Status:** Complete  
**Date:** 2026-07-29

## Delivered

- Vertical-jump analyzer registered through the Day 7 plugin seam.
- Full-body required-landmark confidence gate.
- Stable rolling standing calibration.
- Baseline hip midpoint and torso-length estimation.
- Upward-positive torso-normalized hip displacement.
- Calibrating, ready, jumping, and landed phases.
- Separate takeoff and landing thresholds for hysteresis.
- Minimum-air-time debounce.
- Peak displacement capture.
- Documented 1/2/3 jump scoring bands.
- Exactly-once repetition events at landing.
- Repetition count and latest score state.
- Time-based tracking-loss recalibration that preserves completed repetitions.
- Full reset that clears session state and permits a new track identity.
- Deterministic landmark-sequence regression fixtures.

## Preserved README behavior

- Both shoulders, hips, knees, and ankles are required.
- Standing calibration uses a stable sample window.
- Image-space upward movement is decreasing hip Y.
- Displacement is normalized by the calibrated torso length.
- Takeoff defaults to `0.08` and landing to `0.04`.
- Air time must be at least 100 ms before a landing counts.
- Peak displacement below `0.18` scores 1, below `0.32` scores 2, and otherwise
  scores 3.
- Tracking loss keeps the repetition count and returns to calibration.
- Landed state can begin the next jump without an intermediate forced reset.

## Intentional improvement

Tracking loss uses elapsed milliseconds rather than frame count, making behavior
consistent across camera frame rates. The configured default is 500 ms, which is
approximately the README's 15 lost frames at 30 FPS.

## Output metrics and events

- `calibration_progress` ratio.
- `pose_accepted` ratio for rejected observations.
- `normalized_vertical_displacement` in torso-normalized image-plane units.
- `peak_displacement` in torso-normalized units.
- `repetition_count` count.
- `heuristic_form_score` rule output.
- `RepEvent` with repetition index, landing timestamp, air time, and score.

## Limitations

- Score represents relative hip displacement, not physical jump height.
- Calibration assumes an upright, visible subject and a stable camera.
- The analyzer intentionally handles one track per instance.
- No real-world accuracy claim is made until labeled video evaluation is added.

## Day 9 readiness

Day 9 can add squat phase detection, repetition counting, knee/hip ROM, depth,
and cadence as a separate plugin without changing this analyzer or the registry.
