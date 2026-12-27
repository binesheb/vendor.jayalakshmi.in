# SRM-022 — Permanent vendor identification codes

## Scope and format

Every vendor profile has a company-wide, permanent, automatically generated code: `VND-00000001`, `VND-00000002`, etc. The numeric part is the existing positive profile PK padded to at least eight digits; it expands without truncation beyond eight digits. Maximum supported length is 23 characters (prefix plus 19-digit bigint). No separate showroom or supply-mode namespace, manual assignment, name-based code, or claim of a gap-free sequence. Codes are predictable business identifiers, not secrets, and must not authorize access.

## Database enforcement

- PostgreSQL stores a generated unique column `VendorProfile.vendor_code`. Server-assigned identity PKs are inherently unique across concurrent inserts. The code expression is injective for positive PKs, so same-name vendors and existing IDs cannot collide. No application-side counter or retry loop. Automatic generation works for onboarding, genuine missing-profile repair, ORM bulk inserts and database inserts.
- The positive-ID check rejects invalid legacy identities. PostgreSQL rejects non-default direct SQL assignment; ORM writes to generated fields are ignored rather than persisted. Forms never expose an editable vendor code. The database update/delete trigger protects the PK and user FK and denies ordinary record deletion, reserving issued identities. Suspend rather than delete.
- A privileged database owner can still change schema, disable triggers or truncate tables; the row guard is not protection from such privileges. Preserve database role restrictions, backups, access logging and controlled recovery.
- Business fields, supply mode, activation flags, password reset and suspension/activation remain independent of the code. Existing product, decision, allocation and document relationships remain unchanged; codes are not a replacement for internal foreign keys.
- Admin account page, own vendor dashboard, existing authorized purchase review and document views display codes alongside names. Reports/CSV group by unique code plus current business name, separating vendors with identical names; report filters show the code and name. Existing authorization and vendor isolation enforce access; no new public lookup API or extra permissions. Account onboarding and repair retain their existing transaction/audit behavior.

## Migration 0023

Add a stored generated column (populates existing rows atomically) and unique constraint, positive-ID check, sequence reconciliation and protected identity trigger. Legacy active and disabled profiles retain their original PK, user, commercial data, state and links. The migration moves a stale identity sequence forward to one beyond the highest existing PK only if necessary, never rewinds. Invalid IDs or exhausted bigint space abort rather than inventing replacement identities. Do not hand-edit historical PKs/codes. On staging, inspect counts/PKs, invalid IDs, current sequence and database backup. Schedule a maintenance window for table scan/rewrite/DDL lock. A rollback drops the generated column/guard and does not rewind the sequence; operational recovery must be planned and approved, not a blind downgrade. Existing aligned rows receive codes even if inactive. Account without a profile gets a code only at genuine profile creation/repair.

## Verification

Django 5.2.20 and PostgreSQL 16.2, isolated synthetic local database, manual invocation without CI:
- `python manage.py check` — zero issues.
- `python manage.py makemigrations --check --dry-run` — no changes detected.
- `python manage.py test config.test_vendor_codes --noinput` — 5/5 passed, including four concurrent distinct portal onboardings with same business name, code tampering via submitted data/ORM/direct SQL, PK/owner/deletion guard, large-ID bulk generation, own-code display and same-name report separation.
- Actual populated 0022→0023 upgrade passed. Legacy active/suspended same-name profiles, historical product FK, imported ID 100000001 and stale sequence retained or reconciled as appropriate. An invalid negative legacy identity first caused atomic migration failure; no generated column or partial data changes remained. After removing that synthetic invalid row, the actual upgrade passed, and the next new profile received an ID above the imported maximum without truncation.
- Full `python manage.py test config --noinput` **123/123 passed** in 109.771 seconds. Initial focused test expected ORM generated-column mutation to raise rather than be ignored; corrected to assert unchanged value and actual SQL rejection. Initial full run had one test error because the update API requires the concrete field name `id`, not lookup alias `pk`; corrected and reran focused and full suites. Verification date: 2026-12-27 IST.

Production qualification remains pending: populated staging migration on real data, production PostgreSQL version, browser checks, operational backup/restore, contention and DDL duration. No CI workflow or deployment. No actual vendor data accessed or changed.
