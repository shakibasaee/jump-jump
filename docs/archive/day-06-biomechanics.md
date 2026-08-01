# Day 6 — Biomechanics Engine

**Status:** Complete  
**Date:** 2026-07-29

## Delivered

- Structural `Point3D` protocol accepted by raw and normalized landmarks.
- Euclidean distances in XY, XZ, YZ, and full XYZ space.
- Unsigned interior joint angles with explicit projection planes.
- Validated `JointAngle` domain output with side, time, and confidence.
- Signed 3D displacement and average velocity vectors.
- Upward-positive vertical displacement for image and world conventions.
- Peak-to-peak range of motion.
- Repetition cadence in repetitions per minute.
- RMS trajectory stability around the centroid.
- Relative bilateral asymmetry and clamped 0–100 symmetry scores.
- Explicit failures for missing samples, invalid time, non-finite coordinates,
  and degenerate angle vectors.

## Mathematical conventions

- Joint angles are unsigned interior angles in `[0°, 180°]`.
- XY is the default plane for camera-facing 2D analysis.
- Callers must choose XYZ explicitly when world/depth coordinates are reliable.
- Velocity is reported per second using monotonic millisecond timestamps.
- ROM is `maximum - minimum` over the supplied scalar series.
- Stability is RMS Euclidean distance from a trajectory centroid; lower values
  indicate less movement.
- Asymmetry is `abs(left - right) / max(abs(left), abs(right))`.
- Symmetry score is `max(0, 100 × (1 - asymmetry))`.

## Boundary rules

The biomechanics package imports only Python standard-library modules and
domain value objects. It does not depend on NumPy, MediaPipe, OpenCV, exercise
state machines, or configuration files. Exercise analyzers decide which points,
planes, windows, and thresholds are meaningful.

## Limitations

- 2D joint angles are camera-view dependent and are not clinical measurements.
- Depth from a monocular estimator must be validated before using XYZ angles.
- Stability measures positional dispersion, not postural quality by itself.
- Symmetry scores require comparable left/right measurements and should not be
  interpreted when either side is unreliable.

## Day 7 readiness

Day 7 can build the exercise plugin framework, validated definitions, registry,
and factory while reusing these features by stable metric names.

