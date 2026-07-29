# Day 9 — Squat Analyzer

**Status:** Complete  
**Date:** 2026-07-29

## Delivered

- Squat analyzer registered through the exercise plugin seam.
- Standing, eccentric, bottom, and concentric phase detection.
- Standing-start requirement to reject partial mid-squat sessions.
- Bottom-depth requirement before a repetition can count.
- Direction-sensitive bottom-to-concentric transition.
- Minimum repetition duration rejection.
- Exactly-once repetition event on return to standing.
- Bilateral knee and hip angles plus their means.
- Per-repetition knee and hip ROM.
- Torso-normalized hip-to-knee depth.
- Torso lean from image vertical.
- Bilateral knee symmetry score.
- Session repetition count and cadence.
- Tracking-loss cancellation of active reps while preserving completed counts.
- Configuration-driven thresholds and a validated TOML definition.

## Phase sequence

```text
standing -> eccentric -> bottom -> concentric -> standing + RepEvent
```

A descent that returns to standing before reaching bottom is cancelled. A
session that starts with bent knees must first reach standing before a descent
can begin. A completed geometric cycle shorter than the configured minimum
duration is rejected.

## Output metrics

- Left, right, and mean knee angle.
- Left, right, and mean hip angle.
- Live squat depth.
- Torso lean.
- Knee symmetry score.
- Per-repetition knee ROM, hip ROM, and maximum depth.
- Repetition count and session cadence.

## Limitations

- Angles are image-plane measurements and depend on camera placement.
- The current phase model expects a conventional squat viewed clearly from the
  front-oblique or side perspective.
- Knee symmetry compares angle magnitude; valgus-specific assessment requires
  frontal-plane feature rules in Day 10.
- Thresholds are initial engineering defaults, not clinical cutoffs.

## Day 10 readiness

Day 10 can consume the analyzer's stable metric names through a generic rule
engine for squat depth, torso position, bilateral asymmetry, lockout, and tempo
feedback without adding hard-coded coaching messages to this analyzer.

