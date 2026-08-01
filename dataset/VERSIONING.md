# Dataset versioning and frozen-split policy

Dataset releases use semantic versions and immutable manifests, annotations,
media checksums, source registries, split assignments, and data cards.

- **Patch**: correction that does not change membership, labels, time boundaries,
  protocol interpretation, metrics, or split assignments (for example a typo in
  documentation). Record the exact correction.
- **Minor**: additive participants/trials/metadata, new independent annotations,
  or label additions compatible with the protocol. Regenerate all subject-level
  splits and freeze a new test identity; never compare it as if unchanged.
- **Major**: incompatible schema, consent purpose, protocol, label semantics,
  validity rule, timestamp convention, or substantial preprocessing change.

Content-address every raw media file with SHA-256. The split manifest also binds
to the canonical dataset manifest hash. Store released manifests in write-once
or versioned storage and sign releases where infrastructure supports it.

The frozen-test labels are hidden from model developers and opened only for a
pre-registered release evaluation. Repeated test use, label inspection, tuning,
or participant deletion contaminates that freeze and requires a new version and
new frozen test. The difficult test is also subject-disjoint and contains
participants assigned deliberate failure trials; it is not a bag of extra clips
from training participants.

Every release directory should contain:

```text
manifest.json
splits.json
source-registry.json
annotations/
agreement-report.json
DATACARD.md
CHANGELOG.md
checksums.sha256
```

Raw media may live in restricted object storage referenced by the manifest and
must not be placed in source control or a public release by default.
