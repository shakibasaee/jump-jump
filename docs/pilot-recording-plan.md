# Pilot recording plan

## Objective and scope

Recruit 12-16 consenting adults for a feasibility pilot (the permitted target
range is 10-20). The pilot tests capture, protocol comprehension, annotation,
failure detection, and governance—not health outcomes, injury risk, or clinical
validity. Recruitment must not begin until the consent and privacy materials are
approved for the actual jurisdiction and organization.

## Sampling plan

- Seek varied, voluntarily disclosed age bands, genders, skin-tone ranges, body
  shapes, clothing, and movement experience. Report coverage gaps; do not infer
  sensitive attributes from video.
- Record two sessions per participant on different days when practical.
- Cover at least two device classes (phone rear camera and webcam/laptop), at
  least three concrete models, 720p and 1080p or better, and 30/60 fps where
  available.
- Keep all sessions and devices from one participant in the same split.
- For each exercise, target two protocol-conforming trials, two trials with one
  clearly observable labeled deviation, and assigned failure-condition trials.

Incorrect repetitions mean deviations the participant can demonstrate
comfortably. Never instruct pain, instability, maximal fatigue, dangerous
landings, forced joint positions, or any movement the participant declines.
Stop immediately on discomfort, dizziness, loss of balance, or withdrawal.

## Per-session sequence

1. Confirm consent, recording scope, optional metadata choices, and the right to
   stop; assign only the pseudonymous ID to recording artifacts.
2. Record device, app, resolution, nominal frame rate, mirroring, location type,
   camera view, lighting, and protocol version.
3. Rehearse the protocol off-camera. Capture the valid starting position and
   full movement envelope using the Phase 1 camera requirements.
4. Record squat, push-up, and vertical jump in a counterbalanced order. A
   participant may skip any exercise without losing consent for completed ones.
5. Capture only pre-assigned, ethically acceptable form and failure variations.
6. Review framing and file integrity, calculate SHA-256, and record deviations.
7. Ask whether the participant still agrees to retain the recordings and provide
   the withdrawal contact/process again.

## Deliberate failure matrix

Distribute failure conditions rather than asking every person to perform every
case. Cropping, camera angle, lighting, multiple people, loose clothing, and
non-exercise motion are capture manipulations. Create landmark-swap cases by
identifying naturally failed pose tracks or by synthetic landmark corruption;
do not ask a participant to cause them. Fast movement must remain within the
participant's comfortable self-selected range.

| Failure | Recording method | Required note |
|---|---|---|
| Occlusion | Briefly place an object across required joints | Body region and interval |
| Cropping | Shift camera so a required body part leaves frame | Cropped boundary |
| Bad lighting | Use a pre-approved low-contrast setup | Lighting setup; no flash hazard |
| Incorrect angle | Place camera outside protocol tolerance | Approximate viewpoint |
| Multiple people | Consenting second person enters frame | Both people must consent |
| Fast movement | Comfortable faster repetition | Frame rate and boundary ambiguity |
| Loose clothing | Participant-selected clothing | Do not infer body shape beneath it |
| Landmark swaps | Natural or synthetic landmark-stream case | Never mislabel as human error |
| Non-exercise movement | Benign unrelated movement | Motion description |

## Quality control and stopping rules

- Daily checksum and encrypted backup verification; weekly metadata validation.
- First two participants are a dry run and are excluded or re-consented if the
  protocol or consent language materially changes.
- Pause recruitment if raw media appears in source control, consent cannot be
  linked reliably, a deletion cannot be completed, or required framing fails in
  more than 20% of trials.
- Review coverage after 6 and 12 participants; adjust recruitment without moving
  an already frozen subject between splits.
- Double-annotate at least 25% of trials, stratified across exercises, views,
  form labels, and failure cases. Increase the audit sample for labels with weak
  agreement or very low prevalence.
