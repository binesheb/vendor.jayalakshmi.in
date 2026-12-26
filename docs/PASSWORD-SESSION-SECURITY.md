# SRM-013 — Password and session security

## Policy and operation
The existing admin-created vendor and internal accounts, password-change-on-first-login, CSRF, secure cookies and SRM-012 factor policy are preserved. No public recovery enrollment or email reset is added. Configuration is deployment/operator controlled (environment variables in the existing application configuration; no new UI or automatic deployment):
| Environment variable | Default | Allowed values |
|---|---:|---|
| PORTAL_PASSWORD_MIN_LENGTH | 12 characters | 12–64 |
| PORTAL_PASSWORD_HISTORY | 5 previous passwords | 1–10 |
| PORTAL_SESSION_IDLE_SECONDS | 1800 (30 minutes) | 60 to configured absolute maximum |
| PORTAL_SESSION_MAX_SECONDS | 43200 (12 hours) | 300–86400 |

Invalid or inconsistent settings fail at startup; when reducing absolute lifetime below the default idle interval set both explicitly. Maximum new password length is 128 characters; existing Django common, numeric and similarity validators remain. Existing passwords are not forcibly rotated or rehashed by the migration. The initial fresh-database bootstrap remains a separate existing workflow and forces password change before access. No routine forced periodic expiration is imposed. Password change/reset denies current password and retained recent passwords; historical checking starts with the existing hash on first mutation. Existing pre-migration password history cannot be reconstructed. At most ten prior Django encoded hashes per account are stored (configurable lookback up to ten), including the usable password discarded when disabling an account. No plaintext history or reset secrets. Treat history as sensitive credential data; protect database/backups, do not export or log hashes.

Password changes lock the user record, verify active account and existing session auth hash, validate old/new passwords, preserve the old hash and audit the change. Django password-auth hash invalidates other sessions on their next request and pending MFA tickets; the initiating valid session preserves its deadline. Change attempts are bounded separately from sign-in. Administrator-assisted reset is HTTPS-only, requires active privileged MFA session, recent verified sign-in (existing five-minute window), administrator password and explicit independent identity confirmation; both inline and standalone endpoints share the check. Admin cannot reset staff/superuser via this route. Reset forces next-login change, revokes older password-bound sessions and tickets, preserves existing MFA enrollment, and rejects password reuse. Disabled users remain disabled until separately enabled. No recovery secret is sent to a vendor by the portal. Never send temporary passwords over insecure channels. Privileged lost-password recovery remains owner-controlled offline procedure.

## Session deadlines
On successful password-only authentication or completed mandatory MFA login record server-side issue and last activity times and fixed cookie expiry. Authenticated business views reject expired idle or maximum-age sessions before MFA and business authorization. Session activity is tracked at second resolution; background requests count as activity. Adding a factor and changing password do not extend the absolute deadline. Legacy valid sessions without clocks adopt remaining database expiry on first protected request, bounded by new maximum; idle tracking starts then, not retrospectively. Unauthenticated health and logout remain available. Password-bearing sign-in, change, account creation and reset reject plaintext HTTP; Mailcow must forward trusted HTTPS as documented. Configure only the existing trusted proxy; do not expose backend or deploy on plaintext. Session inventory and targeted remote revocation remain SRM-020.

## Migration and manual acceptance
Migration 0014 creates a new PasswordHistory table only. Preserve all existing accounts, credentials, MFA, scopes and vendor/product data. Upgrade through preserving update, backup and restore rehearsal; never clean-install to upgrade. Run with disposable PostgreSQL and synthetic settings (see MFA.md):
```sh
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py test config.test_password_security config.test_mfa config.test_rbac config.test_org_scope config.test_vendor_isolation config.test_acceptance config.test_security config.test_audit config.test_catalog_security config.test_unified_vendor config.test_standard_masters --noinput
```
Verify password reuse including disabled account reset; forced change and old session invalidation; idle and absolute deadlines; HTTP rejection; administrator reset denial without verification, preserved MFA and both reset paths. Browser/device, representative populated PostgreSQL 17 upgrade, operator recovery and release verification remain open. No CI or production deployment.

## SRM-020 session registry extension
Existing idle/absolute expiry and password history unchanged. Each completed login registers an opaque session identity and server-side binding; self password change rotates and rebinds current, revokes other tracked and unseen legacy sessions. Reset/disable revoke all. Check registry before protected view; next request after revocation denied even if cookie remains. See [Active sessions](ACTIVE-SESSIONS.md) for listing/revocation and migration behavior.
