# CVAT annotation workflow

The project adopts the self-hosted
[CVAT Community edition](https://docs.cvat.ai/docs/getting_started/overview/) for
video annotation, review, and quality control. The official documentation covers
[task creation](https://docs.cvat.ai/docs/manual/basics/create-annotation-task/),
[tags](https://docs.cvat.ai/docs/annotation/tools/annotation-with-tags/), and the
[native video-track format](https://docs.cvat.ai/docs/manual/advanced/formats/format-cvat/).
Approve the deployment under the privacy policy before uploading real video.

## Project setup

Create one CVAT project per protocol/label version. Reproduce the controlled
vocabulary in `labels-v1.json` as track labels and attributes. Lock vocabulary
changes after the first pilot task; a semantic change requires a new label and
dataset version rather than editing historical annotations.

- One task is one trial/video and uses the manifest `trial_id` as its external ID.
- Mark rep, phase, form-error, and occlusion intervals as tracks. Use trial tags
  for validity and failure cases.
- Time is stored in the normalized JSON as integer milliseconds from decoded
  video start. Preserve original frame number, source FPS, and CVAT task/export
  identifier in annotation provenance outside free-text labels.
- Keep uncertainty in the required confidence attribute. Confidence describes
  the annotator's visibility/label certainty, not model output.

## Annotation and review

1. Train raters on the Phase 1 observable definitions and a shared calibration
   set. Do not infer pain, safety, intent, or anatomy hidden by clothing.
2. Label validity and failure cases before reps. If required evidence is absent,
   use `abstain`/`excluded`; do not manufacture negative form labels.
3. Mark completed and incomplete rep boundaries, then phase spans, then observable
   form-error and occlusion intervals. Add concise visible evidence for each form
   error.
4. Two raters independently annotate the audit subset without predictions or
   one another's labels. Export each rater version before review.
5. Run `fitness-coach-dataset agreement`, adjudicate against the written protocol,
   and save a third immutable adjudicated annotation. Never overwrite originals.

CVAT's native export is retained for audit. A reviewed adapter or controlled
normalization step must produce the versioned JSON contract under
`dataset/schemas/trial-annotation.schema.json`; run dataset validation before a
file enters a release.
