# Phase 1 trustworthy baseline

This specification fixes the task definitions, labels, metrics, and abstention
behavior used for Phase 1. Outputs describe observable image-plane motion. They
are not diagnoses, injury-risk estimates, clinical measurements, or guarantees
that a movement is safe.

## Shared recording contract

- Use one stationary camera, 30 fps or faster, with no zoom or camera movement.
- Show exactly one person, at least 90% of their required joints, and the full
  movement envelope for the entire clip.
- The subject must remain in the specified view within 15 degrees of the target
  angle. The camera should be approximately joint-height and at least 3 m away
  when space permits, to reduce perspective distortion.
- A repetition is counted only after every required phase occurs in order. An
  interrupted or partial sequence is not a repetition.
- Left/right instructions refer to the subject, not the image.

## Bodyweight squat

**Camera view.** Full-body front-oblique view, 30–45 degrees from the subject's
front. Both shoulders, hips, knees, ankles, and feet must remain visible.

**Valid start.** Upright and stationary for at least 500 ms; both feet planted;
hips and knees extended; arms must not cover the hips or knees.

**Phases.** `standing` → `eccentric` (hips descend and knees flex) → `bottom`
(lowest hip position/change of direction) → `concentric` (hips rise and knees
extend) → `standing`.

**Completion.** Count on return to a stable standing position after reaching a
bottom phase. Do not require a particular depth to count; label insufficient
depth separately. Minimum elapsed time is 500 ms.

**Observable mistakes.** Insufficient depth; left/right knee motion asymmetry;
large forward torso lean; heel lift; knee moving markedly inward relative to
the same-side foot; incomplete return to standing.

**Abstain.** Apply any shared abstention rule, or abstain when either foot,
ankle, knee, hip, or shoulder is unavailable for more than 500 ms; stance or
floor contact cannot be seen; the subject turns beyond the view tolerance; or
an external load makes this no longer a bodyweight squat.

## Push-up

**Camera view.** Full-body side view, within 15 degrees of perpendicular to the
subject's sagittal plane. The visible-side wrist, elbow, shoulder, hip, knee,
and ankle must remain visible; hands and feet must stay in frame.

**Valid start.** A stationary high plank for at least 500 ms with hands on the
same support surface, elbows extended, feet supported, and shoulder–hip–ankle
alignment observable. Knee push-ups and elevated-hand variants are different
protocols and are excluded from this baseline.

**Phases.** `high_plank` → `descent` (elbow flexes and torso lowers) → `bottom`
(lowest torso position/change of direction) → `ascent` (elbow extends and torso
rises) → `high_plank`.

**Completion.** Count on return to high plank after a bottom phase. The visible
elbow must show clear flexion followed by extension; no numeric depth threshold
is required for counting. Minimum elapsed time is 400 ms.

**Observable mistakes.** Limited descent; incomplete elbow extension; hips
sagging below shoulder–ankle line; hips piked above that line; head moving
independently of the torso; hands or feet shifting enough to change the setup.

**Abstain.** Apply any shared rule, or abstain when the support surfaces, hand,
foot, or required visible-side joints are unavailable for more than 500 ms;
the body overlaps visually so elbow angle is ambiguous; or the exercise is a
knee, incline, decline, one-arm, or assisted variant.

## Countermovement vertical jump

**Camera view.** Full-body side view, within 15 degrees of perpendicular. Leave
at least 20% of body height above the standing head and show both feet and the
floor throughout takeoff and landing.

**Valid start.** Upright, both feet planted, and stationary for at least 1 s.
The baseline hip position and torso length are the median of stable frames.

**Phases.** `ready` → `countermovement` (hip midpoint descends) → `propulsion`
(reversal and upward motion while feet remain planted) → `flight` (both feet
clear the floor) → `landing` (first renewed floor contact) → `recovery`
(upright/stable).

**Completion.** Count after a visible countermovement, takeoff with both feet,
a flight phase, and landing with at least one foot in frame. Report peak
`normalized_vertical_displacement`: upward hip-midpoint displacement divided
by the standing torso length. It is not physical jump height.

**Observable mistakes.** No countermovement; single-foot takeoff; asymmetric
takeoff or landing; visible step before takeoff; incomplete return to balance;
hands or arms obscuring the hip reference.

**Abstain.** Apply any shared rule, or abstain if feet/floor contact or the head
clearance is cropped; calibration never becomes stable; hip/shoulder landmarks
are unreliable for more than 500 ms; takeoff or landing occurs between frames
at an unsupported frame rate; or perspective/camera motion invalidates the
standing normalization.

## Output names and claims

- `heuristic_form_score` is a versioned rule output, not an expert rating. Its
  scale, thresholds, and rule version must accompany reported values.
- `normalized_vertical_displacement` is dimensionless image-plane displacement,
  not centimeters and not `jump_height`.
- Do not use `form_score`, `jump_height`, “safe”, “unsafe”, “injury risk”,
  “diagnosis”, “clinical”, or equivalent claims in product output.

## Mandatory abstention and failure taxonomy

An abstention has `abstained: true`, no repetition/form output for the affected
interval, and one or more machine-readable reason codes. Low confidence is not
silently converted into a negative form label.

| Code | Failure case | Operational trigger |
|---|---|---|
| `occlusion` | Required joint hidden | Required landmark unreliable >500 ms |
| `cropping` | Required body part or movement envelope outside frame | Any required point crosses/approaches frame boundary and cannot be tracked |
| `bad_lighting` | Exposure/contrast prevents stable pose | Required landmark gate fails across >25% of a 1 s window |
| `incorrect_camera_angle` | View outside protocol tolerance | Estimated view differs by >15 degrees or view cannot be established |
| `multiple_people` | More than one plausible subject | Two or more person tracks overlap the analysis interval |
| `fast_movement` | Temporal sampling is insufficient | A required boundary cannot be localized within two frames |
| `loose_clothing` | Joint/torso location is ambiguous | Required landmark confidence remains below threshold >500 ms |
| `landmark_swaps` | Anatomical identity changes implausibly | Left/right swap or discontinuity survives tracking checks |
| `non_exercise_movement` | Ordered protocol phases are absent | Motion does not complete the exercise state sequence |

`bad_lighting` and `loose_clothing` are causal hypotheses. A system that cannot
distinguish them must emit the more general `occlusion` code rather than guess.

## Formal evaluation specification

All splits are participant-disjoint. Report each metric overall, per exercise,
per failure category, camera/device stratum, and demographic strata represented
in the consented dataset. Publish sample counts and 95% bootstrap confidence
intervals. Abstentions remain in the denominator for coverage and calibration;
do not score abstained intervals as ordinary negative predictions.

| Metric | Definition |
|---|---|
| Rep-count error | Per-video absolute error `abs(predicted - reference)`; report MAE, median, exact-match rate, and signed bias |
| Phase F1 | Duration-weighted micro F1 over the union of annotated phase intervals; labels must match exactly |
| Boundary timing error | Absolute error in milliseconds for matched same-label phase starts and ends; report MAE and p95 |
| Joint-angle error | Absolute degree error for same joint/side at nearest timestamp within 100 ms; report MAE and p95 |
| Form-error precision/recall | A true positive has the same error label and timestamp within 100 ms; one-to-one greedy nearest matching; report per-label and micro results |
| Confidence calibration | 10 equal-width-bin expected calibration error (ECE), plus coverage/accuracy risk curves; correctness is defined for the corresponding output task |
| End-to-end latency | Milliseconds from decoded frame availability to complete result availability; report p50 and p95, including pose estimation and post-processing |

The reference annotation guide must record annotator, tool version, frame rate,
uncertain boundaries, adjudication, and exclusions. At least two annotators label
the audit subset; disagreements are adjudicated without viewing predictions.

## Offline runner

The runner consumes a JSON manifest and emits aggregate JSON:

```powershell
uv run fitness-coach-evaluate path/to/manifest.json --output report.json
```

Each `videos` item contains `video_path`, `exercise_id`, `ground_truth`, and
`prediction`. The runner does not decode video or run a model: predictions must
be generated before scoring, which keeps scoring deterministic and lets any
inference implementation use the same benchmark. Paths provide traceability.
See `benchmarks/example_evaluation_manifest.json` for the version-1 shape.
