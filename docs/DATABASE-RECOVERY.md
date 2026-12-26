# Database recovery and deployment gates

Never delete the live database volume or regenerate its credentials to recover an installation.

## Restore drill

Use an isolated PostgreSQL 17 instance with no published ports and a separate disposable volume. Do not connect the production web application to it.

1. Select the update backup directory and run `sha256sum -c SHA256SUMS` inside it.
2. Provision the isolated instance with a fresh private credential and an empty database.
3. Restore database.dump using pg_restore --exit-on-error --no-owner --no-privileges into that empty database.
4. Check Django migration state using the matching source revision and isolated database settings.
5. Verify expected account and business record counts against the backup-time inventory; record any discrepancies.
6. Record backup identity, source revision, restore duration, test results and reviewer. Remove only the disposable test instance after review.

Archive listing and checksums alone do not prove restoration works.

## Production recovery

Keep external access blocked and stop application writes. Preserve the failed database and current configuration. Select a verified backup and matching source revision. Restore to a separate database volume, validate migrations and application behaviour, then switch configuration only after operator approval. Retain the original volume until recovery is accepted. Do not run the legacy clean-install script.

## Release gates

- Fresh install and interrupted-install recovery tested.
- HTTPS and secure cookies verified; reverse proxy trust explicitly reviewed.
- Initial password replacement and direct URL restrictions tested.
- Update preserves credentials and records.
- Backup restoration drill passes; off-host backup location established.
- Login throttling and authorization reviewed.
- No public access until the operator approves these gates.

Status: procedures documented; execution and evidence pending.

SRM-017 private document copies are in the PostgreSQL backup, not a separate public media directory. Treat every database export as containing sensitive document data; secure off-host encryption, restricted access and approved retention/restore drill are release gates. Verify restored document checksums and independent ledger checkpoints, and verify owner/reader access before reopening. No downgrade migration or destructive clean-install to recover documents.
