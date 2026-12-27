# SRM-021 — Unified vendor profile and account lifecycle

Approved scope: existing single vendor-account/profile administration page, transactional onboarding, explicit lifecycle, secure password reset, history preservation and local regression. No CI or production deployment.

## Operations

- Create account: normalized username, unique account, mandatory vendor business name/contact/phone, optional email/address/GSTIN and supply mode (central/direct/both; both default). User, role, profile, first-password-change marker, notification and audit commit atomically. New identity and linked profile active by default. Case-normalized username plus existing database uniqueness protects concurrent portal submissions. GSTIN validation is syntactic; no government registration verification.
- Edit business details: linked profile only; the server fixes owner and status, ignores client attempts to change them, and updates the user display name with the contact. A missing profile can be repaired without activation. The required business fields and supply mode must be present before activation.
- Suspend: explicit POST, synchronized inactive flags, prior usable password retained as a protected history hash, credential invalidated, SRM-020 tracked and legacy sessions revoked, audit and notification. No deletion or reassignment of suppliers, product photos, decisions, allocations, documents or associated identities.
- Reset: same existing recent MFA, administrator password and identity-verification gate for both account-page and dedicated reset route; password history validation, mandatory password change and session revocation. Retain MFA enrollment, and do not change active flags. Deliver the temporary password through the organization's approved secure out-of-band process.
- Activate: explicit POST, valid vendor profile and usable password required. After ordinary suspension, reset first. Revoke previous sessions again, mark required password change, synchronize flags, audit and notify. Previously disabled legacy pairs with a usable credential remain disabled during migration; an authorized explicit activation can retain that credential with mandatory change. Repeated identical requests are idempotent. Legacy action-less toggle requests are suspension-only, for both vendor and purchase accounts.
- Only active superusers can mutate nonstaff/nonsuperuser accounts; HTTPS and CSRF required. Existing MFA middleware protects administrators; reset additionally requires recent MFA and confirmation. Conflicting Vendor/Purchase membership is rejected in vendor management and interactive sign-in. Staff/superuser identities retain their independent auth policy. Missing or inactive vendor profile blocks password sign-in and pending MFA ticket verification. Existing business data access continues to use SRM-011 ownership checks. Changes to role/scope remain governed separately by SRM-019.

## Upgrade

Migration catalog/0022_vendor_lifecycle reconciles missing and mismatched nonstaff/non-superuser Vendor-only identities without enabling any existing disabled account. If newly suspended user has a usable password, retain its prior hash and invalidate it. Synchronize flags to false, reject legacy session adoption and revoke tracked sessions. Aligned active and aligned disabled pairs are unchanged, including their existing credentials. Conflicting Vendor/Purchase roles are not silently changed by the migration. No records deleted or ownership changed. This is a forward-only data migration; use a verified backup and controlled restore rather than assuming reversed data can be reconstructed. Review mismatched or missing profiles on a staging copy, repair and verify account identity before activation.

## Manual local verification — 2026-12-27 (IST)

Fresh isolated PostgreSQL 16.2, Django 5.2.20, synthetic credentials only:
- `python manage.py check` — passed, zero issues.
- `python manage.py makemigrations --check --dry-run` — passed, no changes detected.
- `python manage.py test config --noinput` — **118/118 passed** in 113.768 seconds, no CI. Initial 117-test run had one test-fixture assertion (mandatory password-change redirect before authorization); fixture corrected, extra MFA/document/legacy checks added, full suite rerun.
- Populated disposable PostgreSQL upgrade catalog 0021 → 0022 passed: five legacy identities (aligned active, aligned disabled, both mismatch directions, missing profile), one product and one active session. Verified flags, identity and historical product retention, prior password history, legacy rejection and tracked revocation.
- New lifecycle tests cover duplicate normalized username, atomic rollback on audit failure, suspension replay, explicit activation/reset, session revocation, preserved product/decision/allocation/private-document relationships, profile owner/status tampering, missing-profile repair, HTTPS and denied unauthorized/malformed requests, conflicting roles and rejection of pending MFA for inactive profiles.

Production qualification remains pending: staging upgrade on real data, operator review of legacy identities, actual browser/MFA and secure credential delivery, production-like concurrent operations and recovery drill. No CI workflow added or triggered; no production migration, deployment or live data touched. Profile edits preserve references, not versioned snapshots of personal data; later milestones cover vendor codes, contacts, addresses and verification.

## SRM-022 extension
Issued vendor codes are assigned automatically by the generated database column; they persist through all lifecycle operations. Physical profile deletion and reassignment of its PK or user are now denied by a database guard. Repair only genuinely missing historical profiles; no recreation of issued identities. Suspend instead of deleting. See [Vendor codes](VENDOR-CODES.md).
