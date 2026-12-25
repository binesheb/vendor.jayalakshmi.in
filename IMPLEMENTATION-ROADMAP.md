# Implementation and verification tracker

All entries OPEN unless objective evidence is recorded. No release authorized.

| ID | Severity | Evidence / gap | Remediation | Dependencies | Acceptance criteria | Status | Verification / reviewer / date | Residual risk |
|---|---|---|---|---|---|---|---|---|
| VP-001 | High | Empty application | Implement schema, migrations and authentication | PRD | FR-01 tests pass | OPEN | None | Unauthorized access |
| VP-002 | High | No product submission | Implement vendor UI, validation and private uploads | VP-001 | FR-02 and upload security tests pass | OPEN | None | Data exposure |
| VP-003 | High | No approval workflow | Implement state transitions and audit trail | VP-002 | FR-03 tests pass | OPEN | None | Untraceable decisions |
| VP-004 | High | No allocations | Implement showroom master and transactional allocations | VP-003 | FR-04/05 concurrency and permissions tests pass | OPEN | None | Over-allocation |
| VP-005 | High | No deployment | Docker Compose, install/update scripts, health checks | VP-001 | Clean Linux install on 3005 and update verified | OPEN | None | Downtime |
| VP-006 | High | No recovery | Backup/restore scripts and off-host policy | VP-005 | Restore drill passes | OPEN | None | Data loss |
| VP-007 | High | No security verification | Threat model, dependency scanning, RBAC/CSRF tests, secret checks | VP-001–006 | No unresolved high/critical release blockers | OPEN | None | Compromise |
| VP-008 | High | No CI | Add automated tests and container build | VP-001–005 | Green main workflow with recorded SHA | OPEN | None | Regression |
| VP-009 | Medium | Public repository | Confirm visibility with owner; never store sensitive data | Owner decision | Visibility reviewed and secret scan passes | OPEN | None | Source exposure |
| VP-010 | Medium | Procurement rules incomplete | Confirm PO and delivery requirements | Business decision | Approved specification and tests | OPEN | None | Workflow mismatch |

Owner: unassigned unless explicitly designated. Use stable IDs, append dated evidence and reviewer identity; VERIFIED requires objective passing evidence. Keep PRD, code, migrations, tests and deployment documentation synchronized in each change.
