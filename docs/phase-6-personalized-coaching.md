# Phase 6 — Personalized coaching

Status: implementation foundation complete; personalization thresholds have not
been validated as universal targets.

## What is personalized

The personalization layer compares a user only with their own prior accepted
repetitions for the same exercise. It never pools participants to create a personal
baseline. The tracked dimensions are:

- range of motion;
- eccentric and concentric tempo;
- left-right symmetry;
- stability;
- repetition-to-repetition consistency.

Each value has an independent confidence. A baseline uses the median and median
absolute deviation so one unusual repetition does not dominate it. By default, a
metric needs five repetitions at confidence `>= 0.60`. Baselines for a new set are
built only from history ending before that set starts, preventing current results
from leaking into their own reference.

`InMemoryPersonalHistoryStore` is a reference adapter. A production deployment must
replace it with encrypted, access-controlled storage and implement retention and
deletion using the Phase 3 privacy policy.

## Longitudinal tracking

Session medians are ordered chronologically and adjacent sessions are compared. A
change records the prior and current value, absolute and relative change, direction,
confidence, metric, and both session identifiers. A relative change within 3% is
reported as stable by default. This is a display threshold, not a statement about
health, readiness, or meaningful physiological change.

## Within-set deterioration

The first three repetitions form the within-set reference. Later repetitions can
produce four observations:

| Observation | Default trigger |
|---|---|
| ROM loss | range decreases by more than 10% |
| Slower concentric | concentric duration increases by more than 15% |
| Increasing asymmetry | symmetry score decreases by more than 0.10 |
| Technique inconsistency | consistency score decreases by more than 0.15 |

The defaults are conservative engineering starting points and must be tuned on the
frozen dataset. The detector ignores metrics below confidence `0.65`. It describes
observable change; it does not infer fatigue, injury risk, pain, pathology, or a
cause.

## Feedback contract

Every detected change produces:

1. what was observed;
2. the set, repetition, and time interval;
3. confidence;
4. the reference value, observed value, change, and unit;
5. exactly one linked, actionable cue.

The `CoachingPacket` has four separate collections:

- `observations`: descriptive system output;
- `coaching_recommendations`: cues linked to an observation ID;
- `safety_warnings`: externally authored notices only;
- `clinical_interpretations`: externally supplied content only.

The personalization engine populates only the first two. It cannot generate safety
warnings or clinical interpretations. Existing static product notices remain UI
policy content and are not presented as conclusions from movement analysis.

## Rep replay

Completed reps can be replayed from short-lived pose coordinates. The replay:

- stores `(x, y, confidence)` landmarks only, never camera pixels or audio;
- is bounded to a 20-second in-browser rolling buffer;
- clips snapshots to the repetition boundary;
- displays time-aligned observation markers with confidence;
- is cleared when the live session is reset or restarted.

The Python `RepReplay` contract provides the same pose-only representation for
offline or future API use. Marker evidence retains the metric used by the detector.

## Integration

`PersonalCoachingService.record_set()` performs operations in this order:

1. read only prior history and build the pre-set baseline;
2. detect within-set changes;
3. create pose-only rep replays and markers;
4. append the completed set to history;
5. calculate updated longitudinal changes.

This ordering is intentional: the current set cannot alter the reference used to
assess itself.

