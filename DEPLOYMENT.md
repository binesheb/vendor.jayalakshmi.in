# Deployment script contracts

Status: planned, not implemented. This document is authoritative for deployment script behavior and supplements ARCHITECTURE.md and PRD.md.

Target: Linux, Docker Compose, default configurable host port 3005, /mnt/storage/appdata/vendor.jayalakshmi.in. All scripts resolve paths relative to their own repository, validate prerequisites and report errors with nonzero exit codes. Never expose secrets in logs.

## install.sh
First installation. Check Docker/Compose and port availability, prompt for configuration with default port 3005, generate secrets securely, initialize persistent storage, build/start services, run migrations when applicable and verify health. Refuse to overwrite an existing installation or data; direct operator to update.sh or clean-install.sh.

## clean-install.sh
Explicit destructive reset of this application's deployment only. Show exact affected volumes, directories and configuration; require typed confirmation before deleting data. Preserve a backup outside the deletion scope by default; abort if backup fails. Never delete unrelated containers, volumes or directories; no global Docker prune. Reuse install.sh after reset. Test cancellation and scope isolation. Existing data must not be deleted without explicit operator confirmation.

## update.sh
Preserve configuration, credentials, database and media. Check clean Git working tree, fetch and fast-forward main only, record previous revision, back up persistent data before migrations, build and start, run health checks. On failure report exact state and use a tested recovery procedure; do not claim automatic database rollback unless verified.

## Incremental implementation
After basic Compose and health endpoint are verified, implement install.sh, then clean-install.sh, then update.sh as separate changes. Backup/restore scripts remain separate later milestones; destructive reset and data-bearing updates must remain gated until backup and recovery are verified. Each script requires syntax checks and isolated Linux integration tests before production use. No script is currently ready to run.
