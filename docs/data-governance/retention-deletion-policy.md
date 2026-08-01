# Dataset retention, withdrawal, and deletion policy

Project owners must replace these defaults if law, ethics approval, funding, or
participant consent requires a shorter or longer period, and must disclose the
actual period before recording.

## Default schedule

| Record | Default maximum retention | Rationale |
|---|---:|---|
| Raw video/audio | 24 months after the applicable dataset freeze | Enables audit and correction while limiting identity exposure |
| Derived poses and annotations | 5 years after study close | Supports reproducibility and documented comparison |
| Consent, participant lookup, and request log | 7 years after study close | Evidence of authorization and fulfillment; adjust legally |
| Temporary local capture/export | 7 days after verified encrypted ingest | Minimizes unmanaged copies |
| Access and deletion logs | 5 years | Accountability without retaining deleted content |

Run a quarterly retention review and record the owner, scope, deletion job,
exceptions, verification, and date. Legal holds must be approved, scoped, logged,
and lifted promptly; they do not authorize new processing.

## Withdrawal workflow

1. Record the verified request and immediately quarantine the participant from
   new annotation, training, export, and release.
2. Resolve the participant code through the separately protected lookup and
   enumerate raw files, derivatives, annotations, caches, exports, split entries,
   recipient disclosures, and backups.
3. Delete active-system copies within 30 calendar days unless a disclosed lawful
   exception applies. Notify downstream recipients and record confirmation.
4. Expire encrypted backup copies through normal rotation within 90 days; block
   restoration to production or reapply the deletion ledger after recovery.
5. Validate that manifests no longer contain trials for a withdrawn participant,
   issue a new dataset version, and send the participant a completion or exception
   notice without exposing internal identifiers.

Models and aggregate publications may not support exact record removal. State
this limitation during consent. For each trained model, retain lineage so the
owner can decide whether isolation, retraining, checkpoint withdrawal, or another
documented response is required. Do not claim “unlearning” without verification.

## Routine end-of-life deletion

Use approved cryptographic erasure or storage-provider deletion, revoke exports
and credentials, remove working copies, and verify inventories and sample restore
paths. Never delete the audit record proving that deletion occurred unless its
own retention period has expired.
