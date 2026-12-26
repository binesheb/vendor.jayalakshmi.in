# Multi-factor authentication (SRM-012)

## User workflow

- Superusers and staff always require MFA. Purchase, finance and administrator groups have mandatory defaults; other roles are optional until configured or a factor is enrolled. Superusers may configure individual group requirements, with any required group taking precedence. Enrolled accounts always require MFA even when their role is optional. Existing users keep their accounts/passwords; mandatory accounts enroll on their first HTTPS password sign-in before accessing the application. Existing password-only sessions for mandatory/enrolled accounts must sign in again.
- Use an authenticator app (TOTP: six digits, 30 seconds, setup key entered manually) or a WebAuthn passkey on a supported HTTPS browser. Password verification precedes factor verification. WebAuthn requests explicit user verification (e.g. fingerprint, PIN or device unlock).
- Save the ten single-use recovery codes offline immediately after first enrollment or regeneration. Codes cannot be re-displayed. The MFA settings page supports adding/removing factors and regenerating codes after a recent verified sign-in and password confirmation. A required account cannot remove its last factor.
- A superuser may reset MFA for an ordinary active account only after following the company's independent identity verification procedure, recent MFA and password confirmation. This revokes previous factors/codes and invalidates verified sessions; the account must enroll again. Superusers cannot reset their own MFA or other privileged accounts through this workflow. Privileged users should register multiple factors and preserve recovery codes; loss of every factor/code requires an owner-approved offline recovery procedure, not a web bypass.

## Deployment prerequisites

- Apply migration 0013 before accepting application traffic with the new version. Normal update/upgrade must preserve the existing database and configuration. Do not run clean install to upgrade.
- Use the existing approved HTTPS Mailcow proxy, restricted backend and trusted forwarded-protocol configuration. Do not expose plaintext access. MFA views reject HTTP. Host and TLS certificate must match the configured origin. Default passkey relying-party ID is `vendor.jayalakshmi.in`, origin `https://vendor.jayalakshmi.in`. For a separately approved deployment set `MFA_RP_ID` and `MFA_ORIGIN` to the exact HTTPS hostname/origin. Do not derive them from untrusted request headers. Passkeys registered to one RP cannot be used at another. A change of RP needs recovery/re-enrollment planning.
- Keep `DJANGO_SECRET_KEY` stable and private across routine updates and protected backups: it is used to derive a purpose-separated TOTP encryption key and recovery/ticket digests. Rotation invalidates these factors/digests and sessions; plan qualified recovery or re-enrollment ahead of any intentional rotation. Never print code, key or setup seed in logs. Protect database and config backups independently.
- Verify system time/NTP, TLS, first-time enrollment for a test administrator, login with TOTP and passkey, recovery codes/revocation, role policy, password-change and rollback/recovery paths in disposable/staging deployments before production rollout. No automatic CI; do not deploy based only on repository tests.

## Security controls and manual regression verification

The portal uses maintained WebAuthn and TOTP libraries, encrypted TOTP seeds, digest-only recovery codes, account-bound five-minute database tickets, single-use challenges/codes, monotonic TOTP counter, credential sign counter and user verification, transactional factor state, five-failure/15-minute MFA lockout, session version checks, CSRF and no-cache responses. Enrollment, verification/failure, removal, recovery and policy changes are audited without factor secrets.

Run with synthetic test-only PostgreSQL parameters and Django secret, never against the live database. Set `PORTAL_ENABLE_ACCOUNTS=1` and `DJANGO_ALLOWED_HOSTS=testserver`, then:

```sh
python manage.py test config.test_mfa config.test_rbac config.test_org_scope config.test_vendor_isolation config.test_acceptance config.test_security config.test_audit config.test_catalog_security config.test_unified_vendor config.test_standard_masters --noinput
```

The WebAuthn test constructs a synthetic software key and authenticator response, exercises the library's real cryptographic verification, and rejects replay/wrong origin. Browser/hardware differences, target PostgreSQL 17 deployment, production migration and recovery rehearsal are separate acceptance gates. Do not label them verified without evidence.

## Session revocation regression
All authenticated sessions record the factor-state version, including password-only sessions on optional accounts. Removing the final optional factor invalidates older password-only and MFA-verified sessions on their next protected request; the initiating session remains current, and fresh optional password sign-in remains available. Legacy password-only sessions remain compatible with untouched version-zero accounts. This is covered by the regression suite; no additional schema migration is needed.

SRM-020 extends session binding: pending password-bound MFA tickets are not active sessions; only complete successful authentication registers. Authenticated MFA enrollment/rotation preserves current session ID while updating key/version binding; factor removal updates binding; admin MFA reset revokes target's tracked and unseen legacy sessions. Existing version-based stale-session enforcement remains. See [Active sessions](ACTIVE-SESSIONS.md).
