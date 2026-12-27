# Deployment script contracts

Status: lifecycle scripts implemented; production release and full recovery qualification remain open. This document is authoritative for deployment script behavior and supplements ARCHITECTURE.md and PRD.md.

Target: Linux, Docker Compose, default configurable host port 3005, /mnt/storage/appdata/vendor.jayalakshmi.in. All scripts resolve paths relative to their own repository, validate prerequisites and report errors with nonzero exit codes. Never expose secrets in logs.

## install.sh
First installation. Check Docker/Compose and port availability, prompt for configuration with default port 3005, generate secrets securely, initialize persistent storage, build/start services, run migrations when applicable and verify health. Refuse to overwrite an existing installation or data; direct operator to update.sh or clean-install.sh.

## clean-install.sh
Fresh installation with **no application backup**. From the canonical installation directory, check Docker's local context, prerequisites and exact project-owned resources. If an existing installation is detected, show the irreversible-loss warning and require the exact typed confirmation `ERASE VENDOR PORTAL DATA`. Reject ambiguous, external or shared resources and unexpected Compose storage; remove only the validated application containers, dedicated PostgreSQL volume, project network and `.env`, then run the normal first-install path with fresh setup. Refuse orphaned state without `.env`; a manual reviewed procedure is required. Cancellation leaves the old app untouched; a failed reset may leave partial removal and must never start a fresh installer until state is clear. Existing backups, Git checkout and Mailcow infrastructure are not erased; the usual Mailcow proxy configuration protection during first install remains separate from application data backup. Use `update.sh` to preserve the existing application instead.

## update.sh
Preserve configuration, credentials, database and media. Check clean Git working tree, fetch and fast-forward main only, record previous revision, back up persistent data before migrations, build and start, run health checks. On failure report exact state and use a tested recovery procedure; do not claim automatic database rollback unless verified.

## Incremental implementation
Maintain lifecycle scripts and existing recovery tests together. A verified isolated restore and documented off-host backup remain release gates; never interpret a healthy container as evidence of complete application recovery.

### SRM-013 configuration and migration
Preserving update applies migration 0014. Defaults and supported environment values are in [Password and session security](docs/PASSWORD-SESSION-SECURITY.md). Require trusted Mailcow HTTPS forwarding for password-bearing flows. Protect old password hashes in database backups; no clean-install for migration. Operator must test HTTPS sign-in, idle/absolute logout, MFA, administrator-assisted recovery and restore before production release.

### SRM-014 login throttling
Migration 0015 preserves existing counters. Follow [Login abuse protection](docs/LOGIN-ABUSE.md) for configurable limits and exact trusted proxy peer verification. By default only transport-peer IP is used; do not set trusted proxy addresses until Mailcow overwrite behavior and backend isolation are validated. Shared-proxy budget qualification and audit retention remain release gates. No production configuration changes by this milestone.

### SRM-015 audit ledger
Migration 0016 backfills existing account, login, decision and allocation history and adds append-only triggers. Back up before migration and preserve the audit key with the existing protected application secrets. Follow [Audit trail](docs/AUDIT-TRAIL.md) for verification, independently retained checkpoints, retention and restore gates. Do not downgrade or rotate the audit key in place; use an authorized recovery plan. No production deployment is authorized by SRM-015.

### SRM-016 API credentials
Migration 0017 adds an empty credential table and preserves prior authentication/ledger data. No default API credentials. See [API credentials](docs/API-CREDENTIALS.md) for manual tests and HTTPS, proxy header/log redaction, perimeter rate limits, secret custody, revocation and recovery gates. Do not downgrade or deploy without approval.

### SRM-017 private document storage
Migration 0018 adds an empty protected document table and a new ungranted document-read capability. PDFium and Pillow are used in a resource-bounded child process on Linux. Before deployment, test dependency security, parser isolation, malware policy, reverse-proxy body/rate limits, HTTPS, backup encryption, disk quota, restore/revocation/retention and representative documents. See [Private documents](docs/PRIVATE-DOCUMENTS.md). No CI or production deployment by SRM-017.

### SRM-018 incident register
Migration 0019 adds empty incident/event tables and two ungranted capabilities. Set configurable internal response targets only after owner review; defaults are 15/60/240/1440 minutes for critical/high/medium/low. See [Security incidents](docs/SECURITY-INCIDENTS.md). Production operator drill, legal deadline review, evidence custody, protected backups, notification procedure and MFA role policy validation remain gates. No production deployment or CI.

### SRM-019 maker-checker
Migration 0020 introduces an empty approval register and immutable approval/event triggers; existing roles and scopes remain unchanged. Before rollout confirm at least two distinct active, MFA-enrolled superusers and a tested independent approval/incident recovery workflow. Protected changes fail closed with no eligible independent checker. Account disable remains the existing urgent containment control. See [Maker-checker](docs/MAKER-CHECKER.md). No CI or production deployment.

### SRM-020 active sessions
Migration 0021 adds empty session registry/control tables; existing authenticated sessions are not forcibly logged out and are adopted on next eligible protected request. Bulk revocation blocks unseen legacy sessions. Test actual HTTPS/MFA, multi-device revocation, key rotation, protected database restore and session retention policy before deployment; database restore can restore prior revocation state, requiring isolation and approved re-login procedure. See [Active sessions](docs/ACTIVE-SESSIONS.md). No CI or deployment.

### SRM-021 vendor lifecycle
Migration 0022 is a forward data reconciliation (no new columns). Back up and verify restore before upgrading; compare account/profile flag mismatches and missing profiles on a staging copy. Mismatched/missing vendor identities are left suspended, newly suspended usable credentials invalidated with prior hash retained and associated sessions revoked. Administrators must repair missing profiles, reset credentials via the existing MFA/identity gate as needed, and explicitly activate only verified accounts. No production deployment performed. See [Vendor lifecycle](docs/VENDOR-LIFECYCLE.md).

### SRM-022 permanent vendor codes
Migration 0023 adds a stored generated unique column and identity/owner/deletion guard; PostgreSQL rewrites/scans the vendor table and holds a DDL lock, so plan a maintenance window with a verified backup and staging upgrade. Existing profile PKs and relations remain unchanged; positive PK is required, invalid legacy data aborts rather than silently reassigning identities. A stale identity sequence is advanced only forward. After upgrade verify generated codes, unique constraint, guard, and new onboarding. Do not downgrade/drop the guard or reset sequences on live data; restore from an authorized backup only under the recovery procedure. No deployment performed. See [Vendor codes](docs/VENDOR-CODES.md).
