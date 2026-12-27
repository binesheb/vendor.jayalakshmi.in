# Acceptance and release verification
No automatic CI by owner decision. Retain manual/local automated tests. Record exact commit, environment, operator, date, expected/actual result, evidence and residual risk. Run Django checks, migration consistency, test config, shell syntax, container build and health in safe environment; do not run destructive clean install on production. Verify install/update/restore, backups and rollback separately. Test vendor onboarding, password change, profile editing, disable/reset, own-product isolation, image validation, drafts, decision concurrency, allocation limits, audit immutability, report reconciliation, API authorization and idempotency as implemented. Physical Android Chrome and iOS Safari at 320–430px, camera/gallery, network retry and accessibility. No unresolved critical/high release blockers; owner acceptance. Existing runtime verification pending.
SRM-013: use the test command and migration/recovery gates in [PASSWORD-SESSION-SECURITY.md](PASSWORD-SESSION-SECURITY.md). Test both password-reset endpoints, reuse prevention, current/other session distinction, deadlines and preserved MFA; verify configured values and legacy-session transition. No automated CI.

SRM-014: use [LOGIN-ABUSE.md](LOGIN-ABUSE.md) for the manual PostgreSQL concurrency, expiry, IP/account budget, spoofed proxy header, audit privacy, migration and actual proxy/staging release tests. No automatic CI.

SRM-015: run the manual PostgreSQL test suite and integrity/upgrade checklist in [AUDIT-TRAIL.md](AUDIT-TRAIL.md); preserve independently retained checkpoint and verify after restore. Production key/retention/restore and workload qualifications remain gates. No CI.

SRM-016: run manual API credential and existing regression suite, plus populated migration and audit verification per [API credentials](API-CREDENTIALS.md). Verify real Mailcow HTTPS, Authorization header redaction/forwarding, secret custody, network controls and restore/revocation procedure before deployment. No CI.

SRM-017: run private-document and existing regression suite, populated 0017→0018 upgrade and audit verification per [Private documents](PRIVATE-DOCUMENTS.md). Test actual HTTPS/proxy, file/body limits, PDF/image worker dependency and sandbox/malware policy, backups, retention and mobile upload quality before deployment. No CI.

SRM-018: run manual incident simulation and regression suite, populated migration and audit verification per [Security incidents](SECURITY-INCIDENTS.md). Owner must perform live tabletop escalation/recovery exercise, validate responsible officers, evidence storage, response targets and compliance-approved reporting procedure before production. No CI.

SRM-019: run manual maker-checker and existing regressions, populated 0019→0020 migration and audit integrity verification per [Maker-checker](MAKER-CHECKER.md). Test independent real administrator MFA and account/role recovery/restore on staging before production. No CI.

SRM-020: run session and existing regressions, populated 0020→0021 upgrade and ledger verification per [Active sessions](ACTIVE-SESSIONS.md); test real browsers/devices, session-key rotations, revocation under multiple workers, cookie policies, staging restore/re-login and retention before production. No CI.

SRM-021: manually run vendor lifecycle and existing regressions per [Vendor lifecycle](VENDOR-LIFECYCLE.md). Verify historical ownership, failure rollback, replay-safe transitions, session invalidation, legacy flag reconciliation and rejected cross-role or nonsuperuser operations. On staging, test populated upgrade, actual administrator MFA reset and production-like concurrent requests before release. No CI.

SRM-022: run `config.test_vendor_codes` with the complete local regression suite, including concurrent portal onboarding, generated-column tamper attempts, owner/PK/deletion guard, same-name report separation, own-code display, large IDs and lifecycle persistence. Run actual populated 0022→0023 migration in disposable PostgreSQL, including stale sequence and invalid-ID rollback. Staging maintenance window and actual browser verification remain gates. No CI.
