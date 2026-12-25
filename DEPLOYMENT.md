# Deployment script contracts

Status: lifecycle scripts implemented; production release and full recovery qualification remain open. This document is authoritative for deployment script behavior and supplements ARCHITECTURE.md and PRD.md.

Target: Linux, Docker Compose, default configurable host port 3005, /mnt/storage/appdata/vendor.jayalakshmi.in. All scripts resolve paths relative to their own repository, validate prerequisites and report errors with nonzero exit codes. Never expose secrets in logs.

## install.sh
First installation. Check Docker/Compose and port availability, prompt for configuration with default port 3005, generate secrets securely, initialize persistent storage, build/start services, run migrations when applicable and verify health. Refuse to overwrite an existing installation or data; direct operator to update.sh or clean-install.sh.

## clean-install.sh
Non-destructive rebuild: delegates to update.sh if .env exists, otherwise install.sh. Does not delete accounts, volumes or credentials. Any destructive reset requires a separately reviewed procedure, backup and explicit approval.

## update.sh
Preserve configuration, credentials, database and media. Check clean Git working tree, fetch and fast-forward main only, record previous revision, back up persistent data before migrations, build and start, run health checks. On failure report exact state and use a tested recovery procedure; do not claim automatic database rollback unless verified.

## Incremental implementation
Maintain lifecycle scripts and existing recovery tests together. A verified isolated restore and documented off-host backup remain release gates; never interpret a healthy container as evidence of complete application recovery.
