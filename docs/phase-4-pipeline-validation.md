# Phase 4 pose-pipeline validation

Phase 4 compares pose backends on the same consented, decoded video frames and
publishes a baseline only when the evidence gates pass. The current workspace has
no real videos, model artifacts, or human reference keypoints, so the checked-in
baseline is correctly marked not measured rather than populated with synthetic
accuracy numbers.

## Backends

1. **Current baseline:** MediaPipe Pose Landmarker Lite in `VIDEO` mode using the
   existing `MediaPipePoseEstimator`. Google's
   [official guide](https://developers.google.com/edge/mediapipe/solutions/vision/pose_landmarker/python)
   specifies timestamped decoded frames and notes that video mode uses tracking.
2. **Real-time alternative:** RTMW-l 384x288, or RTMPose-l if whole-body output is
   unnecessary, using MMPose 1.3.2. The
   [official RTMPose project](https://github.com/open-mmlab/mmpose/tree/main/projects/rtmpose)
   publishes configs, checkpoints, whole-body variants, and profiler guidance.
3. **Stronger offline comparator:** ViTPose-H 256x192 through the official MMPose
   `vitpose-h` alias. The
   [MMPose model zoo](https://mmpose.readthedocs.io/en/latest/model_zoo_papers/algorithms.html#vitpose-neurips-2022)
   lists ViTPose variants and checkpoints. It is a comparator, not annotation
   ground truth.

Pin the exact repository/package commit, detector, pose config, checkpoint hash,
precision, device, and driver/runtime for every run. Include person detection,
decoding policy, tracking, and pose inference consistently in runtime claims.

## Fair comparison contract

- Decode each source once to the original resolution and timestamps; use the same
  frame set, orientation, and mirroring for every backend. Do not silently resize
  the source before one backend but not another.
- Compare the common canonical body-13 set: nose, bilateral shoulder, elbow,
  wrist, hip, knee, and ankle. Model-specific extra landmarks are retained in raw
  exports but excluded from common metrics.
- Exclude the declared warm-up frames from latency and throughput. Record every
  decoded frame in the trace, including empty detections, and sample whole-process
  resident memory after each result.
- Human annotators label stable intervals and sparse reference keypoints while
  blinded to backend output. Reference frames should cover each phase boundary,
  stable start/end positions, known failures, and a stratified random sample.
- Keep all videos from one participant in one Phase 3 split. Establish this
  baseline on validation plus frozen/difficult test according to a pre-registered
  evaluation; never tune thresholds on frozen test results.

## Metrics

| Metric | Operational definition |
|---|---|
| Keypoint stability | RMS 2D residual from each joint's median inside human-labeled stationary intervals, divided by median shoulder-midpoint to hip-midpoint length (NME) |
| Joint-angle stability | Mean population SD in degrees across bilateral elbow, hip, and knee angles inside stationary intervals |
| Reference keypoint error | Mean 2D distance to independently annotated keypoints, normalized by reference torso length, matched within 50 ms |
| Reference joint-angle error | Mean absolute error in degrees against angles calculated from the same human reference points |
| Tracking failures | Fraction of decoded frames with no primary pose or any required body-13 landmark below the declared confidence threshold; also report missing-pose rate, track fragments, and ID switches |
| Runtime | Per-frame blocking inference p50/p95 and throughput after warm-up; state whether decode and detector are included |
| Memory | Peak process RSS and growth from the first measured frame; GPU memory must be reported separately by the backend environment when applicable |
| Stratification | Every metric by backend and overall, viewpoint, concrete capture device, exercise, and failure category with video/participant counts |

Stability is not accuracy: an estimator can be consistently wrong. Runtime from
different machines is not directly comparable. Publish hardware and software
metadata beside results and do not pool frames as independent participants.

## Error attribution protocol

Attribution is evidence-gated and can remain `unresolved`.

1. **Camera setup:** use the Phase 2 camera-quality record and human capture label.
   Re-run a matched valid/invalid setup when possible.
2. **Ambiguous labels:** flag low annotator confidence or weak inter-rater agreement;
   adjudicate without model output before blaming the pipeline.
3. **Pose estimation:** require high tracking failure, stationary jitter, or human
   reference error. Inspect overlay examples and landmark identities.
4. **Incorrect thresholds:** sweep pre-registered thresholds on validation only.
   Attribute here only when raw features are plausible and the counterfactual
   threshold materially fixes the error without frozen-test tuning.
5. **Temporal logic:** replace estimator output with human reference pose traces or
   otherwise establish acceptable reference pose error. If phase/rep errors remain
   and the threshold sweep does not fix them, attribute to temporal logic.
6. If camera, labels, or pose quality are simultaneously poor, report all observed
   contributors and mark the downstream temporal cause unresolved.

The runner implements these conservative gates. It never infers a single root
cause merely from a wrong repetition count.

## Commands

```powershell
# Current MediaPipe pipeline
uv run --extra mediapipe fitness-coach-pose-benchmark extract-mediapipe `
  dataset/raw/trial.mp4 --model models/pose_landmarker_lite.task `
  --output benchmarks/phase4/runs/trial-mediapipe.json

# MMPose isolated environment: RTMW or RTMPose
fitness-coach-pose-benchmark extract-mmpose dataset/raw/trial.mp4 `
  --pose2d path/to/rtmw-config.py --checkpoint path/to/rtmw.pth `
  --backend-id rtmw_large --family rtmw --model-name RTMW-l `
  --model-version mmpose-1.3.2 --device cuda:0 `
  --output benchmarks/phase4/runs/trial-rtmw.json

# ViTPose-H uses the same command with family offline_model.

fitness-coach-pose-benchmark evaluate benchmarks/phase4/manifest.json `
  --json-output benchmarks/phase4/reports/baseline.json `
  --markdown-output docs/baselines/phase-4-pose-pipeline-baseline.md `
  --publish
```

`--publish` exits with status 2 unless evidence is real, source videos and hashes
validate, at least two viewpoints and devices exist, every video has independent
reference keypoints and stable intervals, all three backend classes are present,
and runtime/RSS/pipeline diagnostics are complete.
