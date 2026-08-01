# Dataset privacy and access policy

This internal baseline must be adapted to applicable privacy, employment,
consumer, research, and biometric-data requirements before collection.

## Classification and minimization

Raw video, audio, consent records, and the participant-ID lookup are restricted,
high-sensitivity data. Pose landmarks and detailed movement annotations remain
pseudonymous personal data when linkable or distinctive. Collect only fields
necessary for stated analyses. Demographic fields are optional, coarse,
self-described, and never inferred from images.

Disable audio unless it has a documented need and separate consent. Avoid
recording bystanders, screens, addresses, geolocation, or recognizable home
details. A second visible person must independently consent.

## Separation and safeguards

- Store raw media in encrypted object/file storage, not Git. Encrypt transport
  and managed backups.
- Store signed consent and the ID lookup in a separate access domain from media.
- Grant least-privilege roles for intake, annotation, research, adjudication, and
  deletion; require multi-factor authentication where supported.
- Log access, export, sharing, failed authorization, retention, and deletion.
- Use self-hosted CVAT or an approved processor with documented region,
  subprocessors, contract, security controls, deletion behavior, and incident
  terms. Do not upload pilot video to a public CVAT service by default.
- Prohibit face recognition, identity inference, unrelated profiling, and
  attempts to re-identify participants.

## Sharing and publication

Sharing must match the participant's explicit choices and a recorded purpose,
recipient, fields, term, security requirement, deletion obligation, and license.
Prefer derived landmarks and annotations over raw video. Face blurring reduces
but does not eliminate re-identification risk. Review sample frames and metadata
for identifiers before any release.

Public datasets retain their own provenance and license namespace. Never imply
that a source dataset's consent or license covers this pilot, or vice versa.

## Incidents and rights requests

Report suspected loss, unauthorized access, misdirected export, consent mismatch,
or source-control exposure immediately to [incident contact]. Preserve logs,
contain access, assess notification duties, document remediation, and do not
silently replace evidence. Route access, correction, restriction, objection,
withdrawal, and deletion requests through [privacy contact] with proportionate
identity verification.
