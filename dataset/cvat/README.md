# CVAT annotation workflow

The project adopts the self-hosted
[CVAT Community edition](https://docs.cvat.ai/docs/getting_started/overview/) for
video annotation, review, and quality control. The official documentation covers
[task creation](https://docs.cvat.ai/docs/manual/basics/create-annotation-task/),
[tags](https://docs.cvat.ai/docs/annotation/tools/annotation-with-tags/), and the
[native video-track format](https://docs.cvat.ai/docs/manual/advanced/formats/format-cvat/).
Approve the deployment under the privacy policy before uploading real video.

## Project setup

Create one CVAT project per protocol/label version. The active first-model
vocabulary is the squat-only `labels-squat-v2.json`. `labels-v1.json` is retained
only as a historical multi-exercise draft and must not be used for new collection.
The candidate label meanings are controlled by
`src/fitness_coach/ml/squat_target.py` and rendered for raters in
`docs/phase-5-first-ml-models.md`; do not infer labels from runtime coaching cues.
Reproduce the active vocabulary as track labels and attributes. Lock vocabulary
changes after the first pilot task; a semantic change requires a new label and
dataset version rather than editing historical annotations.

- One task is one trial/video and uses the manifest `trial_id` as its external ID.
- Mark rep, phase, form-error, and occlusion intervals as tracks. Use trial tags
  for validity and failure cases.
- Time is stored in the normalized JSON as integer milliseconds from decoded
  video start. Preserve original frame number, source FPS, and CVAT task/export
  identifier in annotation provenance outside free-text labels.
- Record task state separately as `annotated`, `uncertain`, or `unobservable`.
  Confidence alone is not an uncertainty label. Every uncertainty or
  unobservable decision requires a controlled abstention reason.
- For every rep, record each of the three form labels as `present`, `absent`,
  `uncertain`, or `unobservable`. Missing does not mean absent.

## Annotation and review

1. Train raters on the squat v2 observable definitions and a shared calibration
   set. Do not infer pain, safety, intent, or anatomy hidden by clothing.
2. Label validity and failure cases before reps. `invalid` means the protocol is
   observably violated; `uncertain` means validity cannot be decided. These are
   different labels and must not be collapsed during training.
3. Mark completed and incomplete rep boundaries, then phase spans, then all three
   per-rep form assessments and occlusion intervals. Add concise visible evidence
   for both present and absent decisions. Use the form-level abstention state when
   a camera view supports some errors but not others.
4. Two raters independently annotate the audit subset without predictions or
   one another's labels. Export each rater version before review.
5. Run `fitness-coach-dataset agreement`, adjudicate against the written protocol,
   and save a third immutable adjudicated annotation. Never overwrite originals.

CVAT's native export is retained for audit. A reviewed adapter or controlled
normalization step must produce the versioned JSON contract under
`dataset/schemas/trial-annotation.schema.json`; run dataset validation before a
file enters a release.
