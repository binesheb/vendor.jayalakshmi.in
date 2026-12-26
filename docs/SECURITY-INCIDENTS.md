# SRM-018 — Security incident management

## Access and roles
Existing internal workspace → Security incidents. Existing account/session/MFA and password-change enforcement applies; HTTPS required, CSRF on POST and no-store on case pages. Active internal user with unrestricted organizational scope and explicit `catalog.portal_incidents_read` can view all cases and restricted action history. Mutation also requires `catalog.portal_incidents_manage`. Superusers have both; vendors denied even with group permissions. No grants to existing groups; assign via role management. Responsible officer must already be eligible for both capabilities (and not be password-change-required). Assignment does not grant access. Managers can record evidence, deadlines, severity, assignment and escalation for any case; only the current responsible officer or superuser can transition lifecycle. If rights are revoked or a responsible officer is disabled, a manager must reassign; access revocation applies on next request. Ensure authorized officers have enforced MFA through the existing role policy.

## Incident workflow
Register a concise report with severity critical/high/medium/low and eligible responsible officer. Do not enter passwords, tokens, raw evidence contents or unnecessary personal details. Internal response targets from registration to first acknowledgement (transition to investigating):
| Severity | Default minutes | Environment override |
|---|---:|---|
| Critical | 15 | PORTAL_INCIDENT_CRITICAL_MINUTES |
| High | 60 | PORTAL_INCIDENT_HIGH_MINUTES |
| Medium | 240 | PORTAL_INCIDENT_MEDIUM_MINUTES |
| Low | 1440 | PORTAL_INCIDENT_LOW_MINUTES |

Values are 1–10080 minutes and nondecreasing by severity; change protected .env and apply through approved deployment procedure. Existing deadline snapshots are retained. Severity reassessment can shorten but not extend a target. UI indicates missed response target whether pending or acknowledged late. Targets are operational defaults, not statutory timelines. No automatic notifications, timer processes, detection or on-call integration. Officers must monitor the queue and use approved external communication channels.

The normal lifecycle is reported → investigating → contained → recovered → closed. Investigation may close when no containment/recovery is needed (record reason); recovered or closed can return to investigating with note. Original acknowledgement remains in the case history on reopening. A reason/note is mandatory for every action. Reassignment and escalation record previous/new officer; escalation increments the count. Escalation is a recorded responsibility handoff, not external notification. Containment/recovery actions are documented, not automatically executed. State transitions validate current case state and version. Concurrent stale updates return 409; reload before retry. No case or event deletion/overwrite interface.

## Evidence and reporting
Evidence is a restricted reference to material preserved in approved external evidence storage, with custodian and optional SHA-256 supplied by the officer; the portal does not fetch, inspect, hash or host that evidence. Custody transfers reference an evidence record in the same case and retain actor, timestamp, new custodian and rationale. Do not paste access tokens or sensitive filenames/URLs; use opaque approved references. Document acquisition, chain of custody and preservation outside the portal according to organizational policy. Evidence records remain immutable.
External reporting deadlines are manually entered with authority/reviewed basis, timezone-aware due timestamp (UI Asia/Kolkata) and note. Pending/overdue/completed indications and separate completion event/time retained; duplicate completion and other-case references denied. Confirm actual deadlines, applicability and reporting procedure with authorized legal/compliance personnel. This module never calculates legal deadlines or submits notifications. Completion records operator assertion, not proof of receipt. Closed cases may still receive evidence/deadline updates or be reopened; no automatically enforced closure checklist.

## Audit and storage
Every accepted report or update creates an immutable IncidentEvent and linked central AuditLedger entry in a single transaction, serialized by incident row lock and version. Central ledger stores actor, event type, case/event UUID, severity, state, assignee, version and limited safe metadata; not full narrative, evidence references/digest, legal basis or custodian. Ordinary UPDATE/DELETE of timeline rows blocked by trigger; database owners can bypass restrictions. The central verifier checks ledger entries, not independent proof of external evidence integrity or every case-event field. No automatic read/denied access audit or evidence file storage. Protect database/backups and case history, assign retention and evidence custody responsibilities, and retain independent ledger checkpoints.

## Migration and release
Migration 0019 adds SecurityIncident and IncidentEvent tables and two ungranted permission records linked to existing role management. Existing source data unchanged. New tables empty. Backup before migration; avoid destructive downgrade. Existing JSPL deployment and recovery standards apply; no CI or production deployment by SRM-018. Before release perform real operator tabletop detection/escalation/containment/recovery/closure, confirm actual communications, escalation roster and reviewed reporting deadlines, test MFA policy, HTTPS, storage/backup access, evidence custody and restore, and approve operational target policy.

## Manual verification — 2026-12-27
Django 5.2.20 / disposable PostgreSQL 16.2, synthetic case data. `manage.py check` passed, `makemigrations --check --dry-run` no changes. 89/89 tests passed including eight new simulations: configurable target and severity reassessment, responsible officer assignment/escalation/lifecycle/reopen, invalid officer/stale version, same-case evidence and custody, reviewed external reporting deadline/overdue/completion and duplicate rejection, reader/vendor/scope/HTTPS/CSRF authorization, audit rollback and history immutability, and officer revocation. Populated 0018→0019 upgrade preserved prior account/ledger, new tables empty, both new permissions not automatically assigned to groups, new test incident appended and verify_audit passed. No real notifications or official incident reports sent.
```sh
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py test config.test_security_incidents config.test_private_documents config.test_api_credentials config.test_central_audit config.test_login_abuse config.test_password_security config.test_mfa config.test_rbac config.test_org_scope config.test_vendor_isolation config.test_acceptance config.test_security config.test_audit config.test_catalog_security config.test_unified_vendor config.test_standard_masters --noinput
```
Production qualification and actual legal/compliance review are pending.
